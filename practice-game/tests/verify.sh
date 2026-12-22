#!/usr/bin/env bash
set -euo pipefail
umask 077
tmp=$(mktemp -d)
export PRACTICE_BRIDGE_SECRET=$(openssl rand -hex 32)
export PRACTICE_DB_PASSWORD=$(openssl rand -hex 32)
export PRACTICE_DB_USER=practice
export PRACTICE_DB_URL=jdbc:postgresql://127.0.0.1:15432/practice
export CORS_ALLOWED_ORIGINS=" http://localhost:5173, ,http://127.0.0.1:5173"
export PRACTICE_CORE_ORIGIN=https://localhost:18443
export POSTGRES_PASSWORD="$PRACTICE_DB_PASSWORD"
db=$(docker run -d -e POSTGRES_USER=practice -e POSTGRES_PASSWORD -p 127.0.0.1:15432:5432 postgres:16)
cleanup() {
    if [[ -n "${game:-}" ]]; then kill "$game" 2>/dev/null || true; fi
    if [[ -n "${peer:-}" ]]; then kill "$peer" 2>/dev/null || true; fi
    if [[ -n "${image_game:-}" ]]; then docker rm -f "$image_game" >/dev/null; fi
    docker rm -f "$db" >/dev/null
    rm -rf "$tmp"
}
trap cleanup EXIT
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost -addext subjectAltName=DNS:localhost -keyout "$tmp/key" -out "$tmp/cert" 2>/dev/null
storepass=$(openssl rand -hex 16)
keytool -importcert -noprompt -alias fixture -file "$tmp/cert" -keystore "$tmp/trust" -storepass "$storepass" >/dev/null 2>&1
export FIXTURE_CONTROL="$tmp/response"
python3 practice-game/tests/core_fixture.py "$tmp/cert" "$tmp/key" "$FIXTURE_CONTROL" &
peer=$!
bash backend/gradlew -p practice-game prepareAgent test --quiet
mkdir -p practice-game/build/jacoco
java -Djavax.net.ssl.trustStore="$tmp/trust" -Djavax.net.ssl.trustStorePassword="$storepass" \
    -javaagent:practice-game/build/agent/jacocoagent.jar=destfile=practice-game/build/jacoco/http.exec \
    -jar practice-game/build/libs/practice-game.jar --server.port=18080 >"$tmp/game" 2>&1 &
game=$!
for _ in {1..90}; do
    if curl -fsS 'http://localhost:18080/api/practice/ranking?mode=challenge&siteId=basic' >/dev/null 2>&1; then break; fi
    if ! kill -0 "$game" 2>/dev/null; then
        sed -nE 's/^Caused by: ([[:alnum:]_$.]+).*/startup failure \1/p' "$tmp/game"
        exit 1
    fi
    sleep 1
done
PYTHONPATH=practice-game/tests python3 -m unittest test_candidate
tables=$(docker exec "$db" psql -U practice -Atc "select string_agg(tablename, ',' order by tablename) from pg_tables where schemaname='public'")
test "$tables" = 'challenge_grant_outbox,flyway_schema_history,practice_best,practice_result'
kill "$game"
wait "$game" || test "$?" = 143
unset game
bash backend/gradlew -p practice-game jacocoTestReport --quiet
docker build -q -f practice-game/Dockerfile -t practice:ci .
container=$(docker create practice:ci)
docker cp "$container:/app/app.jar" "$tmp/image.jar"
docker rm "$container" >/dev/null
cmp practice-game/build/libs/practice-game.jar "$tmp/image.jar" || python3 - "$tmp/image.jar" <<'PY'
import hashlib, sys, zipfile
def contents(path):
    with zipfile.ZipFile(path) as jar:
        return {n: hashlib.sha256(jar.read(n)).digest() for n in jar.namelist() if not n.endswith('/')}
assert contents(sys.argv[1]) == contents('practice-game/build/libs/practice-game.jar')
PY

# Start the image through its default entry point against an independent, empty target.
docker exec "$db" createdb -U practice rehearsal
export PRACTICE_DB_URL=jdbc:postgresql://127.0.0.1:15432/rehearsal
image_game=$(docker run -d --network host -e PRACTICE_DB_URL -e PRACTICE_DB_PASSWORD -e PRACTICE_DB_USER \
    -e PRACTICE_CORE_ORIGIN -e PRACTICE_BRIDGE_SECRET -e SERVER_PORT=18081 practice:ci)
for _ in {1..60}; do
    if curl -fsS 'http://localhost:18081/api/practice/ranking?mode=challenge&siteId=basic' >/dev/null 2>&1; then break; fi
    sleep 1
done
test "$(curl -s -o /dev/null -w '%{http_code}' 'http://localhost:18081/api/practice/ranking?mode=challenge&siteId=basic')" = 200
for path in /api/concerts /api/bookings /api/queue /api/external-concerts /internal/practice/names; do
    test "$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:18081$path")" = 404
done
docker stop "$image_game" >/dev/null
# Both databases below are isolated synthetic runner fixtures. Freeze both writers first.
docker exec "$db" pg_dump -U practice --data-only --table=practice_result --table=practice_best practice |
    docker exec -i "$db" psql -Xq -v ON_ERROR_STOP=1 -U practice rehearsal >/dev/null
for table in practice_result practice_best; do
    compare="select count(*), md5(string_agg(row_to_json(t)::text, ',' order by id)) from $table t"
    original=$(docker exec "$db" psql -XAt -U practice -d practice -c "$compare")
    restored=$(docker exec "$db" psql -XAt -U practice -d rehearsal -c "$compare")
    test "$original" = "$restored"
    docker exec "$db" psql -Xq -v ON_ERROR_STOP=1 -U practice rehearsal -c \
        "select setval(pg_get_serial_sequence('$table','id'), coalesce(max(id),1), max(id) is not null) from $table" >/dev/null
done
new_id=$(docker exec "$db" psql -XAtq -U practice rehearsal -c \
    "insert into practice_result(user_id,mode,site_id,reached_round,total_ms,created_at) values(3,'challenge','basic',1,1,current_timestamp) returning id")
old_max=$(docker exec "$db" psql -XAtq -U practice practice -c "select max(id) from practice_result")
test "$new_id" -gt "$old_max"
