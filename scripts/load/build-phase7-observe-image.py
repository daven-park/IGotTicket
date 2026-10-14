#!/usr/bin/env python3
"""VM-only local diagnostic image build. Never pushes or changes cloud permissions."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('image_diagnostics', Path(__file__).with_name('phase7-diagnostics.py'))
diagnostics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(diagnostics)


def checked(stage, args, **kwargs):
    try:
        return subprocess.run(args, capture_output=True, check=True, **kwargs)
    except (OSError, subprocess.SubprocessError) as error:
        error.image_build_stage = stage
        raise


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
    entrypoint_sha = sha(ROOT / 'backend/phase7-entrypoint.sh')
    tag = 'phase7-local:' + revision[:12]
    with tempfile.TemporaryDirectory(prefix='phase7-image-') as directory:
        context = Path(directory)
        shutil.copyfile(jar, context / 'app.jar')
        shutil.copyfile(agent, context / 'opentelemetry-javaagent.jar')
        shutil.copyfile(ROOT / 'backend/phase7-entrypoint.sh', context / 'entrypoint.sh')
        shutil.copyfile(ROOT / 'backend/Dockerfile.phase7-observe', context / 'Dockerfile')
        checked('build', ['docker', 'buildx', 'build', '--load', '--platform=linux/amd64',
                        '--tag', tag, '--build-arg', 'BACKEND_BASE_IMAGE=' + lock['backend_base_image'],
                        '--build-arg', 'APP_JAR_SHA256=' + app_sha,
                        '--build-arg', 'OTEL_AGENT_SHA256=' + agent_sha,
                        '--build-arg', 'ENTRYPOINT_SHA256=' + entrypoint_sha,
                        '--build-arg', 'SOURCE_REVISION=' + revision, str(context)],
                       timeout=600)
    output = checked('verify', ['docker', 'run', '--rm', '--network=none', '--entrypoint=/bin/sh', tag,
                             '-c', 'sha256sum /app/app.jar /opt/phase7/opentelemetry-javaagent.jar /opt/phase7/entrypoint.sh'],
                            timeout=30).stdout.decode().splitlines()
    if output != [app_sha + '  /app/app.jar', agent_sha + '  /opt/phase7/opentelemetry-javaagent.jar', entrypoint_sha + '  /opt/phase7/entrypoint.sh']:
        raise ValueError('image_build_embedded_checksum_mismatch')
    entry = checked('inspect', ['docker', 'image', 'inspect', '--format={{json .Config.Entrypoint}}', tag], timeout=15).stdout.decode().strip()
    if json.loads(entry) != ['/opt/phase7/entrypoint.sh']: raise ValueError('image_build_entrypoint_mismatch')
    image_id = checked('inspect', ['docker', 'image', 'inspect', '--format={{.Id}}', tag],
                              timeout=15).stdout.decode().strip()
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
        raise ValueError('image_build_id_invalid')
    return {'source_revision': revision, 'local_tag': tag, 'local_image_id': image_id,
            'app_jar_sha256': app_sha, 'agent_sha256': agent_sha,
            'entrypoint_sha256': entrypoint_sha, 'entrypoint_verified': True, 'embedded_checksums_verified': True, 'registry_digest': None, 'pushed': False}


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
    except (OSError, subprocess.SubprocessError) as error:
        stage = getattr(error, 'image_build_stage', 'input')
        if stage not in ('build', 'verify', 'inspect', 'input'):
            stage = 'input'
        print(json.dumps({'passed': False, 'failure': 'image_build_timeout' if isinstance(error, subprocess.TimeoutExpired) else 'image_build_command_failed',
                          'failure_stage': stage, 'diagnostic': diagnostics.exception_diagnostic(error)}))
        return 2
    print(json.dumps({'passed': True, **result}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
