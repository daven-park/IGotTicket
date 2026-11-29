#!/usr/bin/env bash
set -euo pipefail
umask 077
root=$(mktemp -d)
app=(docker compose --project-directory "$root" -p virtual_room --env-file "$root/.env" -f "$root/compose.test.yml")
edge=(docker compose --project-directory "$root" -p virtual_room_test_edge --env-file "$root/.env" -f "$root/compose.edge.yml")
cleanup() {
  "${edge[@]}" down >/dev/null 2>&1 || true
  "${app[@]}" down >/dev/null 2>&1 || true
  docker network rm virtual_room_default >/dev/null 2>&1 || true
  sudo rm -rf -- "$root"
}
trap cleanup EXIT
cp infra/aws/envs/ec2-test/files/{Caddyfile,compose.edge.yml,compose.test.yml} "$root"
mkdir -p "$root/data"/{postgres,redis} "$root/tls"
for image in postgres:16 redis:7 caddy:2; do
  docker pull "$image" >/dev/null
done
cat > "$root/.env" <<EOF
POSTGRES_IMAGE=$(docker image inspect --format '{{index .RepoDigests 0}}' postgres:16)
REDIS_IMAGE=$(docker image inspect --format '{{index .RepoDigests 0}}' redis:7)
CADDY_IMAGE=$(docker image inspect --format '{{index .RepoDigests 0}}' caddy:2)
TEST_HOSTNAME=isolated.example.com
POSTGRES_PASSWORD=$(openssl rand -hex 24)
REDIS_PASSWORD=$(openssl rand -hex 24)
JWT_SECRET=$(openssl rand -hex 32)
EOF
openssl req -x509 -newkey rsa:2048 -nodes -keyout "$root/tls/key.pem" -out "$root/tls/fullchain.pem" \
  -subj /CN=isolated.example.com -addext subjectAltName=DNS:isolated.example.com -days 2 >/dev/null 2>&1
sudo chown root:root "$root/tls/fullchain.pem" "$root/tls/key.pem"
sudo python3 -c 'import runpy, sys; from pathlib import Path; runpy.run_path(sys.argv[1])["validate_tls"](Path(sys.argv[2]), "isolated.example.com")' \
  infra/aws/envs/ec2-test/files/test-host.py "$root/tls"
docker network create --driver bridge --label virtual-room.environment=ec2-test virtual_room_default >/dev/null
"${app[@]}" config --quiet
"${app[@]}" up -d --wait --wait-timeout 90 postgres redis
[[ $("${app[@]}" ps --services --status running | sort | paste -sd,) == postgres,redis ]]
[[ $(docker exec ticketing-postgres psql -U ticketing -d ticketing -Atc \
  "SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace") == 0 ]]
[[ $(docker inspect --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}' ticketing-postgres) == "$root/compose.test.yml" ]]
before=$(docker inspect --format '{{.Id}}' ticketing-postgres ticketing-redis)
"${app[@]}" up -d --wait --wait-timeout 90 postgres redis
[[ $before == "$(docker inspect --format '{{.Id}}' ticketing-postgres ticketing-redis)" ]]
"${edge[@]}" up -d --wait --wait-timeout 30
probe=(sudo curl -sS --noproxy '*' --cacert "$root/tls/fullchain.pem" --resolve isolated.example.com:443:127.0.0.1 -o /dev/null -w '%{http_code}')
status=0
for attempt in {1..10}; do
  status=$("${probe[@]}" https://isolated.example.com/actuator/health) && break
  sleep 1
done
[[ $status == 404 ]]
[[ $("${probe[@]}" https://isolated.example.com/health) == 502 ]]
echo "Synthetic Compose project, empty schema, Redis, and pre-install TLS edge passed"
