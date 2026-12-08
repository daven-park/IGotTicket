import json
from pathlib import Path
import subprocess
import sys
import unittest

from render import bundle

ROOT = Path(__file__).resolve().parents[2]


class CompactTest(unittest.TestCase):
    def test_COST_01_target(self):
        candidate = bundle('refs/heads/develop', 'core', False)
        self.assertEqual(candidate['host'], 'vr-test-app')
        self.assertEqual(candidate['compose']['name'], 'vr-test-app')
        root = json.loads((ROOT / 'infra/gcp-placement/test/main.tf.json').read_text())
        self.assertTrue(root['module']['placement']['compact_test'])

    def test_COST_01_rejected_targets(self):
        for role in ('catalog', 'game'):
            result = subprocess.run([sys.executable, str(Path(__file__).with_name('render.py')),
                                     'refs/heads/develop', role], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_COST_01_production(self):
        for role, suffix in [('core', 10), ('catalog', 11), ('game', 12)]:
            candidate = bundle('refs/heads/main', role, True)
            self.assertEqual(candidate['host'], 'vr-production-' + role)
            services = candidate['compose']['services']
            self.assertEqual(set(services), {role, 'edge', 'frontend'} if role == 'core' else {role})
            self.assertEqual(services[role]['ports'], [f'10.30.0.{suffix}:8080:8080'])
            self.assertEqual(candidate['runtime_identity'],
                             f'vr-production-{role}@igotticket-516502.iam.gserviceaccount.com')

    def test_COST_03_containers(self):
        services = bundle('refs/heads/develop', 'core', True)['compose']['services']
        self.assertEqual(set(services), {'core', 'catalog', 'game', 'frontend', 'edge', 'postgres', 'redis'})
        self.assertEqual(services['edge']['ports'], ['443:443'])
        for role in ('core', 'catalog', 'game'):
            self.assertNotIn('ports', services[role])
            self.assertEqual(services[role]['networks']['default']['aliases'], [f'{role}.test.vr.internal'])
            self.assertEqual(services[role]['env_file'], [f'/etc/virtual-room/test/{role}/runtime.env'])
            self.assertIn('/vr-test/' + role + '@sha256:', services[role]['image'])

    def test_COST_03_routing(self):
        for split in (False, True):
            candidate = bundle('refs/heads/develop', 'core', split)
            edge = candidate['caddyfile']
            self.assertIn('https://core.test.vr.internal:8080', edge)
            self.assertIn('/internal/practice/*', edge)
            self.assertNotIn('tls_insecure_skip_verify', edge)
            self.assertEqual('@catalog path' in edge, split)
            self.assertEqual('@game path' in edge, split)
            self.assertEqual(candidate['compose']['services']['game']['environment']['PRACTICE_CORE_ORIGIN'],
                             'https://core.test.vr.internal:8080')

    def test_COST_04_data(self):
        compose = bundle('refs/heads/develop', 'core', False)['compose']
        services = compose['services']
        for name in ('postgres', 'redis'):
            self.assertNotIn('ports', services[name])
            self.assertIn(name + '_data', compose['volumes'])
            self.assertIn('healthcheck', services[name])
            self.assertIn('/vr-test/' + name + '@sha256:', services[name]['image'])
        self.assertEqual(services['postgres']['environment']['POSTGRES_USER'], 'postgres')
        self.assertEqual(services['core']['environment']['DB_USERNAME'], 'core_writer')
        self.assertEqual(services['catalog']['environment']['CATALOG_DB_USERNAME'], 'catalog_writer')
        self.assertEqual(services['game']['environment']['PRACTICE_DB_USER'], 'game_writer')
        self.assertIn('postgres/practice', services['game']['environment']['PRACTICE_DB_URL'])

    def test_COST_05_isolation_and_budget(self):
        candidate = bundle('refs/heads/develop', 'core', False)
        self.assertNotIn('/vr-production/', json.dumps(candidate))
        self.assertNotIn('/production/', json.dumps(candidate))
        self.assertEqual(candidate['runtime_identity'], 'vr-test-app@igotticket-516502.iam.gserviceaccount.com')
        services = candidate['compose']['services']
        self.assertLessEqual(sum(int(s['mem_limit'].removesuffix('m')) for s in services.values()), 6 * 1024)
        for role, heap in [('core', 1024), ('catalog', 512), ('game', 512)]:
            self.assertIn(f'-Xmx{heap}m', services[role]['environment']['JAVA_TOOL_OPTIONS'])
        for secret in candidate['secret_resources'].values():
            self.assertIn('/secrets/vr-test-', secret)


if __name__ == '__main__':
    unittest.main()
