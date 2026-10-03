#!/usr/bin/env bash
set -euo pipefail

# Read-only verification; run from any directory. Does not alter kubeconfig.
context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev
namespace=virtual-room-demo
kubectl --context="$context" -n "$namespace" rollout status deployment/echo-dev --timeout=60s
for ((attempt=1; attempt<=40; attempt++)); do
  address=$(kubectl --context="$context" --request-timeout=15s -n "$namespace" \
    get ingress echo-dev -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
  if [[ -n "$address" ]]; then
    health=$(curl --noproxy '*' --fail --silent --show-error --max-time 10 "http://$address/healthz" 2>/dev/null || true)
    body=$(curl --noproxy '*' --fail --silent --show-error --max-time 10 "http://$address/" 2>/dev/null || true)
    if [[ "$health" == "ok" && "$body" == "virtual-room-gke baseline-v1" ]]; then
      printf 'PASS: http://%s/ → %s\n' "$address" "$body"
      kubectl --context="$context" -n "$namespace" get pods,endpointslices,ingress
      exit 0
    fi
  fi
  printf 'Waiting for external HTTP readiness (%s/40, IP=%s)\n' "$attempt" "${address:-pending}"
  sleep 15
done
printf 'FAIL: external HTTP readiness timeout\n' >&2
kubectl --context="$context" -n "$namespace" describe ingress echo-dev
exit 1
