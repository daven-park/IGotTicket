#!/usr/bin/env bash
set -euo pipefail

missing=0
check_file() {
  if [ ! -f "$1" ]; then
    echo "[missing] $1"
    missing=1
  else
    echo "[ok] $1"
  fi
}

check_file .github/workflows/pr-ci.yml
check_file .github/workflows/build-images.yml
check_file .github/workflows/deploy-dev-vm.yml
check_file .github/workflows/deploy-production-vm.yml
check_file docker-compose.deploy.yml
check_file docker-compose.observability.yml
check_file frontend/Dockerfile
check_file frontend/nginx.conf
check_file backend/Dockerfile
check_file docs/CI_CD_SPEC.md
check_file docs/DEV_VM_DEPLOYMENT_TROUBLESHOOTING.md
check_file scripts/ci/vm-reset-dev-data.sh
check_file scripts/ci/vm-reset-postgres-volume.sh
check_file scripts/ci/vm-deploy-compose.sh
check_file scripts/ci/vm-smoke-check.sh

if command -v ruby >/dev/null 2>&1; then
  ruby -e 'require "yaml"; Dir[".github/workflows/*.yml"].sort.each { |f| YAML.load_file(f); puts "[yaml-ok] #{f}" }'
else
  echo "[warn] ruby not found; skip YAML parse check"
fi

if command -v docker >/dev/null 2>&1; then
  BACKEND_IMAGE=local/backend:dev \
  FRONTEND_IMAGE=local/frontend:dev \
  POSTGRES_PASSWORD=ticketing \
  REDIS_PASSWORD=ticketing \
  JWT_SECRET=local-jwt-secret-must-be-at-least-32-bytes \
  CORS_ALLOWED_ORIGINS=http://localhost:5173 \
    docker compose -f docker-compose.deploy.yml config >/tmp/virtual-room-compose-check.yml
  echo "[ok] docker compose deploy config"

  BACKEND_IMAGE=local/backend:dev \
  FRONTEND_IMAGE=local/frontend:dev \
  POSTGRES_PASSWORD=ticketing \
  REDIS_PASSWORD=ticketing \
  JWT_SECRET=local-jwt-secret-must-be-at-least-32-bytes \
  CORS_ALLOWED_ORIGINS=http://localhost:5173 \
    docker compose -f docker-compose.deploy.yml -f docker-compose.observability.yml config >/tmp/virtual-room-compose-observability-check.yml
  echo "[ok] docker compose deploy+observability config"
else
  echo "[warn] docker not found; skip compose config check"
fi

if [ "$missing" -ne 0 ]; then
  exit 1
fi
