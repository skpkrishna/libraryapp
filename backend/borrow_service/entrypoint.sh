#!/bin/sh
set -e

cd /app/borrow_service

echo "Running database migrations..."
python -m alembic upgrade head

echo "Starting Borrow Service..."
cd /app
exec uvicorn borrow_service.main:app --host 0.0.0.0 --port 8002
