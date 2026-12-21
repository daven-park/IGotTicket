"""GKE-01..05 offline contract checks; no credentials, Docker or network."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def release():
    value = json.loads((ROOT / 'docs/evidence/gcp-test-release-20261205/manifest.json').read_text())
    value.update(cluster='vr-test-gke', namespace='vr-test-gke')
    value['secret_versions'] = {k: v for k, v in value['secret_versions'].items() if k != 'catalog'}
    value['secret_versions']['data-tls'] = '1'
    return value


class GKEContract(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('gke_render', HERE / 'render.py')
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.release = release()

    def items(self, **kwargs):
        return self.mod.bundle(self.release, 'igott.duckdns.org', **kwargs)['items']

    def named(self, kind, name, **kwargs):
        return next(x for x in self.items(**kwargs) if x['kind'] == kind and x['metadata']['name'] == name)

    def test_DEV_01_existing_workloads_stay_on_test_pool(self):
        for kind, name in [('Deployment', 'core'), ('Deployment', 'game'), ('StatefulSet', 'data')]:
            pod = self.named(kind, name, activate=True)['spec']['template']['spec']
            self.assertEqual(pod.get('nodeSelector'), {'cloud.google.com/gke-nodepool': 'test-pool'})
            self.assertFalse(pod.get('tolerations'))

    def test_GKE_01_two_single_replica_application_pods(self):
        apps = [x for x in self.items(activate=True) if x['kind'] == 'Deployment']
        self.assertEqual({x['metadata']['name'] for x in apps}, {'core', 'game'})
        for app in apps:
            self.assertEqual(app['spec']['replicas'], 1)
            self.assertEqual(app['spec']['strategy']['type'], 'Recreate')
            self.assertFalse(app['spec']['template']['spec']['automountServiceAccountToken'])
        core = self.named('Deployment', 'core')['spec']['template']['spec']
        self.assertEqual({c['name'] for c in core['containers']}, {'core', 'frontend', 'edge'})
        self.assertFalse(any(x['kind'] == 'HorizontalPodAutoscaler' for x in self.items()))

    def test_GKE_02_dormant_default_before_migration(self):
        for x in self.items():
            if x['kind'] == 'Deployment':
                self.assertEqual(x['spec']['replicas'], 0)
        self.assertFalse(any(x['kind'] == 'Service' and x['spec'].get('type') == 'LoadBalancer' for x in self.items()))

    def test_GKE_02_game_readiness_supplies_required_query(self):
        app = self.named('Deployment', 'game')['spec']['template']['spec']['containers'][0]
        self.assertEqual(app['readinessProbe']['httpGet']['path'],
                         '/api/practice/ranking?mode=challenge&siteId=basic')

    def test_GKE_02_reject_wrong_release_and_mutable_images(self):
        cases = [('project', 'virtual-room-504602'), ('environment', 'production'),
                 ('cluster', 'other'), ('namespace', 'default')]
        for key, value in cases:
            bad = copy.deepcopy(self.release); bad[key] = value
            with self.assertRaises(ValueError): self.mod.bundle(bad, 'igott.duckdns.org')
        bad = copy.deepcopy(self.release); bad['images']['core']['uri'] = 'untrusted/core:latest'
        with self.assertRaises(ValueError): self.mod.bundle(bad, 'igott.duckdns.org')
        bad = copy.deepcopy(self.release); bad['secret_versions']['core'] = 'latest'
        with self.assertRaises(ValueError): self.mod.bundle(bad, 'igott.duckdns.org')

    def test_GKE_02_reject_unapproved_hosts_and_injection(self):
        for host in ['example.com', 'igott.duckdns.org\nrespond 200', '999-1-2-3.sslip.io', 'http://igott.duckdns.org']:
            with self.assertRaises(ValueError): self.mod.bundle(self.release, host)
        self.mod.bundle(self.release, '34-47-64-232.sslip.io')

    def test_GKE_03_retained_data_and_tls_only_database(self):
        data = self.named('StatefulSet', 'data')
        self.assertEqual(data['spec']['replicas'], 1)
        claims = data['spec']['volumeClaimTemplates']
        self.assertEqual(claims[0]['spec']['resources']['requests']['storage'], '20Gi')
        storage = self.named('StorageClass', 'vr-test-retain')
        self.assertEqual(storage['reclaimPolicy'], 'Retain')
        cfg = self.named('ConfigMap', 'data-config')['data']
        self.assertIn('hostssl', cfg['pg_hba.conf'])
        self.assertIn('reject', cfg['pg_hba.conf'])
        self.assertIn('port 0', cfg['redis.conf'])
        self.assertIn('tls-port 6379', cfg['redis.conf'])
        self.assertIn('appendonly yes', cfg['redis.conf'])

    def test_GKE_04_common_edge_routes_and_private_fence(self):
        text = self.named('ConfigMap', 'edge-config')['data']['Caddyfile']
        self.assertIn('https://game.test.vr.internal:8080', text)
        self.assertIn('https://core.test.vr.internal:8080', text)
        self.assertIn('/internal/practice', text)
        self.assertIn('/actuator', text)
        self.assertIn('disable_http_challenge', text)
        edge = self.named('Service', 'edge', public=True)
        self.assertEqual([p['port'] for p in edge['spec']['ports']], [443])
        self.assertEqual(edge['metadata']['annotations']['networking.gke.io/load-balancer-ip-addresses'], 'vr-test-gke-ip')

    def test_GKE_04_default_deny_and_scoped_flows(self):
        deny = self.named('NetworkPolicy', 'default-deny')['spec']
        self.assertEqual(deny['podSelector'], {})
        self.assertEqual(set(deny['policyTypes']), {'Ingress', 'Egress'})
        data = self.named('NetworkPolicy', 'data-ingress')['spec']
        rules = data['ingress']
        self.assertEqual({p['port'] for r in rules for p in r['ports']}, {5432, 6379})
        self.assertTrue(all('podSelector' in peer for r in rules for peer in r['from']))

    def test_GKE_04_app_does_not_receive_data_private_key(self):
        for name in ['core', 'game']:
            pod = self.named('Deployment', name)['spec']['template']['spec']
            for volume in pod['volumes']:
                if volume.get('secret', {}).get('secretName', '').startswith('data-tls-'):
                    self.assertNotIn('server.key', {x['key'] for x in volume['secret']['items']})
            for c in pod['containers']:
                self.assertNotIn('envFrom', c)
                self.assertIn('@sha256:', c['image'])
                self.assertIn('limits', c['resources'])
        env = self.named('Deployment', 'core')['spec']['template']['spec']['containers'][0]['env']
        settings = {x['name']: x.get('value') for x in env}
        self.assertIn('sslmode=verify-full', settings['SPRING_DATASOURCE_URL'])
        self.assertEqual(settings['SPRING_DATA_REDIS_SSL_ENABLED'], 'true')

    def test_GKE_05_secret_sync_exact_context_and_pins(self):
        spec = importlib.util.spec_from_file_location('gke_sync', HERE / 'secret_sync.py')
        sync = importlib.util.module_from_spec(spec); spec.loader.exec_module(sync)
        with self.assertRaises(ValueError): sync.validate_context('gke_other')
        sync.validate_context('gke_igotticket-516502_asia-northeast3-a_vr-test-gke')
        self.assertEqual(sync.secret_resource('core', '2'),
                         'projects/igotticket-516502/secrets/vr-test-core-runtime/versions/2')
        for role, version in [('catalog', '1'), ('core', 'latest'), ('data-tls', '0')]:
            with self.assertRaises(ValueError): sync.secret_resource(role, version)


if __name__ == '__main__':
    unittest.main()
