#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/virtual_room}"
DEPLOY_OBSERVABILITY="${DEPLOY_OBSERVABILITY:-true}"
GAR_LOCATION="${GAR_LOCATION:?GAR_LOCATION is required}"
ACCESS_TOKEN_B64="${ACCESS_TOKEN_B64:?ACCESS_TOKEN_B64 is required}"
cd "$APP_DIR"

if sudo docker compose version >/dev/null 2>&1; then
  COMPOSE=(sudo docker compose)
else
  COMPOSE=(sudo docker-compose)
fi

COMPOSE_FILES=(-f docker-compose.deploy.yml)
if [ "$DEPLOY_OBSERVABILITY" = "true" ]; then
  COMPOSE_FILES+=(-f docker-compose.observability.yml)
fi

ACCESS_TOKEN="$(printf '%s' "$ACCESS_TOKEN_B64" | base64 -d)"
printf '%s' "$ACCESS_TOKEN" | sudo docker login \
  -u oauth2accesstoken \
  --password-stdin \
  "https://${GAR_LOCATION}-docker.pkg.dev"

"${COMPOSE[@]}" --env-file .env "${COMPOSE_FILES[@]}" pull
"${COMPOSE[@]}" --env-file .env "${COMPOSE_FILES[@]}" up -d
"${COMPOSE[@]}" "${COMPOSE_FILES[@]}" ps
