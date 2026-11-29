#!/usr/bin/env bash
set -euo pipefail
umask 077

source_sha=$1
backend_id=$2
frontend_id=$3
bundle=$4
cd /opt/virtual_room
stage=baseline
trap 'echo "SSM install or regression failed at $stage"' ERR
mountpoint -q /opt/virtual_room
systemctl is-active --quiet virtual-room-test-data.service
test "$(stat -c '%u:%a' .env)" = 0:600
exec 9>.first-install.lock
flock -n 9
test ! -e compose.first-install.yml

data=(docker compose --env-file .env -p virtual_room_test_ssm -f compose.yml)
test "$("${data[@]}" ps --services --status running | sort)" = "$(printf 'postgres\nredis')"
postgres=$("${data[@]}" ps -q postgres)
redis=$("${data[@]}" ps -q redis)
source_mount=$(findmnt -n -o MAJ:MIN,UUID --mountpoint /opt/virtual_room)
test -n "$source_mount"
check_data() {
  test "$("${data[@]}" ps -q postgres)" = "$postgres"
  test "$("${data[@]}" ps -q redis)" = "$redis"
  test "$(findmnt -n -o MAJ:MIN,UUID --mountpoint /opt/virtual_room)" = "$source_mount"
  for container in "$postgres" "$redis"; do
    test "$(docker inspect --format '{{.State.Health.Status}} {{len .HostConfig.PortBindings}}' "$container")" = 'healthy 0'
  done
}
check_data
pg() {
  docker exec -i "$postgres" sh -ec 'PGPASSWORD="$POSTGRES_PASSWORD" exec psql -X -q -h 127.0.0.1 -U ticketing -d ticketing -At -v ON_ERROR_STOP=1' 2>/dev/null
}
test "$(pg <<< "SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace")" = 0

