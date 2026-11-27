#!/usr/bin/env python3
"""Carga pequena y reproducible (solo libreria estandar).
Uso: python3 scripts/loadtest.py [--url URL] [--users 20] [--requests 25] [--seed 1]
Cada usuario hace: 1 POST (cita nueva), 1 PUT y luego GETs. Informa p50/p95/max, errores y reparto por instancia."""
import argparse, json, random, statistics, threading, time, urllib.request, urllib.error
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://localhost:8080")
ap.add_argument("--users", type=int, default=20)
ap.add_argument("--requests", type=int, default=25, help="solicitudes por usuario")
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()

lat, errs, inst, lock = [], Counter(), Counter(), threading.Lock()

def call(method, path, body=None):
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(a.url + path, data=data, method=method, headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            r.read(); code = r.status; who = r.headers.get("X-Instance", "?")
    except urllib.error.HTTPError as e:
        code, who = e.code, e.headers.get("X-Instance", "?")
    except Exception:
        code, who = 0, "-"
    dt = (time.perf_counter() - t0) * 1000
    with lock:
        lat.append(dt); inst[who] += 1
        if code >= 400 or code == 0:
            errs[code] += 1
    return code

def user(uid):
    rnd = random.Random(a.seed * 1000 + uid)
    cid = None
    for i in range(a.requests):
        if i == 0:   # cita unica por usuario/iteracion de corrida
            body = {"dueno": f"Cliente {uid}", "telefono": "999000111", "mascota": f"Mascota{uid}", "especie": "Perro",
                    "motivo": "Carga", "veterinario": f"Vet-carga-{uid}-{int(time.time())}", "fecha_hora": "2032-01-01T09:00"}
            req = urllib.request.Request(a.url + "/citas", data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json"})
            t0 = time.perf_counter()
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    cid = json.loads(r.read())["id"]; code = r.status; who = r.headers.get("X-Instance", "?")
            except Exception:
                code, who = 0, "-"
            with lock:
                lat.append((time.perf_counter() - t0) * 1000); inst[who] += 1
                if code != 201: errs[code] += 1
        elif i == 1 and cid:
            call("PUT", f"/citas/{cid}", {"estado": "ATENDIDA"})
        else:
            call("GET", "/citas?fecha=2032-01-01")
        time.sleep(rnd.uniform(0, 0.05))

t0 = time.perf_counter()
ths = [threading.Thread(target=user, args=(u,)) for u in range(a.users)]
[t.start() for t in ths]; [t.join() for t in ths]
total = time.perf_counter() - t0
lat.sort(); n = len(lat)
print(f"Solicitudes: {n} | Duracion: {total:.1f}s | Throughput: {n/total:.1f} req/s")
print(f"Errores: {sum(errs.values())} ({100*sum(errs.values())/n:.2f}%) detalle={dict(errs)}")
print(f"Latencia ms -> p50={statistics.median(lat):.1f}  p95={lat[int(n*0.95)-1]:.1f}  max={lat[-1]:.1f}")
print(f"Reparto por instancia: {dict(inst)}")
