#!/usr/bin/env bash
set -euo pipefail

# Public smoke test. Creates a uniquely named test account (it remains in Cloud SQL)
# and a short queue session, then exits that session without creating a booking.
app_url=${1:?usage: bash deploy/verify-virtual-room.sh http://<INGRESS-IP>}
smoke_email="gke-smoke-$(date +%s)@example.test"
# Generate a one-time credential at runtime. Never put a smoke credential in Git.
smoke_password=$(openssl rand -base64 36 | tr -d '\n' | tr '+/' 'AZ')

signup_body=$(curl --noproxy '*' --fail --silent --show-error --max-time 15 \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$smoke_email\",\"password\":\"$smoke_password\",\"name\":\"GKE Smoke\"}" \
  "$app_url/api/auth/signup")
login_body=$(curl --noproxy '*' --fail --silent --show-error --max-time 15 \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$smoke_email\",\"password\":\"$smoke_password\"}" \
  "$app_url/api/auth/login")
access_token=$(jq -r '.data.accessToken' <<< "$login_body")
test -n "$access_token" && test "$access_token" != null

availability_body=$(curl --noproxy '*' --fail --silent --show-error --max-time 15 \
  -H "Authorization: Bearer $access_token" "$app_url/api/concerts/1/availability")
queue_body=$(curl --noproxy '*' --fail --silent --show-error --max-time 15 \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $access_token" \
  -d '{"concertId":1,"clientId":"gke-smoke-client"}' "$app_url/api/queue/enter")
queue_uuid=$(jq -r '.data.uuid' <<< "$queue_body")
test -n "$queue_uuid" && test "$queue_uuid" != null
curl --noproxy '*' --fail --silent --show-error --max-time 15 -o /dev/null \
  -H 'Content-Type: application/json' -H "Authorization: Bearer $access_token" \
  -d "{\"concertId\":1,\"uuid\":\"$queue_uuid\"}" "$app_url/api/queue/exit"

test "$(jq -r '.success' <<< "$signup_body")" = true
test "$(jq -r '.success' <<< "$login_body")" = true
test "$(jq -r '.success' <<< "$availability_body")" = true
test "$(jq -r '.success' <<< "$queue_body")" = true
printf 'PASS: signup/login/availability/queue enter-exit\n'
