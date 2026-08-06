#!/bin/bash
set -euo pipefail

PGDATA="/var/lib/postgresql/data"
PG_BIN="/usr/lib/postgresql/15/bin"

if [ ! -f "${PGDATA}/PG_VERSION" ]; then
  mkdir -p "${PGDATA}"
  chown -R postgres:postgres "${PGDATA}"
  su postgres -c "${PG_BIN}/initdb -D ${PGDATA}"
  echo "host all all 127.0.0.1/32 trust" >> "${PGDATA}/pg_hba.conf"
  echo "host all all ::1/128 trust" >> "${PGDATA}/pg_hba.conf"
fi

su postgres -c "${PG_BIN}/pg_ctl -D ${PGDATA} -w start"
su postgres -c "psql -c \"CREATE USER lifestylo WITH PASSWORD 'lifestylo';\"" 2>/dev/null || true
su postgres -c "psql -c \"CREATE DATABASE lifestylo OWNER lifestylo;\"" 2>/dev/null || true

/usr/local/bin/qdrant &
for _ in $(seq 1 30); do
  curl -sf http://127.0.0.1:6333/healthz >/dev/null && break
  sleep 1
done

exec uvicorn app.main:app --host 0.0.0.0 --port 7860
