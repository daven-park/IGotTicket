#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/virtual_room}"
ATTEMPTS="${SMOKE_ATTEMPTS:-30}"
SLEEP_SECONDS="${SMOKE_SLEEP_SECONDS:-5}"
cd "$APP_DIR"

if sudo docker compose version >/dev/null 2>&1; then
  COMPOSE=(sudo docker compose)
else
  COMPOSE=(sudo docker-compose)
fi

COMPOSE_FILES=(-f docker-compose.deploy.yml)
if [ -f docker-compose.observability.yml ]; then
  COMPOSE_FILES+=(-f docker-compose.observability.yml)
fi

for i in $(seq 1 "$ATTEMPTS"); do
  printf '[smoke] attempt %s/%s\n' "$i" "$ATTEMPTS"
  if curl -fsS http://localhost:8080/actuator/health >/tmp/backend-health.json \
    && curl -fsS http://localhost:5173/health >/tmp/frontend-health.txt \
    && curl -fsS 'http://localhost:8080/api/concerts?page=0&size=10' >/tmp/concerts-smoke.json \
    && curl -fsS 'http://localhost:8080/api/concerts/1/seats' >/tmp/seats-smoke.json; then
    cat /tmp/backend-health.json
    printf '\n'
    cat /tmp/frontend-health.txt
    printf '\n[smoke] backend/frontend/API smoke passed\n'
    exit 0
  fi
  sleep "$SLEEP_SECONDS"
done

echo '[smoke] failed after retries'
"${COMPOSE[@]}" "${COMPOSE_FILES[@]}" ps
"${COMPOSE[@]}" "${COMPOSE_FILES[@]}" logs --tail=200 --timestamps \
  backend postgres redis frontend loki promtail grafana || true
exit 1
