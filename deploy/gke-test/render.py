"""Offline, fail-closed Kubernetes JSON renderer for the explicitly approved GKE test."""
import argparse
import ipaddress
import copy
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[2]
render_caddy = runpy.run_path(str(ROOT / 'scripts/edge/caddy.py'))['render_caddy']
PROJECT, NAME = 'igotticket-516502', 'vr-test-gke'
ROLES = ('core', 'game', 'postgres', 'redis', 'data-tls')
IMAGES = ('core', 'game', 'frontend', 'postgres', 'redis', 'caddy')
SERVICE_IPS = {'core': '10.42.0.20', 'game': '10.42.0.21', 'data': '10.42.0.22'}
REDIS_CONFIG = '''bind 0.0.0.0
protected-mode yes
port 0
tls-port 6379
tls-cert-file /data-tls/server.pem
tls-key-file /data-tls/server.key
tls-ca-cert-file /data-tls/ca.pem
tls-auth-clients no
appendonly yes
dir /data
maxmemory 128mb
maxmemory-policy noeviction
'''
PG_HBA = '''local all all trust
hostssl all all 10.41.0.0/20 scram-sha-256
hostssl all all 127.0.0.1/32 scram-sha-256
host all all 0.0.0.0/0 reject
host all all ::/0 reject
'''


DEV_NAMESPACE = 'vr-dev'
DEV_HOST = 'igott-dev.duckdns.org'
DEV_IPS = {'core': '10.42.0.30', 'game': '10.42.0.31', 'data': '10.42.0.32'}


def validate_release(value, *, dev=False):
    if any(value.get(k) != v for k, v in {'project': PROJECT, 'environment': 'dev' if dev else 'test',
                                         'cluster': NAME, 'namespace': DEV_NAMESPACE if dev else NAME}.items()):
        raise ValueError('wrong_gke_release_target')
    versions = value.get('secret_versions', {})
    if set(versions) != set(ROLES) or any(not isinstance(v, str) or not re.fullmatch(r'[1-9][0-9]*', v) for v in versions.values()):
        raise ValueError('explicit_secret_versions_required')
    for name in IMAGES:
        image = value.get('images', {}).get(name, {})
        expected = f'asia-northeast3-docker.pkg.dev/{PROJECT}/vr-test/{name}@sha256:'
        if not re.fullmatch(re.escape(expected) + r'[a-f0-9]{64}', image.get('uri', '')):
            raise ValueError('immutable_approved_image_required')
        if image.get('digest') != image['uri'].rsplit(':', 1)[1]:
            raise ValueError('image_digest_mismatch')


def validate_host(host):
    if host == 'igott.duckdns.org':
        return
    match = re.fullmatch(r'(\d{1,3})-(\d{1,3})-(\d{1,3})-(\d{1,3})\.sslip\.io', host)
    if match:
        address = ipaddress.IPv4Address('.'.join(match.groups()))
        if address.is_global:
            return
    raise ValueError('unapproved_public_hostname')


def object_(kind, name, spec=None, **extra):
    api = {'Deployment': 'apps/v1', 'StatefulSet': 'apps/v1', 'NetworkPolicy': 'networking.k8s.io/v1',
           'StorageClass': 'storage.k8s.io/v1'}.get(kind, 'v1')
    obj = {'apiVersion': api, 'kind': kind, 'metadata': {'name': name}}
    if kind not in ('Namespace', 'StorageClass'):
        obj['metadata']['namespace'] = NAME
    if spec is not None:
        obj['spec'] = spec
    obj.update(extra)
    return obj


def envs(values, role=None, keys=(), versions=None):
    entries = []
    if role:
        entries += [{'name': k, 'valueFrom': {'secretKeyRef': {
            'name': f'{role}-runtime-v{versions[role]}', 'key': k}}} for k in keys]
    return entries + [{'name': k, 'value': v} for k, v in values.items()]


def secret_volume(name, secret, keys):
    return {'name': name, 'secret': {'secretName': secret,
                                    'items': [{'key': k, 'path': k} for k in keys]}}


def mount(name, path, **extra):
    return dict(name=name, mountPath=path, **extra)


def resources(cpu, memory, limit):
    return {'requests': {'cpu': cpu, 'memory': memory}, 'limits': {'memory': limit}}


def claim(name, size):
    return object_('PersistentVolumeClaim', name, {'accessModes': ['ReadWriteOnce'],
        'storageClassName': 'vr-test-retain', 'resources': {'requests': {'storage': size}}})


