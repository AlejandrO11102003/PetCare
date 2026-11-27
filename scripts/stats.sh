#!/usr/bin/env bash
# Registra CPU y memoria de los contenedores cada 2 s en evidencias/stats.csv. Detener con Ctrl+C.
cd "$(dirname "$0")/.."
OUT="${1:-evidencias/stats.csv}"
echo "hora,contenedor,cpu,memoria" > "$OUT"
while true; do
  docker stats --no-stream --format "$(date +%H:%M:%S),{{.Name}},{{.CPUPerc}},{{.MemUsage}}" >> "$OUT"
  sleep 2
done
