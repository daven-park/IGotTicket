"""Apply an observability release on its dedicated Linux monitor host."""
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
from urllib.request import urlopen
from urllib.parse import urlencode

PRIVATE_NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
DOCKER = "docker"
STATE = Path("/opt/virtual_room/observability")


def backend_scrape(private_ip):
    address = ipaddress.IPv4Address(private_ip)
    if not any(address in network for network in PRIVATE_NETWORKS):
        raise ValueError("private IPv4 required")
    return {
        "job_name": "backend", "scheme": "https", "metrics_path": "/actuator/prometheus",
        "follow_redirects": False,
        "tls_config": {"ca_file": "/etc/prometheus/backend-ca.pem"},
        "static_configs": [{"targets": [f"{address}:9443"]}],
    }


def trusted_file(path, secret=False):
    metadata = path.lstat()
    prohibited = 0o077 if secret else 0o022
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != 0 or metadata.st_mode & prohibited:
        raise ValueError("untrusted runtime input")
    return path


def render(directory):
    aws = directory / "observability/aws"
    scrape = backend_scrape(trusted_file(STATE / "backend-ip").read_text().strip())
    ca = aws / "backend-ca.pem"
    ca.write_bytes(trusted_file(STATE / ca.name).read_bytes())
    ca.chmod(0o644)
    (aws / "prometheus.live.yml").write_text(json.dumps({
        "global": {"scrape_interval": "30s", "scrape_timeout": "5s", "evaluation_interval": "30s"},
        "rule_files": ["/etc/prometheus/alerts.yml"],
        "scrape_config_files": ["/etc/prometheus/scrape.d/*.yml"],
        "scrape_configs": [scrape],
    }))


def compose(directory, *args):
    return subprocess.run(
        [DOCKER, "compose", "--project-name", "ticketing-observability", "--env-file",
         str(trusted_file(STATE / ".env", secret=True)),
         "-f", "compose.json", "-f", "compose.public-probes.json", "-f", "compose.live.json", *args],
        cwd=directory / "observability/aws", check=True, capture_output=True, timeout=240,
        text=True,
    ).stdout


def check_rules(directory):
    image = json.loads((directory / "observability/aws/compose.json").read_text())["services"]["prometheus"]["image"]
    subprocess.run(
        [DOCKER, "run", "--rm", "--network", "none", "-v", f"{directory}/observability:/repo:ro",
         "-w", "/repo/aws/tests", "--entrypoint", "/bin/promtool", image,
         "test", "rules", "alerts.test.yml", "queries.test.yml"],
        capture_output=True, check=True, timeout=240,
    )


def ready(directory):
    fresh = int(time.time())
    backend = 'up{job="backend"}'
    probes = 'up{job="public_http"}'
    successes = 'probe_success{job="public_http"}'
    expression = (
        f'count(({backend} == 1) and (timestamp({backend}) > {fresh})) == 1 and '
        f'count(({probes} == 1) and (timestamp({probes}) > {fresh})) == 2 and '
        f'count(timestamp({successes}) > {fresh}) == 2'
    )
    query = "http://localhost:9090/api/v1/query?" + urlencode({"query": expression})
    deadline = time.monotonic() + 100
    while time.monotonic() < deadline:
        try:
            with urlopen("http://127.0.0.1:3000/api/health", timeout=3) as response:
                healthy = json.load(response).get("database") == "ok"
            result = json.loads(compose(directory, "exec", "-T", "prometheus", "wget", "-T", "5", "-qO-", query))
            if healthy and result["status"] == "success" and result["data"]["result"][0]["value"][1] == "1":
                return
        except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
            pass
        time.sleep(3)
    raise RuntimeError("readiness failed")


def activate(candidate, previous, apply, verify, mark):
    try:
        apply(candidate, "up")
        verify(candidate)
        mark(candidate)
    except Exception:
        if previous:
            apply(previous, "up")
            verify(previous)
        else:
            apply(candidate, "down")
        raise


def change(directory, action):
    if action == "up":
        compose(directory, "up", "-d", "--force-recreate", "--pull", "never")
    else:
        compose(directory, "down")


def apply(candidate):
    import fcntl

    if not re.fullmatch(r"[a-f0-9]{40}\.[A-Za-z0-9_-]+", candidate.name):
        raise ValueError("invalid release directory")
    if candidate.parent != STATE / "releases":
        raise ValueError("invalid release root")
    marker = STATE / "current"
    with (STATE / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = None
        if marker.exists():
            name = trusted_file(marker).read_text().strip()
            if not re.fullmatch(r"[a-f0-9]{40}\.[A-Za-z0-9_-]+", name):
                raise ValueError("invalid current release")
            previous = candidate.parent / name
            compose(previous, "config", "--quiet")

        def mark(directory):
            temporary = marker.with_suffix(".new")
            temporary.write_text(directory.name + "\n")
            temporary.replace(marker)

        render(candidate)
        compose(candidate, "config", "--quiet")
        compose(candidate, "pull")
        compose(candidate, "run", "--rm", "--no-deps", "--entrypoint", "/bin/promtool",
                "prometheus", "check", "config", "/etc/prometheus/prometheus.yml")
        check_rules(candidate)
        activate(candidate, previous, change, ready, mark)


if __name__ == "__main__":
    os.umask(0o022)
    try:
        apply(Path(sys.argv[1]))
    except Exception:
        print('{"status":"FAIL"}')
        raise SystemExit(1)
