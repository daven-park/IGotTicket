"""Reviewed AWS EC2 identities shared by the image builder and release controllers."""
import ipaddress
import re


ACCOUNT = '762108242355'
REGION = 'ap-northeast-2'
GITHUB_REPOSITORY = 'daven-park/virtual_room_test'
REGISTRY = f'{ACCOUNT}.dkr.ecr.{REGION}.amazonaws.com'
SERVICES = ('backend', 'frontend')
SHA = r'[0-9a-f]{40}'
DIGEST = r'sha256:[0-9a-f]{64}'
ROLE_PREFIX = f'arn:aws:iam::{ACCOUNT}:role/'
LIVE_HOST_ROLE = 'ticketing-aws-baseline-ec2'
OBSERVABILITY_ROLE = ROLE_PREFIX + 'ticketing-aws-observability-deploy'
OBSERVABILITY_INSTANCE = 'i-0af2351a19e71509c'

PROFILES = {
    'live': {
        'instance': 'i-0e01769ce2a30e7ab',
        'origin': 'https://igott.duckdns.org',
        'address': '43.200.227.2',
        'host_role': LIVE_HOST_ROLE,
        'image_role': ROLE_PREFIX + 'ticketing-aws-baseline-github-build',
        'deploy_role': ROLE_PREFIX + 'ticketing-aws-develop-deploy',
        'repository': 'ticketing-aws-baseline/',
    },
    # EC2-SPLIT-02 supplies reviewed host, address and identity pins after provisioning.
    'test': None,
    'production': {
        'instance': 'i-0e01769ce2a30e7ab',
        'origin': 'https://igott.duckdns.org',
        'address': '43.200.227.2',
        'host_role': LIVE_HOST_ROLE,
        'image_role': ROLE_PREFIX + 'ticketing-aws-production-build',
        'deploy_role': ROLE_PREFIX + 'ticketing-aws-production-deploy',
        'repository': 'ticketing-aws-production/',
    },
}


def profile(target):
    policy = PROFILES.get(target)
    if policy is None:
        raise ValueError('UNREVIEWED_EC2_TARGET')
    if target != 'test':
        return policy

    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    role_pattern = re.escape(ROLE_PREFIX) + r'[A-Za-z0-9_+=,.@-]{1,64}'
    if set(policy) != set(PROFILES['live']):
        raise ValueError('UNREVIEWED_TEST_POLICY')
    address = ipaddress.IPv4Address(policy['address'])
    if (not re.fullmatch(r'i-[0-9a-f]{17}', policy['instance'])
            or not re.fullmatch(r'https://' + label + r'(?:\.' + label + r')*\.[a-z]{2,63}', policy['origin'])
            or len(policy['origin']) > 261
            or not address.is_global or address.is_multicast or address.is_reserved
            or not re.fullmatch(r'[a-z0-9]+(?:[._/-][a-z0-9]+)*/', policy['repository'])
            or not re.fullmatch(r'[A-Za-z0-9_+=,.@-]{1,64}', policy['host_role'])
            or not re.fullmatch(role_pattern, policy['image_role'])
            or not re.fullmatch(role_pattern, policy['deploy_role'])
            or policy['image_role'] == policy['deploy_role']
            or policy['repository'] == PROFILES['production']['repository']):
        raise ValueError('UNREVIEWED_TEST_POLICY')

    for key in ('instance', 'origin', 'address', 'host_role'):
        if policy[key] in {PROFILES[name][key] for name in ('live', 'production')}:
            raise ValueError('CROSS_TARGET_TEST_POLICY')
    if policy['instance'] == OBSERVABILITY_INSTANCE:
        raise ValueError('CROSS_TARGET_TEST_POLICY')
    forbidden_roles = {OBSERVABILITY_ROLE, ROLE_PREFIX + policy['host_role']}
    for name in ('live', 'production'):
        forbidden_roles.update(PROFILES[name][key] for key in ('image_role', 'deploy_role'))
        forbidden_roles.add(ROLE_PREFIX + PROFILES[name]['host_role'])
    if {policy['image_role'], policy['deploy_role']} & forbidden_roles or ROLE_PREFIX + policy['host_role'] == OBSERVABILITY_ROLE:
        raise ValueError('CROSS_TARGET_TEST_ROLE')
    return policy


def develop_target(env):
    target = env.get('AWS_EC2_TARGET') or 'live'
    if target not in ('live', 'test'):
        raise ValueError('UNREVIEWED_DEVELOP_TARGET')
    return target, profile(target)


def develop_ref(env):
    return (env.get('GITHUB_REPOSITORY') == GITHUB_REPOSITORY
            and env.get('GITHUB_REF') == 'refs/heads/develop'
            and env.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch'))


def run_identity(env):
    source = env.get('GITHUB_SHA', '')
    if not re.fullmatch(SHA, source):
        raise ValueError('INVALID_SOURCE_REVISION')
    run_id, attempt = (env.get(name, '') for name in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'))
    if any(not re.fullmatch(r'[1-9][0-9]*', value) for value in (run_id, attempt)):
        raise ValueError('INVALID_RUN_IDENTITY')
    return source, f'aws-{source}-{run_id}-{attempt}'
