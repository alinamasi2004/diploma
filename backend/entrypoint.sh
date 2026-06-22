#!/bin/sh
set -e

echo "Waiting for Postgres at $POSTGRES_HOST:$POSTGRES_PORT..."
while ! nc -z "$POSTGRES_HOST" "$POSTGRES_PORT"; do
  sleep 1
done
echo "Postgres is up."

if [ "$1" = "web" ]; then
  echo "Running migrations..."
  python manage.py migrate --noinput
  echo "Starting ASGI server (Daphne)..."
  exec daphne -b 0.0.0.0 -p 8000 config.asgi:application
elif [ "$1" = "celery-worker" ]; then
  exec celery -A config worker -l info
elif [ "$1" = "celery-beat" ]; then
  exec celery -A config beat -l info
else
  exec "$@"
fi
