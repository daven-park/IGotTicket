#!/usr/bin/env bash
set -euo pipefail

root=infra/aws/envs/ec2-test-ssm/files
work=$(mktemp -d)
project=virtual_room_test_ssm
compose=(docker compose --project-directory "$work" --env-file "$work/.env" -p "$project" -f "$work/compose.yml")
trap '"${compose[@]}" down -v >/dev/null 2>&1 || true; sudo rm -rf -- "$work"' EXIT
cp "$root"/compose.yml "$work/"
bash "$root"/start-data.sh "$work" >/dev/null 2>&1
test "$(stat -c '%a' "$work/.env")" = 600
env_hash=$(sha256sum "$work/.env")
ids=$("${compose[@]}" ps -q | sort)
bash "$root"/start-data.sh "$work" >/dev/null 2>&1
test "$(sha256sum "$work/.env")" = "$env_hash"
test "$("${compose[@]}" ps -q | sort)" = "$ids"
test "$("${compose[@]}" ps --services --status running | sort)" = "$(printf 'postgres\nredis')"
while read -r id; do
  test "$(docker inspect --format '{{.State.Health.Status}}' "$id")" = healthy
  test "$(docker inspect --format '{{len .HostConfig.PortBindings}}' "$id")" = 0
done <<< "$ids"
test "$("${compose[@]}" exec -T postgres sh -ec 'PGPASSWORD="$POSTGRES_PASSWORD" psql -X -h 127.0.0.1 -U ticketing -d ticketing -Atqc "select count(*) from pg_class where relnamespace = '\''public'\''::regnamespace"')" = 0
test "$("${compose[@]}" exec -T redis sh -ec 'redis-cli ping' | tr -d '\r')" = 'NOAUTH Authentication required.'
test "$("${compose[@]}" exec -T redis sh -ec 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli ping')" = PONG
