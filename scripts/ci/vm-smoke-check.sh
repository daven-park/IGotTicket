#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/virtual_room}"
ATTEMPTS="${SMOKE_ATTEMPTS:-60}"
SLEEP_SECONDS="${SMOKE_SLEEP_SECONDS:-5}"
DEPLOY_OBSERVABILITY="${DEPLOY_OBSERVABILITY:-false}"
cd "$APP_DIR"

SMOKE_TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$SMOKE_TMP_DIR"' EXIT

if sudo docker compose version >/dev/null 2>&1; then
  COMPOSE=(sudo docker compose)
else
  COMPOSE=(sudo docker-compose)
fi

COMPOSE_FILES=(-f docker-compose.deploy.yml)
LOG_SERVICES=(backend postgres redis frontend)
if [ "$DEPLOY_OBSERVABILITY" = "true" ] && [ -f docker-compose.observability.yml ]; then
  COMPOSE_FILES+=(-f docker-compose.observability.yml)
  LOG_SERVICES+=(loki promtail grafana)
fi

for i in $(seq 1 "$ATTEMPTS"); do
  printf '[smoke] attempt %s/%s\n' "$i" "$ATTEMPTS"
  if curl -fsS http://localhost:8080/actuator/health >"$SMOKE_TMP_DIR/backend-health.json" \
    && curl -fsS http://localhost:5173/health >"$SMOKE_TMP_DIR/frontend-health.txt" \
    && curl -fsS 'http://localhost:8080/api/concerts?page=0&size=10' >"$SMOKE_TMP_DIR/concerts-smoke.json" \
    && curl -fsS 'http://localhost:8080/api/concerts/1/seats' >"$SMOKE_TMP_DIR/seats-smoke.json"; then
    cat "$SMOKE_TMP_DIR/backend-health.json"
    printf '\n'
    cat "$SMOKE_TMP_DIR/frontend-health.txt"
    printf '\n[smoke] backend/frontend/API smoke passed\n'
    exit 0
  fi
  sleep "$SLEEP_SECONDS"
done

echo '[smoke] failed after retries'
"${COMPOSE[@]}" "${COMPOSE_FILES[@]}" ps
"${COMPOSE[@]}" "${COMPOSE_FILES[@]}" logs --tail=200 --timestamps \
  "${LOG_SERVICES[@]}" || true
exit 1
