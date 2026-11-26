#!/usr/bin/env bash
set -e

echo "=== ResearchMate AI Backend Startup ==="

# 1. Run database schema migrations, pgvector extension, and synthesis cache table
echo "Running database initialization and migrations..."
python init_db.py

# 2. Bind to Render assigned port (defaults to 8000 if not set)
PORT="${PORT:-8000}"
WORKERS="${WEB_CONCURRENCY:-2}"

echo "Starting Gunicorn with Uvicorn workers ($WORKERS workers) on 0.0.0.0:$PORT..."
exec gunicorn app.main:app \
  --workers "$WORKERS" \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind "0.0.0.0:$PORT" \
  --access-logfile - \
  --error-logfile - \
  --timeout 120
