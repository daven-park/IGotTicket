import json
import unittest

import render
from test_gke import release


def dev_release():
    return dict(release(), namespace='vr-dev', environment='dev')


class DevContract(unittest.TestCase):
    def test_dev_isolation(self):
        objects = render.dev_bundle(dev_release())['items']
        pods = {}
        for obj in objects:
            kind, meta = obj['kind'], obj['metadata']
            self.assertNotIn(kind, ['PersistentVolumeClaim', 'StorageClass', 'Secret'])
            self.assertEqual(meta['name'] if kind == 'Namespace' else meta['namespace'], 'vr-dev')
            if kind in ('StatefulSet', 'Deployment'):
                spec = obj['spec']
                self.assertEqual(spec['replicas'], 0)
                self.assertNotIn('volumeClaimTemplates', spec)
                pod = spec['template']['spec']
                pods[meta['name']] = pod
                self.assertEqual(pod['nodeSelector'], {'cloud.google.com/gke-nodepool': 'dev-pool'})
                self.assertEqual(pod['tolerations'], [dict(key='igotticket.dev/session', operator='Equal',
                                                           value='dev', effect='NoSchedule')])
                self.assertFalse(pod['automountServiceAccountToken'])
                self.assertNotIn('persistentVolumeClaim', json.dumps(pod))
                for volume in pod['volumes']:
                    if 'secret' in volume:
                        self.assertTrue(volume['secret']['secretName'].startswith('dev-'))
        self.assertEqual(set(pods), {'data', 'core', 'game'})
        self.assertTrue(any(v['name'] == 'persistent' and 'emptyDir' in v for v in pods['data']['volumes']))
        for value in ('test.vr.internal', '10.42.0.2', 'igott.duckdns.org', 'vr-test-gke-ip'):
            self.assertNotIn(value, json.dumps(objects))
        for name in ['core', 'game']:
            self.assertIn('data.dev.vr.internal', str(pods[name]['hostAliases']))

    def test_mobile_edge(self):
        objects = render.dev_bundle(dev_release())['items']
        config = next(o['data']['Caddyfile'] for o in objects if o['metadata']['name'] == 'edge-config')
        for token in ['auto_https disable_redirects', 'igott-dev.duckdns.org', 'require_and_verify', 'trust_pool file /mobile/devices.pem',
                      '/internal/practice/*', '/actuator/*', 'respond 404']:
            self.assertIn(token, config)
        edges = [o for o in objects if o['kind'] == 'Service' and o['spec'].get('type') == 'LoadBalancer']
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0]['spec']['ports'], [dict(name='https', port=443, targetPort=443)])
        self.assertIn('vr-dev-edge', edges[0]['metadata']['annotations'].values())
        policies = [o for o in objects if o['kind'] == 'NetworkPolicy']
        self.assertNotIn('ipBlock', str(policies))
        self.assertIn('default-deny', str(policies))

    def test_reject_other_targets(self):
        for key, value in [('environment', 'test'), ('namespace', 'vr-test-gke'), ('cluster', 'other')]:
            with self.assertRaises(ValueError):
                render.dev_bundle({**dev_release(), key: value})
        bad = dev_release()
        bad['images']['game']['uri'] = 'game:latest'
        with self.assertRaises(ValueError):
            render.dev_bundle(bad)

    def test_DEV_06_single_prefix(self):
        items = render.dev_bundle(dev_release())['items']
        refs = [v['secret']['secretName'] for item in items if item['kind'] == 'Deployment'
                for v in item['spec']['template']['spec']['volumes'] if v['name'] == 'data-ca']
        self.assertEqual(refs, ['dev-data-tls-v' + dev_release()['secret_versions']['data-tls']] * 2)
