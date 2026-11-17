#!/usr/bin/env bash
set -euo pipefail

# Creates dedicated accounts before the Phase 4 k6 run.
# Keep this preparation out of the k6 scenario so signup/password hashing does not
# distort queue-admission latency and error metrics.

: "${BASE_URL:?Set BASE_URL, for example http://localhost:8080}"
: "${RUN_ID:?Set RUN_ID, for example 20260817-l3}"
: "${LOAD_TEST_CREDENTIAL:?Set LOAD_TEST_CREDENTIAL for the dedicated load-test accounts}"

USER_COUNT="${USER_COUNT:-100}"
START_INDEX="${START_INDEX:-1}"
EMAIL_DOMAIN="${EMAIL_DOMAIN:-load.test}"

if ! [[ "$RUN_ID" =~ ^[A-Za-z0-9-]+$ ]]; then
  echo "RUN_ID may contain only letters, digits, and hyphens." >&2
  exit 64
fi

if ! [[ "$USER_COUNT" =~ ^[1-9][0-9]*$ ]] || ! [[ "$START_INDEX" =~ ^[1-9][0-9]*$ ]]; then
  echo "USER_COUNT and START_INDEX must be positive integers." >&2
  exit 64
fi

if [[ "$LOAD_TEST_CREDENTIAL" == *'"'* || "$LOAD_TEST_CREDENTIAL" == *'\'* || "$LOAD_TEST_CREDENTIAL" == *$'\n'* ]]; then
  echo "LOAD_TEST_CREDENTIAL cannot contain double quotes, backslashes, or newlines." >&2
  exit 64
fi

last_index=$((START_INDEX + USER_COUNT - 1))
created=0
existing=0

for ((index = START_INDEX; index <= last_index; index++)); do
  email="queue-load-${RUN_ID}-${index}@${EMAIL_DOMAIN}"
  payload=$(printf '{"email":"%s","password":"%s","name":"Queue Load %s"}' \
    "$email" "$LOAD_TEST_CREDENTIAL" "$index")

  status=$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
    --request POST "${BASE_URL%/}/api/auth/signup" \
    --header 'Content-Type: application/json' \
    --data "$payload")

  case "$status" in
    201) ((created += 1)) ;;
    409) ((existing += 1)) ;;
    *)
      echo "Failed to seed ${email}: HTTP ${status}" >&2
      exit 1
      ;;
  esac

  if ((index % 50 == 0 || index == last_index)); then
    echo "Seeded through ${index}/${last_index} (created=${created}, existing=${existing})"
  fi
done

echo "Queue load accounts are ready: runId=${RUN_ID}, range=${START_INDEX}-${last_index}, created=${created}, existing=${existing}"
