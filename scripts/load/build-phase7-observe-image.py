#!/usr/bin/env python3
"""VM-only local diagnostic image build. Never pushes or changes cloud permissions."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def build(jar, agent, revision):
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('image_build_vm_required')
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('image_build_revision_invalid')
    lock = json.loads((ROOT / 'deploy/helm/virtual-room/files/phase7-tools.lock.json').read_text())
    app_sha, agent_sha = sha(jar), sha(agent)
    if agent_sha != lock['java_agent']['sha256']:
        raise ValueError('image_build_agent_checksum_mismatch')
    tag = 'phase7-local:' + revision[:12]
    with tempfile.TemporaryDirectory(prefix='phase7-image-') as directory:
        context = Path(directory)
        shutil.copyfile(jar, context / 'app.jar')
        shutil.copyfile(agent, context / 'opentelemetry-javaagent.jar')
        shutil.copyfile(ROOT / 'backend/Dockerfile.phase7-observe', context / 'Dockerfile')
        subprocess.run(['docker', 'buildx', 'build', '--load', '--platform=linux/amd64',
                        '--tag', tag, '--build-arg', 'BACKEND_BASE_IMAGE=' + lock['backend_base_image'],
                        '--build-arg', 'APP_JAR_SHA256=' + app_sha,
                        '--build-arg', 'OTEL_AGENT_SHA256=' + agent_sha,
                        '--build-arg', 'SOURCE_REVISION=' + revision, str(context)],
                       capture_output=True, check=True, timeout=600)
    output = subprocess.run(['docker', 'run', '--rm', '--network=none', '--entrypoint=/bin/sh', tag,
                             '-c', 'sha256sum /app/app.jar /opt/phase7/opentelemetry-javaagent.jar'],
                            capture_output=True, check=True, timeout=30).stdout.decode().splitlines()
    if output != [app_sha + '  /app/app.jar', agent_sha + '  /opt/phase7/opentelemetry-javaagent.jar']:
        raise ValueError('image_build_embedded_checksum_mismatch')
    image_id = subprocess.run(['docker', 'image', 'inspect', '--format={{.Id}}', tag],
                              capture_output=True, check=True, timeout=15).stdout.decode().strip()
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
        raise ValueError('image_build_id_invalid')
    return {'source_revision': revision, 'local_tag': tag, 'local_image_id': image_id,
            'app_jar_sha256': app_sha, 'agent_sha256': agent_sha,
            'embedded_checksums_verified': True, 'registry_digest': None, 'pushed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jar', type=Path, required=True)
    parser.add_argument('--agent', type=Path, required=True)
    parser.add_argument('--source-revision', required=True)
    args = parser.parse_args()
    try:
        result = build(args.jar, args.agent, args.source_revision)
    except ValueError as exc:
        code = str(exc)
        if not re.fullmatch(r'image_build_[a-z_]+', code):
            code = 'image_build_contract_failed'
        print(json.dumps({'passed': False, 'failure': code}))
        return 2
    except subprocess.TimeoutExpired:
        print(json.dumps({'passed': False, 'failure': 'image_build_timeout'}))
        return 2
    except (OSError, subprocess.SubprocessError):
        print(json.dumps({'passed': False, 'failure': 'image_build_command_failed'}))
        return 2
    print(json.dumps({'passed': True, **result}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
