#!/bin/sh
set -e

# Run database setup & migrations before starting app
echo "[ResearchMate AI] Running database initialization and migrations..."
python init_db.py

# Start production Gunicorn server with Uvicorn workers
PORT="${PORT:-8000}"
WORKERS="${GUNICORN_WORKERS:-4}"
THREADS="${GUNICORN_THREADS:-2}"
TIMEOUT="${GUNICORN_TIMEOUT:-120}"
BACKLOG="${GUNICORN_BACKLOG:-2048}"

echo "[ResearchMate AI] Starting Gunicorn with ${WORKERS} Uvicorn workers on port ${PORT} (backlog ${BACKLOG})..."
exec gunicorn \
  -k uvicorn.workers.UvicornWorker \
  --bind "0.0.0.0:${PORT}" \
  --workers "${WORKERS}" \
  --threads "${THREADS}" \
  --timeout "${TIMEOUT}" \
  --backlog "${BACKLOG}" \
  --graceful-timeout 30 \
  --access-logfile - \
  --error-logfile - \
  app.main:app
