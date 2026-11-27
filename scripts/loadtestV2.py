
#!/usr/bin/env python3
"""
Prueba de carga reproducible para API REST.

Uso:
    python3 scripts/loadtest.py
    python3 scripts/loadtest.py --url http://localhost:8080
    python3 scripts/loadtest.py --users 50 --requests 100
    python3 scripts/loadtest.py --url http://localhost:8080 --users 20 --requests 25 --seed 1

Cada usuario realiza:
    - 1 POST (crear cita)
    - 1 PUT (actualizar cita)
    - GETs restantes

Genera:
    resultados/detalle_FECHA.csv
    resultados/resumen_FECHA.csv

Métricas:
    - p50, p95 y latencia máxima
    - Errores HTTP
    - Throughput
    - Distribución por instancia
"""

import argparse
import csv
import json
import os
import random
import statistics
import threading
import time
import urllib.request
import urllib.error

from collections import Counter
from datetime import datetime


# --------------------------------------------------
# CONFIGURACION
# --------------------------------------------------

ap = argparse.ArgumentParser(
    description="Prueba de carga para API REST"
)

ap.add_argument("--url", default="http://localhost:8080")
ap.add_argument("--users", type=int, default=20)
ap.add_argument("--requests", type=int, default=25)
ap.add_argument("--seed", type=int, default=1)

a = ap.parse_args()

if a.users < 1 or a.requests < 1:
    ap.error("--users y --requests deben ser mayores que cero")


# --------------------------------------------------
# VARIABLES COMPARTIDAS
# --------------------------------------------------

lat = []
errs = Counter()
inst = Counter()
detalle = []

lock = threading.Lock()

total_exitosas = 0
total_fallidas = 0
disponibilidad_instancia = Counter()
solicitudes_instancia = Counter()


# --------------------------------------------------
# REGISTRO DE SOLICITUDES
# --------------------------------------------------

def registrar(method, path, code, dt, who):

    global total_exitosas, total_fallidas

    with lock:

        lat.append(dt)
        inst[who] += 1
        solicitudes_instancia[who] += 1

        error = not (200 <= code < 400)

        if error:
            errs[code] += 1
            total_fallidas += 1
        else:
            total_exitosas += 1
            disponibilidad_instancia[who] += 1

        detalle.append({
            "fecha_hora": datetime.now().isoformat(
                timespec="milliseconds"
            ),
            "metodo": method,
            "endpoint": path,
            "codigo": code,
            "latencia_ms": round(dt, 2),
            "instancia": who,
            "disponible": not error,
            "error": error
        })


# --------------------------------------------------
# EJECUTAR SOLICITUD HTTP
# --------------------------------------------------

def call(method, path, body=None):

    data = json.dumps(body).encode() if body is not None else None

    req = urllib.request.Request(
        a.url + path,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json"
        }
    )

    t0 = time.perf_counter()

    try:

        with urllib.request.urlopen(req, timeout=10) as r:

            r.read()
            code = r.status
            who = r.headers.get("X-Instance", "?")

    except urllib.error.HTTPError as e:

        code = e.code
        who = e.headers.get("X-Instance", "?")

    except Exception:

        code = 0
        who = "-"

    dt = (time.perf_counter() - t0) * 1000

    registrar(method, path, code, dt, who)

    return code


# --------------------------------------------------
# SIMULACION DE USUARIO
# --------------------------------------------------

def user(uid):

    rnd = random.Random(a.seed * 1000 + uid)

    cid = None

    for i in range(a.requests):

        # POST: crear cita
        if i == 0:

            body = {
                "dueno": f"Cliente {uid}",
                "telefono": "999000111",
                "mascota": f"Mascota{uid}",
                "especie": "Perro",
                "motivo": "Carga",
                "veterinario": (
                    f"Vet-carga-{uid}-{int(time.time())}"
                ),
                "fecha_hora": "2032-01-01T09:00"
            }

            req = urllib.request.Request(
                a.url + "/citas",
                data=json.dumps(body).encode(),
                method="POST",
                headers={
                    "Content-Type": "application/json"
                }
            )

            t0 = time.perf_counter()

            try:

                with urllib.request.urlopen(
                    req,
                    timeout=10
                ) as r:

                    response = json.loads(r.read())

                    cid = response["id"]
                    code = r.status
                    who = r.headers.get("X-Instance", "?")

            except urllib.error.HTTPError as e:

                code = e.code
                who = e.headers.get("X-Instance", "-")

            except Exception:

                code = 0
                who = "-"

            dt = (time.perf_counter() - t0) * 1000

            registrar("POST", "/citas", code, dt, who)

        # PUT: actualizar cita
        elif i == 1 and cid is not None:

            call(
                "PUT",
                f"/citas/{cid}",
                {"estado": "ATENDIDA"}
            )

        # GET: consultar citas
        else:

            call(
                "GET",
                "/citas?fecha=2032-01-01"
            )

        time.sleep(rnd.uniform(0, 0.05))


# --------------------------------------------------
# EJECUTAR PRUEBA DE CARGA
# --------------------------------------------------

