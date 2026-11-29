"""Validate the AWS image publication boundary and record the build's digest."""
import argparse
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
import ec2_release_policy as POLICY


def configuration(env):
    if env.get('CLOUD_PLATFORM') != 'aws':
        raise ValueError('AWS_PLATFORM_REQUIRED')
    publish = env.get('PUBLISH', 'false')
    if publish not in ('true', 'false'):
        raise ValueError('INVALID_PUBLICATION_MODE')
    revision, tag = POLICY.run_identity(env)
    service = env.get('SERVICE', '')
    if service not in POLICY.SERVICES:
        raise ValueError('INVALID_SERVICE')
    region = env.get('AWS_REGION', '')
    if region != POLICY.REGION:
        raise ValueError('UNREVIEWED_AWS_REGION')
    repository = env.get('ECR_REPOSITORY', '')
    api = env.get('AWS_VITE_API_BASE_URL', '')
    target = ''
    role = ''
    account = ''
    if publish == 'true':
        if not POLICY.develop_ref(env):
            raise ValueError('PUBLICATION_REQUIRES_INTEGRATION_BRANCH')
        target, profile = POLICY.develop_target(env)
        role = profile['image_role']
        if target == 'live':
            if env.get('AWS_IMAGE_ROLE_ARN') != role:
                raise ValueError('AWS_OIDC_IMAGE_ROLE_REQUIRED')
            if not api:
                raise ValueError('EXPLICIT_FRONTEND_API_ORIGIN_REQUIRED')
            if api != profile['origin'] or repository != profile['repository'] + service:
                raise ValueError('UNREVIEWED_PUBLICATION_CONTEXT')
        repository = profile['repository'] + service
        api = profile['origin']
        account = POLICY.ACCOUNT
    if not re.fullmatch(r'[a-z0-9]+(?:[._/-][a-z0-9]+)*', repository):
        raise ValueError('INVALID_ECR_REPOSITORY')
    if api:
        try:
            parsed = urlsplit(api)
            parsed.port
        except ValueError:
            raise ValueError('INVALID_FRONTEND_API_ORIGIN') from None
        if api != '/api' and (parsed.scheme not in ('http', 'https') or not parsed.hostname
                              or parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment):
            raise ValueError('INVALID_FRONTEND_API_ORIGIN')
        if any(character.isspace() for character in api):
            raise ValueError('INVALID_FRONTEND_API_ORIGIN')
    return {'tag': tag, 'repository': repository, 'aws_account_id': account,
            'registry': POLICY.REGISTRY, 'image_role': role, 'target': target,
            'source': revision, 'publish': publish,
            'frontend_api_base_url': api or '/api', 'local_image': f'local/virtual-room-{service}:{tag}'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', type=Path)
    args = parser.parse_args()
    try:
        result = configuration(os.environ)
        if args.record:
            service = os.environ['SERVICE']
            digest = os.environ.get('IMAGE_DIGEST', '')
            if result['publish'] == 'true':
                if not re.fullmatch(POLICY.DIGEST, digest):
                    raise ValueError('IMAGE_DIGEST_MISSING')
                receipt = {key: result[key] for key in ('target', 'source', 'tag')}
                receipt['image'] = f"{result['registry']}/{result['repository']}@{digest}"
                args.record.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                args.record.write_text(json.dumps(receipt), encoding='utf-8')
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as output:
                checked_digest = f', digest={digest}' if result['publish'] == 'true' else ''
                output.write(f"{service}: source={result['source']}{checked_digest}, published={result['publish']}\n")
            return 0
    except Exception as error:
        print(json.dumps({'configured': False, 'classification': type(error).__name__}))
        return 2
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        for key, value in result.items():
            output.write(f'{key}={value}\n')
    print(json.dumps({'configured': True, 'publish': os.environ.get('PUBLISH') == 'true', 'tag': result['tag']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
