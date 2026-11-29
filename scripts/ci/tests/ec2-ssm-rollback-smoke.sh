#!/usr/bin/env bash
set -euo pipefail
source scripts/aws/ec2-test-ssm-rollback.sh

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
start_candidate() {
  echo candidate-start
  [[ "$failure" != start ]]
}
verify_candidate() { echo candidate-verified; }
restore_original() {
  echo original-start
  [[ "$failure" != restore ]]
}
verify_original() { echo original-verified; }

for failure in inject start restore; do
  set +e
  rehearse_release >"$work/$failure"
  status=$?
  set -e
  case "$failure" in
    inject)
      test "$status" = 42
      test "$(cat "$work/$failure")" = "$(printf 'candidate-start\ncandidate-verified\nInjected failure after candidate verification\noriginal-start\noriginal-verified\nrecovery=rollback')"
      ;;
    start)
      test "$status" != 42 && test "$status" != 0
      test "$(cat "$work/$failure")" = "$(printf 'candidate-start\noriginal-start\noriginal-verified\nrecovery=rollback')"
      ;;
    restore)
      test "$status" != 42 && test "$status" != 0
      grep -qx 'recovery=failed' "$work/$failure"
      ! grep -qx 'original-verified' "$work/$failure"
      ;;
  esac
done
