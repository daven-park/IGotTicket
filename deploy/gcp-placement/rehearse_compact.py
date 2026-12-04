"""Exercise generated data services with synthetic credentials on the disposable hosted runner."""
import copy
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time

from render import bundle


def command(*args, env=None):
    return subprocess.run(args, env={**os.environ, **(env or {})}, capture_output=True,
                          text=True, timeout=180)


def require(result, classification):
    if result.returncode:
        raise RuntimeError(classification)
    return result.stdout.strip()


def wait_for(probe):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if probe():
            return
        time.sleep(1)
    raise RuntimeError('data_readiness_timeout')


def rehearse(directory):
    services = copy.deepcopy(bundle('refs/heads/develop', 'core', False)['compose']['services'])
    passwords = {role: secrets.token_hex(20) + "'\\probe" for role in
                 ('postgres', 'core_writer', 'catalog_writer', 'game_writer')}
    redis_password = secrets.token_hex(24)
    postgres_env = directory / 'postgres.env'
    values = dict(zip(('POSTGRES_PASSWORD', 'CORE_DB_PASSWORD', 'CATALOG_DB_PASSWORD', 'GAME_DB_PASSWORD'),
                      passwords.values()))
    postgres_env.write_text(''.join(key + '=' + json.dumps(value) + '\n' for key, value in values.items()))
    (directory / 'redis.env').write_text('REDISCLI_AUTH=' + redis_password + '\n')
    (directory / 'redis.conf').write_text('requirepass ' + redis_password + '\n')
    config = {'name': 'compact-' + secrets.token_hex(5), 'services': {},
              'volumes': {'postgres_data': {}, 'redis_data': {}}}
    for name, tag in (('postgres', 'postgres:16'), ('redis', 'redis:7')):
        require(command('docker', 'pull', '--quiet', tag), 'fixture_image_pull_failed')
        # Freeze the public fixture to the immutable digest downloaded by this run.
        digest = require(command('docker', 'image', 'inspect', tag, '--format', '{{index .RepoDigests 0}}'),
                         'fixture_digest_missing')
        service = services[name]
        service['image'] = digest
        service['env_file'] = [str(directory / (name + '.env'))]
        if name == 'postgres':
            service['volumes'][1] = str(Path(__file__).with_name('postgres-init.sh')) + ':/' + 'docker-entrypoint-initdb.d/10-databases.sh:ro'
        else:
            service['volumes'][1] = str(directory / 'redis.conf') + ':/usr/local/etc/redis/redis.conf:ro'
        config['services'][name] = service
    compose_file = directory / 'compose.json'
    compose_file.write_text(json.dumps(config))
    compose = ['docker', 'compose', '-f', str(compose_file)]

    def container(name):
        return require(command(*compose, 'ps', '-q', name), 'fixture_container_missing')

    def query(role, database, statement, password=None):
        return command('docker', 'exec', '-e', 'PGPASSWORD', container('postgres'),
                       'psql', '-X', '-h', 'postgres', '-U', role, '-d', database,
                       '-v', 'ON_ERROR_STOP=1', '-At', '-c', statement,
                       env={'PGPASSWORD': password or passwords[role]})

    def ready():
        return command('docker', 'exec', container('postgres'), 'pg_isready',
                       '-h', '127.0.0.1', '-U', 'postgres').returncode == 0

    try:
        require(command(*compose, 'up', '-d'), 'fixture_start_failed')
        wait_for(ready)
        roles = {'core_writer': 'ticketing', 'catalog_writer': 'external_concert_catalog',
                 'game_writer': 'practice'}
        for role, database in roles.items():
            require(query(role, database, 'CREATE TABLE probe (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY)'),
                    'own_schema_write_denied')
            inserted = require(query(role, database, 'INSERT INTO probe DEFAULT VALUES RETURNING id'), 'insert_failed')
            if inserted.splitlines()[0] != '1':
                raise RuntimeError('generated_id_mismatch')
            if query(role, database, 'SELECT 1', password=secrets.token_hex(16)).returncode == 0:
                raise RuntimeError('invalid_password_accepted')
            for other in (*roles.values(), 'postgres'):
                if other != database and query(role, other, 'SELECT 1').returncode == 0:
                    raise RuntimeError('cross_database_access_allowed')
        redis = container('redis')
        wait_for(lambda: command('docker', 'exec', redis, 'redis-cli', 'ping').stdout.strip() == 'PONG')
        denied = command('docker', 'exec', '-e', 'REDISCLI_AUTH=', redis, 'redis-cli', 'ping')
        if denied.stdout.strip() == 'PONG':
            raise RuntimeError('redis_anonymous_access_allowed')
        require(command('docker', 'exec', redis, 'redis-cli', 'set', 'compact-probe', 'synthetic'), 'redis_write_failed')
        require(command(*compose, 'restart', 'postgres', 'redis'), 'fixture_restart_failed')
        wait_for(ready)
        wait_for(lambda: command('docker', 'exec', redis, 'redis-cli', 'ping').stdout.strip() == 'PONG')
        for role, database in roles.items():
            if require(query(role, database, 'SELECT count(*) FROM probe'), 'restored_read_failed') != '1':
                raise RuntimeError('postgres_persistence_failed')
        if require(command('docker', 'exec', redis, 'redis-cli', 'get', 'compact-probe'), 'redis_read_failed') != 'synthetic':
            raise RuntimeError('redis_persistence_failed')
        print('COST-04 passed: three database owners, password rejection, cross-database denial, Redis authentication and restart persistence.')
    finally:
        require(command(*compose, 'down', '-v', '--remove-orphans'), 'fixture_cleanup_failed')


if __name__ == '__main__':
    try:
        if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('PLACEMENT_DISPOSABLE_RUNNER') != 'github-hosted':
            raise RuntimeError('hosted_runner_required')
        with tempfile.TemporaryDirectory(prefix='compact-placement-', dir=os.environ['RUNNER_TEMP']) as temporary:
            rehearse(Path(temporary))
    except Exception as error:
        print(json.dumps({'passed': False, 'classification': str(error) if type(error) is RuntimeError else type(error).__name__}))
        raise SystemExit(1)
