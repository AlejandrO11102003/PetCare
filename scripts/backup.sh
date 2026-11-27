#!/usr/bin/env bash
# Respaldo logico de la BD -> backups/petcare_FECHA.sql (+ checksum)
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
mkdir -p backups
F="backups/petcare_$(date +%Y%m%d_%H%M%S).sql"
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner > "$F"
sha256sum "$F" | tee "$F.sha256"
echo "Respaldo creado: $F"
