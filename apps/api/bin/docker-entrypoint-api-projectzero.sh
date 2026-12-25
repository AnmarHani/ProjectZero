#!/bin/bash
set -e
export DJANGO_SETTINGS_MODULE=projectzero.settings.production
python manage.py wait_for_db
# Wait for migrations
python manage.py wait_for_migrations

# Register instance
python manage.py register_instance local

# Load the configuration variable
python manage.py configure_instance

# Create the default bucket
python manage.py create_bucket

# Clear Cache before starting to remove stale values
python manage.py clear_cache

# Collect static files
python manage.py collectstatic --noinput

# A server without people prints the code that lets the first one in.
python manage.py pz_setup_code --at-start || true

# projectzero: long AI answers get a process without --max-requests, because a recycled process breaks them off.
# If it ever stops, start it again.
(while true; do
  gunicorn -w 1 -k uvicorn.workers.UvicornWorker plane.asgi:application --bind 0.0.0.0:8001 --access-logfile - || true
  sleep 2
done) &

exec gunicorn -w "$GUNICORN_WORKERS" -k uvicorn.workers.UvicornWorker plane.asgi:application --bind 0.0.0.0:"${PORT:-8000}" --max-requests 1200 --max-requests-jitter 1000 --access-logfile -
