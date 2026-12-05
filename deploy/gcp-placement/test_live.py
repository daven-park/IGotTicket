"""LIVE acceptance: fail closed before cloud publishing or runtime writes."""
import importlib.util
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

HERE = Path(__file__).parent
render = runpy.run_path(str(HERE / 'render.py'))


def module(name):
    path = HERE / (name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


class LiveAcceptance(unittest.TestCase):
    def test_LIVE_02_publisher_exact_source_and_hosted_runner(self):
        publisher = module('publish')
        env = {'GITHUB_REPOSITORY_ID': '1244380804',
               'GITHUB_REF': 'refs/heads/daven-park/gcp-placement-preflight-codex',
               'GITHUB_SHA': 'a' * 40, 'GCP_TEST_RELEASE_SHA': 'a' * 40,
               'GITHUB_ACTIONS': 'true', 'RUNNER_ENVIRONMENT': 'github-hosted'}
        publisher.validate_source(env)
        for key, bad in [('GITHUB_REPOSITORY_ID', 'other'), ('GITHUB_REF', 'refs/heads/main'),
                         ('GITHUB_SHA', 'b' * 40), ('GCP_TEST_RELEASE_SHA', ''),
                         ('RUNNER_ENVIRONMENT', 'self-hosted'), ('GITHUB_ACTIONS', 'false')]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    publisher.validate_source({**env, key: bad})

    def test_LIVE_03_https_only_persistent_test_edge(self):
        value = render['bundle']('refs/heads/develop', 'core', True, automatic_https=True)
        self.assertIn('disable_http_challenge', value['caddyfile'])
        self.assertIn('auto_https disable_redirects', value['caddyfile'])
        self.assertNotIn('tls /tls/public.crt', value['caddyfile'])
        self.assertIn('caddy_data:/data', value['compose']['services']['edge']['volumes'])
        self.assertIn('caddy_config:/config', value['compose']['services']['edge']['volumes'])
        self.assertEqual(['443:443'], value['compose']['services']['edge']['ports'])
        self.assertIn('/internal/practice', value['caddyfile'])
        self.assertIn('https://game.test.vr.internal:8080', value['caddyfile'])

    def test_LIVE_03_reject_production_automatic_https(self):
        with self.assertRaises(ValueError):
            render['bundle']('refs/heads/main', 'core', True, automatic_https=True)

    def test_LIVE_03_default_stays_manual(self):
        for ref in ('refs/heads/develop', 'refs/heads/main'):
            value = render['bundle'](ref, 'core', True)
            self.assertIn('tls /tls/public.crt /tls/public.key', value['caddyfile'])
            self.assertNotIn('caddy_data', value['compose'].get('volumes', {}))

    def test_LIVE_04_runtime_target_guard(self):
        runtime = module('runtime')
        good = ('vr-test-app', 'igotticket-516502',
                'vr-test-app@igotticket-516502.iam.gserviceaccount.com')
        runtime.validate_target(*good)
        for index, bad in enumerate(('vr-production-core', 'virtual-room-504602',
                                     'vr-production-core@igotticket-516502.iam.gserviceaccount.com')):
            args = list(good)
            args[index] = bad
            with self.assertRaises(ValueError):
                runtime.validate_target(*args)

    def test_LIVE_04_secret_binding_and_existing_refusal(self):
        runtime = module('runtime')
        self.assertEqual('projects/igotticket-516502/secrets/vr-test-game-runtime',
                         runtime.secret_resource('game'))
        for role in ('production', '../core', 'unknown'):
            with self.assertRaises(ValueError):
                runtime.secret_resource(role)
        runtime.require_empty([False] * 5)
        for values in ([True] * 5, [False, True, False, False, False]):
            with self.assertRaises(ValueError):
                runtime.require_empty(values)

    def test_LIVE_04_reject_path_or_env_injection(self):
        runtime = module('runtime')
        bundle = {'env': {'REDISCLI_AUTH': 'a' * 64}, 'files': {}}
        runtime.validate_bundle('redis', bundle)
        for bad in ({'env': {'REDISCLI_AUTH': 'a\nINJECTED=yes'}, 'files': {}},
                    {'env': {'REDISCLI_AUTH': 'a' * 64}, 'files': {'../../key': 'abc'}},
                    {'env': {'OTHER': 'a' * 64}, 'files': {}}):
            with self.assertRaises(ValueError):
                runtime.validate_bundle('redis', bad)

    def test_LIVE_04_redis_configuration_readable_by_container(self):
        # The official entrypoint drops to uid redis before reading this bind-mounted config.
        runtime = module('runtime')
        def fixture(token, role, version):
            self.assertEqual((token, version), ('synthetic', '7'))
            return '7', {'env': {key: 'a' * 64 for key in runtime.ENV_KEYS[role]}, 'files': {}}
        with patch.object(runtime, 'read_bundle', side_effect=fixture) as read:
            with patch.object(runtime, 'write_file') as write:
                runtime.materialize('synthetic', '7')
        self.assertEqual(read.call_count, 5)
        config = next(call.args for call in write.call_args_list if call.args[0].name == 'redis.conf')
        self.assertEqual(config[0], runtime.ROOT / 'data/redis.conf')
        self.assertIn(b'requirepass ' + b'a' * 64 + b'\n', config[1])
        self.assertTrue(config[2] & 0o004)
        self.assertEqual({call.args[2] for call in write.call_args_list if call.args[0].suffix == '.env'}, {0o600})

    def test_LIVE_06_mixed_pinned_versions(self):
        runtime = module('runtime')
        versions = {role: '2' if role == 'core' else '1' for role in runtime.ROLES}
        def fixture(token, role, version):
            self.assertEqual(version, versions[role])
            return version, {'env': {key: 'a' * 64 for key in runtime.ENV_KEYS[role]}, 'files': {}}
        with patch.object(runtime, 'read_bundle', side_effect=fixture) as read:
            with patch.object(runtime, 'write_file'):
                runtime.materialize('synthetic', versions)
        self.assertEqual(read.call_count, 5)

    def test_LIVE_06_reject_unpinned_maps_before_reads_or_writes(self):
        runtime = module('runtime')
        valid = {role: '1' for role in runtime.ROLES}
        for invalid in ({}, {**valid, 'production': '1'},
                        {**valid, 'core': 'latest'}, {**valid, 'core': '0'},
                        {**valid, 'core': '1/../../2'}, {**valid, 'core': 2}):
            with self.subTest(case=invalid):
                with patch.object(runtime, 'read_bundle') as read:
                    with patch.object(runtime, 'write_file') as write:
                        with self.assertRaises(ValueError):
                            runtime.materialize('synthetic', invalid)
                read.assert_not_called()
                write.assert_not_called()


if __name__ == '__main__':
    unittest.main()
