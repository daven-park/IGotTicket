"""Deploy an exact develop publication to its reviewed EC2 or preview a main plan."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import zlib
import ec2_release_policy as POLICY

ROOT = Path(__file__).resolve().parents[2]
INSTANCE = POLICY.PROFILES['live']['instance']
REGISTRY = POLICY.REGISTRY + '/' + POLICY.PROFILES['live']['repository']
ROLE = POLICY.PROFILES['live']['deploy_role']
ORIGIN = POLICY.PROFILES['live']['origin']
RESULT_KEYS = ('status', 'source', 'target', 'mode', 'images', 'data_containers_preserved',
               'baseline_reset_to_false', 'migration_version', 'development_seed_skipped',
               'business_rows_after', 'public_health_verified')


def context(env):
    required = {'CLOUD_PLATFORM': 'aws', 'AWS_DEVELOP_DEPLOY_ENABLED': 'true', 'AWS_REGION': POLICY.REGION}
    if not POLICY.develop_ref(env) or any(env.get(k) != v for k, v in required.items()):
        raise ValueError('UNREVIEWED_DEPLOY_CONTEXT')
    source, tag = POLICY.run_identity(env)
    if source != env.get('DEVELOP_HEAD_SHA'):
        raise ValueError('STALE_OR_INVALID_DEVELOP_SOURCE')
    target, profile = POLICY.develop_target(env)
    if target == 'live' and (env.get('AWS_DEPLOY_ROLE_ARN') != ROLE or env.get('AWS_VITE_API_BASE_URL') != ORIGIN):
        raise ValueError('UNREVIEWED_LIVE_CONTEXT')
    manual = env.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
    if manual and (env.get('AWS_DEPLOY_REQUESTED'), env.get('AWS_PUBLISH_REQUESTED')) != ('true', 'true'):
        raise ValueError('EXPLICIT_DEPLOY_AND_PUBLICATION_REQUIRED')
    first = env.get('AWS_FIRST_INSTALL', 'false')
    if first not in ('true', 'false') or (first == 'true' and (not manual or target != 'test')):
        raise ValueError('FIRST_INSTALL_REQUIRES_MANUAL_TEST_DEPLOY')
    return {'source': source, 'tag': tag, 'target': target, 'profile': profile,
            'mode': 'first-install' if first == 'true' else 'replace'}


def production_plan(env):
    source, _ = POLICY.run_identity(env)
    if (env.get('CLOUD_PLATFORM') != 'aws' or env.get('AWS_REGION') != POLICY.REGION
            or env.get('GITHUB_REPOSITORY') != POLICY.GITHUB_REPOSITORY
            or env.get('GITHUB_REF') != 'refs/heads/main'
            or env.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
            or source != env.get('EXPECTED_MAIN_SHA') or source != env.get('MAIN_HEAD_SHA')):
        raise ValueError('UNREVIEWED_PRODUCTION_PLAN')
    policy = POLICY.profile('production')
    return {'target': 'production', 'source': source, 'apply_enabled': False,
            'region': POLICY.REGION, 'instance': policy['instance'], 'origin': policy['origin'],
            'repositories': [policy['repository'] + service for service in POLICY.SERVICES]}


def valid_images(images, profile=POLICY.PROFILES['live']):
    prefix = POLICY.REGISTRY + '/' + profile['repository']
    if set(images) != set(POLICY.SERVICES) or any(
            not re.fullmatch(re.escape(prefix + service) + '@' + POLICY.DIGEST, images[service])
            for service in POLICY.SERVICES):
        raise ValueError('UNREVIEWED_IMAGES')


def remote_script(cfg, images, helper):
    valid_images(images, cfg['profile'])
    policy = (ROOT / 'scripts/aws/ec2_release_policy.py').read_bytes()
    files = {'release.py': base64.b64encode(helper).decode(),
             'ec2_release_policy.py': base64.b64encode(policy).decode()}
    bundle = zlib.compress(json.dumps(files).encode(), level=9)
    encoded = base64.b64encode(bundle).decode()
    checksum = hashlib.sha256(bundle).hexdigest()
    payload = {key: cfg[key] for key in ('source', 'target', 'mode')}
    payload['images'] = images
    return f'''import base64,contextlib,hashlib,io,json,os,pathlib,sys,tempfile,zlib
captured = io.StringIO()
try:
    os.umask(0o077)
    bundle = base64.b64decode({encoded!r})
    if hashlib.sha256(bundle).hexdigest() != {checksum!r}:
        raise ValueError()
    with tempfile.TemporaryDirectory(prefix='ci-release-', dir='/opt/virtual_room') as temporary:
        directory = pathlib.Path(temporary)
        for name, content in json.loads(zlib.decompress(bundle)).items():
            (directory / name).write_bytes(base64.b64decode(content))
        sys.path.insert(0, temporary)
        import release
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(io.StringIO()), release.deployment_deadline(600):
            manifest = directory / 'manifest.json'
            manifest.write_text(json.dumps(release.ci_manifest({payload!r})))
            sys.argv = [str(directory / 'release.py'), '--manifest', str(manifest), '--apply']
            release.main()
    result = json.loads(captured.getvalue().splitlines()[-1])
    print(json.dumps({{key: result[key] for key in {RESULT_KEYS!r}}}))
except Exception:
    recovery = 'unconfirmed'
    for line in captured.getvalue().splitlines():
        try:
            row = json.loads(line)
            if row.get('recovery') in ('rollback', 'app-cleanup'):
                recovery = row['recovery']
        except (AttributeError, ValueError):
            pass
    print(json.dumps({{'status': 'FAIL', 'recovery': recovery}}))
    raise SystemExit(1)
'''


def aws(service, operation, **kwargs):
    command = ['aws', '--region', POLICY.REGION, '--no-cli-pager', service, operation, '--output', 'json']
    for key, value in kwargs.items():
        command.extend(['--' + key, value if isinstance(value, str) else json.dumps(value)])
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if result.returncode:
        if operation == 'get-command-invocation' and '(InvocationDoesNotExist)' in result.stderr:
            return {'Status': 'Pending'}
        raise RuntimeError('AWS_' + operation.upper().replace('-', '_') + '_FAILED')
    return json.loads(result.stdout)


def safe_result(value, cfg, images):
    if (value.get('status') != 'PASS' or value.get('source') != cfg['source']
            or value.get('target') != cfg['target'] or value.get('mode') != cfg['mode']
            or value.get('images') != images or value.get('data_containers_preserved') is not True
            or value.get('baseline_reset_to_false') is not True
            or value.get('public_health_verified') is not True
            or type(value.get('development_seed_skipped')) is not bool
            or (cfg['target'] == 'live' and not value['development_seed_skipped'])
            or (cfg['mode'] == 'first-install' and value['development_seed_skipped'])
            or not re.fullmatch('[0-9]+', str(value.get('migration_version', '')))
            or type(value.get('business_rows_after')) is not int or value['business_rows_after'] < 0):
        raise ValueError('RELEASE_NOT_VERIFIED')
    return {key: value[key] for key in RESULT_KEYS}


def latest_head(branch):
    endpoint = f'repos/{POLICY.GITHUB_REPOSITORY}/git/ref/heads/{branch}'
    result = subprocess.run(['gh', 'api', endpoint, '--jq', '.object.sha'],
                            timeout=30, capture_output=True, text=True)
    source = result.stdout.strip()
    if result.returncode or not re.fullmatch(POLICY.SHA, source):
        raise ValueError('GITHUB_HEAD_UNAVAILABLE')
    return source


def verify_role(profile):
    identity = aws('sts', 'get-caller-identity')
    role = profile['deploy_role'].split('/')[-1]
    assumed_role = f'arn:aws:sts::{POLICY.ACCOUNT}:assumed-role/{role}/'
    if identity.get('Account') != POLICY.ACCOUNT or not re.fullmatch(
            re.escape(assumed_role) + r'[A-Za-z0-9_+=,.@-]{2,64}', identity.get('Arn', '')):
        raise ValueError('UNREVIEWED_ASSUMED_DEPLOY_ROLE')


def published_images(directory, cfg):
    images = {}
    for service in POLICY.SERVICES:
        path = directory / (service + '.json')
        if not path.is_file() or path.stat().st_size > 2048:
            raise ValueError('RUN_PUBLICATION_RECEIPT_MISSING')
        receipt = json.loads(path.read_text(encoding='utf-8'))
        expected = {key: cfg[key] for key in ('source', 'target', 'tag')}
        images[service] = receipt.pop('image', '')
        if receipt != expected:
            raise ValueError('RUN_PUBLICATION_IDENTITY_MISMATCH')
    valid_images(images, cfg['profile'])
    for service, image in images.items():
        repository = cfg['profile']['repository'] + service
        records = aws('ecr', 'describe-images', **{'registry-id': POLICY.ACCOUNT,
                      'repository-name': repository, 'image-ids': [{'imageTag': cfg['tag']}]})['imageDetails']
        if len(records) != 1:
            raise ValueError('ECR_IMAGE_NOT_UNIQUE')
        row = records[0]
        if (row.get('registryId') != POLICY.ACCOUNT or row.get('repositoryName') != repository
                or row.get('imageDigest') != image.split('@')[1] or cfg['tag'] not in row.get('imageTags', [])):
            raise ValueError('ECR_PUBLICATION_MISMATCH')
    return images


class RemoteReleaseError(RuntimeError):
    def __init__(self, result):
        super().__init__('REMOTE_RELEASE_FAILED')
        self.recovery = 'unconfirmed'
        try:
            report = json.loads(result.get('StandardOutputContent', ''))
            if report.get('status') == 'FAIL' and report.get('recovery') in ('rollback', 'app-cleanup'):
                self.recovery = report['recovery']
        except (AttributeError, TypeError, ValueError):
            pass


def deploy(env):
    cfg = context(env)
    verify_role(cfg['profile'])
    images = published_images(Path(env.get('AWS_IMAGE_RECEIPTS', '')), cfg)
    helper = (ROOT / 'scripts/aws/deploy-ec2-release.py').read_bytes()
    script = remote_script(cfg, images, helper)
    if len(script.encode()) >= 24000:
        raise ValueError('REMOTE_RELEASE_BUNDLE_TOO_LARGE')
    if latest_head('develop') != cfg['source']:
        raise ValueError('STALE_OR_INVALID_DEVELOP_SOURCE')
    instance = cfg['profile']['instance']
    response = aws('ssm', 'send-command', **{'instance-ids': instance, 'document-name': 'AWS-RunShellScript',
                   'parameters': {'commands': ["python3 - <<'CI_REMOTE'\n" + script + '\nCI_REMOTE'],
                                  'executionTimeout': ['1800']}, 'comment': 'Deploy tested develop image pair'})
    command = response['Command']['CommandId']
    if not re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}', command):
        raise ValueError('INVALID_SSM_COMMAND_ID')
    print(json.dumps({'ssm_command_id': command, 'source': cfg['source']}), flush=True)
    for _ in range(360):
        # SSM may not expose a newly accepted command immediately. Do not resubmit.
        time.sleep(5)
        result = aws('ssm', 'get-command-invocation', **{'command-id': command, 'instance-id': instance})
        if result['Status'] in ('Pending', 'InProgress', 'Delayed'):
            continue
        if result['Status'] != 'Success' or result.get('ResponseCode') != 0:
            raise RemoteReleaseError(result)
        return safe_result(json.loads(result.get('StandardOutputContent', '')), cfg, images)
    raise RuntimeError('REMOTE_RELEASE_STATUS_UNKNOWN')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    entry = parser.add_mutually_exclusive_group()
    entry.add_argument('--check-context', action='store_true')
    entry.add_argument('--production-plan', action='store_true')
    args = parser.parse_args()
    try:
        env = dict(os.environ)
        if args.production_plan:
            result = production_plan(env | {'MAIN_HEAD_SHA': latest_head('main')})
        elif args.check_context:
            cfg = context(env | {'DEVELOP_HEAD_SHA': latest_head('develop')})
            with open(env['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
                output.write('deploy_role=' + cfg['profile']['deploy_role'] + '\n')
            result = {'context': 'PASS', 'source': cfg['source'], 'target': cfg['target'], 'mode': cfg['mode']}
        else:
            result = deploy(env | {'DEVELOP_HEAD_SHA': latest_head('develop')})
        print(json.dumps(result))
        return 0
    except Exception as error:
        # Never propagate CLI stderr, remote stdout, HTTP bodies or arbitrary exception messages.
        result = {'status': 'FAIL', 'classification': type(error).__name__}
        if isinstance(error, RemoteReleaseError):
            result['recovery'] = error.recovery
        print(json.dumps(result))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
