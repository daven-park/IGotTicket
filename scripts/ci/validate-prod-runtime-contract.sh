#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  scripts/ci/validate-prod-runtime-contract.sh check-vars
  scripts/ci/validate-prod-runtime-contract.sh check-secrets

check-vars:
  Fails fast if any GitHub Actions variable required to deploy to the
  production VM is missing. Reads values from the environment, so the
  caller (the deploy-production-vm.yml workflow, or a human dry run) must
  export the `vars.*` values first. Requires no GCP access.

  Required env:
    GCP_PROJECT_ID
    GCP_WORKLOAD_IDENTITY_PROVIDER
    GCP_SERVICE_ACCOUNT
    GAR_LOCATION
    GAR_REPOSITORY
    PROD_VM_NAME
    PROD_VM_ZONE
    PROD_CORS_ALLOWED_ORIGINS

check-secrets:
  Fails fast if the production Secret Manager secrets the deploy step
  reads at runtime do not exist yet. Does not read secret values. Must
  run after `gcloud auth` has already authenticated as the deploy
  identity. Writes the resolved secret ids to $GITHUB_OUTPUT when set, so
  callers can reuse the same defaulting logic instead of duplicating it.

  Required env:
    GCP_PROJECT_ID

  Optional env (defaults shown):
    PROD_POSTGRES_PASSWORD_SECRET_ID=prod-postgres-password
    PROD_REDIS_PASSWORD_SECRET_ID=prod-redis-password
    PROD_JWT_SECRET_SECRET_ID=prod-jwt-secret
USAGE
}

check_vars() {
  local missing=()
  local name
  for name in \
    GCP_PROJECT_ID \
    GCP_WORKLOAD_IDENTITY_PROVIDER \
    GCP_SERVICE_ACCOUNT \
    GAR_LOCATION \
    GAR_REPOSITORY \
    PROD_VM_NAME \
    PROD_VM_ZONE \
    PROD_CORS_ALLOWED_ORIGINS \
  ; do
    if [ -z "${!name:-}" ]; then
      missing+=("$name")
    else
      echo "[ok] $name is set"
    fi
  done

  if [ "${#missing[@]}" -ne 0 ]; then
    echo "[error] production runtime contract violated: missing required variables:" >&2
    local m
    for m in "${missing[@]}"; do
      echo "  - $m" >&2
    done
    echo "[error] set these as GitHub repository or 'production' environment variables before deploying." >&2
    return 1
  fi

  echo "[ok] production runtime contract: all required variables are set"
}

check_secrets() {
  if [ -z "${GCP_PROJECT_ID:-}" ]; then
    echo "[error] GCP_PROJECT_ID is required for check-secrets" >&2
    return 1
  fi

  command -v gcloud >/dev/null 2>&1 || { echo "[error] gcloud CLI is required for check-secrets" >&2; return 1; }

  local postgres_id="${PROD_POSTGRES_PASSWORD_SECRET_ID:-prod-postgres-password}"
  local redis_id="${PROD_REDIS_PASSWORD_SECRET_ID:-prod-redis-password}"
  local jwt_id="${PROD_JWT_SECRET_SECRET_ID:-prod-jwt-secret}"

  local missing=()
  local id
  for id in "$postgres_id" "$redis_id" "$jwt_id"; do
    if gcloud secrets describe "$id" --project "$GCP_PROJECT_ID" >/dev/null 2>&1; then
      echo "[ok] Secret Manager secret exists: $id"
    else
      missing+=("$id")
    fi
  done

  if [ "${#missing[@]}" -ne 0 ]; then
    echo "[error] production runtime contract violated: missing Secret Manager secrets:" >&2
    local m
    for m in "${missing[@]}"; do
      echo "  - $m" >&2
    done
    echo "[error] create these secret values in project '$GCP_PROJECT_ID' before deploying." >&2
    return 1
  fi

  if [ -n "${GITHUB_OUTPUT:-}" ]; then
    {
      printf 'postgres_password_secret_id=%s\n' "$postgres_id"
      printf 'redis_password_secret_id=%s\n' "$redis_id"
      printf 'jwt_secret_secret_id=%s\n' "$jwt_id"
    } >> "$GITHUB_OUTPUT"
  fi

  echo "[ok] production runtime contract: all required Secret Manager secrets exist"
}

case "${1:-}" in
  check-vars)
    check_vars
    ;;
  check-secrets)
    check_secrets
    ;;
  *)
    usage >&2
    exit 1
    ;;
esac
