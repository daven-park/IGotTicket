"""Apply a reviewed EC2 app release while preserving the host's data services."""
import argparse
import base64
import contextlib
import datetime
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
import ec2_release_policy as POLICY


APP = Path('/opt/virtual_room')
SERVICES = POLICY.SERVICES
CONTAINERS = {s: f'ticketing-{s}' for s in SERVICES}
REPOSITORY = POLICY.REGISTRY + '/' + POLICY.PROFILES['live']['repository']
DATA_CONTAINERS = ('ticketing-postgres', 'ticketing-redis')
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


def validate_dns(frontend, address=POLICY.PROFILES['live']['address']):
    if frontend == 'http://43.200.227.2:5173':
        return
    try:
        addresses = {answer[4][0] for answer in socket.getaddrinfo(urlsplit(frontend).hostname, 443,
                                                                 type=socket.SOCK_STREAM)}
    except OSError:
        raise RuntimeError('https_dns_lookup_failed') from None
    if addresses != {address}:
        raise RuntimeError('https_dns_not_current_app')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def metadata_instance():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    metadata = 'http://169.254.169.254'
    token_request = urllib.request.Request(metadata + '/latest/api/token', method='PUT',
                                          headers={'X-aws-ec2-metadata-token-ttl-seconds': '60'})
    with opener.open(token_request, timeout=3) as response:
        token = response.read(4096).decode('ascii')
    request = urllib.request.Request(metadata + '/latest/meta-data/instance-id',
                                     headers={'X-aws-ec2-metadata-token': token})
    with opener.open(request, timeout=3) as response:
        return response.read(64).decode('ascii')


def public_status(origin, path, address):
    hostname = urlsplit(origin).hostname
    connection = http.client.HTTPSConnection(hostname, timeout=10)
    try:
        with socket.create_connection((address, 443), timeout=10) as raw:
            connection.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=hostname)
            connection.request('GET', path)
            with connection.getresponse() as response:
                return response.status
    except (OSError, http.client.HTTPException):
        return 0
    finally:
        connection.close()


def public_health(origin, address=POLICY.PROFILES['live']['address']):
    validate_dns(origin, address)
    if any(public_status(origin, path, address) != 200 for path in ('/health', '/api/concerts')):
        raise RuntimeError('public_application_health_failed')


def remote_profile(manifest):
    target = manifest.get('target')
    if target not in ('live', 'test'):
        raise RuntimeError('unreviewed_remote_target')
    profile = POLICY.profile(target)
    origin = profile['origin']
    if (manifest.get('frontend_origin'), manifest.get('api_origin')) != (origin, origin):
        raise RuntimeError('unreviewed_application_origins')
    if metadata_instance() != profile['instance']:
        raise RuntimeError('unexpected_instance_id')
    validate_dns(origin, profile['address'])
    return profile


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


def registry_password(expected_role=POLICY.LIVE_HOST_ROLE):
    # The host already has boto3. Use its instance profile, never copied operator credentials.
    import boto3
    from botocore.config import Config
    from botocore.utils import InstanceMetadataFetcher

    credentials = InstanceMetadataFetcher(timeout=3, num_attempts=2,
                                          config={'ec2_metadata_v1_disabled': True}).retrieve_iam_role_credentials()
    if credentials.get('role_name') != expected_role or not credentials.get('token'):
        raise RuntimeError('unexpected_instance_role')
    client = boto3.client('ecr', region_name=POLICY.REGION,
                          aws_access_key_id=credentials['access_key'], aws_secret_access_key=credentials['secret_key'],
                          aws_session_token=credentials['token'],
                          config=Config(connect_timeout=3, read_timeout=10, retries={'max_attempts': 2}))
    return decode_registry_auth(client.get_authorization_token())


def status(url):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        with opener.open(url, timeout=5) as response:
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
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(request, timeout=10) as response:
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


def ci_manifest(payload):
    if payload.get('target') not in ('live', 'test'):
        raise RuntimeError('unreviewed_remote_target')
    origin = POLICY.profile(payload['target'])['origin']
    manifest = dict(payload, baseline_existing_empty_schema=False, frontend_origin=origin, api_origin=origin)
    if payload.get('mode') == 'replace':
        current = {service: inspect(CONTAINERS[service]) for service in SERVICES}
        manifest['previous_images'] = {s: row['Config']['Image'] for s, row in current.items()}
        manifest['previous_ids'] = {s: row['Image'] for s, row in current.items()}
        manifest['previous_container_ids'] = {s: row['Id'] for s, row in current.items()}
    return manifest


def app_containers_present():
    names = run(['docker', 'ps', '-a', '--filter', 'name=^/ticketing-(backend|frontend)$',
                 '--format', '{{.Names}}'], 'app_container_list_failed')
    return bool(names.strip())


