#!/usr/bin/env bash
set -euo pipefail
umask 077

cd "$1"
if [[ ! -e .env ]]; then
  test ! -e data/postgres
  test ! -e data/redis
  candidate=$(mktemp .env.XXXXXXXX)
  trap 'rm -f -- "$candidate"' EXIT
  postgres=$(openssl rand -hex 32)
  redis=$(openssl rand -hex 32)
  test "$postgres" != "$redis"
  printf 'POSTGRES_PASSWORD=%s\nREDIS_PASSWORD=%s\n' "$postgres" "$redis" > "$candidate"
  ln -- "$candidate" .env
fi
test -f .env
test ! -L .env
test "$(stat -c '%u:%a' .env)" = "$(id -u):600"
test "$(wc -l < .env)" = 2
grep -qE '^POSTGRES_PASSWORD=[a-f0-9]{64}$' .env
grep -qE '^REDIS_PASSWORD=[a-f0-9]{64}$' .env
test "$(cut -d= -f2 .env | sort -u | wc -l)" = 2
mkdir -p data/postgres data/redis
docker compose --env-file .env -p virtual_room_test_ssm -f compose.yml up -d --wait --wait-timeout 90
