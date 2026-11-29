"""Run on the existing EC2 host; preserve data and replace only reviewed app images."""
import argparse
import base64
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit


APP = Path('/opt/virtual_room')
SERVICES = ('backend', 'frontend')
CONTAINERS = {s: f'ticketing-{s}' for s in SERVICES}
REPOSITORY = '762108242355.dkr.ecr.ap-northeast-2.amazonaws.com/ticketing-aws-baseline/'
SCHEMA_QUERY = """SELECT json_build_object(
'database',current_database(),'schema',current_schema(),'search_path',current_setting('search_path'),
'columns',(SELECT json_agg(r ORDER BY table_name,ordinal_position) FROM
 (SELECT table_name,ordinal_position,column_name,data_type,is_nullable,character_maximum_length,
 datetime_precision,is_identity,identity_generation,column_default FROM information_schema.columns
 WHERE table_schema='public') r),
'constraints',(SELECT json_agg(r ORDER BY tablename,conname) FROM
 (SELECT conrelid::regclass::text AS tablename,conname,pg_get_constraintdef(oid) AS definition
 FROM pg_constraint WHERE connamespace='public'::regnamespace) r))::text"""


def validate_origins(frontend, api):
    if (frontend, api) == ('http://43.200.227.2:5173', 'http://43.200.227.2:8080'):
        return
    try:
        parsed = urlsplit(frontend)
    except ValueError:
        raise RuntimeError('unreviewed_application_origins') from None
    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    hostname = parsed.hostname or ''
    if (frontend != api or parsed.scheme != 'https' or frontend != 'https://' + hostname
            or len(hostname) > 253 or not re.fullmatch(label + r'(?:\.' + label + r')*\.[a-z]{2,63}', hostname)):
        raise RuntimeError('unreviewed_application_origins')


def validate_dns(frontend):
    if frontend == 'http://43.200.227.2:5173':
        return
    try:
        addresses = {answer[4][0] for answer in socket.getaddrinfo(urlsplit(frontend).hostname, 443,
                                                                 type=socket.SOCK_STREAM)}
    except OSError:
        raise RuntimeError('https_dns_lookup_failed') from None
    if addresses != {'43.200.227.2'}:
        raise RuntimeError('https_dns_not_current_app')


_deadline_active = False


def cancel_deployment_deadline():
    if _deadline_active:
        signal.alarm(0)


@contextlib.contextmanager
def deployment_deadline(seconds):
    global _deadline_active
    if type(seconds) is not int or not 1 <= seconds <= 600:
        raise ValueError('invalid_deployment_deadline')
    previous = signal.getsignal(signal.SIGALRM)

    def expired(signum, frame):
        # The one-shot forward deadline must not interrupt the rollback handler.
        signal.alarm(0)
        raise RuntimeError('deployment_deadline_exceeded')

    signal.signal(signal.SIGALRM, expired)
    _deadline_active = True
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        _deadline_active = False
        signal.signal(signal.SIGALRM, previous)


def run(command, stage, **kwargs):
    kwargs.setdefault('timeout', 60)
    try:
        result = subprocess.run(command, capture_output=True, **kwargs)
    except subprocess.TimeoutExpired:
        raise RuntimeError(stage + '_timeout') from None
    if result.returncode:
        raise RuntimeError(stage)
    return result.stdout


def inspect(name):
    return json.loads(run(['docker', 'inspect', name], 'inspect_failed'))[0]


def save(path, value):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as output:
        json.dump(value, output, indent=2)


def decode_registry_auth(data):
    rows = data.get('authorizationData', [])
    if len(rows) != 1 or rows[0].get('proxyEndpoint') != 'https://' + REPOSITORY.split('/')[0]:
        raise RuntimeError('unreviewed_registry_auth')
    decoded = base64.b64decode(rows[0]['authorizationToken'], validate=True)
    if not decoded.startswith(b'AWS:') or len(decoded) <= 4:
        raise RuntimeError('invalid_registry_auth')
    return decoded[4:]


