#!/usr/bin/env bash
set -euo pipefail
# staged: pre-commit snapshot; history: all reachable commits. Never print secret values.
command -v gitleaks >/dev/null || { echo 'gitleaks required; no scan performed' >&2; exit 2; }
case "${1:-staged}" in
  staged) gitleaks git --pre-commit --staged --redact=100 --no-banner --ignore-gitleaks-allow . ;;
  history) gitleaks git --log-opts='--all' --redact=100 --no-banner --ignore-gitleaks-allow . ;;
  *) echo 'Usage: bash scripts/ci/check-secrets.sh [staged|history]' >&2; exit 2 ;;
esac
