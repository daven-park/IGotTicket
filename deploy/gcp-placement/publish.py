"""Build on a disposable runner, then publish only an explicitly authorized source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

REGISTRY = 'asia-northeast3-docker.pkg.dev/igotticket-516502/vr-test'
REF = 'refs/heads/daven-park/gcp-placement-preflight-codex'


def validate_source(env):
    if not (env.get('GITHUB_REPOSITORY_ID') == '1244380804'
            and env.get('GITHUB_REF') == REF
            and env.get('GITHUB_ACTIONS') == 'true'
            and env.get('RUNNER_ENVIRONMENT') == 'github-hosted'
            and re.fullmatch('[a-f0-9]{40}', env.get('GITHUB_SHA', ''))
            and env.get('GITHUB_SHA') == env.get('GCP_TEST_RELEASE_SHA')):
        raise ValueError('unapproved_test_release_source')


def command(*args):
    result = subprocess.run(args, capture_output=True, timeout=1800)
    if result.returncode:
        raise RuntimeError('release_command_failed_' + args[0])
    return result.stdout


def tag(name, sha):
    return f'{REGISTRY}/{name}:candidate-{sha}'


def build(sha):
    for name, dockerfile, context in [('core', 'backend/Dockerfile', 'backend'),
                                      ('catalog', 'backend/external-concert-catalog/Dockerfile', 'backend'),
                                      ('game', 'practice-game/Dockerfile', '.'),
                                      ('frontend', 'frontend/Dockerfile', 'frontend')]:
        extra = []
        if name == 'frontend':
            for value in ('VITE_API_BASE_URL=', 'VITE_ENABLE_INQUIRY=false',
                          'VITE_ENABLE_ADMIN_DASHBOARD=false', 'VITE_ENABLE_EXTERNAL_CONCERTS=false'):
                extra += ['--build-arg', value]
        print(json.dumps({'building': name}), flush=True)
        command('docker', 'build', '--platform=linux/amd64', '-t', tag(name, sha),
                '-f', dockerfile, *extra, context)
    for name, source in [('postgres', 'postgres:16'), ('redis', 'redis:7')]:
        command('docker', 'pull', '--platform=linux/amd64', source)
        command('docker', 'tag', source, tag(name, sha))
    print(json.dumps({'built': 6, 'source_sha': sha}), flush=True)


def publish(sha):
    images = {}
    for name in ('core', 'catalog', 'game', 'frontend', 'postgres', 'redis'):
        image = tag(name, sha)
        command('docker', 'push', image)
        digests = json.loads(command('docker', 'image', 'inspect', '--format', '{{json .RepoDigests}}', image))
        uri = next(d for d in digests if d.startswith(REGISTRY + '/' + name + '@sha256:'))
        images[name] = {'uri': uri, 'digest': uri.split('@sha256:')[1]}
        print(json.dumps({'published': name}), flush=True)
    pin = json.loads(Path('deploy/aws-demo/image.json').read_text())['caddy_image']
    target = tag('caddy', sha)
    command('skopeo', 'copy', '--all', '--preserve-digests', '--dest-authfile',
            str(Path.home() / '.docker/config.json'), 'docker://' + pin, 'docker://' + target)
    digest = pin.split('@sha256:')[1]
    raw = command('skopeo', 'inspect', '--authfile', str(Path.home() / '.docker/config.json'),
                  '--raw', 'docker://' + REGISTRY + '/caddy@sha256:' + digest)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise RuntimeError('caddy_mirror_digest_mismatch')
    images['caddy'] = {'uri': REGISTRY + '/caddy@sha256:' + digest, 'digest': digest}
    manifest = {'schema': 1, 'project': 'igotticket-516502', 'environment': 'test',
                'source_sha': sha, 'images': images}
    Path('test-release-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'published': len(images), 'source_sha': sha}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'publish'])
    args = parser.parse_args()
    try:
        validate_source(os.environ)
        (build if args.action == 'build' else publish)(os.environ['GITHUB_SHA'])
    except Exception as error:
        print(json.dumps({'release': 'failed', 'classification': type(error).__name__}))
        raise SystemExit(1)
