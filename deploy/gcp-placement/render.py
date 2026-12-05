"""Print one offline placement bundle. No credentials, subprocesses or network."""
import argparse
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]
ENVIRONMENTS = {"refs/heads/develop": ("test", 20), "refs/heads/main": ("production", 30)}
HOSTS = {"core": 10, "catalog": 11, "game": 12}


def service_bundle(ref, role, split):
    env, subnet = ENVIRONMENTS[ref]
    host = f"vr-{env}-{role}"
    base = f"/etc/virtual-room/{env}/{role}"
    domain = f"{env}.vr.internal"
    ip = f"10.{subnet}.0.{HOSTS[role]}"
    registry = f"asia-northeast3-docker.pkg.dev/igotticket-516502/vr-{env}"

    def image(name):
        return f"{registry}/{name}@sha256:${{{name.upper()}_SHA256:?release digest required}}"

    settings = {
        "SERVER_SSL_ENABLED": "true", "SERVER_SSL_KEY_STORE": "file:/tls/store.p12",
        "SERVER_SSL_KEY_STORE_TYPE": "PKCS12", "SERVER_PORT": "8080",
        "CORS_ALLOWED_ORIGINS": "https://${PUBLIC_HOST:?approved origin required}",
    }
    mounts = [base + "/store.p12:/tls/store.p12:ro"]
    if role == "game":
        settings.update(PRACTICE_CORE_ORIGIN=f"https://core.{domain}:8080",
                        JAVA_TOOL_OPTIONS="-Djavax.net.ssl.trustStore=/tls/trust.jks -Djavax.net.ssl.trustStoreType=JKS")
        mounts.append(base + "/trust.jks:/tls/trust.jks:ro")
    if role == "core":
        settings.update(PRACTICE_BRIDGE_ENABLED="true", CONCERT_AGGREGATOR_ENABLED="false",
                        SPRING_PROFILES_ACTIVE="production", SPRING_SQL_INIT_MODE="never",
                        SPRING_JPA_HIBERNATE_DDL_AUTO="validate", SPRING_FLYWAY_BASELINE_ON_MIGRATE="false")
    services = {role: {
        "image": image(role), "restart": "unless-stopped", "env_file": [base + "/runtime.env"],
        "environment": settings, "volumes": mounts, "ports": [f"{ip}:8080:8080"],
    }}
    result = {"host": host, "root": f"infra/gcp-placement/{env}",
              "runtime_identity": f"{host}@igotticket-516502.iam.gserviceaccount.com",
              "secret_resource": f"projects/igotticket-516502/secrets/{host}-runtime",
              "compose": {"name": host, "services": services}}
    if role == "core":
        pin = json.loads((ROOT / "deploy/aws-demo/image.json").read_text())["caddy_image"]
        render_edge = runpy.run_path(str(ROOT / "scripts/aws/demo/edge-config.py"))["configuration"]
        edge = render_edge("placeholder.invalid", pin, split_services=split)["caddyfile"]
        edge = edge.replace("placeholder.invalid {", "{$PUBLIC_HOST} {\n    tls /tls/public.crt /tls/public.key")
        if not split:
            edge = edge.replace("@private path ", "@private path /internal/practice /internal/practice/* ")
            edge = edge.replace("reverse_proxy ticketing-backend:", "reverse_proxy https://ticketing-backend:")
        edge = edge.replace("ticketing-backend:", f"core.{domain}:")
        edge = edge.replace("reverse_proxy external-concert-catalog:", f"reverse_proxy https://catalog.{domain}:")
        edge = edge.replace("reverse_proxy practice-game:", f"reverse_proxy https://game.{domain}:")
        result["caddyfile"] = edge.replace("ticketing-frontend:80", "frontend:80")
        services["core"]["networks"] = {"default": {"aliases": [f"core.{domain}"]}}
        services["frontend"] = {"image": image("frontend"), "restart": "unless-stopped"}
        services["edge"] = {
            "image": f"{registry}/{pin}", "restart": "unless-stopped", "ports": [f"{ip}:443:443"],
            "environment": {"PUBLIC_HOST": "${PUBLIC_HOST:?approved origin required}", "SSL_CERT_FILE": "/tls/ca.pem"},
            "volumes": [base + "/Caddyfile:/etc/caddy/Caddyfile:ro", base + "/edge-tls:/tls:ro"],
        }
    return result


