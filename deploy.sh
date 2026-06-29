#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

LOG_DIR="$SCRIPT_DIR/logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/deploy-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG_FILE") 2>&1
echo "=== Deploy started at $(date) ==="

if [ ! -d ".git" ]; then
    echo "Error: $SCRIPT_DIR is not a git repository"
    exit 1
fi
SCALE="${SCALE:-4}"
ENGINE="${ENGINE:-podman}"
BUNDLE="${BUNDLE:-${1:-}}"

if [ "$ENGINE" = "podman" ]; then
    COMPOSE="podman-compose"
else
    COMPOSE="docker compose"
fi
echo "Using container engine: $ENGINE"

if [ -n "$BUNDLE" ]; then
    if [ ! -f "$BUNDLE" ]; then
        echo "Error: bundle file '$BUNDLE' not found"
        exit 1
    fi
    # Resolve to absolute path (git needs it once we've cd'd around)
    BUNDLE="$(cd "$(dirname "$BUNDLE")" && pwd)/$(basename "$BUNDLE")"
    echo "Updating from bundle: $BUNDLE"
    git bundle verify "$BUNDLE"
    CURRENT_BRANCH="$(git symbolic-ref --short HEAD 2>/dev/null || echo main)"
    git pull --ff-only "$BUNDLE" "$CURRENT_BRANCH"
else
    echo "Pulling latest code from remote..."
    git pull
fi

echo "Building and starting containers..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  up -d --build --scale django="$SCALE"
echo "Fixing writable directory permissions..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  exec -T -u root django \
  sh -c '
    mkdir -p /app/mediafiles
    mkdir -p /app/static_build
    chown -R 1000:1000 /app/mediafiles
    chown -R 1000:1000 /app/static_build
    chmod -R 775 /app/mediafiles
    chmod -R 775 /app/static_build
  '
echo "Running migrations once..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  exec -T django python manage.py migrate
echo "Collecting static files..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  exec -T django python manage.py collectstatic --noinput
echo "Restarting django..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  up -d --force-recreate --no-deps --scale django="$SCALE" django
echo "Restarting nginx..."
$COMPOSE -f docker-compose.yml -f docker-compose.prod.yml \
  restart nginx
echo "Deploy complete."