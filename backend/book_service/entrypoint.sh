#!/bin/sh
set -e

cd /app/book_service

echo "Running database migrations..."
python -m alembic upgrade head

echo "Starting Book Service..."
cd /app
exec uvicorn book_service.main:app --host 0.0.0.0 --port 8001
