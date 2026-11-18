"""Deploy a tested develop image pair to the existing EC2. Never print cloud output."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

INSTANCE = 'i-0e01769ce2a30e7ab'
REGISTRY = '762108242355.dkr.ecr.ap-northeast-2.amazonaws.com/ticketing-aws-baseline/'
ROLE = 'arn:aws:iam::762108242355:role/ticketing-aws-develop-deploy'
ORIGIN = 'https://igott.duckdns.org'
ROOT = Path(__file__).resolve().parents[2]


def context(env):
    required = {'CLOUD_PLATFORM': 'aws', 'GITHUB_REF': 'refs/heads/develop',
                'AWS_DEVELOP_DEPLOY_ENABLED': 'true', 'AWS_REGION': 'ap-northeast-2',
                'AWS_DEPLOY_ROLE_ARN': ROLE, 'AWS_VITE_API_BASE_URL': ORIGIN}
    if any(env.get(k) != v for k, v in required.items()):
        raise ValueError('UNREVIEWED_DEPLOY_CONTEXT')
    source = env.get('GITHUB_SHA', '')
    if not re.fullmatch('[a-f0-9]{40}', source) or source != env.get('DEVELOP_HEAD_SHA'):
        raise ValueError('STALE_OR_INVALID_DEVELOP_SOURCE')
    ids = [env.get('GITHUB_RUN_ID', ''), env.get('GITHUB_RUN_ATTEMPT', '')]
    if any(not re.fullmatch('[0-9]+', v) for v in ids):
        raise ValueError('INVALID_RUN_IDENTITY')
    return {'source': source, 'tag': '-'.join(['aws', source, *ids])}


def valid_images(images):
    if set(images) != {'backend', 'frontend'} or any(
        not re.fullmatch(re.escape(REGISTRY + s) + r'@sha256:[a-f0-9]{64}', images[s]) for s in images
    ):
        raise ValueError('UNREVIEWED_IMAGES')


def remote_script(cfg, images, helper):
    valid_images(images)
    # Both payloads are encoded data; no shell interpolation of arbitrary inputs.
    payload = base64.b64encode(json.dumps({'source': cfg['source'], 'images': images}).encode()).decode()
    code = base64.b64encode(helper).decode()
    digest = hashlib.sha256(helper).hexdigest()
    return f'''import base64,contextlib,hashlib,importlib.util,io,json,os,pathlib,sys,tempfile,urllib.request
os.umask(0o077)
payload=json.loads(base64.b64decode({payload!r}))
code=base64.b64decode({code!r})
assert hashlib.sha256(code).hexdigest()=={digest!r}
directory=pathlib.Path(tempfile.mkdtemp(prefix='ci-release-',dir='/opt/virtual_room'))
helper=directory/'release.py'
helper.write_bytes(code)
helper.chmod(0o700)
spec=importlib.util.spec_from_file_location('release',helper)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.validate_origins({ORIGIN!r},{ORIGIN!r})
m.validate_dns({ORIGIN!r})
for path in ['/health','/api/concerts']:
 with urllib.request.urlopen({ORIGIN!r}+path,timeout=15) as response:
  assert response.status==200
manifest=dict(payload,previous_images={{s:m.inspect(m.CONTAINERS[s])['Config']['Image'] for s in m.SERVICES}},
 baseline_existing_empty_schema=False,frontend_origin={ORIGIN!r},api_origin={ORIGIN!r})
manifest_path=directory/'manifest.json'
manifest_path.write_text(json.dumps(manifest))
manifest_path.chmod(0o600)
captured=io.StringIO()
previous_argv=sys.argv
succeeded=False
try:
 sys.argv=[str(helper),'--manifest',str(manifest_path),'--apply']
 with contextlib.redirect_stdout(captured),contextlib.redirect_stderr(io.StringIO()),m.deployment_deadline(600):
  m.main()
 succeeded=True
except Exception:
 pass
finally:
 sys.argv=previous_argv
rows=[]
for line in captured.getvalue().splitlines():
 try: rows.append(json.loads(line))
 except ValueError: pass
passed=next((row for row in rows if row.get('status')=='PASS'),None)
if not succeeded or passed is None:
 print(json.dumps({{'status':'FAIL','reason':'REMOTE_RELEASE_FAILED','rollback_confirmed':any(row.get('rollback')=='PASS' for row in rows)}}))
 raise SystemExit(1)
keys=['status','source','images','data_containers_preserved','baseline_reset_to_false','migration_version','development_seed_skipped','business_rows_after']
print(json.dumps({{key:passed[key] for key in keys}}))
'''


def aws(service, operation, **kwargs):
    command = ['aws', '--region', 'ap-northeast-2', '--no-cli-pager', service, operation, '--output', 'json']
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
            or value.get('images') != images or value.get('data_containers_preserved') is not True
            or value.get('baseline_reset_to_false') is not True
            or value.get('development_seed_skipped') is not True
            or not re.fullmatch('[0-9]+', str(value.get('migration_version', '')))
            or type(value.get('business_rows_after')) is not int):
        raise ValueError('RELEASE_NOT_VERIFIED')
    return {k: value[k] for k in ['status', 'source', 'images', 'data_containers_preserved',
                                'baseline_reset_to_false', 'migration_version',
                                'development_seed_skipped', 'business_rows_after']}


def deploy(env):
    cfg = context(env)
    images = {}
    for service in ['backend', 'frontend']:
        found = aws('ecr', 'describe-images', **{'repository-name': 'ticketing-aws-baseline/' + service,
                                               'image-ids': [{'imageTag': cfg['tag']}]})
        images[service] = REGISTRY + service + '@' + found['imageDetails'][0]['imageDigest']
    valid_images(images)
    helper = (ROOT / 'scripts/aws/deploy-ec2-release.py').read_bytes()
    script = remote_script(cfg, images, helper)
    response = aws('ssm', 'send-command', **{'instance-ids': INSTANCE, 'document-name': 'AWS-RunShellScript',
                   'parameters': {'commands': ["python3 - <<'CI_REMOTE'\n" + script + '\nCI_REMOTE'],
                                  'executionTimeout': ['1800']}, 'comment': 'Deploy tested develop image pair'})
    command = response['Command']['CommandId']
    print(json.dumps({'ssm_command_id': command, 'source': cfg['source']}), flush=True)
    for _ in range(360):
        # SSM may not expose a newly accepted command immediately. Do not resubmit.
        time.sleep(5)
        result = aws('ssm', 'get-command-invocation', **{'command-id': command, 'instance-id': INSTANCE})
        if result['Status'] in ('Pending', 'InProgress', 'Delayed'):
            continue
        if result['Status'] != 'Success' or result.get('ResponseCode') != 0:
            raise RuntimeError('REMOTE_RELEASE_FAILED')
        return safe_result(json.loads(result.get('StandardOutputContent', '')), cfg, images)
    raise RuntimeError('REMOTE_RELEASE_STATUS_UNKNOWN')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-context', action='store_true')
    args = parser.parse_args()
    try:
        result = {'context': 'PASS', **context(os.environ)} if args.check_context else deploy(os.environ)
        print(json.dumps(result))
        return 0
    except Exception as error:
        # Never propagate CLI stderr, remote stdout, HTTP bodies or arbitrary exception messages.
        print(json.dumps({'status': 'FAIL', 'classification': type(error).__name__}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
