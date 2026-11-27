#!/bin/bash
# Se ejecuta SOLO la primera vez que el volumen esta vacio.
set -e
psql -v ON_ERROR_STOP=1 -v app_pass="$APP_DB_PASSWORD" --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'EOSQL'
CREATE TABLE citas (
  id          SERIAL PRIMARY KEY,
  dueno       VARCHAR(100) NOT NULL,
  telefono    VARCHAR(20)  NOT NULL,
  mascota     VARCHAR(60)  NOT NULL,
  especie     VARCHAR(30)  NOT NULL,
  motivo      VARCHAR(200) NOT NULL,
  veterinario VARCHAR(60)  NOT NULL,
  fecha_hora  TIMESTAMP    NOT NULL,
  estado      VARCHAR(20)  NOT NULL DEFAULT 'PROGRAMADA'
              CHECK (estado IN ('PROGRAMADA','ATENDIDA','CANCELADA','NO_ASISTIO')),
  created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);
-- RF4: un veterinario no puede tener dos citas PROGRAMADAS a la misma hora
CREATE UNIQUE INDEX uq_vet_hora ON citas (veterinario, fecha_hora) WHERE estado = 'PROGRAMADA';
CREATE INDEX idx_citas_fecha ON citas (fecha_hora);

-- Usuario de la aplicacion con permisos minimos: sin DELETE ni DDL
CREATE ROLE app_user LOGIN PASSWORD :'app_pass';
GRANT CONNECT ON DATABASE petcare TO app_user;
GRANT USAGE ON SCHEMA public TO app_user;
GRANT SELECT, INSERT, UPDATE ON citas TO app_user;
GRANT USAGE, SELECT ON SEQUENCE citas_id_seq TO app_user;
EOSQL
