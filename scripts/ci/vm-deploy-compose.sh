#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/virtual_room}"
DEPLOY_OBSERVABILITY="${DEPLOY_OBSERVABILITY:-false}"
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
elif [ -f docker-compose.observability.yml ]; then
  # App VM을 경량 배포로 전환할 때, 과거 배포에서 남은 관측성 컨테이너도 함께 정리한다.
  OBSERVABILITY_SERVICES=(grafana prometheus loki promtail cadvisor postgres-exporter)
  "${COMPOSE[@]}" --env-file .env -f docker-compose.deploy.yml \
    -f docker-compose.observability.yml stop "${OBSERVABILITY_SERVICES[@]}" || true
  "${COMPOSE[@]}" --env-file .env -f docker-compose.deploy.yml \
    -f docker-compose.observability.yml rm -f "${OBSERVABILITY_SERVICES[@]}" || true
fi

ACCESS_TOKEN="$(printf '%s' "$ACCESS_TOKEN_B64" | base64 -d)"
printf '%s' "$ACCESS_TOKEN" | sudo docker login \
  -u oauth2accesstoken \
  --password-stdin \
  "https://${GAR_LOCATION}-docker.pkg.dev"

"${COMPOSE[@]}" --env-file .env "${COMPOSE_FILES[@]}" pull
"${COMPOSE[@]}" --env-file .env "${COMPOSE_FILES[@]}" up -d
"${COMPOSE[@]}" "${COMPOSE_FILES[@]}" ps
