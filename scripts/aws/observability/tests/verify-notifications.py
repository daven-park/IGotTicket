"""Verify Prometheus to Alertmanager firing and recovery on an isolated Linux host."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from queue import Empty, Queue
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time

PROMETHEUS = "prom/prometheus:v2.55.1"
ALERTMANAGER = "prom/alertmanager:v0.28.1"


class Fixture(BaseHTTPRequestHandler):
    signal = 1
    events = Queue()

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write(f"synthetic_observability_signal {self.signal}\n".encode())

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if all(alert["labels"].get("alertname") == "IsolatedMonitoringFixture" for alert in payload["alerts"]):
            self.events.put(payload["status"])
        self.send_response(200)
        self.end_headers()


def docker(*args, check=True):
    return subprocess.run(["docker", *args], check=check, capture_output=True, timeout=120)


def container(name, image, directory, *args):
    docker("run", "-d", "--name", name, "--network", "host",
           "-v", f"{directory}:/fixture:ro", image, *args)


def expect(phase):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            if Fixture.events.get(timeout=1) == phase:
                return
        except Empty:
            continue
    raise RuntimeError("expected notification phase absent")


def verify():
    with TemporaryDirectory(prefix="monitor-notifications-") as path:
        directory = Path(path)
        directory.chmod(0o755)
        (directory / "alertmanager.yml").write_text("""
route:
  receiver: fixture
  group_wait: 1s
  group_interval: 2s
  repeat_interval: 1h
receivers:
  - name: fixture
    webhook_configs:
      - url: http://127.0.0.1:18091/notify
        send_resolved: true
""")
        (directory / "prometheus.yml").write_text("""
global:
  scrape_interval: 1s
  scrape_timeout: 1s
  evaluation_interval: 1s
rule_files: [/fixture/rules.yml]
alerting:
  alertmanagers:
    - static_configs:
        - targets: [127.0.0.1:19093]
scrape_configs:
  - job_name: fixture
    static_configs:
      - targets: [127.0.0.1:18091]
""")
        (directory / "rules.yml").write_text("""
groups:
  - name: isolated
    rules:
      - alert: IsolatedMonitoringFixture
        expr: synthetic_observability_signal == 0
        for: 2s
""")
        with ThreadingHTTPServer(("127.0.0.1", 18091), Fixture) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                container("reliability-fixture-am", ALERTMANAGER, directory,
                          "--config.file=/fixture/alertmanager.yml", "--storage.path=/alertmanager",
                          "--web.listen-address=127.0.0.1:19093", "--cluster.listen-address=")
                container("reliability-fixture-prom", PROMETHEUS, directory,
                          "--config.file=/fixture/prometheus.yml", "--storage.tsdb.path=/prometheus",
                          "--web.listen-address=127.0.0.1:19090")
                Fixture.signal = 0
                expect("firing")
                Fixture.signal = 1
                expect("resolved")
                print('{"firing":"PASS","resolved":"PASS"}', flush=True)
            finally:
                docker("rm", "-f", "-v", "reliability-fixture-prom", "reliability-fixture-am", check=False)
                server.shutdown()


if __name__ == "__main__":
    try:
        verify()
    except (OSError, RuntimeError, subprocess.SubprocessError):
        raise SystemExit("ISOLATED_NOTIFICATION_VERIFICATION_FAILED") from None
