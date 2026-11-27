#!/usr/bin/env bash
# Muestra cantidad de citas y una huella (md5) del contenido, para comparar antes/despues.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
DB="${1:-$POSTGRES_DB}"
docker compose exec -T db psql -U "$POSTGRES_USER" -d "$DB" -At -F ' | ' -c \
 "SELECT count(*) AS citas, coalesce(md5(string_agg(concat_ws(',',id,dueno,mascota,veterinario,fecha_hora,estado), ';' ORDER BY id)),'-') AS huella FROM citas;"
