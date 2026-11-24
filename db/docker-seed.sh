#!/bin/sh
# Init de docker-compose (SCRUM-112): carga los datos sintéticos solo si SEED=1.
set -e
if [ "${SEED:-0}" = "1" ]; then
  psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /seed/seed.sql
fi
