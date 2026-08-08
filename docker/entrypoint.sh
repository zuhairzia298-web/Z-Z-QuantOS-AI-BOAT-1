#!/bin/sh
set -e
if [ "$QUANTOS_STANDALONE" != "false" ]; then
  echo "[entrypoint] Starting QuantOS backend..."
  (cd /app/backend-py && uvicorn app.main:app --host 0.0.0.0 --port 3001) &
fi
echo "[entrypoint] Starting nginx..."
exec nginx -g 'daemon off;'
