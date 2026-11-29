#!/usr/bin/env bash
set -euo pipefail
umask 077

rehearse_release() (
  set -euo pipefail
  recover() {
    local status=$?
    if restore_original && verify_original; then
      echo 'recovery=rollback'
      exit "$status"
    fi
    echo 'recovery=failed'
    exit 1
  }
  trap recover EXIT
  trap 'exit 143' TERM
  start_candidate
  verify_candidate
  echo 'Injected failure after candidate verification'
  exit 42
)

main() {
  local candidate_sha=$1 candidate_backend=$2 candidate_frontend=$3 bundle=$4
  local original_sha=25075c7f7604c3107c4792f9aa020bdf0bd2c569
  local original_backend=sha256:95cb1a909f2fbcf63307702d4aa9a749d6e2c0f86ac8a9a1b14d3fc2941e2780
  local original_frontend=sha256:23b00333cb1a9f850a262011c8e7e0f37e41b4d9ab519ccef08077afde35013c
  [[ "$candidate_sha" = ea2d189d72401c2ad1333d05b176b11b88023f93 ]]
  [[ "$candidate_backend" != "$original_backend" && "$candidate_frontend" != "$original_frontend" ]]
  mountpoint -q /opt/virtual_room
  systemctl is-active --quiet virtual-room-test-data.service
  cd /opt/virtual_room
  exec 9>.first-install.lock
  flock -n 9
  test "$(stat -c '%u:%a' .env .first-install-jwt)" = "$(printf '0:600\n0:600')"
  local data=(docker compose --env-file .env -p virtual_room_test_ssm -f compose.yml)
  local app=("${data[@]}" --env-file .first-install-jwt -f compose.first-install.yml)
  local postgres redis device compose_hash
  postgres=$("${data[@]}" ps -q postgres)
  redis=$("${data[@]}" ps -q redis)
  device=$(findmnt -n -o MAJ:MIN,UUID --mountpoint /opt/virtual_room)
  compose_hash=$(sha256sum compose.yml compose.first-install.yml)
  [[ -n "$device" && "$postgres" =~ ^[a-f0-9]{64}$ && "$redis" =~ ^[a-f0-9]{64}$ ]]

  verify_data() {
    test "$("${data[@]}" ps -q postgres)" = "$postgres" &&
    test "$("${data[@]}" ps -q redis)" = "$redis" &&
    test "$(findmnt -n -o MAJ:MIN,UUID --mountpoint /opt/virtual_room)" = "$device" &&
    test "$(sha256sum compose.yml compose.first-install.yml)" = "$compose_hash" &&
    test "$(docker inspect --format '{{.State.Health.Status}} {{len .HostConfig.PortBindings}}' "$postgres" "$redis")" = "$(printf 'healthy 0\nhealthy 0')"
  }
  pg() {
    docker exec -i "$postgres" sh -ec 'PGPASSWORD="$POSTGRES_PASSWORD" exec psql -X -q -h 127.0.0.1 -U ticketing -d ticketing -At -v ON_ERROR_STOP=1' 2>/dev/null
  }
  snapshot() {
    pg <<'SQL'
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT version,script,checksum,success,type FROM flyway_schema_history ORDER BY installed_rank;
SELECT count(*),md5(string_agg(md5(row_to_json(t)::text),'' ORDER BY t.id)) FROM users t;
SELECT count(*),md5(string_agg(md5(row_to_json(t)::text),'' ORDER BY t.id)) FROM concerts t;
SELECT count(*),md5(string_agg(md5(row_to_json(t)::text),'' ORDER BY t.id)) FROM seats t;
SELECT count(*),md5(string_agg(md5(row_to_json(t)::text),'' ORDER BY t.id)) FROM bookings t;
SELECT count(*),md5(string_agg(md5(row_to_json(t)::text),'' ORDER BY t.id)) FROM inquiries t;
COMMIT;
SQL
  }
  health() {
    for attempt in {1..55}; do
      if curl -fsS --max-time 2 http://127.0.0.1:8080/actuator/health | python3 -c 'import json,sys; assert json.load(sys.stdin)["status"] == "UP"' &&
         test "$(curl -fsS --max-time 2 http://127.0.0.1:5173/health)" = ok; then
        return 0
      fi
      sleep 2
    done 2>/dev/null
    return 1
  }
  image_identity() {
    test "$(docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}} {{index .Config.Labels "org.opencontainers.image.revision"}}' "$1" 2>/dev/null)" = "$2 linux/amd64 $3"
  }
  verify_pair() {
    local backend=$1 frontend=$2 sha=$3
    local service port bind digest id
    for entry in "backend 8080/tcp 8080 $backend" "frontend 80/tcp 5173 $frontend"; do
      read -r service port bind digest <<< "$entry"
      id=$("${app[@]}" ps -q "$service") || return 1
      [[ "$id" =~ ^[a-f0-9]{64}$ ]] &&
      test "$(docker inspect --format '{{.Image}} {{len .HostConfig.PortBindings}}' "$id")" = "$digest 1" &&
      test "$(docker port "$id" "$port")" = "127.0.0.1:$bind" &&
      image_identity "$digest" "$digest" "$sha" || return 1
    done
  }
  app_ids() {
    printf '%s\n' "$("${app[@]}" ps -q backend)" "$("${app[@]}" ps -q frontend)"
  }
  report_ids() {
    local first second
    { read -r first; read -r second; } <<< "$2" &&
    [[ "$first" =~ ^[a-f0-9]{64}$ && "$second" =~ ^[a-f0-9]{64}$ ]] &&
    printf '%s containers backend=%s frontend=%s\n' "$1" "$first" "$second"
  }
  different_pair() {
    local old_backend old_frontend new_backend new_frontend
    { read -r old_backend; read -r old_frontend; } <<< "$1" &&
    { read -r new_backend; read -r new_frontend; } <<< "$2" &&
    [[ "$old_backend" != "$new_backend" && "$old_frontend" != "$new_frontend" ]]
  }

  local baseline baseline_ids actual_flyway expected_flyway
  verify_data
  health
  verify_pair "$original_backend" "$original_frontend" "$original_sha"
  baseline_ids=$(app_ids)
  report_ids Current "$baseline_ids"
  baseline=$(snapshot)
  expected_flyway=$(python3 - "$bundle/migration" <<'PY'
from pathlib import Path
import sys
import zlib

files = sorted(Path(sys.argv[1]).glob('V*.sql'))
assert len(files) == 7
for f in files:
    crc = 0
    for line in f.read_text(encoding='utf-8-sig').splitlines():
        crc = zlib.crc32(line.encode(), crc)
    print(f'{f.name.split("__", 1)[0][1:]}|{f.name}|{crc if crc < 2**31 else crc - 2**32}|t|SQL')
PY
)
  actual_flyway=$(pg <<< 'SELECT version,script,checksum,success,type FROM flyway_schema_history ORDER BY installed_rank')
  test "$actual_flyway" = "$expected_flyway"
  test "$(pg <<'SQL'
WITH demo AS (
  SELECT id,available_seats FROM concerts
  WHERE title IN ('Virtual Room Demo: Stage A','Virtual Room Demo: Stage B')
    AND artist = 'Virtual Room Demo Ensemble' AND venue = 'Virtual Room Demo Hall'
)
SELECT (SELECT count(*) FROM demo),
       (SELECT sum(available_seats) FROM demo),
       (SELECT count(*) FROM seats WHERE concert_id IN (SELECT id FROM demo) AND status='AVAILABLE'),
       (SELECT count(*) FROM bookings WHERE concert_id IN (SELECT id FROM demo) AND status<>'CANCELLED'),
       (SELECT count(*) FROM users WHERE email IN ('user@test.com','admin@test.com')
         OR email LIKE 'vr-demo-journey-%@example.invalid');
SQL
)" = '2|32|32|0|0'
  echo "Current source=$original_sha backend=$original_backend frontend=$original_frontend"
  echo 'Baseline verified: Flyway V1-V7 source checksums, two fixtures and 32 available seats'

  local service
  for service in backend frontend; do
    if docker image inspect "local/ec2-test-$service:$candidate_sha" >/dev/null 2>&1; then
      echo 'Candidate tag already exists before rehearsal'
      return 1
    fi
  done
  docker load -i "$bundle/images.tar" >/dev/null 2>&1
  image_identity "local/ec2-test-backend:$candidate_sha" "$candidate_backend" "$candidate_sha"
  image_identity "local/ec2-test-frontend:$candidate_sha" "$candidate_frontend" "$candidate_sha"
  printf 'services:\n  backend:\n    image: local/ec2-test-backend:%s\n  frontend:\n    image: local/ec2-test-frontend:%s\n' \
    "$candidate_sha" "$candidate_sha" > "$bundle/compose.rollback-candidate.yml"
  local candidate=("${app[@]}" -f "$bundle/compose.rollback-candidate.yml")
  local candidate_ids_file="$bundle/candidate-ids"
  start_candidate() {
    timeout 60 "${candidate[@]}" up -d --no-deps --pull never backend frontend >/dev/null 2>&1
  }
  same_data() {
    local observed
    verify_data && observed=$(snapshot) && test "$observed" = "$baseline"
  }
  verify_candidate() {
    health
    verify_pair "$candidate_backend" "$candidate_frontend" "$candidate_sha"
    local candidate_ids
    candidate_ids=$(app_ids)
    different_pair "$baseline_ids" "$candidate_ids"
    printf '%s\n' "$candidate_ids" > "$candidate_ids_file"
    same_data
    report_ids Candidate "$candidate_ids"
    echo "Candidate source=$candidate_sha backend=$candidate_backend frontend=$candidate_frontend"
    echo 'Both candidate containers replaced and healthy; Flyway, fixture and data state preserved'
  }
  restore_original() {
    timeout 60 "${app[@]}" up -d --no-deps --pull never backend frontend >/dev/null 2>&1
  }
  verify_original() {
    health &&
    verify_pair "$original_backend" "$original_frontend" "$original_sha" &&
    same_data || return 1
    if [[ -f "$candidate_ids_file" ]]; then
      local restored_ids
      restored_ids=$(app_ids) &&
      different_pair "$(cat "$candidate_ids_file")" "$restored_ids" &&
      different_pair "$baseline_ids" "$restored_ids" &&
      report_ids Restored "$restored_ids" || return 1
    fi
    echo "Restored source=$original_sha backend=$original_backend frontend=$original_frontend"
    echo 'Original loopback health, Flyway, fixture and data state verified'
  }
  local result
  set +e
  rehearse_release
  result=$?
  set -e
  if [[ "$result" != 42 ]]; then
    echo "Rehearsal unexpected result=$result"
    return 1
  fi
  docker image rm "local/ec2-test-backend:$candidate_sha" "local/ec2-test-frontend:$candidate_sha" >/dev/null 2>&1
  echo 'Scope-owned candidate tags removed'
}

if [[ "${BASH_SOURCE[0]}" = "$0" ]]; then
  main "$@"
fi
