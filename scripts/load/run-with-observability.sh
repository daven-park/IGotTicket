#!/usr/bin/env bash
set -euo pipefail

if [[ $# -eq 0 ]]; then
  echo "Usage: $0 <k6-script> [k6 arguments...]" >&2
  exit 64
fi

: "${K6_PROMETHEUS_RW_SERVER_URL:=http://localhost:9090/api/v1/write}"
: "${K6_PROMETHEUS_RW_TREND_STATS:=p(95),p(99)}"
: "${TEST_ID:=load-$(date -u +%Y%m%dT%H%M%SZ)}"

export K6_PROMETHEUS_RW_SERVER_URL
export K6_PROMETHEUS_RW_TREND_STATS

exec k6 run \
  -o experimental-prometheus-rw \
  --tag "testid=${TEST_ID}" \
  "$@"