def bundle(release, host, *, activate=False, public=False):
    validate_release(release); validate_host(host)
    if not isinstance(activate, bool) or not isinstance(public, bool):
        raise ValueError('explicit_boolean_activation_required')
    return _bundle(release, host, activate=activate, public=public, dev=False)


def dev_bundle(release):
    validate_release(release, dev=True)
    return _bundle(release, DEV_HOST, activate=False, public=True, dev=True)


def _bundle(release, host, *, activate, public, dev):
    versions = release['secret_versions']
    ips = DEV_IPS if dev else SERVICE_IPS
    domain = 'dev.vr.internal' if dev else 'test.vr.internal'
    images = {k: release['images'][k]['uri'] for k in IMAGES}
    items = [object_('Namespace', NAME), object_('StorageClass', 'vr-test-retain',
        provisioner='pd.csi.storage.gke.io', parameters={'type': 'pd-balanced'},
        reclaimPolicy='Retain', volumeBindingMode='WaitForFirstConsumer', allowVolumeExpansion=True)]
    items[0]['metadata']['labels'] = {'pod-security.kubernetes.io/enforce': 'baseline'}
    items += [object_('ServiceAccount', 'app', automountServiceAccountToken=False), claim('edge-data', '10Gi')]
    caddyfile = render_caddy(host, split_services=True, block_private_bridge=True, tls_mode='manual' if dev else 'tls-alpn',
        upstreams={'core': f'https://core.{domain}:8080', 'catalog': f'https://core.{domain}:8080',
                   'game': f'https://game.{domain}:8080', 'frontend': '127.0.0.1:80'})
    if dev:
        caddyfile = caddyfile.replace('admin off', 'admin off\n    auto_https disable_redirects', 1)
        # Only the edge gets the public server key and the client trust anchor.
        manual = 'tls /tls/public.crt /tls/public.key'
        if caddyfile.count(manual) != 1:
            raise ValueError('unexpected_edge_tls_template')
        caddyfile = caddyfile.replace(manual, '''tls /mobile/public.crt /mobile/public.key {
        client_auth {
            mode require_and_verify
            trust_pool file /mobile/devices.pem
        }
    }''')
    items += [object_('ConfigMap', 'edge-config', data={'Caddyfile': caddyfile}),
              object_('ConfigMap', 'data-config', data={'pg_hba.conf': PG_HBA, 'redis.conf': REDIS_CONFIG,
                '10-databases.sh': (ROOT / 'deploy/gcp-placement/postgres-init.sh').read_text().replace('\r\n', '\n')})]
    tls_name = 'data-tls-v' + versions['data-tls']
    tls_volume = secret_volume('data-ca', tls_name, ['ca.pem', 'core-trust.jks'])
    common = {'SERVER_SSL_ENABLED': 'true', 'SERVER_SSL_KEY_STORE': 'file:/tls/store.p12',
        'SERVER_SSL_KEY_STORE_TYPE': 'PKCS12', 'SERVER_PORT': '8080',
        'CORS_ALLOWED_ORIGINS': 'https://' + host, 'LOGGING_LEVEL_ROOT': 'WARN'}
    for name in ('core', 'game'):
        settings = dict(common)
        if name == 'core':
            settings.update(SPRING_PROFILES_ACTIVE='production', SPRING_SQL_INIT_MODE='never',
                SPRING_JPA_HIBERNATE_DDL_AUTO='validate', SPRING_FLYWAY_BASELINE_ON_MIGRATE='false',
                PRACTICE_BRIDGE_ENABLED='true', CONCERT_AGGREGATOR_ENABLED='false', DB_USERNAME='core_writer',
                SPRING_DATASOURCE_URL=f'jdbc:postgresql://data.{domain}:5432/ticketing?sslmode=verify-full&sslrootcert=/data-ca/ca.pem',
                REDIS_HOST=f'data.{domain}', REDIS_PORT='6379', SPRING_DATA_REDIS_SSL_ENABLED='true',
                JAVA_TOOL_OPTIONS='-Xms128m -Xmx1024m -Djavax.net.ssl.trustStore=/data-ca/core-trust.jks -Djavax.net.ssl.trustStoreType=JKS')
            keys = ['DB_PASSWORD', 'REDIS_PASSWORD', 'JWT_SECRET', 'PRACTICE_BRIDGE_SECRET', 'SERVER_SSL_KEY_STORE_PASSWORD']
        else:
            settings.update(PRACTICE_DB_URL=f'jdbc:postgresql://data.{domain}:5432/practice?sslmode=verify-full&sslrootcert=/data-ca/ca.pem',
                PRACTICE_DB_USER='game_writer', PRACTICE_CORE_ORIGIN=f'https://core.{domain}:8080',
                JAVA_TOOL_OPTIONS='-Xms128m -Xmx512m -Djavax.net.ssl.trustStore=/tls/trust.jks -Djavax.net.ssl.trustStoreType=JKS')
            keys = ['PRACTICE_DB_PASSWORD', 'PRACTICE_BRIDGE_SECRET', 'SERVER_SSL_KEY_STORE_PASSWORD']
        app = {'name': name, 'image': images[name], 'imagePullPolicy': 'IfNotPresent',
            'env': envs(settings, name, keys, versions), 'ports': [{'containerPort': 8080}],
            'resources': resources('300m' if name == 'core' else '200m',
                '1536Mi' if name == 'core' else '768Mi', '1536Mi' if name == 'core' else '768Mi'),
            'securityContext': {'runAsNonRoot': True, 'runAsUser': 10001, 'allowPrivilegeEscalation': False,
                'capabilities': {'drop': ['ALL']}, 'seccompProfile': {'type': 'RuntimeDefault'}},
            'volumeMounts': [mount('app-tls', '/tls', readOnly=True), mount('data-ca', '/data-ca', readOnly=True), mount('tmp', '/tmp')]}
        if name == 'core':
            app['startupProbe'] = {'httpGet': {'scheme': 'HTTPS', 'path': '/actuator/health', 'port': 8080}, 'periodSeconds': 5, 'failureThreshold': 90}
            app['readinessProbe'] = {'httpGet': {'scheme': 'HTTPS', 'path': '/actuator/health', 'port': 8080}, 'periodSeconds': 10}
        else:
            app['startupProbe'] = {'tcpSocket': {'port': 8080}, 'periodSeconds': 5, 'failureThreshold': 90}
            app['readinessProbe'] = {'httpGet': {'scheme': 'HTTPS', 'path': '/api/practice/ranking?mode=challenge&siteId=basic', 'port': 8080}, 'periodSeconds': 10}
        app['livenessProbe'] = {'tcpSocket': {'port': 8080}, 'periodSeconds': 15, 'failureThreshold': 4}
        pod = {'serviceAccountName': 'app', 'automountServiceAccountToken': False, 'terminationGracePeriodSeconds': 60,
            'containers': [app], 'volumes': [tls_volume, {'name': 'tmp', 'emptyDir': {}},
                secret_volume('app-tls', f'{name}-runtime-v{versions[name]}',
                              ['store.p12', 'ca.pem'] if name == 'core' else ['store.p12', 'trust.jks'])]}
        if name == 'core':
            pod['hostAliases'] = [{'ip': '127.0.0.1', 'hostnames': [f'core.{domain}']}]
            pod['volumes'] += [{'name': 'edge-config', 'configMap': {'name': 'edge-config'}},
                               {'name': 'edge-data', 'persistentVolumeClaim': {'claimName': 'edge-data'}}]
            pod['containers'] += [
                {'name': 'frontend', 'image': images['frontend'], 'resources': resources('25m', '64Mi', '128Mi'),
                 'readinessProbe': {'httpGet': {'path': '/health', 'port': 80}, 'periodSeconds': 10}},
                {'name': 'edge', 'image': images['caddy'], 'resources': resources('25m', '64Mi', '128Mi'),
                 'env': envs({'SSL_CERT_FILE': '/tls/ca.pem'}), 'ports': [{'containerPort': 443}],
                 'volumeMounts': [mount('edge-config', '/etc/caddy', readOnly=True),
                    mount('app-tls', '/tls', readOnly=True), mount('edge-data', '/data', subPath='data'),
                    mount('edge-data', '/config', subPath='config')]}]
        items.append(object_('Deployment', name, {'replicas': 1 if activate else 0, 'strategy': {'type': 'Recreate'},
            'selector': {'matchLabels': {'app': name}}, 'template': {'metadata': {'labels': {'app': name}}, 'spec': pod}}))
        items.append(object_('Service', name, {'clusterIP': ips[name], 'selector': {'app': name},
            'ports': [{'name': 'https', 'port': 8080, 'targetPort': 8080}]}))
    data_containers = [
        {'name': 'postgres', 'image': images['postgres'], 'resources': resources('100m', '768Mi', '1024Mi'),
         'env': envs({'POSTGRES_USER': 'postgres', 'POSTGRES_DB': 'postgres', 'PGDATA': '/var/lib/postgresql/data/pgdata'},
                     'postgres', ['POSTGRES_PASSWORD', 'CORE_DB_PASSWORD', 'CATALOG_DB_PASSWORD', 'GAME_DB_PASSWORD'], versions),
         'args': ['postgres', '-c', 'shared_buffers=128MB', '-c', 'max_connections=80', '-c', 'work_mem=4MB',
            '-c', 'ssl=on', '-c', 'ssl_cert_file=/data-tls/server.pem', '-c', 'ssl_key_file=/data-tls/server.key',
            '-c', 'ssl_ca_file=/data-tls/ca.pem', '-c', 'hba_file=/etc/postgres/pg_hba.conf'],
         'ports': [{'containerPort': 5432}], 'volumeMounts': [mount('persistent', '/var/lib/postgresql/data', subPath='postgres'),
            mount('data-tls', '/data-tls', readOnly=True), mount('data-config', '/etc/postgres', readOnly=True),
            mount('data-config', '/docker-entrypoint-initdb.d/10-databases.sh', subPath='10-databases.sh', readOnly=True)],
         'readinessProbe': {'exec': {'command': ['pg_isready', '-U', 'postgres', '-d', 'postgres']}, 'periodSeconds': 5}},
        {'name': 'redis', 'image': images['redis'], 'resources': resources('50m', '128Mi', '256Mi'),
         'env': envs({}, 'redis', ['REDISCLI_AUTH'], versions), 'args': ['redis-server', '/etc/redis/redis.conf'],
         'ports': [{'containerPort': 6379}], 'volumeMounts': [mount('persistent', '/data', subPath='redis'),
            mount('data-tls', '/data-tls', readOnly=True), mount('redis-config', '/etc/redis', readOnly=True)],
         'readinessProbe': {'exec': {'command': ['redis-cli', '--tls', '--cacert', '/data-tls/ca.pem',
            '-h', '127.0.0.1', '--sni', f'data.{domain}', '--no-auth-warning', 'ping']}, 'periodSeconds': 5}}]
    data_pod = {'serviceAccountName': 'app', 'automountServiceAccountToken': False, 'terminationGracePeriodSeconds': 60,
        'initContainers': [{'name': 'tls-permissions', 'image': images['postgres'],
            'command': ['sh', '-ec', 'cp /source/* /data-tls/; chown 999:999 /data-tls/*; chmod 600 /data-tls/server.key; chmod 644 /data-tls/*.pem'],
            'resources': resources('10m', '32Mi', '64Mi'),
            'volumeMounts': [mount('tls-source', '/source', readOnly=True), mount('data-tls', '/data-tls')]}],
        'containers': data_containers, 'volumes': [secret_volume('tls-source', tls_name, ['ca.pem', 'server.pem', 'server.key']),
            {'name': 'data-tls', 'emptyDir': {'medium': 'Memory'}}, {'name': 'data-config', 'configMap': {'name': 'data-config', 'defaultMode': 365}},
            secret_volume('redis-config', 'redis-runtime-v' + versions['redis'], ['redis.conf'])]}
    pvc = claim('persistent', '20Gi'); pvc['metadata'].pop('namespace')
    items += [object_('StatefulSet', 'data', {'serviceName': 'data', 'replicas': 1,
        'selector': {'matchLabels': {'app': 'data'}}, 'template': {'metadata': {'labels': {'app': 'data'}}, 'spec': data_pod},
        'volumeClaimTemplates': [pvc]}), object_('Service', 'data', {'clusterIP': ips['data'], 'selector': {'app': 'data'},
        'ports': [{'name': 'postgres', 'port': 5432}, {'name': 'redis', 'port': 6379}]})]
    for workload in items:
        if workload['kind'] in ('Deployment', 'StatefulSet'):
            workload['spec']['template']['spec']['nodeSelector'] = {'cloud.google.com/gke-nodepool': 'test-pool'}
    if public:
        edge = object_('Service', 'edge', {'type': 'LoadBalancer', 'loadBalancerClass': 'networking.gke.io/l4-regional-external',
            'externalTrafficPolicy': 'Local', 'selector': {'app': 'core'}, 'ports': [{'name': 'https', 'port': 443, 'targetPort': 443}]})
        edge['metadata']['annotations'] = {'networking.gke.io/load-balancer-ip-addresses': 'vr-test-gke-ip'}
        items.append(edge)
    items += policies()
    if dev:
        items = dev_resources(items)
    return {'apiVersion': 'v1', 'kind': 'List', 'items': items}


