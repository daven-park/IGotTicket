"""Validate generated Caddyfiles on a disposable hosted runner, without network or real TLS inputs."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def validate_runner(env):
    if not (env.get('GITHUB_ACTIONS') == 'true' and env.get('RUNNER_OS') == 'Linux'
            and env.get('RUNNER_ARCH') == 'X64'
            and env.get('PLACEMENT_DISPOSABLE_RUNNER') == 'github-hosted'):
        raise ValueError('disposable_hosted_linux_amd64_runner_required')


def command(*args):
    result = subprocess.run(args, capture_output=True, timeout=180)
    if result.returncode:
        raise RuntimeError('offline_caddy_command_failed_' + args[0])


def main():
    validate_runner(os.environ)
    os.umask(0o077)
    pin = json.loads((ROOT / 'deploy/aws-demo/image.json').read_text())['caddy_image']
    aws = runpy.run_path(str(ROOT / 'scripts/aws/demo/edge-config.py'))['configuration']
    gcp = runpy.run_path(str(ROOT / 'deploy/gcp-placement/render.py'))['bundle']
    configs = [aws('offline.example.invalid', pin, split_services=split)['caddyfile']
               for split in (False, True)]
    for ref, modes in [('refs/heads/develop', (False, True)), ('refs/heads/main', (False,))]:
        for split in (False, True):
            for automatic in modes:
                configs.append(gcp(ref, 'core', split, automatic_https=automatic)['caddyfile'])
    if len(configs) != 8:
        raise RuntimeError('unexpected_caddy_case_count')
    command('docker', 'pull', pin)
    with tempfile.TemporaryDirectory(prefix='offline-caddy-') as directory:
        temp = Path(directory)
        command('openssl', 'req', '-x509', '-nodes', '-newkey', 'rsa:2048', '-days', '1',
                '-subj', '/CN=offline.example.invalid', '-keyout', str(temp / 'public.key'),
                '-out', str(temp / 'public.crt'))
        for index, text in enumerate(configs, 1):
            path = temp / f'case-{index}.caddy'
            path.write_text(text, encoding='utf-8')
            command('docker', 'run', '--rm', '--network=none',
                    '-e', 'PUBLIC_HOST=offline.example.invalid', '-e', 'SSL_CERT_FILE=/tls/public.crt',
                    '-v', f'{temp}:/tls:ro', '-v', f'{path}:/etc/caddy/Caddyfile:ro', pin,
                    'caddy', 'validate', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile')
            print(json.dumps({'caddy_case': index, 'validated': True}), flush=True)
    print(json.dumps({'validated_caddyfiles': len(configs), 'network_disabled': True}))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'caddy_validation': 'failed', 'classification': type(error).__name__}))
        raise SystemExit(1)
