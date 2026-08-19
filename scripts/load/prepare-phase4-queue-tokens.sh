#!/usr/bin/env bash
set -euo pipefail

# Gatling SSE 테스트용 JWT를 순차 발급한다. 로그인 자체의 부하는 이 준비 단계에
# 포함하지 않으며, 발급된 CSV는 테스트가 끝나면 반드시 삭제한다.

BASE_URL="${BASE_URL:-http://localhost:8080}"
RUN_ID="${RUN_ID:?RUN_ID is required}"
USER_COUNT="${USER_COUNT:-100}"
LOAD_TEST_CREDENTIAL="${LOAD_TEST_CREDENTIAL:?LOAD_TEST_CREDENTIAL is required}"
EMAIL_DOMAIN="${EMAIL_DOMAIN:-load.test}"
OUTPUT_FILE="${OUTPUT_FILE:-tokens-${RUN_ID}.csv}"

command -v curl >/dev/null || { echo "curl is required" >&2; exit 1; }
command -v jq >/dev/null || { echo "jq is required" >&2; exit 1; }

umask 077
TEMP_FILE="$(mktemp "${OUTPUT_FILE}.tmp.XXXXXX")"
trap 'rm -f "$TEMP_FILE"' EXIT

printf 'accessToken\n' > "$TEMP_FILE"

for index in $(seq 1 "$USER_COUNT"); do
  email="queue-load-${RUN_ID}-${index}@${EMAIL_DOMAIN}"
  payload="$(jq -nc --arg email "$email" --arg password "$LOAD_TEST_CREDENTIAL" \
    '{email: $email, password: $password}')"

  token="$(curl --fail --silent --show-error --retry 3 --retry-all-errors \
    --connect-timeout 5 --max-time 30 \
    -H 'Content-Type: application/json' \
    --data "$payload" \
    "${BASE_URL}/api/auth/login" | jq -er '.data.accessToken')"

  printf '%s\n' "$token" >> "$TEMP_FILE"
  printf '[%s/%s] token prepared\n' "$index" "$USER_COUNT"
done

mv "$TEMP_FILE" "$OUTPUT_FILE"
chmod 600 "$OUTPUT_FILE"
trap - EXIT

printf 'Prepared %s JWTs in %s (mode 600). Delete this file after the run.\n' "$USER_COUNT" "$OUTPUT_FILE"
