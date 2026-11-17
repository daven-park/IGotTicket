#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/require-legacy-gcp.sh"

usage() {
  cat <<'USAGE'
Usage:
  scripts/ci/set-github-actions-vars.sh --repo owner/repo --file .omx/generated/github-actions-vars.env

Sets non-secret GitHub Actions repository variables with gh CLI.
Does not set GitHub Secrets.
USAGE
}

REPO=""
FILE=""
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

echo "[setup] setting GitHub repository variables for ${REPO}"
while IFS='=' read -r key value; do
  case "$key" in
    ''|'#'*) continue ;;
  esac
  echo "[var] ${key}"
  gh variable set "$key" --repo "$REPO" --body "$value" </dev/null
done < "$FILE"

echo "[done] GitHub variables set. Set required GitHub environment secrets manually, for example DEV_GRAFANA_ADMIN_PASSWORD / PROD_GRAFANA_ADMIN_PASSWORD when Grafana is enabled."
