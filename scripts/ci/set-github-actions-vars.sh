#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage:
  scripts/ci/set-github-actions-vars.sh --repo owner/repo --file .omx/generated/github-actions-vars.env
  scripts/ci/set-github-actions-vars.sh --repo owner/repo --env production \
    --file scripts/ci/templates/prod-github-actions-vars.env.example

Sets non-secret GitHub Actions variables with gh CLI, from a dotenv-style
file. Without --env, sets repository variables. With --env, sets variables
scoped to that GitHub Environment (requires the Environment to already
exist). Lines with an empty value are skipped, not set as an empty string.

Does not set GitHub Secrets.
USAGE
}

REPO=""
FILE=""
ENVIRONMENT=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --repo)
      REPO="${2:-}"
      shift 2
      ;;
    --file)
      FILE="${2:-}"
      shift 2
      ;;
    --env)
      ENVIRONMENT="${2:-}"
      shift 2
      ;;
    --help)
      usage
      exit 0
      ;;
    *)
      echo "[error] unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [ -z "$REPO" ] || [ -z "$FILE" ]; then
  usage >&2
  exit 1
fi

command -v gh >/dev/null 2>&1 || { echo "[error] gh CLI is required" >&2; exit 1; }
[ -f "$FILE" ] || { echo "[error] vars file not found: $FILE" >&2; exit 1; }

GH_ENV_ARGS=()
if [ -n "$ENVIRONMENT" ]; then
  GH_ENV_ARGS=(--env "$ENVIRONMENT")
  echo "[setup] setting GitHub Environment '${ENVIRONMENT}' variables for ${REPO}"
else
  echo "[setup] setting GitHub repository variables for ${REPO}"
fi

while IFS='=' read -r key value; do
  case "$key" in
    ''|'#'*) continue ;;
  esac
  if [ -z "$value" ]; then
    echo "[skip] ${key} (empty value in ${FILE})"
    continue
  fi
  echo "[var] ${key}"
  gh variable set "$key" --repo "$REPO" "${GH_ENV_ARGS[@]}" --body "$value" </dev/null
done < "$FILE"

if [ -n "$ENVIRONMENT" ]; then
  echo "[done] GitHub Environment variables set. Set Secret Manager secret values manually."
else
  echo "[done] GitHub variables set. Set secrets manually: DEV_POSTGRES_PASSWORD, DEV_REDIS_PASSWORD, DEV_JWT_SECRET"
fi
