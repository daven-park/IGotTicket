#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

echo "[gate] backend unit/service tests"
(cd backend && ./gradlew test)

echo "[gate] k6 script syntax/threshold inspection"
for script in \
  scripts/load/phase1-smoke.js \
  scripts/load/phase1-single-seat-smoke.js \
  scripts/load/phase1-single-seat.js \
  scripts/load/phase1-concert-booking.js \
  scripts/load/phase2-seat-lock-smoke.js; do
  echo "[gate] k6 inspect ${script}"
  k6 inspect "$script" >/dev/null
done

echo "[gate] PASS phase1/phase2 local validation gate"
