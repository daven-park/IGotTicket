"""Hosted develop build/publish. No runtime secrets or data images are involved."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from cicd import REPOSITORY, REPOSITORY_ID, REGISTRY, source_context, validate_manifest, migration_fingerprint


def command(*args):
    result = subprocess.run(args, capture_output=True, timeout=1800)
    if result.returncode: raise RuntimeError('build_operation_failed')
    return result.stdout


def tags(context, attempt):
    if not isinstance(attempt, str) or not re.fullmatch(r'[1-9][0-9]*', attempt):
        raise ValueError('invalid_build_attempt')
    return {name: f'{REGISTRY}/{name}:develop-{context["source_sha"]}-{context["run_id"]}-{attempt}'
            for name in ('core', 'game', 'frontend')}


def current_head():
    value = command('gh', 'api', 'repos/' + REPOSITORY + '/git/ref/heads/develop')
    return json.loads(value)['object']['sha']


def build(context, image_tags):
    if command('git', 'rev-parse', 'HEAD').decode().strip() != context['source_sha']:
        raise ValueError('checkout_source_mismatch')
    command('git', 'diff', '--exit-code', 'HEAD', '--')
    for name, dockerfile, folder in [('core', 'backend/Dockerfile', 'backend'),
                                     ('game', 'practice-game/Dockerfile', '.'),
                                     ('frontend', 'frontend/Dockerfile', 'frontend')]:
        extra = []
        if name == 'frontend':
            for value in ['VITE_API_BASE_URL=', 'VITE_ENABLE_INQUIRY=false',
                          'VITE_ENABLE_ADMIN_DASHBOARD=false', 'VITE_ENABLE_EXTERNAL_CONCERTS=false']:
                extra += ['--build-arg', value]
        command('docker', 'build', '--platform=linux/amd64', '--label',
                'org.opencontainers.image.revision=' + context['source_sha'],
                '-t', image_tags[name], '-f', dockerfile, *extra, folder)
        print(json.dumps({'built': name}), flush=True)


def publish(context, image_tags, output):
    if current_head() != context['source_sha']:
        print(json.dumps({'publication': 'SKIPPED_STALE_SOURCE'})); return False
    images = {}
    for name, tag in image_tags.items():
        info = json.loads(command('docker', 'image', 'inspect', tag))[0]
        if info.get('Config', {}).get('Labels', {}).get('org.opencontainers.image.revision') != context['source_sha']:
            raise ValueError('image_source_mismatch')
        command('docker', 'push', tag)
        info = json.loads(command('docker', 'image', 'inspect', tag))[0]
        images[name] = next(x for x in info['RepoDigests'] if x.startswith(REGISTRY + '/' + name + '@sha256:'))
        print(json.dumps({'published': name}), flush=True)
    if current_head() != context['source_sha']:
        print(json.dumps({'publication': 'SKIPPED_STALE_SOURCE'})); return False
    value = dict(schema=1, repository_id=REPOSITORY_ID, branch='develop', source_sha=context['source_sha'],
                 run_id=context['run_id'], images=images, migration_fingerprint=migration_fingerprint(Path.cwd()))
    validate_manifest(value)
    output.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['build', 'publish'])
    parser.add_argument('--output', type=Path, default=Path('release.json'))
    args = parser.parse_args()
    try:
        context = source_context(os.environ)
        image_tags = tags(context, os.environ.get('GITHUB_RUN_ATTEMPT', '1'))
        if args.action == 'build': build(context, image_tags)
        else:
            published = publish(context, image_tags, args.output)
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
                out.write('published=' + str(published).lower() + '\n')
    except Exception:
        print(json.dumps({'image_release': 'FAILED', 'details_omitted': True})); sys.exit(1)
