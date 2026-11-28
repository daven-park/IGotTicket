"""Verify the real release and Caddy TLS on a disposable AWS Linux EC2."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[4]
EDGE = ROOT / "observability/aws/compose.metrics-edge.json"
STATE = Path("/opt/virtual_room/observability")


class Metrics(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.send_response(200 if self.path == "/actuator/prometheus" else 404)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write(b"isolated_fixture 1\n")


def run(*command, env=None, check=True, timeout=600):
    return subprocess.run(command, env=env, check=check, capture_output=True, text=True, timeout=timeout)


def certificate(directory, private_ip):
    directory.mkdir(mode=0o700)
    run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
        "-subj", "/CN=isolated-observability", "-addext", f"subjectAltName=IP:{private_ip}",
        "-keyout", str(directory / "tls.key"), "-out", str(directory / "tls.crt"))


def status(private_ip, context, path="/actuator/prometheus", method="GET"):
    request = Request(f"https://{private_ip}:9443{path}", method=method)
    try:
        with urlopen(request, context=context, timeout=3) as response:
            return response.status
    except HTTPError as error:
        return error.code


def verify(private_ip, caddy_image, source_revision=None):
    if os.geteuid() != 0 or STATE.exists():
        raise RuntimeError("fixture requires a fresh observability host")
    if not re.fullmatch(r"(?:docker\.io/library/)?caddy@sha256:[a-f0-9]{64}", caddy_image):
        raise ValueError("official Caddy digest required")
    client = runpy.run_path(str(ROOT / "scripts/aws/observability/deploy-from-ci.py"))
    if source_revision is None:
        source_revision = run("git", "-C", str(ROOT), "rev-parse", "HEAD").stdout.strip()
        if run("git", "-C", str(ROOT), "status", "--porcelain").stdout.strip():
            raise RuntimeError("fixture requires a clean checkout")

    with TemporaryDirectory(prefix="observability-fixture-") as directory:
        fixture = Path(directory)
        certificate(fixture / "trusted", private_ip)
        certificate(fixture / "different", private_ip)
        trusted = fixture / "trusted/tls.crt"
        env = dict(os.environ, CADDY_METRICS_IMAGE=caddy_image, METRICS_PRIVATE_IP=private_ip,
                   METRICS_TLS_DIRECTORY=str(fixture / "trusted"))
        edge = ("docker", "compose", "-f", str(EDGE))
        with ThreadingHTTPServer(("127.0.0.1", 8080), Metrics) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            STATE.mkdir(parents=True, mode=0o700)
            try:
                (STATE / ".env").write_text("GRAFANA_ADMIN_PASSWORD=" + secrets.token_hex(24) + "\n")
                (STATE / ".env").chmod(0o600)
                (STATE / "backend-ip").write_text(private_ip + "\n")
                ca = STATE / "backend-ca.pem"
                shutil.copyfile(trusted, ca)
                run(*edge, "run", "--rm", "--no-deps", "metrics-edge", "caddy", "validate",
                    "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile", env=env)
                run(*edge, "up", "-d", env=env)
                context = ssl.create_default_context(cafile=str(trusted))
                for _ in range(20):
                    try:
                        if status(private_ip, context) == 200:
                            break
                    except URLError:
                        pass
                    time.sleep(1)
                else:
                    raise RuntimeError("TLS edge unavailable")
                if (status(private_ip, context, "/actuator/health") != 404
                        or status(private_ip, context, method="POST") != 404):
                    raise RuntimeError("TLS edge accepted an unapproved request")
                print(json.dumps({"private_tls_edge": "PASS"}), flush=True)
                command = client["remote_command"](source_revision)
                result = run("sh", "-c", command)
                expected = {"status": "PASS", "source": source_revision}
                if json.loads(result.stdout) != expected:
                    raise RuntimeError("initial release not verified")
                print(json.dumps({"release_and_promtool": "PASS", "source": source_revision}), flush=True)
                marker = STATE / "current"
                previous = marker.read_text()
                shutil.copyfile(fixture / "different/tls.crt", ca)
                failed = run("sh", "-c", command, check=False)
                if failed.returncode == 0 or marker.read_text() != previous:
                    raise RuntimeError("untrusted TLS candidate accepted")
                containers = run("docker", "ps", "-q", "--filter",
                                 "label=com.docker.compose.project=ticketing-observability").stdout.split()
                prometheus = run("docker", "ps", "-q", "--filter",
                                 "label=com.docker.compose.project=ticketing-observability",
                                 "--filter", "label=com.docker.compose.service=prometheus").stdout.strip()
                mounts = json.loads(run("docker", "inspect", "--format", "{{json .Mounts}}", prometheus).stdout)
                mounted_paths = {item["Source"] for item in mounts}
                previous_path = STATE / "releases" / previous.strip() / "observability/aws/prometheus.live.yml"
                if len(containers) != 3 or str(previous_path) not in mounted_paths:
                    raise RuntimeError("previous release did not return")
                print(json.dumps({"bad_ca_rejected_and_previous_release_restored": "PASS"}), flush=True)
            finally:
                run(*edge, "down", env=env, check=False)
                server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disposable-ec2-private-ip", required=True, type=ipaddress.IPv4Address)
    parser.add_argument("--caddy-image", required=True)
    parser.add_argument("--source-revision", help="Git commit verified by the exporter of this source archive")
    args = parser.parse_args()
    try:
        if args.source_revision and not re.fullmatch(r"[a-f0-9]{40}", args.source_revision):
            raise ValueError("invalid exported source revision")
        verify(str(args.disposable_ec2_private_ip), args.caddy_image, args.source_revision)
    except Exception as error:
        print(json.dumps({"status": "FAIL", "classification": type(error).__name__}))
        raise SystemExit(1)
