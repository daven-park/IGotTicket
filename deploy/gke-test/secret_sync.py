"""Copy pinned runtime versions in memory to the guarded GKE context; print status only."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
render = runpy.run_path(str(HERE / 'render.py'))
PROJECT, NAME = render['PROJECT'], render['NAME']
CONTEXT = f'gke_{PROJECT}_asia-northeast3-a_{NAME}'


def validate_context(value):
    if value != CONTEXT:
        raise ValueError('wrong_kubernetes_context')


def secret_resource(role, version):
    if role not in render['ROLES'] or not isinstance(version, str) or not re.fullmatch(r'[1-9][0-9]*', version):
        raise ValueError('explicit_approved_secret_version_required')
    name = 'vr-test-gke-data-tls' if role == 'data-tls' else f'vr-test-{role}-runtime'
    return f'projects/{PROJECT}/secrets/{name}/versions/{version}'


def command(argv, data=None):
    result = subprocess.run(argv, input=data, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError('runtime_operation_failed')
    return result.stdout


def secret_objects(release, read):
    render['validate_release'](release)
    legacy = runpy.run_path(str(HERE.parents[1] / 'deploy/gcp-placement/runtime.py'))
    objects = []
    for role, version in release['secret_versions'].items():
        value = json.loads(read(secret_resource(role, version)))
        if role == 'data-tls':
            if set(value) != {'env', 'files'} or value['env'] or set(value['files']) != {'ca.pem', 'server.pem', 'server.key', 'core-trust.jks'}:
                raise ValueError('invalid_data_tls_bundle')
            for encoded in value['files'].values():
                if len(encoded) > 1024 * 1024:
                    raise ValueError('invalid_data_tls_file')
                base64.b64decode(encoded, validate=True)
        else:
            legacy['validate_bundle'](role, value)
        data = dict(value['files'])
        data.update({k: base64.b64encode(v.encode()).decode() for k, v in value['env'].items()})
        if role == 'redis':
            config = render['REDIS_CONFIG'] + 'requirepass ' + value['env']['REDISCLI_AUTH'] + '\n'
            data['redis.conf'] = base64.b64encode(config.encode()).decode()
        name = f'data-tls-v{version}' if role == 'data-tls' else f'{role}-runtime-v{version}'
        objects.append({'apiVersion': 'v1', 'kind': 'Secret', 'type': 'Opaque', 'immutable': True,
            'metadata': {'name': name, 'namespace': NAME}, 'data': data})
    return objects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('--gcloud-script', type=Path, required=True)
    parser.add_argument('--kubectl', type=Path, required=True)
    args = parser.parse_args()
    try:
        if not os.environ.get('KUBECONFIG'):
            raise ValueError('explicit_kubeconfig_required')
        kubectl = [str(args.kubectl)]
        validate_context(command(kubectl + ['config', 'current-context']).decode().strip())
        release = json.loads(args.release.read_text())
        def read(resource):
            version = resource.rsplit('/', 1)[1]
            name = resource.split('/secrets/', 1)[1].split('/versions/', 1)[0]
            return command([sys.executable, str(args.gcloud_script), '--configuration=igotticket',
                '--project=' + PROJECT, '--quiet', 'secrets', 'versions', 'access', version, '--secret=' + name])
        objects = secret_objects(release, read)
        command(kubectl + ['apply', '--server-side', '--field-manager=vr-test-gke-runtime', '-f', '-'],
                json.dumps({'apiVersion': 'v1', 'kind': 'List', 'items': objects}).encode())
        print(json.dumps({'runtime_synced': True, 'secret_count': len(objects)}))
    except (ValueError, RuntimeError, KeyError, OSError, subprocess.SubprocessError):
        parser.exit(1, 'gke_runtime_sync_failed_output_omitted\n')


if __name__ == '__main__':
    main()
