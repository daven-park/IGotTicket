"""Deploy the tested develop observability bundle to its dedicated EC2."""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time
import zlib

ROOT = Path(__file__).resolve().parents[3]
APP = "i-0e01769ce2a30e7ab"
ROLE = "arn:aws:iam::762108242355:role/ticketing-aws-observability-deploy"
FILES = (
    "scripts/aws/observability/release.py",
    "observability/aws/compose.json", "observability/aws/compose.live.json",
    "observability/aws/compose.public-probes.json", "observability/aws/public-probes.yml",
    "observability/aws/blackbox.yml", "observability/aws/tests/alerts.test.yml",
    "observability/aws/tests/queries.test.yml", "observability/prometheus/alerts.yml",
    "observability/grafana/provisioning/datasources/prometheus.yml",
    "observability/grafana/provisioning/dashboards/dashboards.yml",
    "observability/grafana/dashboards/application-sli.json",
    "observability/grafana/dashboards/booking-queue.json",
    "observability/grafana/dashboards/practice.json",
    "observability/grafana/dashboards/external-concerts.json",
)


def context(env):
    required = {
        "CLOUD_PLATFORM": "aws", "GITHUB_REF": "refs/heads/develop", "AWS_REGION": "ap-northeast-2",
        "AWS_OBSERVABILITY_DEPLOY_ENABLED": "true", "AWS_OBSERVABILITY_DEPLOY_ROLE_ARN": ROLE,
    }
    if any(env.get(key) != value for key, value in required.items()):
        raise ValueError("unreviewed observability context")
    source = env.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[a-f0-9]{40}", source) or source != env.get("DEVELOP_HEAD_SHA"):
        raise ValueError("stale develop source")
    instance = env.get("AWS_OBSERVABILITY_INSTANCE_ID", "")
    if instance == APP or not re.fullmatch(r"i-[a-f0-9]{17}", instance):
        raise ValueError("dedicated observability instance required")
    return instance, source


def remote_command(source):
    if not re.fullmatch(r"[a-f0-9]{40}", source):
        raise ValueError("invalid revision")
    files = json.dumps({path: (ROOT / path).read_text(encoding="utf-8") for path in FILES}).encode()
    compressed = zlib.compress(files, level=9)
    encoded = base64.b64encode(compressed).decode()
    checksum = hashlib.sha256(compressed).hexdigest()
    script = f"""python3 - <<'OBS_RELEASE'
import base64,hashlib,json,os,pathlib,subprocess,tempfile,zlib
try:
    os.umask(0o022)
    blob = base64.b64decode({encoded!r})
    if hashlib.sha256(blob).hexdigest() != {checksum!r}:
        raise ValueError()
    root = pathlib.Path('/opt/virtual_room/observability')
    if not root.is_dir() or root.is_symlink() or root.stat().st_uid != 0 or root.stat().st_mode & 0o022:
        raise ValueError()
    releases = root / 'releases'
    releases.mkdir(mode=0o700, exist_ok=True)
    candidate = pathlib.Path(tempfile.mkdtemp(prefix={source + "."!r}, dir=releases))
    for name, content in json.loads(zlib.decompress(blob)).items():
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    subprocess.run(['python3', str(candidate / 'scripts/aws/observability/release.py'), str(candidate)],
                   check=True, capture_output=True)
    print(json.dumps({{'status': 'PASS', 'source': {source!r}}}))
except Exception:
    print('{{"status":"FAIL"}}')
    raise SystemExit(1)
OBS_RELEASE"""
    if len(script.encode()) >= 24000:
        raise ValueError("observability bundle too large")
    return script


def aws_client():
    spec = importlib.util.spec_from_file_location("app_ci", ROOT / "scripts/aws/deploy-from-ci.py")
    module = importlib.util.module_from_spec(spec)
    original_path = sys.path[:]
    try:
        sys.path.insert(0, str(Path(spec.origin).parent))
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = original_path
    return module.aws


def verify(receipt, source):
    expected = {"status": "PASS", "source": source}
    if (receipt.get("Status") != "Success" or receipt.get("ResponseCode") != 0
            or json.loads(receipt.get("StandardOutputContent", "{}")) != expected):
        raise ValueError("observability release not verified")
    return expected


def deploy(env):
    instance, source = context(env)
    aws = aws_client()
    response = aws("ssm", "send-command", **{
        "instance-ids": instance, "document-name": "AWS-RunShellScript",
        "parameters": {"commands": [remote_command(source)], "executionTimeout": ["1800"]},
        "comment": "Deploy tested develop observability",
    })
    command = response["Command"]["CommandId"]
    if not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", command):
        raise ValueError("invalid SSM command ID")
    print(json.dumps({"ssm_command_id": command, "source": source}), flush=True)
    for _ in range(360):
        time.sleep(5)
        receipt = aws("ssm", "get-command-invocation", **{"command-id": command, "instance-id": instance})
        if receipt["Status"] not in ("Pending", "InProgress", "Delayed"):
            return verify(receipt, source)
    raise RuntimeError("observability release status unknown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-context", action="store_true")
    args = parser.parse_args()
    try:
        if args.check_context:
            _, source = context(os.environ)
            remote_command(source)
            print(json.dumps({"context": "PASS", "source": source}))
        else:
            print(json.dumps(deploy(os.environ)))
        return 0
    except Exception as error:
        print(json.dumps({"status": "FAIL", "classification": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