def test_bootstrap(manifest, profile):
    if manifest.get('target') != 'test' or any(key in manifest for key in
            ('previous_images', 'previous_ids', 'previous_container_ids')):
        raise RuntimeError('first_install_requires_test_bootstrap')
    if app_containers_present():
        raise RuntimeError('first_install_app_already_present')
    compose_file = APP / 'compose.test.yml'
    if not compose_file.is_file() or compose_file.resolve() != compose_file:
        raise RuntimeError('unreviewed_test_compose_file')
    for name in DATA_CONTAINERS:
        container = inspect(name)
        labels = container['Config']['Labels']
        if (container.get('State', {}).get('Running') is not True
                or labels.get('com.docker.compose.project') != 'virtual_room'
                or labels.get('com.docker.compose.project.config_files') != str(compose_file)):
            raise RuntimeError('test_data_services_not_ready')
    if sql("""SELECT (SELECT count(*) FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace)
                    + (SELECT count(*) FROM pg_catalog.pg_proc WHERE pronamespace='public'::regnamespace)
                    + (SELECT count(*) FROM pg_catalog.pg_type WHERE typnamespace='public'::regnamespace)""") != '0':
        raise RuntimeError('first_install_schema_not_empty')
    if public_status(profile['origin'], '/health', profile['address']) not in (200, 404, 502, 503):
        raise RuntimeError('test_edge_not_ready')
    return 'virtual_room', [str(compose_file)]


