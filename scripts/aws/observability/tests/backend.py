"""Measure the deployed backend image on an isolated AWS VM with fresh test data."""

import argparse
import json
import math
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[4]
APP = "http://127.0.0.1:18080"
PROMETHEUS = "http://127.0.0.1:19090"
SERIES = {
    "http_server_requests_seconds_count",
    "http_server_requests_seconds_bucket",
    "hikaricp_connections_active",
    "hikaricp_connections_max",
    "booking_success_total",
    "booking_conflict_total",
    "queue_waiting_users",
    "queue_admit_total",
}


def request(base, path, *, method="GET", data=None, headers=None, expected=200):
    headers = {"Content-Type": "application/json", **(headers or {})}
    request = Request(base + path, method=method, headers=headers,
                      data=json.dumps(data).encode() if data is not None else None)
    try:
        with urlopen(request, timeout=6) as response:
            body = response.read(2 * 1024 * 1024 + 1)
            if len(body) > 2 * 1024 * 1024:
                raise RuntimeError("response_limit_exceeded")
            if not 200 <= response.status <= 299 or expected >= 400:
                raise RuntimeError("unexpected_success")
            return body
    except HTTPError as error:
        if error.code != expected:
            raise RuntimeError(f"http_{error.code}") from None


def api(path, **options):
    body = request(APP, path, **options)
    return json.loads(body)["data"] if body else None


def rendered_series():
    return {
        re.split(rb"[{ ]", line, maxsplit=1)[0].decode("ascii")
        for line in request(APP, "/actuator/prometheus").splitlines()
        if line and not line.startswith(b"#")
    }


def query(expression):
    path = "/api/v1/query?" + urlencode({"query": expression})
    body = json.loads(request(PROMETHEUS, path))
    return [float(item["value"][1]) for item in body["data"]["result"]]


def poll(check, label, seconds=95):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(2)
    raise RuntimeError(label)


def book(concert_id, seat_id, *, expected=200):
    email = "observability-" + secrets.token_hex(8) + "@example.invalid"
    account = {"email": email, "password": secrets.token_urlsafe(24)}
    api("/api/auth/signup", method="POST", data={**account, "name": "Observability fixture"})
    access = api("/api/auth/login", method="POST", data=account)["accessToken"]
    headers = {"Authorization": "Bearer " + access}
    entered = api("/api/queue/enter", method="POST", headers=headers,
                  data={"concertId": concert_id, "clientId": secrets.token_hex(16)})
    session = entered["uuid"]
    poll(lambda: api(f"/api/queue/status/{session}/snapshot", headers=headers)["status"] == "READY",
         "queue_not_ready", seconds=25)
    grant = api(f"/api/queue/token/{session}",
                headers={**headers, "X-Queue-Client-Id": entered["ownerClientId"]})
    return api("/api/bookings", method="POST", data={"concertId": concert_id, "seatId": seat_id},
               headers={**headers, "X-Queue-Token": grant["token"]}, expected=expected)