def dev_resources(items):
    # Reuse container probes and resource limits, never storage or identities.
    result = []
    for item in items:
        item = copy.deepcopy(item)
        kind, meta = item['kind'], item['metadata']
        name = meta['name']
        if kind in ('PersistentVolumeClaim', 'StorageClass'):
            continue
        if kind == 'Namespace':
            meta['name'] = DEV_NAMESPACE
        else:
            meta['namespace'] = DEV_NAMESPACE
        if kind == 'Service' and name == 'edge':
            meta['annotations']['networking.gke.io/load-balancer-ip-addresses'] = 'vr-dev-edge'
        if kind == 'NetworkPolicy' and name == 'core-egress':
            item['spec']['egress'] = [rule for rule in item['spec']['egress']
                                      if all('ipBlock' not in peer for peer in rule['to'])]
        if kind in ('Deployment', 'StatefulSet'):
            spec = item['spec']
            spec['replicas'] = 0
            pod = spec['template']['spec']
            pod['nodeSelector'] = {'cloud.google.com/gke-nodepool': 'dev-pool'}
            pod['tolerations'] = [dict(key='igotticket.dev/session', operator='Equal',
                                       value='dev', effect='NoSchedule')]
            if name == 'data':
                del spec['volumeClaimTemplates']
                pod['volumes'].append({'name': 'persistent', 'emptyDir': {}})
            else:
                pod['hostAliases'] = [{'ip': '127.0.0.1' if peer == name else ip,
                                       'hostnames': [peer + '.dev.vr.internal']}
                                      for peer, ip in DEV_IPS.items()]
            for volume in pod['volumes']:
                if 'secret' in volume:
                    volume['secret']['secretName'] = 'dev-' + volume['secret']['secretName']
                if volume['name'] == 'edge-data':
                    del volume['persistentVolumeClaim']
                    volume['emptyDir'] = {}
            for container in pod['containers']:
                for entry in container.get('env', []):
                    if 'valueFrom' in entry:
                        entry['valueFrom']['secretKeyRef']['name'] = 'dev-' + entry['valueFrom']['secretKeyRef']['name']
                if container['name'] == 'edge':
                    pod['volumes'].append(secret_volume('mobile', 'dev-mobile-tls',
                                                        ['public.crt', 'public.key', 'devices.pem']))
                    container['volumeMounts'].append(mount('mobile', '/mobile', readOnly=True))
        result.append(item)
    return result


