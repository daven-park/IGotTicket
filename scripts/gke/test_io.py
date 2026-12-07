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
        self.assertTrue(all(x['metadata']['namespace'] == 'vr-test-gke' for x in objects))

    def test_CD_03_build_tags_do_not_reuse_mutable_or_other_role_names(self):
        m = module('build_release')
        context = {'source_sha': 'a' * 40, 'run_id': '12', 'branch': 'develop'}
        tags = m.tags(context, '2')
        self.assertEqual(set(tags), {'core', 'game', 'frontend'})
        self.assertTrue(all(value.endswith('-12-2') for value in tags.values()))
        self.assertNotEqual(tags, m.tags(context, '3'))
        with self.assertRaises(ValueError): m.tags(context, 'bad;command')


if __name__ == '__main__': unittest.main()