def main(image):
    if not re.fullmatch(r"[0-9]{12}\.dkr\.ecr\.ap-northeast-2\.amazonaws\.com/"
                        r"ticketing-aws-baseline/backend@sha256:[a-f0-9]{64}", image):
        raise RuntimeError("expected_immutable_project_backend")
    run = "obs-backend-" + secrets.token_hex(6)
    database = run + "-postgres"
    cache = run + "-redis"
    backend = run + "-app"
    prometheus = run + "-prometheus"
    db_password = secrets.token_hex(20)
    redis_password = secrets.token_hex(20)
    backend_env = {
        "DB_HOST": "postgres", "DB_USERNAME": "ticketing", "DB_PASSWORD": db_password,
        "REDIS_HOST": "redis", "REDIS_PASSWORD": redis_password,
        "JWT_SECRET": secrets.token_hex(32), "SPRING_PROFILES_ACTIVE": "vm-load",
        "CONCERT_AGGREGATOR_ENABLED": "false",
    }

    def docker(*args, env=None, data=None):
        result = subprocess.run(["docker", *args], input=data, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=180, env={**os.environ, **(env or {})})
        return result.returncode == 0

    def require(*args, label, env=None, data=None):
        if not docker(*args, env=env, data=data):
            raise RuntimeError(label)

    def launch_backend(histogram):
        env = dict(backend_env)
        if histogram:
            env["SPRING_APPLICATION_JSON"] = json.dumps({"management": {"metrics": {"distribution": {
                "percentiles-histogram": {"[http.server.requests]": True},
            }}}})
        require("run", "-d", "--name", backend, "--network", run, "--network-alias", "backend",
                "-p", "127.0.0.1:18080:8080", *(token for key in env for token in ("-e", key)),
                image, env=env, label="backend_start")
        def ready():
            try:
                return request(APP, "/actuator/health")
            except RuntimeError as error:
                if str(error) != "http_503":
                    raise
                return False

        poll(ready, "backend_unhealthy")
        api("/api/concerts")

    require("image", "inspect", image, label="pinned_image_not_present")
    require("network", "create", run, label="isolated_network_create")
    containers = []
    try:
        containers.append(database)
        require("run", "-d", "--name", database, "--network", run, "--network-alias", "postgres",
                "-e", "POSTGRES_DB=ticketing", "-e", "POSTGRES_USER=ticketing", "-e", "POSTGRES_PASSWORD",
                "postgres:16", env={"POSTGRES_PASSWORD": db_password}, label="postgres_start")
        poll(lambda: docker("exec", database, "pg_isready", "-h", "127.0.0.1", "-U", "ticketing", "-d", "ticketing"),
             "postgres_unready")
        containers.append(cache)
        require("run", "-d", "--name", cache, "--network", run, "--network-alias", "redis",
                "-e", "REDIS_PASSWORD", "redis:7", "sh", "-c", 'exec redis-server --requirepass "$REDIS_PASSWORD"',
                env={"REDIS_PASSWORD": redis_password}, label="redis_start")

        containers.append(backend)
        launch_backend(histogram=False)
        baseline = rendered_series()
        if "http_server_requests_seconds_count" not in baseline or "http_server_requests_seconds_bucket" in baseline:
            raise RuntimeError("baseline_did_not_reproduce_histogram_gap")
        print("OBS-02 backend baseline: HTTP counter present; histogram absent", flush=True)
        require("rm", "-fv", backend, label="baseline_backend_remove")

        launch_backend(histogram=True)
        if "http_server_requests_seconds_bucket" not in rendered_series():
            raise RuntimeError("opt_in_histogram_not_exposed")
        print("OBS-02 backend opt-in: HTTP histogram exposed", flush=True)

        require("exec", "-i", database, "psql", "-U", "ticketing", "-d", "ticketing", "-v", "ON_ERROR_STOP=1",
                data=(ROOT / "scripts/aws/demo/seed.sql").read_bytes(), label="synthetic_concert_seed")
        concerts = api("/api/concerts?size=100")["content"]
        concert = next(row for row in concerts if row["title"] == "Virtual Room Demo: Stage A")
        seat = next(row for row in api(f"/api/concerts/{concert['id']}/seats") if row["status"] == "AVAILABLE")
        confirmation = book(concert["id"], seat["id"])
        if confirmation["status"] != "CONFIRMED":
            raise RuntimeError("booking_not_confirmed")
        book(concert["id"], seat["id"], expected=409)
        missing = SERIES - rendered_series()
        if missing:
            print("OBS-02 missing series: " + ",".join(sorted(missing)), flush=True)
            raise RuntimeError("application_series_incomplete")
        print("OBS-02 backend booking success/conflict, queue and connection pool: PASS", flush=True)

        containers.append(prometheus)
        require("run", "-d", "--name", prometheus, "--network", run, "-p", "127.0.0.1:19090:9090",
                "-v", f"{ROOT / 'observability/aws/prometheus.yml'}:/etc/prometheus/prometheus.yml:ro",
                "-v", f"{ROOT / 'observability/prometheus/alerts.yml'}:/etc/prometheus/alerts.yml:ro",
                "prom/prometheus:v2.55.1", label="prometheus_start")
        poll(lambda: query('up{job="backend"}') == [1], "prometheus_scrape_failed")

        def p95_after_request():
            api("/api/concerts")
            values = query('histogram_quantile(0.95, sum by (le) (rate('
                           'http_server_requests_seconds_bucket{uri="/api/concerts"}[5m])))')
            return next((value for value in values if math.isfinite(value) and value > 0), None)

        p95 = poll(p95_after_request, "prometheus_no_finite_p95")
        print(f"OBS-02 Prometheus p95 from isolated backend: {p95 * 1000:.3f} ms", flush=True)
    finally:
        for name in reversed(containers):
            if docker("inspect", name):
                require("rm", "-fv", name, label="isolated_container_cleanup")
        require("network", "rm", run, label="isolated_network_cleanup")
        print("OBS-05 isolated backend resources removed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    try:
        main(parser.parse_args().image)
    except Exception as error:
        message = str(error)
        print("OBS-02 backend smoke failure: " + (message if re.fullmatch(r"[a-z_0-9]+", message)
                                                else type(error).__name__), file=sys.stderr)
        sys.exit(1)
