#!/usr/bin/env bash
set -euo pipefail
umask 077
tmp=$(mktemp -d)
export PRACTICE_BRIDGE_SECRET=$(openssl rand -hex 32)
export PRACTICE_DB_PASSWORD=$(openssl rand -hex 32)
export PRACTICE_DB_USER=practice
export PRACTICE_DB_URL=jdbc:postgresql://127.0.0.1:15432/practice
export PRACTICE_CORE_ORIGIN=https://localhost:18443
export POSTGRES_PASSWORD="$PRACTICE_DB_PASSWORD"
db=$(docker run -d -e POSTGRES_USER=practice -e POSTGRES_PASSWORD -p 127.0.0.1:15432:5432 postgres:16)
cleanup() {
    if [[ -n "${game:-}" ]]; then kill "$game" 2>/dev/null || true; fi
    if [[ -n "${peer:-}" ]]; then kill "$peer" 2>/dev/null || true; fi
    docker rm -f "$db" >/dev/null
    rm -rf "$tmp"
}
trap cleanup EXIT
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost -addext subjectAltName=DNS:localhost -keyout "$tmp/key" -out "$tmp/cert" 2>/dev/null
storepass=$(openssl rand -hex 16)
keytool -importcert -noprompt -alias fixture -file "$tmp/cert" -keystore "$tmp/trust" -storepass "$storepass" >/dev/null 2>&1
export FIXTURE_CONTROL="$tmp/response"
python practice-game/tests/core_fixture.py "$tmp/cert" "$tmp/key" "$FIXTURE_CONTROL" &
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
PYTHONPATH=practice-game/tests python -m unittest test_candidate
tables=$(docker exec "$db" psql -U practice -Atc "select string_agg(tablename, ',' order by tablename) from pg_tables where schemaname='public'")
test "$tables" = 'flyway_schema_history,practice_best,practice_result'
kill "$game"
wait "$game" || test "$?" = 143
unset game
bash backend/gradlew -p practice-game jacocoTestReport --quiet
docker build -q -f practice-game/Dockerfile -t practice:ci .
container=$(docker create practice:ci)
docker cp "$container:/app/app.jar" "$tmp/image.jar"
docker rm "$container" >/dev/null
cmp practice-game/build/libs/practice-game.jar "$tmp/image.jar" || python - "$tmp/image.jar" <<'PY'
import hashlib, sys, zipfile
def contents(path):
    with zipfile.ZipFile(path) as jar:
        return {n: hashlib.sha256(jar.read(n)).digest() for n in jar.namelist() if not n.endswith('/')}
assert contents(sys.argv[1]) == contents('practice-game/build/libs/practice-game.jar')
PY