def policies():
    def peers(*apps):
        return [{'podSelector': {'matchLabels': {'app': app}}} for app in apps]
    def ports(*numbers):
        return [{'protocol': 'TCP', 'port': number} for number in numbers]
    def policy(name, app, **rules):
        return object_('NetworkPolicy', name, {'podSelector': {'matchLabels': {'app': app}} if app else {}, **rules})
    dns = {'to': [{'namespaceSelector': {'matchLabels': {'kubernetes.io/metadata.name': 'kube-system'}}}],
           'ports': [{'protocol': protocol, 'port': 53} for protocol in ('UDP', 'TCP')]}
    return [policy('default-deny', None, policyTypes=['Ingress', 'Egress']),
        policy('dns-egress', None, policyTypes=['Egress'], egress=[dns]),
        policy('core-ingress', 'core', policyTypes=['Ingress'], ingress=[
            {'ports': ports(443)}, {'from': peers('game'), 'ports': ports(8080)}]),
        policy('game-ingress', 'game', policyTypes=['Ingress'], ingress=[{'from': peers('core'), 'ports': ports(8080)}]),
        policy('data-ingress', 'data', policyTypes=['Ingress'], ingress=[
            {'from': peers('core', 'game'), 'ports': ports(5432)}, {'from': peers('core'), 'ports': ports(6379)}]),
        policy('core-egress', 'core', policyTypes=['Egress'], egress=[
            {'to': peers('data'), 'ports': ports(5432, 6379)}, {'to': peers('game'), 'ports': ports(8080)},
            {'to': [{'ipBlock': {'cidr': '0.0.0.0/0', 'except': ['10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '169.254.0.0/16']}}], 'ports': ports(443)}]),
        policy('game-egress', 'game', policyTypes=['Egress'], egress=[
            {'to': peers('core'), 'ports': ports(8080)}, {'to': peers('data'), 'ports': ports(5432)}])]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--host')
    target.add_argument('--dev', action='store_true')
    parser.add_argument('--activate', action='store_true')
    parser.add_argument('--public', action='store_true')
    args = parser.parse_args()
    try:
        if args.dev and (args.activate or args.public):
            parser.error('dev_is_dormant_only')
        release = json.loads(args.release.read_text())
        result = dev_bundle(release) if args.dev else bundle(release, args.host, activate=args.activate, public=args.public)
        print(json.dumps(result, indent=2))
    except (ValueError, KeyError):
        parser.exit(2, 'invalid_gke_release_input\n')
