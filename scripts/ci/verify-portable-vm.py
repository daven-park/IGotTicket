"""Verify the merged Compose and Caddy contracts using synthetic values only."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
FILES = (
    ROOT / 'docker-compose.deploy.yml',
    ROOT / 'deploy/vm/compose.portable.yml',
)
CADDYFILE = ROOT / 'deploy/vm/Caddyfile'


def run(args, env=None, *, expected_failure=False):
    result = subprocess.run(args, capture_output=True, text=True, env=env, timeout=120, cwd=ROOT)
    if (result.returncode != 0) != expected_failure:
        raise AssertionError('Unexpected command result: ' + ' '.join(args[:3]))
    return result.stdout


def verify_compose(env):
    assert FILES[1].is_file(), 'PORTABLE-VM-01: override missing'
    assert CADDYFILE.is_file(), 'PORTABLE-VM-02: Caddyfile missing'
    with tempfile.TemporaryDirectory() as folder:
        env_file = Path(folder) / 'empty.env'
        env_file.touch()
        args = ['docker', 'compose', '--env-file', str(env_file), '-f', str(FILES[0]), '-f', str(FILES[1])]
        bindings = {}
        for name in ('test', 'production'):
            rendered = json.loads(run([*args, '-p', f'virtual-room-{name}', 'config', '--format', 'json'], env))
            bindings[name] = {volume['name'] for volume in rendered['volumes'].values()}
            services = rendered['services']
            assert set(services) == {'postgres', 'redis', 'backend', 'frontend', 'caddy'}
            for service in ('postgres', 'redis', 'backend', 'frontend'):
                assert not services[service].get('ports'), f'PORTABLE-VM-01: public port on {service}'
            assert {(int(port['published']), port['target'], port['protocol']) for port in services['caddy']['ports']} == {
                (80, 80, 'tcp'), (443, 443, 'tcp'),
            }
            assert {v['target'] for v in services['caddy']['volumes']} == {'/etc/caddy/Caddyfile', '/data', '/config'}
            runtime = services['backend']['environment']
            assert runtime['DB_HOST'] == 'postgres' and runtime['REDIS_HOST'] == 'redis'
            assert {key: runtime[key] for key in (
                'SPRING_PROFILES_ACTIVE', 'SPRING_JPA_HIBERNATE_DDL_AUTO', 'SPRING_SQL_INIT_MODE',
                'SPRING_FLYWAY_ENABLED', 'SPRING_FLYWAY_BASELINE_ON_MIGRATE', 'CONCERT_AGGREGATOR_ENABLED',
                'CORS_ALLOWED_ORIGINS',
            )} == {
                'SPRING_PROFILES_ACTIVE': 'production', 'SPRING_JPA_HIBERNATE_DDL_AUTO': 'validate',
                'SPRING_SQL_INIT_MODE': 'never', 'SPRING_FLYWAY_ENABLED': 'true',
                'SPRING_FLYWAY_BASELINE_ON_MIGRATE': 'false', 'CONCERT_AGGREGATOR_ENABLED': 'false',
                'CORS_ALLOWED_ORIGINS': f'https://{env["PORTABLE_HTTPS_HOST"]}',
            }
        assert not bindings['test'] & bindings['production'], 'PORTABLE-VM-01: shared volumes'
        for key in ('BACKEND_IMAGE', 'FRONTEND_IMAGE', 'PORTABLE_CADDY_IMAGE', 'PORTABLE_HTTPS_HOST',
                    'POSTGRES_PASSWORD', 'REDIS_PASSWORD', 'JWT_SECRET'):
            run([*args, '-p', 'virtual-room-test', 'config', '--quiet'],
                {k: v for k, v in env.items() if k != key}, expected_failure=True)


def dictionaries(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from dictionaries(child)
    elif isinstance(value, list):
        for child in value:
            yield from dictionaries(child)


def verify_caddy(env):
    adapted = json.loads(run([
        'docker', 'run', '--rm', '--network', 'none', '-v', f'{CADDYFILE}:/etc/caddy/Caddyfile:ro',
        '-e', 'PORTABLE_HTTPS_HOST', env['PORTABLE_CADDY_IMAGE'],
        'caddy', 'adapt', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile',
    ], env))
    routes = list(dictionaries(adapted['apps']['http']['servers']))
    assert any(env['PORTABLE_HTTPS_HOST'] in node.get('host', []) for node in routes)
    for paths, expected_handler in (
        ({'/api', '/api/*'}, {'handler': 'reverse_proxy', 'upstreams': [{'dial': 'backend:8080'}]}),
        ({'/actuator', '/actuator/*', '/metrics', '/metrics/*'}, {'handler': 'static_response', 'status_code': 404}),
    ):
        route = next(node for node in routes if any(set(match.get('path', [])) == paths for match in node.get('match', [])))
        assert any(all(node.get(k) == v for k, v in expected_handler.items()) for node in dictionaries(route['handle']))
    assert any(node.get('upstreams') == [{'dial': 'frontend:80'}] for node in routes)


if __name__ == '__main__':
    caddy_image = json.loads((ROOT / 'deploy/aws-demo/image.json').read_text(encoding='utf-8'))['caddy_image']
    variables = dict(os.environ, PORTABLE_CADDY_IMAGE=caddy_image, PORTABLE_HTTPS_HOST='app.example.invalid',
                     BACKEND_IMAGE='backend:fixture', FRONTEND_IMAGE='frontend:fixture',
                     POSTGRES_PASSWORD=secrets.token_hex(32), REDIS_PASSWORD=secrets.token_hex(32),
                     JWT_SECRET=secrets.token_hex(32))
    verify_compose(variables)
    verify_caddy(variables)
    print('PORTABLE-VM-01/02 Compose and Caddy contracts passed')
