"""Run as root on the exact test VM. Secret contents and command output are never logged."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import tempfile
import urllib.error
import urllib.request

PROJECT = 'igotticket-516502'
ROLES = ('core', 'catalog', 'game', 'postgres', 'redis')
ROOT = Path('/etc/virtual-room/test')
ENV_KEYS = {
    'core': {'DB_PASSWORD', 'REDIS_PASSWORD', 'JWT_SECRET', 'PRACTICE_BRIDGE_SECRET', 'SERVER_SSL_KEY_STORE_PASSWORD'},
    'catalog': {'CATALOG_DB_PASSWORD', 'SERVER_SSL_KEY_STORE_PASSWORD'},
    'game': {'PRACTICE_DB_PASSWORD', 'PRACTICE_BRIDGE_SECRET', 'SERVER_SSL_KEY_STORE_PASSWORD'},
    'postgres': {'POSTGRES_PASSWORD', 'CORE_DB_PASSWORD', 'CATALOG_DB_PASSWORD', 'GAME_DB_PASSWORD'},
    'redis': {'REDISCLI_AUTH'},
}
FILE_KEYS = {'core': {'store.p12', 'ca.pem'}, 'catalog': {'store.p12'},
             'game': {'store.p12', 'trust.jks'}, 'postgres': set(), 'redis': set()}


def validate_target(host, project, identity):
    if (host, project, identity) != ('vr-test-app', PROJECT, f'vr-test-app@{PROJECT}.iam.gserviceaccount.com'):
        raise ValueError('wrong_test_runtime_target')


def secret_resource(role):
    if role not in ROLES:
        raise ValueError('unknown_test_role')
    return f'projects/{PROJECT}/secrets/vr-test-{role}-runtime'


def require_empty(existing):
    if len(existing) != len(ROLES) or any(existing):
        raise ValueError('existing_runtime_requires_explicit_recovery')


def validate_bundle(role, bundle):
    secret_resource(role)
    if (set(bundle) != {'env', 'files'} or set(bundle['env']) != ENV_KEYS[role]
            or set(bundle['files']) != FILE_KEYS[role]):
        raise ValueError('invalid_runtime_bundle_keys')
    if any(not isinstance(v, str) or not re.fullmatch('[a-f0-9]{32,256}', v)
           for v in bundle['env'].values()):
        raise ValueError('invalid_runtime_env_value')
    for value in bundle['files'].values():
        if not isinstance(value, str) or len(value) > 1024 * 1024:
            raise ValueError('invalid_runtime_file')
        base64.b64decode(value, validate=True)


def metadata(path):
    req = urllib.request.Request('http://metadata.google.internal/computeMetadata/v1/' + path,
                                 headers={'Metadata-Flavor': 'Google'})
    with urllib.request.urlopen(req, timeout=10) as response:
        return response.read().decode()


def api(token, path, data=None, *, missing=False):
    payload = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request('https://secretmanager.googleapis.com/v1/' + path, data=payload,
                                 headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if missing and error.code == 404:
            return None
        raise RuntimeError('secret_api_status_' + str(error.code)) from None


def read_bundle(token, role, version, *, missing=False):
    value = api(token, secret_resource(role) + f'/versions/{version}:access', missing=missing)
    if value is None:
        return None
    bundle = json.loads(base64.b64decode(value['payload']['data'], validate=True))
    validate_bundle(role, bundle)
    return value['name'].rsplit('/', 1)[1], bundle


def command(*args, env=None):
    result = subprocess.run(args, capture_output=True, timeout=120, env={**os.environ, **(env or {})})
    if result.returncode:
        raise RuntimeError('runtime_command_failed_' + args[0])


def generate_bundles():
    passwords = {role: secrets.token_hex(32) for role in ROLES}
    storepass = {role: secrets.token_hex(24) for role in ('core', 'catalog', 'game')}
    bridge = secrets.token_hex(32)
    bundles = {role: {'env': {}, 'files': {}} for role in ROLES}
    bundles['core']['env'] = {'DB_PASSWORD': passwords['core'], 'REDIS_PASSWORD': passwords['redis'],
        'JWT_SECRET': secrets.token_hex(48), 'PRACTICE_BRIDGE_SECRET': bridge,
        'SERVER_SSL_KEY_STORE_PASSWORD': storepass['core']}
    bundles['catalog']['env'] = {'CATALOG_DB_PASSWORD': passwords['catalog'],
                               'SERVER_SSL_KEY_STORE_PASSWORD': storepass['catalog']}
    bundles['game']['env'] = {'PRACTICE_DB_PASSWORD': passwords['game'], 'PRACTICE_BRIDGE_SECRET': bridge,
                            'SERVER_SSL_KEY_STORE_PASSWORD': storepass['game']}
    bundles['postgres']['env'] = {'POSTGRES_PASSWORD': passwords['postgres'],
        'CORE_DB_PASSWORD': passwords['core'], 'CATALOG_DB_PASSWORD': passwords['catalog'],
        'GAME_DB_PASSWORD': passwords['game']}
    bundles['redis']['env'] = {'REDISCLI_AUTH': passwords['redis']}
    with tempfile.TemporaryDirectory(prefix='vr-test-tls-') as directory:
        temp = Path(directory)
        ca, key = str(temp / 'ca.pem'), str(temp / 'ca.key')
        command('openssl', 'req', '-x509', '-nodes', '-newkey', 'rsa:2048', '-days', '365',
                '-subj', '/CN=VR Test Private CA', '-keyout', key, '-out', ca)
        for role in ('core', 'catalog', 'game'):
            leaf, csr, private, store = [str(temp / (role + suffix)) for suffix in ('.pem', '.csr', '.key', '.p12')]
            name = role + '.test.vr.internal'
            command('openssl', 'req', '-nodes', '-newkey', 'rsa:2048', '-subj', '/CN=' + name,
                    '-addext', 'subjectAltName=DNS:' + name, '-keyout', private, '-out', csr)
            command('openssl', 'x509', '-req', '-in', csr, '-CA', ca, '-CAkey', key,
                    '-set_serial', str(secrets.randbits(120) + 1), '-days', '365',
                    '-copy_extensions', 'copy', '-out', leaf)
            command('openssl', 'pkcs12', '-export', '-in', leaf, '-inkey', private, '-certfile', ca,
                    '-out', store, '-passout', 'env:TLS_STORE_PASSWORD',
                    env={'TLS_STORE_PASSWORD': storepass[role]})
            bundles[role]['files']['store.p12'] = base64.b64encode(Path(store).read_bytes()).decode()
        trust = str(temp / 'trust.jks')
        command('keytool', '-importcert', '-noprompt', '-alias', 'vr-test-ca', '-file', ca,
                '-keystore', trust, '-storetype', 'JKS', '-storepass:env', 'TLS_STORE_PASSWORD',
                env={'TLS_STORE_PASSWORD': storepass['game']})
        bundles['game']['files']['trust.jks'] = base64.b64encode(Path(trust).read_bytes()).decode()
        bundles['core']['files']['ca.pem'] = base64.b64encode(Path(ca).read_bytes()).decode()
    for role, value in bundles.items():
        validate_bundle(role, value)
    return bundles


def bootstrap(token):
    # A private journal makes a partially completed first bootstrap resumable without rotation.
    pending = ROOT / '.runtime-bootstrap.json'
    if pending.is_symlink():
        raise ValueError('invalid_bootstrap_journal')
    existing = {role: read_bundle(token, role, 'latest', missing=True) for role in ROLES}
    if pending.exists():
        bundles = json.loads(pending.read_text())
        if set(bundles) != set(ROLES):
            raise ValueError('invalid_bootstrap_journal')
        for role, value in bundles.items():
            validate_bundle(role, value)
    else:
        require_empty([value is not None for value in existing.values()])
        bundles = generate_bundles()
        with pending.open('x') as output:
            json.dump(bundles, output)
            output.flush()
            os.fsync(output.fileno())
        pending.chmod(0o600)
    versions = {}
    for role in ROLES:
        if existing[role] is not None:
            version, saved = existing[role]
            if saved != bundles[role]:
                raise ValueError('existing_runtime_bundle_mismatch')
        else:
            encoded = base64.b64encode(json.dumps(bundles[role]).encode()).decode()
            result = api(token, secret_resource(role) + ':addVersion', {'payload': {'data': encoded}})
            version = result['name'].rsplit('/', 1)[1]
        versions[role] = version
    pending.unlink()
    return versions


def write_file(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise ValueError('invalid_runtime_file_target')
    path.write_bytes(data)
    path.chmod(mode)


def pinned_versions(value):
    versions = {role: value for role in ROLES} if isinstance(value, str) else value
    if (not isinstance(versions, dict) or set(versions) != set(ROLES)
            or any(not isinstance(v, str) or not re.fullmatch('[1-9][0-9]*', v)
                   for v in versions.values())):
        raise ValueError('explicit_role_secret_versions_required')
    return versions


def materialize(token, version):
    versions = pinned_versions(version)
    values = {role: read_bundle(token, role, versions[role])[1] for role in ROLES}
    for role, bundle in values.items():
        directory = ROOT / (role if role in ('core', 'catalog', 'game') else 'data')
        filename = 'runtime.env' if role in ('core', 'catalog', 'game') else role + '.env'
        content = ''.join(key + '=' + value + '\n' for key, value in sorted(bundle['env'].items()))
        write_file(directory / filename, content.encode(), 0o600)
        for name, data in bundle['files'].items():
            target = directory / ('edge-tls/ca.pem' if name == 'ca.pem' else name)
            write_file(target, base64.b64decode(data, validate=True), 0o444)
    password = values['redis']['env']['REDISCLI_AUTH']
    # The host directory is root-only; the bind-mounted file must be readable after gosu redis.
    write_file(ROOT / 'data/redis.conf', ('bind 0.0.0.0\nprotected-mode yes\nrequirepass ' + password + '\n').encode(), 0o444)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['bootstrap', 'materialize'])
    parser.add_argument('--approved', action='store_true', required=True)
    pins = parser.add_mutually_exclusive_group()
    pins.add_argument('--version')
    pins.add_argument('--versions-file', type=Path, help='Release manifest containing secret_versions')
    args = parser.parse_args()
    try:
        if os.geteuid() != 0:
            raise ValueError('root_required')
        versions = None
        if args.action == 'materialize':
            versions = pinned_versions(json.loads(args.versions_file.read_text())['secret_versions']
                                       if args.versions_file else args.version)
        os.umask(0o077)
        validate_target(socket.gethostname().split('.')[0], metadata('project/project-id'),
                        metadata('instance/service-accounts/default/email'))
        ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
        token = json.loads(metadata('instance/service-accounts/default/token'))['access_token']
        versions = bootstrap(token) if args.action == 'bootstrap' else None
        if args.action == 'materialize':
            materialize(token, versions)
        print(json.dumps({'runtime_action': args.action, 'status': 'success', 'versions': versions}))
    except Exception as error:
        print(json.dumps({'runtime_action': args.action, 'status': 'failed', 'classification': type(error).__name__}))
        raise SystemExit(1)
