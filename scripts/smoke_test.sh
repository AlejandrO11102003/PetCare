#!/usr/bin/env bash
# P1 - Funcionamiento: crear, consultar, actualizar, duplicado (409) y validacion (400)
set -uo pipefail
URL="${1:-http://localhost:8080}"
H='Content-Type: application/json'
T=$(date +%s); FECHA="2031-03-$(printf '%02d' $((T % 28 + 1)))T10:00"
BODY="{\"dueno\":\"Ana Rojas\",\"telefono\":\"999111222\",\"mascota\":\"Firulais\",\"especie\":\"Perro\",\"motivo\":\"Vacuna\",\"veterinario\":\"Dr. Paz $T\",\"fecha_hora\":\"$FECHA\"}"
echo "1) Crear (esperado 201)";            curl -s -o r.json -w '%{http_code}\n' -X POST -H "$H" -d "$BODY" "$URL/citas"; cat /tmp/r.json; echo
ID=$(python3 -c "import json;print(json.load(open('r.json'))['id'])")
echo "2) Duplicado (esperado 409)";        curl -s -o /dev/null -w '%{http_code}\n' -X POST -H "$H" -d "$BODY" "$URL/citas"
echo "3) Invalido, sin campos (esperado 400)"; curl -s -o /dev/null -w '%{http_code}\n' -X POST -H "$H" -d '{"dueno":"x"}' "$URL/citas"
echo "4) Consultar por id (esperado 200)"; curl -s -w '\n%{http_code}\n' "$URL/citas/$ID"
echo "5) Actualizar estado (esperado 200)"; curl -s -o /dev/null -w '%{http_code}\n' -X PUT -H "$H" -d '{"estado":"ATENDIDA"}' "$URL/citas/$ID"
echo "6) Estado invalido (esperado 400)";  curl -s -o /dev/null -w '%{http_code}\n' -X PUT -H "$H" -d '{"estado":"XYZ"}' "$URL/citas/$ID"
echo "7) Listar por fecha (esperado 200)"; curl -s -o /dev/null -w '%{http_code}\n' "$URL/citas?fecha=${FECHA%T*}"
