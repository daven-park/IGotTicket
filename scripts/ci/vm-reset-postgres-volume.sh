#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/virtual_room}"
POSTGRES_VOLUME_NAME="${POSTGRES_VOLUME_NAME:-virtual_room_postgres_data}"
cd "$APP_DIR"

if sudo docker compose version >/dev/null 2>&1; then
  COMPOSE=(sudo docker compose)
else
  COMPOSE=(sudo docker-compose)
fi

echo "[reset] stopping backend/postgres before explicit dev PostgreSQL volume reset"
if [ -f docker-compose.deploy.yml ]; then
  "${COMPOSE[@]}" --env-file .env -f docker-compose.deploy.yml stop backend postgres || true
fi

echo "[reset] removing stopped backend/postgres containers before volume reset"
sudo docker rm ticketing-backend ticketing-postgres || true

if sudo docker volume inspect "$POSTGRES_VOLUME_NAME" >/dev/null 2>&1; then
  echo "[reset] removing dev PostgreSQL volume: ${POSTGRES_VOLUME_NAME}"
  sudo docker volume rm "$POSTGRES_VOLUME_NAME"
else
  echo "[reset] PostgreSQL volume not found, skip: ${POSTGRES_VOLUME_NAME}"
fi
