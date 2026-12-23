#!/usr/bin/env bash
# Builds and starts the version checked out on the live server.
# Run by .github/workflows/deploy.yml, or by hand: bash deploy/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# Docker Compose with the live files and settings.
compose() {
  docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production "$@"
}

# One image at a time, to stay within the server's memory.
compose build backend
compose build frontend

# The backend applies database migrations when it starts.
compose up -d --wait --wait-timeout 300 --remove-orphans
compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile </dev/null

# Adds missing faculties, majors and courses. Safe to repeat.
compose exec -T backend python -m scripts.seed --itcs </dev/null

# Keep the disk from filling up with old builds.
docker image prune -f
docker builder prune -f --filter until=168h