stage=images_load
docker load -i "$bundle/images.tar" >"$bundle/docker-load.log" 2>&1
stage=images_config
for pair in "backend:$backend_id" "frontend:$frontend_id"; do
  service=${pair%%:*}
  expected=${pair#*:}
  tag="local/ec2-test-$service:$source_sha"
  test "$(docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}} {{index .Config.Labels "org.opencontainers.image.revision"}}' "$tag")" = "$expected linux/amd64 $source_sha"
done
echo 'Loaded both app images and matched archived config digests'

stage=app_start
if [[ ! -e .first-install-jwt ]]; then
  openssl rand -hex 48 | sed 's/^/JWT_SECRET=/' > .first-install-jwt
fi
test "$(stat -c '%u:%a' .first-install-jwt)" = 0:600
cat > compose.first-install.yml <<COMPOSE
services:
  backend:
    image: local/ec2-test-backend:$source_sha
    restart: unless-stopped
    mem_limit: 1536m
    ports: ["127.0.0.1:8080:8080"]
    networks: [default, app]
    environment:
      DB_HOST: postgres
      DB_USERNAME: ticketing
      DB_PASSWORD: \${POSTGRES_PASSWORD:?required}
      REDIS_HOST: redis
      REDIS_PASSWORD: \${REDIS_PASSWORD:?required}
      JWT_SECRET: \${JWT_SECRET:?required}
      SPRING_PROFILES_ACTIVE: vm-load
      SPRING_FLYWAY_BASELINE_ON_MIGRATE: "false"
      SPRING_SQL_INIT_MODE: never
      SPRING_JPA_HIBERNATE_DDL_AUTO: validate
      CONCERT_AGGREGATOR_ENABLED: "false"
  frontend:
    image: local/ec2-test-frontend:$source_sha
    restart: unless-stopped
    mem_limit: 128m
    ports: ["127.0.0.1:5173:80"]
    networks: [app]
networks:
  app:
COMPOSE
app=("${data[@]}" --env-file .first-install-jwt -f compose.first-install.yml)
cleanup_failed_install() {
  local result=$?
  if (( result != 0 )); then
    echo "SSM install or regression failed at $stage"
    if [[ "${seed_blocked:-0}" != 1 ]]; then
      "${app[@]}" rm --stop --force backend frontend >/dev/null 2>&1 || echo 'App stop needs follow-up'
    fi
    check_data && echo 'Data container identities and mount preserved'
  fi
}
trap - ERR
trap cleanup_failed_install EXIT
"${app[@]}" up -d --no-deps --pull never backend frontend >/dev/null 2>&1
stage=health
healthy=0
for attempt in {1..75}; do
  if curl -fsS --max-time 2 http://127.0.0.1:8080/actuator/health | python3 -c 'import json,sys; assert json.load(sys.stdin)["status"] == "UP"' 2>/dev/null &&
     test "$(curl -fsS --max-time 2 http://127.0.0.1:5173/health)" = ok; then
    healthy=1
    break
  fi
  sleep 2
done 2>/dev/null
test "$healthy" = 1
for entry in "backend 8080/tcp 8080 $backend_id" "frontend 80/tcp 5173 $frontend_id"; do
  read -r service container_port host_port expected_id <<< "$entry"
  running=$("${app[@]}" ps -q "$service")
  test "$(docker inspect --format '{{.Image}}' "$running")" = "$expected_id"
  test "$(docker port "$running" "$container_port")" = "127.0.0.1:$host_port"
  test "$(docker inspect --format '{{len .HostConfig.PortBindings}}' "$running")" = 1
done

stage=flyway
python3 - "$bundle" <<'PY'
from pathlib import Path
import sys
import zlib

bundle = Path(sys.argv[1])
expected = []
for migration in sorted((bundle / 'migration').glob('V*.sql')):
    checksum = 0
    for line in migration.read_text(encoding='utf-8-sig').splitlines():
        checksum = zlib.crc32(line.encode('utf-8'), checksum)
    if checksum >= 2**31:
        checksum -= 2**32
    version = migration.name.split('__', 1)[0][1:]
    expected.append(f'{version}|{migration.name}|{checksum}|t|SQL')
assert len(expected) == 7
(bundle / 'flyway-expected').write_text('\n'.join(expected))
PY
flyway_query='SELECT version,script,checksum,success,type FROM flyway_schema_history ORDER BY installed_rank'
test "$(pg <<< "$flyway_query")" = "$(cat "$bundle/flyway-expected")"
echo 'Flyway V1-V7, source checksums and both loopback health checks passed'

stage=seed_block
pg >/dev/null <<'SQL'
BEGIN;
LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE;
DO $block$
BEGIN
  IF (SELECT count(*) FROM users WHERE (id,email,role) IN
      ((1,'user@test.com','USER'),(2,'admin@test.com','ADMIN'))) <> 2 THEN
    RAISE EXCEPTION 'unexpected_development_seed_identity';
  END IF;
  IF EXISTS (SELECT 1 FROM bookings WHERE user_id IN (1,2)) THEN
    RAISE EXCEPTION 'development_seed_accounts_have_bookings';
  END IF;
  DELETE FROM users WHERE (id,email,role) IN
      ((1,'user@test.com','USER'),(2,'admin@test.com','ADMIN'));
  IF EXISTS (SELECT 1 FROM users WHERE email IN ('user@test.com','admin@test.com')) THEN
    RAISE EXCEPTION 'development_seed_identity_remains';
  END IF;
END
$block$;
COMMIT;
SQL
seed_blocked=1
echo 'Both exact development seed accounts removed transactionally'

stage=journey_and_restore
verification=$(mktemp -d /opt/virtual_room/.first-install-verification.XXXXXXXX)
python3 "$bundle/ec2-test-ssm-verify.py" "$bundle" "$postgres" "$verification"
stage=preservation
check_data
test "$(pg <<< "$flyway_query")" = "$(cat "$bundle/flyway-expected")"
echo 'PostgreSQL and Redis container identities and encrypted data mount preserved'
echo 'Previous app image absent on first install; image rollback unverified'
