"""CD-02/03/04: network boundary and least-privilege manifest contracts."""
import importlib.util
from pathlib import Path
import sys
import unittest
import urllib.request

HERE = Path(__file__).resolve().parent


def module(name):
    sys.path.insert(0, str(HERE))
    spec = importlib.util.spec_from_file_location(name, HERE / (name + '.py'))
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    return value


class IOContracts(unittest.TestCase):
    def test_DEV_01_only_ready_test_workers(self):
        backend = module('deploy').Backend()
        def node(pool='test-pool', ready='True', **spec):
            return {'metadata': {'labels': {'cloud.google.com/gke-nodepool': pool}}, 'spec': spec,
                    'status': {'conditions': [{'type': 'Ready', 'status': ready}]}}
        deleting = node()
        deleting['metadata']['deletionTimestamp'] = '2026-12-19T00:00:00Z'
        items = [node('dev-pool'), node(ready='Unknown'), node(ready='False'), deleting,
                 node(unschedulable=True), {}, node('other-pool')]
        backend.call = lambda *args: {'items': items}
        self.assertEqual(backend.worker_count(), 0)
        items.append(node())
        self.assertEqual(backend.worker_count(), 1)

    def test_CD_04_cross_host_artifact_redirect_removes_github_authorization(self):
        m = module('select_release')
        request = urllib.request.Request('https://api.github.com/archive', headers={'Authorization': 'Bearer synthetic'})
        redirected = m.SafeRedirect().redirect_request(request, None, 302, 'redirect', {},
                                                       'https://storage.example/archive?signature=synthetic')
        self.assertIsNone(redirected.get_header('Authorization'))
        with self.assertRaises(ValueError):
            m.SafeRedirect().redirect_request(request, None, 302, 'redirect', {}, 'http://storage.example/archive')

    def test_CD_02_rbac_cannot_read_secrets_exec_or_change_storage_and_replicas(self):
        m = module('cicd')
        objects = m.rbac_manifest()['items']
        role = next(x for x in objects if x['kind'] == 'Role')
        rules = role['rules']
        self.assertEqual({r for rule in rules for r in rule['resources']}, {'deployments', 'configmaps'})
        self.assertEqual({v for rule in rules for v in rule['verbs']}, {'get', 'patch', 'update'})
        for rule in rules:
            self.assertTrue(rule['resourceNames'])
        deployment = next(x for x in rules if x['resources'] == ['deployments'])
        self.assertEqual(set(deployment['resourceNames']), {'core', 'game'})
        binding = next(x for x in objects if x['kind'] == 'RoleBinding')
        self.assertEqual(binding['subjects'][0]['name'], 'vr-gke-ci-deployer@igotticket-516502.iam.gserviceaccount.com')
        self.assertTrue(all(x['metadata']['namespace'] == 'vr-test-gke' for x in objects
                            if x['kind'] in {'Role', 'RoleBinding'}))

    def test_CD_03_build_tags_do_not_reuse_mutable_or_other_role_names(self):
        m = module('build_release')
        context = {'source_sha': 'a' * 40, 'run_id': '12', 'branch': 'develop'}
        tags = m.tags(context, '2')
        self.assertEqual(set(tags), {'core', 'game', 'frontend'})
        self.assertTrue(all(value.endswith('-12-2') for value in tags.values()))
        self.assertNotEqual(tags, m.tags(context, '3'))
        with self.assertRaises(ValueError): m.tags(context, 'bad;command')

    def test_CD_02_worker_discovery_is_read_only(self):
        objects = module('cicd').rbac_manifest()['items']
        role = next(x for x in objects if x['kind'] == 'ClusterRole')
        self.assertEqual(role['rules'], [{'apiGroups': [''], 'resources': ['nodes'], 'verbs': ['list']}])

    def test_CD_05_adapter_rejects_scaled_or_unknown_containers_before_patch(self):
        m = module('deploy')
        value = {'spec': {'replicas': 1, 'strategy': {'type': 'Recreate'}, 'template': {'spec': {
            'containers': [{'name': n, 'image': 'fixture'} for n in ('core', 'frontend', 'edge')]}}}}
        m.check_deployment('core', value)
        value['spec']['replicas'] = 2
        with self.assertRaises(ValueError): m.check_deployment('core', value)
        value['spec']['replicas'] = 1
        value['spec']['template']['spec']['containers'].append({'name': 'unknown'})
        with self.assertRaises(ValueError): m.check_deployment('core', value)

    def test_CD_05_resource_version_prevents_lost_manual_updates(self):
        m = module('deploy')
        b = m.Backend()
        b.record = {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': {
            'name': 'gke-release-state', 'namespace': 'vr-test-gke', 'resourceVersion': '17'}}
        calls = []
        def capture(*args, data=None):
            calls.append((args, data)); return {**data, 'metadata': {**data['metadata'], 'resourceVersion': '18'}}
        b.call = capture
        state = {'schema': 1, 'phase': 'verified', 'verified': {'source_sha': 'a' * 40,
            'images': {n: module('cicd').REGISTRY + '/' + n + '@sha256:' + 'b' * 64
                       for n in ('core', 'game', 'frontend')}, 'migration_fingerprint': 'c' * 64}, 'pending': None}
        b.write_state(state)
        self.assertEqual(calls[0][1]['metadata']['resourceVersion'], '17')
        self.assertEqual(b.record['metadata']['resourceVersion'], '18')

    def test_CD_05_manual_change_between_observation_and_patch_is_not_overwritten(self):
        m = module('deploy'); c = module('cicd'); b = m.Backend()
        approved = {n: c.REGISTRY + '/' + n + '@sha256:' + 'b' * 64 for n in c.ROLES}
        b.observed = approved
        def value(name, roles):
            return {'metadata': {'resourceVersion': '22'}, 'spec': {'template': {'spec': {
                'containers': [{'name': n, 'image': approved[n].replace('b' * 64, 'c' * 64)} for n in roles]}}}}
        b.deployments = lambda: {'core': value('core', ('core', 'frontend')), 'game': value('game', ('game',))}
        calls = []; b.call = lambda *args, **kwargs: calls.append(args)
        with self.assertRaises(ValueError): b.patch_images(approved, 'a' * 40)
        self.assertEqual(calls, [])

    def test_CD_06_failed_build_does_not_block_prior_transaction_recovery(self):
        m = module('select_release'); sha = 'a' * 40
        responses = [{'id': 7, 'path': '.github/workflows/gke-develop.yml'}, {'object': {'sha': sha}},
                     {'id': 8, 'head_sha': sha, 'conclusion': 'failure', 'event': 'push',
                      'head_branch': 'develop', 'workflow_id': 7, 'head_repository': {'id': 1244380804}}]
        m.get = lambda *args, **kwargs: responses.pop(0)
        self.assertFalse(m.select({'workflow_run': {'id': 8}}, Path('must-not-be-created.json')))
        self.assertEqual(responses, [])

    def test_CD_08_dns_kubeconfig_requires_exec_plugin_without_static_credentials(self):
        m = module('credentials'); import copy
        config = {'current-context': 'gke_igotticket-516502_asia-northeast3-a_vr-test-gke',
                  'clusters': [{'cluster': {'server': 'https://fixture.asia-northeast3-a.gke.goog'}}],
                  'users': [{'user': {'exec': {'command': 'gke-gcloud-auth-plugin',
                      'apiVersion': 'client.authentication.k8s.io/v1beta1', 'provideClusterInfo': True}}}]}
        m.validate_config(config)
        for forbidden in ('token', 'client-key-data', 'client-certificate-data', 'auth-provider'):
            changed = copy.deepcopy(config); changed['users'][0]['user'][forbidden] = 'synthetic'
            with self.assertRaises(ValueError): m.validate_config(changed)
        changed = copy.deepcopy(config); changed['clusters'][0]['cluster']['server'] = 'https://192.0.2.1'
        with self.assertRaises(ValueError): m.validate_config(changed)

    def smoke_fixture(self, *, peer='8.230.29.95', private_status=404):
        m = module('deploy'); paths = []
        class Connection:
            def __init__(self, *args, **kwargs): self.sock = self; self.path = ''
            def connect(self): pass
            def getpeername(self): return (peer, 443)
            def request(self, method, path): self.path = path; paths.append(path)
            def getresponse(self):
                from types import SimpleNamespace
                code = private_status if self.path in {'/actuator/health', '/internal/practice/identity'} else 200
                return SimpleNamespace(status=code, read=lambda size: b'')
            def close(self): pass
        from unittest.mock import patch
        with patch.object(m.http.client, 'HTTPSConnection', Connection): result = m.Backend().smoke()
        return result, paths

    def test_CD_11_smoke_checks_real_bridge_fence_not_unknown_frontend_path(self):
        passed, paths = self.smoke_fixture()
        self.assertTrue(passed)
        self.assertIn('/internal/practice/identity', paths)
        self.assertNotIn('/internal/catalog', paths)

    def test_CD_11_public_private_bridge_is_a_real_smoke_failure(self):
        passed, paths = self.smoke_fixture(private_status=200)
        self.assertFalse(passed)

    def test_CD_11_wrong_cloud_peer_is_rejected_before_any_http_request(self):
        passed, paths = self.smoke_fixture(peer='192.0.2.1')
        self.assertFalse(passed)
        self.assertEqual(paths, [])


if __name__ == '__main__': unittest.main()
