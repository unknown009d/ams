#!/bin/bash
set -e

APP_DIR="/home/druba/projects/ams"
SCALE="${SCALE:-4}"

# Default = docker compose
ENGINE="${ENGINE:-docker}"

# Podman uses podman-compose
if [ "$ENGINE" = "podman" ]; then
    COMPOSE="podman-compose"
else
    COMPOSE="docker compose"
fi

cd "$APP_DIR"

echo "Using container engine: $ENGINE"

echo "Pulling latest code..."
git pull

echo "Building and starting containers..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  up -d --build --scale django="$SCALE"

echo "Running migrations once..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  exec -T django python manage.py migrate

echo "Collecting static files..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  exec -T django python manage.py collectstatic --noinput

echo "Restarting nginx..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  restart nginx

echo "Deploy complete."