def reviewed_replacement(manifest, ci):
    current = {s: inspect(CONTAINERS[s]) for s in SERVICES}
    old_images = {s: v['Config']['Image'] for s, v in current.items()}
    old_ids = {s: v['Image'] for s, v in current.items()}
    if (old_images != manifest['previous_images']
            or (ci and old_ids != manifest.get('previous_ids'))
            or ('previous_container_ids' in manifest and
                {s: v['Id'] for s, v in current.items()} != manifest['previous_container_ids'])):
        raise RuntimeError('deployment_changed_since_review')
    labels = current['backend']['Config']['Labels']
    project = labels['com.docker.compose.project']
    files = labels['com.docker.compose.project.config_files'].split(',')
    if project != 'virtual_room' or any(not Path(p).resolve().is_relative_to(APP) or not Path(p).is_file() for p in files):
        raise RuntimeError('unreviewed_compose_configuration')
    frontend_labels = current['frontend']['Config']['Labels']
    if (frontend_labels['com.docker.compose.project'] != project
            or frontend_labels['com.docker.compose.project.config_files'].split(',') != files):
        raise RuntimeError('inconsistent_compose_configuration')
    if manifest.get('target') == 'test':
        base = APP / 'compose.test.yml'
        if (files[0] != str(base) or base.resolve() != base
                or any(not re.fullmatch(r'releases/[0-9a-f]{12}-[0-9]{8}T[0-9]{6}Z/(?:rollback-)?compose\.json',
                                       Path(path).resolve().relative_to(APP).as_posix()) for path in files[1:])):
            raise RuntimeError('unreviewed_test_compose_file')
    return project, files, old_images, old_ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    manifest = json.loads(args.manifest.read_text())
    with open(APP / '.aws-release.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        release_app(manifest, args.apply)


def release_app(manifest, apply):
    source = manifest['source']
    if not re.fullmatch(POLICY.SHA, source):
        raise RuntimeError('invalid_source')
    ci = 'target' in manifest
    mode = manifest.get('mode')
    first = mode == 'first-install'
    profile = POLICY.PROFILES['live']
    if ci:
        if mode not in ('replace', 'first-install') or manifest.get('baseline_existing_empty_schema') is not False:
            raise RuntimeError('unreviewed_remote_release_mode')
        profile = remote_profile(manifest)
    else:
        if mode is not None:
            raise RuntimeError('unreviewed_remote_release_mode')
        validate_origins(manifest.get('frontend_origin', ''), manifest.get('api_origin', ''))
        validate_dns(manifest['frontend_origin'])
    repository = POLICY.REGISTRY + '/' + profile['repository']
    if set(manifest['images']) != set(SERVICES):
        raise RuntimeError('invalid_image')
    for service in SERVICES:
        if not re.fullmatch(re.escape(repository + service) + '@' + POLICY.DIGEST, manifest['images'][service]):
            raise RuntimeError('invalid_image')
    if first:
        project, files = test_bootstrap(manifest, profile)
        old_images, old_ids = {}, {}
    else:
        project, files, old_images, old_ids = reviewed_replacement(manifest, ci)
    baseline = not first and sql("SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tablename='flyway_schema_history'") == '0'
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
    if not first:
        if not healthy():
            raise RuntimeError('original_application_unhealthy')
        if ci:
            if manifest['target'] == 'live' and sql(
                    "SELECT count(*) FROM flyway_schema_history WHERE version='2' AND type='BASELINE' AND success") != '1':
                raise RuntimeError('unreviewed_existing_migration_history')
            public_health(profile['origin'], profile['address'])
    if shutil.disk_usage(APP).free < 4 * 1024**3:
        raise RuntimeError('insufficient_disk')
    print(json.dumps({'preflight': 'PASS', 'source': source, 'baseline_required': baseline, 'apply': apply}), flush=True)
    if not apply:
        return
    password = registry_password(profile['host_role'])
    release = APP / 'releases' / (source[:12] + '-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    release.mkdir(parents=True, mode=0o700, exist_ok=False)
    save(release / 'manifest.json', manifest)
    if not first:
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
    reviewed_compose = compose[:]
    for path in files:
        reviewed_compose.extend(['-f', path])
    if manifest.get('target') == 'test':
        compose.extend(['-f', files[0]])
    else:
        compose = reviewed_compose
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
    if not first:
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
        run(deploy + ['up', '-d', '--no-deps', '--pull', 'never', 'backend', 'frontend'], 'application_start_failed')
        wait_backend()
        wait_frontend()
        smoke(manifest['frontend_origin'], manifest['api_origin'])
        for service in SERVICES:
            if inspect(CONTAINERS[service])['Image'] != inspect(manifest['images'][service])['Id']:
                raise RuntimeError('runtime_image_mismatch')
        if inspect('ticketing-postgres')['Id'] != database_id or inspect('ticketing-redis')['Id'] != redis_id:
            raise RuntimeError('data_container_changed')
        if ci:
            public_health(profile['origin'], profile['address'])
        seed_skipped = sql("SELECT count(*) FROM flyway_schema_history WHERE version='2' AND type='SQL' AND success") == '0'
        if first and (seed_skipped or sql("SELECT count(*) FROM flyway_schema_history WHERE version IN ('1','2') AND type='SQL' AND success") != '2'):
            raise RuntimeError('initial_migration_not_confirmed')
        if ci and manifest['target'] == 'live' and not seed_skipped:
            raise RuntimeError('development_seed_not_skipped')
        result = {'status': 'PASS', 'source': source, 'images': manifest['images'], 'data_containers_preserved': True,
                  'baseline_reset_to_false': True, 'migration_version': sql('SELECT version FROM flyway_schema_history WHERE success AND version IS NOT NULL ORDER BY installed_rank DESC LIMIT 1'),
                  'development_seed_skipped': seed_skipped,
                  'business_rows_after': int(sql('SELECT (SELECT count(*) FROM users)+(SELECT count(*) FROM concerts)+(SELECT count(*) FROM seats)+(SELECT count(*) FROM bookings)+(SELECT count(*) FROM inquiries)'))}
        if ci:
            result.update(target=manifest['target'], mode=mode, public_health_verified=True)
        save(release / 'result.json', result)
        print(json.dumps(result), flush=True)
    except Exception:
        # Every forward failure, including ordinary command errors, gets the full rollback budget.
        cancel_deployment_deadline()
        if changed and first:
            run(deploy + ['rm', '-s', '-f', 'backend', 'frontend'], 'first_install_cleanup_failed')
            if (app_containers_present() or inspect('ticketing-postgres')['Id'] != database_id
                    or inspect('ticketing-redis')['Id'] != redis_id):
                raise RuntimeError('first_install_cleanup_unconfirmed')
            print(json.dumps({'recovery': 'app-cleanup', 'database_restore': 'NOT_ATTEMPTED'}), flush=True)
        elif changed:
            run(reviewed_compose + ['-f', str(rollback_override), 'up', '-d', '--no-deps', '--pull', 'never',
                           'backend', 'frontend'], 'rollback_failed')
            wait_backend()
            wait_frontend()
            if any(inspect(CONTAINERS[s])['Image'] != old_ids[s] for s in SERVICES):
                raise RuntimeError('rollback_image_mismatch')
            if inspect('ticketing-postgres')['Id'] != database_id or inspect('ticketing-redis')['Id'] != redis_id:
                raise RuntimeError('rollback_data_container_changed')
            if ci:
                public_health(profile['origin'], profile['address'])
            print(json.dumps({'rollback': 'PASS', 'recovery': 'rollback', 'database_restore': 'NOT_ATTEMPTED'}), flush=True)
        raise


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        allowed = str(error) if type(error) is RuntimeError else type(error).__name__
        print(json.dumps({'status': 'FAIL', 'reason': allowed}), flush=True)
        raise SystemExit(1)
