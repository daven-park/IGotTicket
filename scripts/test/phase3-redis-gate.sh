#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

(cd "$repo_root/backend" && ./gradlew test)
k6 inspect "$repo_root/scripts/load/phase1-single-seat.js" >/dev/null

echo "Phase 3 Redis gate passed: backend tests and k6 script inspection succeeded."
