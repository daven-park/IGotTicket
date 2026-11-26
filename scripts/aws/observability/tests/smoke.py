"""Run an isolated synthetic smoke test on an approved AWS validation VM."""

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


PROMETHEUS = "http://prometheus:9090"
GRAFANA = "http://grafana:3000"


class Fixture(BaseHTTPRequestHandler):
    mode = "healthy"
    start = time.monotonic()

    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path not in {"/healthy", "/failed", "/timeout"}:
            self.send_error(404)
            return
        Fixture.mode = self.path[1:]
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path != "/actuator/prometheus":
            self.send_error(404)
            return
        if self.mode == "timeout":
            time.sleep(7)
            return
        if self.mode == "failed":
            self.send_error(500)
            return
        samples = int(time.monotonic() - self.start)
        body = (
            "# TYPE http_server_requests_seconds histogram\n"
            f'http_server_requests_seconds_bucket{{uri="/api/concerts",status="200",le="0.1"}} {samples}\n'
            f'http_server_requests_seconds_bucket{{uri="/api/concerts",status="200",le="+Inf"}} {samples}\n'
            f'http_server_requests_seconds_count{{uri="/api/concerts",status="200"}} {samples}\n'
            f'http_server_requests_seconds_sum{{uri="/api/concerts",status="200"}} {samples / 20}\n'
            f"booking_success_total {samples}\n"
            f'booking_conflict_total{{reason="reservation_unavailable"}} {samples}\n'
            'queue_waiting_users{concert_id="1"} 3\n'
            f"queue_admit_total {samples}\n"
            'hikaricp_connections_active{pool="synthetic"} 2\n'
            'hikaricp_connections_max{pool="synthetic"} 10\n'
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write(body)


def request(url, *, method="GET", headers=None):
    with urlopen(Request(url, headers=headers or {}, method=method), timeout=4) as response:
        return response.read()


def query(expression, source=PROMETHEUS, headers=None):
    result = json.loads(request(f"{source}/api/v1/query?{urlencode({'query': expression})}", headers=headers))
    return [float(sample["value"][1]) for sample in result["data"]["result"]]


def wait(check, label, seconds=110):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if check():
                print(f"{label}: PASS", flush=True)
                return
        except (URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(2)
    raise RuntimeError(label)


def target_error(expected):
    targets = json.loads(request(f"{PROMETHEUS}/api/v1/targets"))["data"]["activeTargets"]
    return any(
        target["labels"]["job"] == "backend" and target["health"] == "down"
        and expected in target["lastError"].lower()
        for target in targets
    )


def verify():
    up = 'up{job="backend"}'
    wait(lambda: query(f"min_over_time({up}[65s])") == [1]
         and any(value >= 2 for value in query(f"count_over_time({up}[65s])")),
         "OBS-01 two successful samples")
    for mode, error in [("timeout", "deadline exceeded"), ("failed", "500")]:
        request(f"http://backend:8080/{mode}", method="POST")
        wait(lambda: target_error(error) and query(up) == [0], f"OBS-01 {mode} down")
        request("http://backend:8080/healthy", method="POST")
        wait(lambda: query(up) == [1], f"OBS-01 {mode} recovery")

    p95 = "histogram_quantile(0.95, sum by (le) (rate(http_server_requests_seconds_bucket[5m])))"
    wait(lambda: any(0 < value <= 0.1 for value in query(p95)), "OBS-02 synthetic HTTP p95")
    wait(lambda: query("ticketing:http_5xx_ratio:rate5m") == [0], "OBS-02 synthetic healthy 5xx")
    wait(lambda: all(any(value > 0 for value in query(f"rate({series}[5m])"))
                     for series in ("booking_success_total", "booking_conflict_total", "queue_admit_total")),
         "OBS-02 synthetic booking and queue rates")
    wait(lambda: query("queue_waiting_users") == [3]
         and query("hikaricp_connections_active / hikaricp_connections_max") == [0.2],
         "OBS-02 synthetic waiting users and connection pool")
    dashboard = f"{GRAFANA}/api/dashboards/uid/virtual-room-application-sli"
    wait(lambda: request(f"{GRAFANA}/api/health"), "OBS-04 Grafana ready")
    try:
        request(dashboard)
    except HTTPError as error:
        if error.code not in {401, 403}:
            raise
    else:
        raise RuntimeError("OBS-04 anonymous dashboard accessible")
    credential = base64.b64encode(f"admin:{os.environ['GRAFANA_ADMIN_PASSWORD']}".encode()).decode()
    headers = {"Authorization": f"Basic {credential}"}
    proxy = f"{GRAFANA}/api/datasources/proxy/uid/Prometheus"
    wait(lambda: request(dashboard, headers=headers) and query(up, proxy, headers) == [1],
         "OBS-04 authenticated dashboard and data source")


def run():
    root = Path(__file__).resolve().parents[4]
    project = f"ticketing-obs-smoke-{secrets.token_hex(8)}"
    compose = [
        "docker", "compose", "-p", project,
        "-f", "observability/aws/compose.json", "-f", "observability/aws/tests/fixture.compose.json",
    ]
    env = dict(os.environ, GRAFANA_ADMIN_PASSWORD=secrets.token_urlsafe(32))

    def command(arguments, *, label, seconds=120, fixture_output=False):
        try:
            result = subprocess.run(arguments, cwd=root, env=env, timeout=seconds, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE if fixture_output else subprocess.DEVNULL, text=True)
            if fixture_output:
                for line in (result.stdout + result.stderr).splitlines():
                    if re.fullmatch(r"OBS-[0-9/]+ [a-zA-Z0-9 _:-]+", line):
                        print(line, flush=True)
            result.check_returncode()
            return result
        except (OSError, subprocess.SubprocessError) as error:
            raise RuntimeError(f"{label}: {type(error).__name__}") from None

    # Check disk before pulling images and before starting the isolated project.
    docker_root = command(["docker", "info", "--format", "{{.DockerRootDir}}"],
                          label="OBS-05 Docker storage path").stdout.strip()
    if shutil.disk_usage(docker_root).free < 2 * 1024 ** 3:
        raise RuntimeError("OBS-05 less than 2 GiB free on Docker storage")
    command(compose + ["config", "--quiet"], label="OBS-01 Compose render")
    try:
        command(compose + ["up", "-d"], label="OBS-01 Compose start", seconds=300)
        wait(lambda: request("http://127.0.0.1:3000/api/health"), "OBS-04 host loopback")
        grafana_port = command(compose + ["port", "grafana", "3000"],
                               label="OBS-04 Grafana port mapping").stdout.strip()
        if grafana_port != "127.0.0.1:3000":
            raise RuntimeError("OBS-04 unexpected Grafana port mapping")
        command(compose + ["exec", "-T", "prometheus", "promtool", "check", "config",
                           "/etc/prometheus/prometheus.yml"], label="OBS-01 promtool config")
        print("OBS-01 promtool config: PASS")
        command(compose + ["exec", "-T", "-w", "/rules/aws/tests", "prometheus", "promtool", "test",
                           "rules", "queries.test.yml", "alerts.test.yml"], label="OBS-02/03 promtool rules")
        print("OBS-02/03 promtool synthetic rules: PASS")
        command(compose + ["exec", "-T", "-e", "GRAFANA_ADMIN_PASSWORD", "backend",
                           "python", "/fixture/smoke.py", "verify"],
                label="OBS-01/02/04 synthetic fixture", seconds=720, fixture_output=True)
        if shutil.disk_usage(docker_root).free < 1024 ** 3:
            raise RuntimeError("OBS-05 less than 1 GiB free after smoke")
        print("OBS-05 Docker storage: PASS")
    finally:
        command(compose + ["down", "--volumes", "--remove-orphans"], label="OBS-05 Compose cleanup")
        filters = ["--filter", f"label=com.docker.compose.project={project}"]
        for resource in (["ps", "-a"], ["volume", "ls"], ["network", "ls"]):
            if command(["docker", *resource, *filters, "-q"], label="OBS-05 cleanup query").stdout.strip():
                raise RuntimeError("OBS-05 project resources remain")
        print("OBS-05 isolated project cleanup: PASS")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["fixture"]:
            ThreadingHTTPServer(("0.0.0.0", 8080), Fixture).serve_forever()
        elif sys.argv[1:] == ["verify"]:
            verify()
        elif not sys.argv[1:]:
            run()
        else:
            sys.exit(2)
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        # Preserve explicit assertion IDs while withholding Docker and HTTP errors.
        message = str(error)
        print(message if message.startswith("OBS-") else type(error).__name__, file=sys.stderr)
        sys.exit(1)
