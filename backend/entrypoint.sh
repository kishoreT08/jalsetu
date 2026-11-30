#!/bin/sh
set -e

echo "=========================================================="
echo " Starting JalSetu Backend Services (FastAPI + MySQL)"
echo " Pilot: Karasangal Gram Panchayat, Tamil Nadu"
echo "=========================================================="

# If using MySQL in Docker, wait for the database port to accept connections
if [ "$USE_SQLITE" != "true" ] && [ "$USE_SQLITE" != "True" ]; then
    echo "[JalSetu Backend] Waiting for MySQL database to become healthy on port 3306..."
    while ! nc -z mysql 3306; do
        sleep 1
    done
    echo "[JalSetu Backend] MySQL is up and reachable!"
fi

echo "[JalSetu Backend] Running Alembic migrations for 18 normalized tables..."
alembic upgrade head

echo "[JalSetu Backend] Seeding database with 10 PAI indicators and sample data..."
python seed_data.py

echo "[JalSetu Backend] Starting Uvicorn web server on 0.0.0.0:8000..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