def registry_password():
    # The host already has boto3. Use its instance profile, never copied operator credentials.
    import boto3
    from botocore.config import Config
    from botocore.utils import InstanceMetadataFetcher

    credentials = InstanceMetadataFetcher(timeout=3, num_attempts=2,
                                          config={'ec2_metadata_v1_disabled': True}).retrieve_iam_role_credentials()
    if credentials.get('role_name') != 'ticketing-aws-baseline-ec2' or not credentials.get('token'):
        raise RuntimeError('unexpected_instance_role')
    client = boto3.client('ecr', region_name='ap-northeast-2',
                          aws_access_key_id=credentials['access_key'], aws_secret_access_key=credentials['secret_key'],
                          aws_session_token=credentials['token'],
                          config=Config(connect_timeout=3, read_timeout=10, retries={'max_attempts': 2}))
    return decode_registry_auth(client.get_authorization_token())


def status(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, response.read(65536)
    except urllib.error.HTTPError as error:
        return error.code, b''
    except (OSError, TimeoutError):
        return 0, b''


def healthy():
    code, body = status('http://127.0.0.1:8080/actuator/health')
    try:
        return code == 200 and json.loads(body).get('status') == 'UP'
    except (ValueError, AttributeError):
        return False


def wait_backend():
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if healthy():
            return
        time.sleep(2)
    raise RuntimeError('backend_health_timeout')


def wait_frontend():
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if status('http://127.0.0.1:5173/health')[0] == 200:
            return
        time.sleep(2)
    raise RuntimeError('frontend_health_timeout')


def smoke(frontend_origin, api_origin):
    request = urllib.request.Request('http://127.0.0.1:8080/api/concerts', headers={'Origin': frontend_origin})
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 200 or response.headers.get('Access-Control-Allow-Origin') != frontend_origin:
            raise RuntimeError('api_cors_smoke_failed')
        if response.headers.get('Access-Control-Allow-Credentials') != 'true':
            raise RuntimeError('api_cors_credentials_failed')
        json.loads(response.read(65536))
    paths = run(['docker', 'exec', 'ticketing-frontend', 'find', '/usr/share/nginx/html/assets',
                 '-name', '*.js', '-type', 'f'], 'frontend_assets_missing', text=True).splitlines()
    found = False
    for path in paths:
        if not path.startswith('/usr/share/nginx/html/assets/'):
            raise RuntimeError('invalid_frontend_asset')
        body = run(['docker', 'exec', 'ticketing-frontend', 'cat', path], 'frontend_asset_read_failed')
        found |= api_origin.encode() in body
    if not found:
        raise RuntimeError('frontend_api_origin_missing')


def sql(query):
    cfg = inspect('ticketing-postgres')
    env = dict(v.split('=', 1) for v in cfg['Config']['Env'] if '=' in v)
    return run(['docker', 'exec', 'ticketing-postgres', 'psql', '-v', 'ON_ERROR_STOP=1',
                '-U', env['POSTGRES_USER'], '-d', env['POSTGRES_DB'], '-Atc', query],
               'database_inspection_failed', text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    manifest = json.loads(args.manifest.read_text())
    lock = open(APP / '.aws-release.lock', 'a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    source = manifest['source']
    if not re.fullmatch(r'[0-9a-f]{40}', source):
        raise RuntimeError('invalid_source')
    validate_origins(manifest.get('frontend_origin', ''), manifest.get('api_origin', ''))
    validate_dns(manifest['frontend_origin'])
    for service in SERVICES:
        if not re.fullmatch(re.escape(REPOSITORY + service) + r'@sha256:[0-9a-f]{64}',
                            manifest['images'][service]):
            raise RuntimeError('invalid_image')
    current = {s: inspect(CONTAINERS[s]) for s in SERVICES}
    old_images = {s: v['Config']['Image'] for s, v in current.items()}
    old_ids = {s: v['Image'] for s, v in current.items()}
    if old_images != manifest['previous_images']:
        raise RuntimeError('deployment_changed_since_review')
    labels = current['backend']['Config']['Labels']
    project = labels['com.docker.compose.project']
    files = labels['com.docker.compose.project.config_files'].split(',')
    if project != 'virtual_room' or any(not Path(p).resolve().is_relative_to(APP) or not Path(p).is_file() for p in files):
        raise RuntimeError('unreviewed_compose_configuration')
    if current['frontend']['Config']['Labels']['com.docker.compose.project.config_files'].split(',') != files:
        raise RuntimeError('inconsistent_compose_configuration')
    baseline = sql("SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tablename='flyway_schema_history'") == '0'
    if baseline:
        if manifest.get('baseline_existing_empty_schema') is not True:
            raise RuntimeError('baseline_requires_explicit_review')
        tables = sql("SELECT string_agg(tablename, ',' ORDER BY tablename) FROM pg_tables WHERE schemaname='public'")
        if tables != 'bookings,concerts,inquiries,seats,users':
            raise RuntimeError('unexpected_existing_schema')
        if sql('SELECT (SELECT count(*) FROM users)+(SELECT count(*) FROM concerts)+(SELECT count(*) FROM seats)+(SELECT count(*) FROM bookings)+(SELECT count(*) FROM inquiries)') != '0':
            raise RuntimeError('baseline_requires_empty_tables')
        fingerprint = hashlib.sha256(sql(SCHEMA_QUERY).encode()).hexdigest()
        if fingerprint != manifest.get('reviewed_schema_sha256'):
            raise RuntimeError('schema_changed_since_review')
    if not healthy():
        raise RuntimeError('original_application_unhealthy')
    if shutil.disk_usage(APP).free < 4 * 1024**3:
        raise RuntimeError('insufficient_disk')
    print(json.dumps({'preflight': 'PASS', 'source': source, 'baseline_required': baseline, 'apply': args.apply}), flush=True)
    if not args.apply:
        return
    password = registry_password()
    release = APP / 'releases' / (source[:12] + '-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    release.mkdir(parents=True, mode=0o700, exist_ok=False)
    save(release / 'manifest.json', manifest)
    save(release / 'previous.json', {'images': old_images, 'ids': old_ids, 'files': files, 'project': project})
    cfg = inspect('ticketing-postgres')
    env = dict(v.split('=', 1) for v in cfg['Config']['Env'] if '=' in v)
    with open(release / 'database.dump', 'xb') as output:
        result = subprocess.run(['docker', 'exec', 'ticketing-postgres', 'pg_dump', '-Fc',
                                 '-U', env['POSTGRES_USER'], '-d', env['POSTGRES_DB']],
                                stdout=output, stderr=subprocess.PIPE, timeout=120)
    if result.returncode or (release / 'database.dump').stat().st_size == 0:
        raise RuntimeError('database_backup_failed')
    with open(release / 'database.dump', 'rb') as dump:
        run(['docker', 'exec', '-i', 'ticketing-postgres', 'pg_restore', '--list'], 'database_backup_invalid', stdin=dump)
    database_id = cfg['Id']
    redis_id = inspect('ticketing-redis')['Id']
    compose = ['docker', 'compose', '--project-directory', str(APP), '-p', project, '--env-file', str(APP / '.env')]
    for path in files:
        compose.extend(['-f', path])
    override = release / 'compose.json'
    settings = {'SPRING_JPA_HIBERNATE_DDL_AUTO': 'validate', 'SPRING_SQL_INIT_MODE': 'never',
                'SPRING_FLYWAY_BASELINE_ON_MIGRATE': 'false',
                'SPRING_FLYWAY_BASELINE_VERSION': '2',
                'TICKETING_HTTP_HISTOGRAM_ENABLED': 'true',
                'TICKETING_MONITORING_SEAT_CONSISTENCY_ENABLED': 'true',
                'CORS_ALLOWED_ORIGINS': manifest['frontend_origin']}
    payload = {'services': {s: {'image': manifest['images'][s]} for s in SERVICES}}
    payload['services']['backend']['environment'] = settings
    save(override, payload)
    deploy = compose + ['-f', str(override)]
    rollback_override = release / 'rollback-compose.json'
    save(rollback_override, {'services': {s: {'image': old_images[s]} for s in SERVICES}})
    with tempfile.TemporaryDirectory(prefix='aws-ecr-') as docker_config:
        run(['docker', '--config', docker_config, 'login', '--username', 'AWS', '--password-stdin', REPOSITORY.split('/')[0]],
            'registry_login_failed', input=password)
        password = None
        for service in SERVICES:
            image = manifest['images'][service]
            run(['docker', '--config', docker_config, 'pull', image], 'image_pull_failed')
            metadata = inspect(image)
            if metadata['Config'].get('Labels', {}).get('org.opencontainers.image.revision') != source:
                raise RuntimeError('image_revision_mismatch')
    changed = False
    try:
        if baseline:
            initial = release / 'baseline.json'
            save(initial, {'services': {'backend': {'environment': {'SPRING_FLYWAY_BASELINE_ON_MIGRATE': 'true'}}}})
            changed = True
            run(deploy + ['-f', str(initial), 'up', '-d', '--no-deps', 'backend'], 'initial_backend_start_failed')
            wait_backend()
            if sql("SELECT count(*) FROM flyway_schema_history WHERE version='3' AND success") != '1':
                raise RuntimeError('migration_not_confirmed')
            if sql("SELECT count(*) FROM flyway_schema_history WHERE version='2' AND type='BASELINE' AND success") != '1':
                raise RuntimeError('baseline_version_not_confirmed')
            if sql("SELECT count(*) FROM flyway_schema_history WHERE version IN ('1','2') AND type='SQL'") != '0':
                raise RuntimeError('development_seed_not_skipped')
        changed = True
        run(deploy + ['up', '-d', '--no-deps', 'backend', 'frontend'], 'application_start_failed')
        wait_backend()
        wait_frontend()
        smoke(manifest['frontend_origin'], manifest['api_origin'])
        for service in SERVICES:
            if inspect(CONTAINERS[service])['Image'] != inspect(manifest['images'][service])['Id']:
                raise RuntimeError('runtime_image_mismatch')
        if inspect('ticketing-postgres')['Id'] != database_id or inspect('ticketing-redis')['Id'] != redis_id:
            raise RuntimeError('data_container_changed')
        result = {'status': 'PASS', 'source': source, 'images': manifest['images'], 'data_containers_preserved': True,
                  'baseline_reset_to_false': True, 'migration_version': sql('SELECT max(version) FROM flyway_schema_history WHERE success'),
                  'development_seed_skipped': sql("SELECT count(*) FROM flyway_schema_history WHERE version='2' AND type='SQL' AND success") == '0',
                  'business_rows_after': int(sql('SELECT (SELECT count(*) FROM users)+(SELECT count(*) FROM concerts)+(SELECT count(*) FROM seats)+(SELECT count(*) FROM bookings)+(SELECT count(*) FROM inquiries)'))}
        save(release / 'result.json', result)
        print(json.dumps(result), flush=True)
    except Exception:
        # Every forward failure, including ordinary command errors, gets the full rollback budget.
        cancel_deployment_deadline()
        if changed:
            run(compose + ['-f', str(rollback_override), 'up', '-d', '--no-deps', 'backend', 'frontend'], 'rollback_failed')
            wait_backend()
            wait_frontend()
            if any(inspect(CONTAINERS[s])['Image'] != old_ids[s] for s in SERVICES):
                raise RuntimeError('rollback_image_mismatch')
            print(json.dumps({'rollback': 'PASS', 'database_restore': 'NOT_ATTEMPTED'}), flush=True)
        raise


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        allowed = str(error) if type(error) is RuntimeError else type(error).__name__
        print(json.dumps({'status': 'FAIL', 'reason': allowed}), flush=True)
        raise SystemExit(1)