print("\n======================================")
print("       PRUEBA DE CARGA API REST")
print("======================================")

print(f"URL: {a.url}")
print(f"Usuarios: {a.users}")
print(f"Solicitudes por usuario: {a.requests}")
print(f"Semilla: {a.seed}")

t0 = time.perf_counter()

ths = [
    threading.Thread(target=user, args=(u,))
    for u in range(a.users)
]

for t in ths:
    t.start()

for t in ths:
    t.join()

total = time.perf_counter() - t0


# --------------------------------------------------
# CALCULAR METRICAS
# --------------------------------------------------

n = len(lat)

if n == 0:
    raise SystemExit("No se registraron solicitudes.")

lat.sort()

p50 = statistics.median(lat)
p95 = lat[min(int(n * 0.95), n - 1)]
max_lat = lat[-1]

total_errors = sum(errs.values())
error_pct = 100 * total_errors / n
throughput = n / total


disponibilidad_global = (
    total_exitosas / n
) * 100

print("\n======================================")
print("       DISPONIBILIDAD DEL SERVICIO")
print("======================================")

print(f"Solicitudes exitosas: {total_exitosas}")
print(f"Solicitudes fallidas: {total_fallidas}")

print(
    f"Disponibilidad global: "
    f"{disponibilidad_global:.2f}%"
)

estado = (
    "DISPONIBLE"
    if disponibilidad_global == 100
    else "DEGRADADO"
    if disponibilidad_global > 0
    else "NO DISPONIBLE"
)

print(f"Estado del servicio: {estado}")

print("\nDisponibilidad por instancia:")

for nombre, cantidad in solicitudes_instancia.items():

    exitosas = disponibilidad_instancia[nombre]

    porcentaje = (exitosas / cantidad) * 100

    print(
        f"{nombre}: {porcentaje:.2f}% "
        f"({exitosas}/{cantidad})"
    )


# --------------------------------------------------
# MOSTRAR RESULTADOS
# --------------------------------------------------

print("\n======================================")
print("           RESULTADOS")
print("======================================")

print(f"Solicitudes: {n}")
print(f"Duracion: {total:.2f} segundos")
print(f"Throughput: {throughput:.2f} req/s")

print(
    f"Errores: {total_errors} "
    f"({error_pct:.2f}%)"
)

print(f"Detalle errores: {dict(errs)}")

print("\nLatencia (ms):")

print(f"p50: {p50:.2f}")
print(f"p95: {p95:.2f}")
print(f"Max: {max_lat:.2f}")

print("\nReparto por instancia:")

for nombre, cantidad in inst.items():

    porcentaje = 100 * cantidad / n

    print(
        f"{nombre}: {cantidad} "
        f"({porcentaje:.2f}%)"
    )


# --------------------------------------------------
# GENERAR ARCHIVOS CSV
# --------------------------------------------------
import csv
from datetime import datetime
from pathlib import Path

# Carpeta superior a la ubicación del script -> evidencias
carpeta_evidencias = Path(__file__).resolve().parent.parent / "evidencias"
carpeta_evidencias.mkdir(parents=True, exist_ok=True)

fecha = datetime.now().strftime("%Y%m%d_%H%M%S")

# CSV DETALLE
archivo_detalle = carpeta_evidencias / f"detalle_{fecha}.csv"

with open(archivo_detalle, "w", newline="", encoding="utf-8-sig") as f:
    campos = [
        "fecha_hora",
        "metodo",
        "endpoint",
        "codigo",
        "latencia_ms",
        "instancia",
        "error",
        "disponible",
    ]

    writer = csv.DictWriter(f, fieldnames=campos)
    writer.writeheader()
    writer.writerows(detalle)

# CSV RESUMEN
archivo_resumen = carpeta_evidencias / f"resumen_{fecha}.csv"

with open(archivo_resumen, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)

    writer.writerow([
        "fecha_ejecucion",
        "url",
        "usuarios",
        "solicitudes_por_usuario",
        "total_solicitudes",
        "duracion_segundos",
        "throughput_req_s",
        "errores",
        "porcentaje_errores",
        "p50_ms",
        "p95_ms",
        "max_ms",
        "seed",
        "solicitudes_exitosas",
        "solicitudes_fallidas",
        "disponibilidad_global_pct",
        "estado_servicio",
    ])

    writer.writerow([
        datetime.now().isoformat(timespec="seconds"),
        a.url,
        a.users,
        a.requests,
        n,
        round(total, 2),
        round(throughput, 2),
        total_errors,
        round(error_pct, 2),
        round(p50, 2),
        round(p95, 2),
        round(max_lat, 2),
        a.seed,
        total_exitosas,
        total_fallidas,
        round(disponibilidad_global, 2),
        estado,
    ])

# --------------------------------------------------
# FINALIZACION
# --------------------------------------------------

print("\n======================================")
print("          ARCHIVOS GENERADOS")
print("======================================")

print(f"Detalle: {archivo_detalle}")
print(f"Resumen: {archivo_resumen}")

print("\nPrueba de carga finalizada correctamente.")