def bundle(ref, role, split, *, automatic_https=False):
    if automatic_https and ref != 'refs/heads/develop':
        raise ValueError('automatic_https_requires_compact_test')
    if ref != 'refs/heads/develop':
        return service_bundle(ref, role, split)
    if role != 'core':
        raise ValueError('compact_test_requires_core_entrypoint')

    result = service_bundle(ref, 'core', split)
    services = result['compose']['services']
    for peer in ('catalog', 'game'):
        services[peer] = service_bundle(ref, peer, split)['compose']['services'][peer]
    base = '/etc/virtual-room/test'
    registry = 'asia-northeast3-docker.pkg.dev/igotticket-516502/vr-test'
    memory = {'core': 1536, 'catalog': 768, 'game': 768, 'frontend': 128,
              'edge': 128, 'postgres': 1024, 'redis': 256}
    for name, heap in (('core', 1024), ('catalog', 512), ('game', 512)):
        app = services[name]
        del app['ports']
        app['networks'] = {'default': {'aliases': [f'{name}.test.vr.internal']}}
        settings = app['environment']
        settings['JAVA_TOOL_OPTIONS'] = (
            settings.get('JAVA_TOOL_OPTIONS', '') + f' -Xms128m -Xmx{heap}m'
        ).strip()
        app['depends_on'] = {'postgres': {'condition': 'service_healthy'}}
    services['core']['environment'].update(DB_HOST='postgres', DB_PORT='5432', DB_USERNAME='core_writer',
                                         REDIS_HOST='redis', REDIS_PORT='6379')
    services['core']['depends_on']['redis'] = {'condition': 'service_healthy'}
    services['catalog']['environment'].update(CATALOG_DB_HOST='postgres', CATALOG_DB_PORT='5432',
                                            CATALOG_DB_USERNAME='catalog_writer')
    services['game']['environment'].update(PRACTICE_DB_URL='jdbc:postgresql://postgres/practice',
                                         PRACTICE_DB_USER='game_writer')
    services['edge']['ports'] = ['443:443']
    services['postgres'] = {
        'image': registry + '/postgres@sha256:${POSTGRES_SHA256:?release digest required}',
        'restart': 'unless-stopped', 'env_file': [base + '/data/postgres.env'],
        'environment': {'POSTGRES_USER': 'postgres', 'POSTGRES_DB': 'postgres'},
        'command': ['postgres', '-c', 'shared_buffers=128MB', '-c', 'max_connections=80', '-c', 'work_mem=4MB'],
        'volumes': ['postgres_data:/var/lib/postgresql/data',
                    base + '/data/postgres-init.sh:/docker-entrypoint-initdb.d/10-databases.sh:ro'],
        'healthcheck': {'test': ['CMD', 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres', '-d', 'postgres'],
                        'interval': '5s', 'timeout': '3s', 'retries': 20},
    }
    services['redis'] = {
        'image': registry + '/redis@sha256:${REDIS_SHA256:?release digest required}',
        'restart': 'unless-stopped', 'env_file': [base + '/data/redis.env'],
        'command': ['redis-server', '/usr/local/etc/redis/redis.conf', '--appendonly', 'yes',
                    '--maxmemory', '128mb', '--maxmemory-policy', 'noeviction'],
        'volumes': ['redis_data:/data', base + '/data/redis.conf:/usr/local/etc/redis/redis.conf:ro'],
        'healthcheck': {'test': ['CMD-SHELL', 'test "$(redis-cli --no-auth-warning ping)" = PONG'],
                        'interval': '5s', 'timeout': '3s', 'retries': 20},
    }
    for name, app in services.items():
        app['mem_limit'] = str(memory[name]) + 'm'
    result['host'] = 'vr-test-app'
    result['runtime_identity'] = 'vr-test-app@igotticket-516502.iam.gserviceaccount.com'
    result['secret_resources'] = {
        name: f'projects/igotticket-516502/secrets/vr-test-{name}-runtime'
        for name in ('core', 'catalog', 'game', 'postgres', 'redis')
    }
    result['compose']['name'] = 'vr-test-app'
    result['compose']['volumes'] = {'postgres_data': {}, 'redis_data': {}}
    if automatic_https:
        result['caddyfile'] = result['caddyfile'].replace(
            '    admin off', '    admin off\n    auto_https disable_redirects'
        ).replace('    tls /tls/public.crt /tls/public.key',
                  '    tls {\n        issuer acme {\n            disable_http_challenge\n        }\n    }')
        services['edge']['volumes'] += ['caddy_data:/data', 'caddy_config:/config']
        result['compose']['volumes'].update(caddy_data={}, caddy_config={})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ref", choices=ENVIRONMENTS)
    parser.add_argument("role", choices=HOSTS)
    parser.add_argument("--split", action="store_true", help="Select the fenced standalone writer routes")
    parser.add_argument("--automatic-https", action="store_true", help="Compact test TLS-ALPN on public 443")
    args = parser.parse_args()
    try:
        rendered = bundle(args.ref, args.role, args.split, automatic_https=args.automatic_https)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(rendered, indent=2))
