"""PetCare Lima - API de citas (Flask + PostgreSQL)."""
import os
import socket
from datetime import datetime, timedelta, timezone

import psycopg2
from flask import Flask, jsonify, request, send_from_directory
from psycopg2 import errors, pool
from psycopg2.extras import RealDictCursor

app = Flask(__name__, static_folder="static")
INSTANCE = os.getenv("INSTANCE_NAME", socket.gethostname())
LIMA_TIMEZONE = timezone(timedelta(hours=-5))
ESTADOS = {"PROGRAMADA", "ATENDIDA", "CANCELADA", "NO_ASISTIO"}
REQUERIDOS = ["dueno", "telefono", "mascota", "especie", "motivo", "veterinario", "fecha_hora"]
EDITABLES = REQUERIDOS + ["estado"]
_pool = None
app.json.default = lambda o: o.isoformat() if hasattr(o, "isoformat") else str(o)  # fechas en ISO 8601


def get_pool():
    global _pool
    if _pool is None:
        _pool = pool.ThreadedConnectionPool(
            1, 5,
            host=os.environ["DB_HOST"], dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
            connect_timeout=3,
        )
    return _pool


def run(sql, params=(), fetch="all"):
    """Ejecuta una consulta con conexion del pool; hace commit/rollback."""
    p = get_pool()
    conn = p.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            out = cur.fetchall() if fetch == "all" else cur.fetchone() if fetch == "one" else None
        conn.commit()
        return out
    except Exception:
        conn.rollback()
        raise
    finally:
        p.putconn(conn)


def parse_fecha(valor):
    try:
        fecha = datetime.fromisoformat(valor)
        if fecha.tzinfo is not None:
            return fecha.astimezone(LIMA_TIMEZONE).replace(tzinfo=None)
        return fecha
    except (TypeError, ValueError):
        return None


def ahora_lima():
    return datetime.now(LIMA_TIMEZONE).replace(tzinfo=None)


@app.after_request
def add_instance(resp):
    resp.headers["X-Instance"] = INSTANCE
    return resp


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/whoami")
def whoami():
    return jsonify(instance=INSTANCE, hostname=socket.gethostname())


@app.get("/health")
def health():
    try:
        run("SELECT 1", fetch="one")
        return jsonify(status="ok", instance=INSTANCE)
    except Exception as e:
        return jsonify(status="error", instance=INSTANCE, detail=str(e)[:120]), 503


@app.post("/citas")
def crear():
    d = request.get_json(silent=True) or {}
    faltan = [c for c in REQUERIDOS if not str(d.get(c, "")).strip()]
    if faltan:
        return jsonify(error="Faltan campos", campos=faltan), 400
    fecha_hora = parse_fecha(d["fecha_hora"])
    if fecha_hora is None:
        return jsonify(error="fecha_hora invalida (use AAAA-MM-DDTHH:MM)"), 400
    if fecha_hora <= ahora_lima():
        return jsonify(error="La fecha y hora debe ser futura"), 400
    try:
        fila = run(
            """INSERT INTO citas (dueno, telefono, mascota, especie, motivo, veterinario, fecha_hora)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            [fecha_hora if c == "fecha_hora" else d[c] for c in REQUERIDOS], fetch="one")
    except errors.UniqueViolation:
        return jsonify(error="El veterinario ya tiene una cita a esa hora"), 409
    fila["atendido_por"] = INSTANCE
    return jsonify(fila), 201


@app.get("/citas")
def listar():
    cond, params = [], []
    if request.args.get("fecha"):
        cond.append("fecha_hora::date = %s")
        params.append(request.args["fecha"])
    if request.args.get("veterinario"):
        cond.append("veterinario = %s")
        params.append(request.args["veterinario"])
    if request.args.get("estado"):
        cond.append("estado = %s")
        params.append(request.args["estado"])
    where = ("WHERE " + " AND ".join(cond)) if cond else ""
    try:
        filas = run(f"SELECT * FROM citas {where} ORDER BY fecha_hora LIMIT 200", params)
    except psycopg2.DataError:
        return jsonify(error="Filtro invalido"), 400
    return jsonify(filas)


@app.get("/citas/<int:cid>")
def obtener(cid):
    fila = run("SELECT * FROM citas WHERE id = %s", [cid], fetch="one")
    return (jsonify(fila), 200) if fila else (jsonify(error="No existe"), 404)


@app.route("/citas/<int:cid>", methods=["PUT", "PATCH"])
def actualizar(cid):
    d = request.get_json(silent=True) or {}
    campos = {k: v for k, v in d.items() if k in EDITABLES}
    if not campos:
        return jsonify(error="Nada que actualizar"), 400
    if "estado" in campos and campos["estado"] not in ESTADOS:
        return jsonify(error="estado invalido", validos=sorted(ESTADOS)), 400
    if "fecha_hora" in campos:
        fecha_hora = parse_fecha(campos["fecha_hora"])
        if fecha_hora is None:
            return jsonify(error="fecha_hora invalida"), 400
        if fecha_hora <= ahora_lima():
            return jsonify(error="La fecha y hora debe ser futura"), 400
        campos["fecha_hora"] = fecha_hora
    sets = ", ".join(f"{k} = %s" for k in campos)  # las claves salen de la lista blanca EDITABLES
    try:
        fila = run(f"UPDATE citas SET {sets}, updated_at = now() WHERE id = %s RETURNING *",
                   list(campos.values()) + [cid], fetch="one")
    except errors.UniqueViolation:
        return jsonify(error="El veterinario ya tiene una cita a esa hora"), 409
    if not fila:
        return jsonify(error="No existe"), 404
    fila["atendido_por"] = INSTANCE
    return jsonify(fila)
