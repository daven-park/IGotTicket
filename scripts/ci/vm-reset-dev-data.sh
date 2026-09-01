#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/virtual_room}"
REDIS_VOLUME_NAME="${REDIS_VOLUME_NAME:-virtual_room_redis_data}"

bash "${APP_DIR}/ci/vm-reset-postgres-volume.sh"
cd "$APP_DIR"

if sudo docker compose version >/dev/null 2>&1; then
  COMPOSE=(sudo docker compose)
else
  COMPOSE=(sudo docker-compose)
fi

echo "[reset] stopping Redis before explicit dev state reset"
if [ -f docker-compose.deploy.yml ]; then
  "${COMPOSE[@]}" --env-file .env -f docker-compose.deploy.yml stop redis || true
fi

echo "[reset] removing stopped Redis container before volume reset"
sudo docker rm ticketing-redis || true

if sudo docker volume inspect "$REDIS_VOLUME_NAME" >/dev/null 2>&1; then
  echo "[reset] removing dev Redis volume: ${REDIS_VOLUME_NAME}"
  sudo docker volume rm "$REDIS_VOLUME_NAME"
else
  echo "[reset] Redis volume not found, skip: ${REDIS_VOLUME_NAME}"
fi
