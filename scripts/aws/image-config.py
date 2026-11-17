"""Validate the explicit AWS image publication boundary before requesting credentials."""
import json
import os
import re
import sys
from urllib.parse import urlsplit


def configuration(env):
    if env.get('CLOUD_PLATFORM') != 'aws':
        raise ValueError('AWS_PLATFORM_REQUIRED')
    publish = env.get('PUBLISH', 'false')
    if publish not in ('true', 'false'):
        raise ValueError('INVALID_PUBLICATION_MODE')
    revision = env.get('GITHUB_SHA', '')
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('INVALID_SOURCE_REVISION')
    identifiers = [env.get('GITHUB_RUN_ID', ''), env.get('GITHUB_RUN_ATTEMPT', '')]
    if any(not re.fullmatch(r'[0-9]+', value) for value in identifiers):
        raise ValueError('INVALID_RUN_IDENTITY')
    service = env.get('SERVICE', '')
    if service not in ('backend', 'frontend'):
        raise ValueError('INVALID_SERVICE')
    region = env.get('AWS_REGION', '')
    if region != 'ap-northeast-2':
        raise ValueError('UNREVIEWED_AWS_REGION')
    repository = env.get('ECR_REPOSITORY', '')
    if not re.fullmatch(r'[a-z0-9]+(?:[._/-][a-z0-9]+)*', repository):
        raise ValueError('INVALID_ECR_REPOSITORY')
    api = env.get('AWS_VITE_API_BASE_URL', '')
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
    account = ''
    if publish == 'true':
        if env.get('GITHUB_REF') not in ('refs/heads/develop', 'refs/heads/main'):
            raise ValueError('PUBLICATION_REQUIRES_INTEGRATION_BRANCH')
        role = re.fullmatch(r'arn:aws:iam::([0-9]{12}):role/[A-Za-z0-9_+=,.@/-]+', env.get('AWS_IMAGE_ROLE_ARN', ''))
        if not role:
            raise ValueError('AWS_OIDC_IMAGE_ROLE_REQUIRED')
        account = role.group(1)
        if not api:
            raise ValueError('EXPLICIT_FRONTEND_API_ORIGIN_REQUIRED')
    tag = '-'.join(['aws', revision, *identifiers])
    return {'tag': tag, 'repository': repository, 'aws_account_id': account,
            'frontend_api_base_url': api or '/api', 'local_image': f'local/virtual-room-{service}:{tag}'}


def main():
    try:
        result = configuration(os.environ)
    except ValueError as error:
        print(json.dumps({'configured': False, 'reason': str(error)}))
        return 2
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        for key, value in result.items():
            output.write(f'{key}={value}\n')
    print(json.dumps({'configured': True, 'publish': os.environ.get('PUBLISH') == 'true', 'tag': result['tag']}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
