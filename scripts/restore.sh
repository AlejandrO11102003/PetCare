#!/usr/bin/env bash
# Uso: scripts/restore.sh backups/ARCHIVO.sql [base_destino]
# Si base_destino != la base de produccion, se recrea vacia antes de restaurar.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
FILE="${1:?Indique el archivo de respaldo}"
DEST="${2:-$POSTGRES_DB}"
if [ "$DEST" != "$POSTGRES_DB" ]; then
  docker compose exec -T db psql -U "$POSTGRES_USER" -d postgres \
    -c "DROP DATABASE IF EXISTS \"$DEST\";" -c "CREATE DATABASE \"$DEST\";"
fi
docker compose exec -T db psql -U "$POSTGRES_USER" -d "$DEST" -v ON_ERROR_STOP=1 -q < "$FILE"
echo "Restaurado $FILE en la base $DEST"
