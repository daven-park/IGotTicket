import importlib.util
import io
import json
from pathlib import Path
import subprocess
import unittest
from unittest import mock
import urllib.error


SPEC = importlib.util.spec_from_file_location('demo_operations', Path(__file__).resolve().parents[2] / 'aws/demo/operations.py')
OPS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(OPS)


class DemoOperationsTests(unittest.TestCase):
    def database(self, role='USER', digest=None):
        pg = mock.Mock()
        pg.query.return_value = json.dumps({'role': role, 'email_sha256': digest or 'a' * 64})
        return pg

    def test_DEMO_02_preview_never_updates_user(self):
        pg = self.database()
        result = OPS.promote(pg, 7, 'a' * 64, apply=False)
        self.assertFalse(result['changed'])
        self.assertTrue(result['matched'])
        self.assertEqual(pg.query.call_count, 1)
        self.assertNotIn('UPDATE', pg.query.call_args.args[0])

    def test_DEMO_02_wrong_account_refused_before_write(self):
        pg = self.database(digest='b' * 64)
        with self.assertRaisesRegex(RuntimeError, '^account_identity_mismatch$'):
            OPS.promote(pg, 7, 'a' * 64, apply=True)
        self.assertEqual(pg.query.call_count, 1)

    def test_DEMO_02_invalid_id_and_digest_cannot_enter_sql(self):
        pg = self.database()
        for identifier, digest in [(0, 'a' * 64), (7, "x' OR true"), (-3, 'a' * 64)]:
            with self.assertRaises(ValueError):
                OPS.promote(pg, identifier, digest, apply=True)
        pg.query.assert_not_called()

    def test_DEMO_02_apply_is_a_single_identity_checked_update(self):
        pg = self.database()
        pg.query.side_effect = [pg.query.return_value, '1']
        result = OPS.promote(pg, 7, 'a' * 64, apply=True)
        self.assertTrue(result['changed'])
        mutation = pg.query.call_args.args[0]
        self.assertIn("role = 'USER'", mutation)
        self.assertIn('id = 7', mutation)
        self.assertIn('a' * 64, mutation)

    def test_DEMO_02_existing_admin_is_idempotent(self):
        pg = self.database(role='ADMIN')
        result = OPS.promote(pg, 7, 'a' * 64, apply=True)
        self.assertFalse(result['changed'])
        self.assertEqual(pg.query.call_count, 1)

    def test_DEMO_03_drop_cannot_target_source_or_external_database(self):
        pg = mock.Mock()
        for name in ['ticketing', 'postgres', 'someone_else', 'vr_restore_bad;DROP DATABASE ticketing']:
            with self.assertRaises(ValueError):
                OPS.drop_owned_restore(pg, name, created_by_this_run=True)
        pg.query.assert_not_called()

    def test_DEMO_03_unowned_scratch_is_not_dropped(self):
        pg = mock.Mock()
        with self.assertRaisesRegex(RuntimeError, '^restore_database_not_owned$'):
            OPS.drop_owned_restore(pg, 'vr_restore_' + 'a' * 32, created_by_this_run=False)
        pg.query.assert_not_called()

    def test_DEMO_03_owned_scratch_cleanup_has_exact_target(self):
        pg = mock.Mock()
        name = 'vr_restore_' + 'a' * 32
        OPS.drop_owned_restore(pg, name, created_by_this_run=True)
        self.assertEqual(pg.query.call_args.args[0], 'DROP DATABASE "' + name + '" WITH (FORCE)')

    def test_DEMO_03_command_failure_never_exposes_database_or_secret_output(self):
        response = subprocess.CompletedProcess([], 1, b'private-db-row', b'private-auth-value')
        with mock.patch.object(OPS.subprocess, 'run', return_value=response):
            with self.assertRaisesRegex(RuntimeError, '^restore_failed$'):
                OPS.command(['docker', 'exec'], 'restore_failed')


class JourneySafetyTests(unittest.TestCase):
    def module(self):
        spec = importlib.util.spec_from_file_location('demo_journey', Path(__file__).resolve().parents[2] / 'aws/demo/journey.py')
        module = importlib.util.module_from_spec(spec)
        with mock.patch.dict('sys.modules', {'operations': OPS}):
            spec.loader.exec_module(module)
        return module

    def test_DEMO_04_credentials_cannot_be_sent_to_public_plaintext_origin(self):
        module = self.module()
        with self.assertRaisesRegex(ValueError, '^loopback_api_required$'):
            module.Client('http://public.example.invalid:8080')

    def test_DEMO_04_http_failure_does_not_surface_response_or_credentials(self):
        module = self.module()
        client = module.Client()
        error = urllib.error.HTTPError('http://127.0.0.1:8080/api/auth/login', 500, 'private-marker', {}, io.BytesIO(b'private-row'))
        with mock.patch.object(module.urllib.request, 'urlopen', side_effect=error):
            with self.assertRaisesRegex(RuntimeError, '^api_status_500$'):
                client.request('POST', '/api/auth/login', {'password': 'not-a-credential'})

    def test_DEMO_04_cleanup_cannot_target_an_unverified_account(self):
        module = self.module()
        pg = mock.Mock()
        for identifier, digest in [(0, 'a' * 64), (7, 'invalid')]:
            with self.assertRaises(ValueError):
                module.cleanup_owned_user(pg, identifier, digest)
        pg.query.assert_not_called()

    def test_DEMO_04_consumed_session_is_already_clean_only_when_snapshot_is_gone(self):
        module = self.module()
        client = mock.Mock()
        client.request.side_effect = [RuntimeError('api_status_404'), RuntimeError('api_status_404')]
        module.exit_session(client, 'a' * 32)
        self.assertEqual(client.request.call_count, 2)

    def test_DEMO_04_exit_error_is_not_hidden(self):
        module = self.module()
        client = mock.Mock()
        client.request.side_effect = RuntimeError('api_status_500')
        with self.assertRaisesRegex(RuntimeError, '^api_status_500$'):
            module.exit_session(client, 'a' * 32)

    def test_DEMO_04_successful_exit_must_remove_snapshot(self):
        module = self.module()
        client = mock.Mock()
        client.request.side_effect = [None, {'status': 'READY'}]
        with self.assertRaisesRegex(RuntimeError, '^demo_session_cleanup_failed$'):
            module.exit_session(client, 'a' * 32)


class EdgeConfigurationTests(unittest.TestCase):
    def module(self):
        spec = importlib.util.spec_from_file_location('demo_edge', Path(__file__).resolve().parents[2] / 'aws/demo/edge-config.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_DEMO_05_hostname_cannot_inject_caddy_configuration(self):
        module = self.module()
        for hostname in ['localhost', '43.200.227.2', 'demo.example.invalid\nrespond bad', 'https://demo.example.invalid']:
            with self.assertRaises(ValueError):
                module.configuration(hostname, 'caddy@sha256:' + 'a' * 64)

    def test_DEMO_05_only_official_digest_pinned_proxy_image_is_accepted(self):
        module = self.module()
        for image in ['caddy:latest', 'unreviewed/caddy@sha256:' + 'a' * 64]:
            with self.assertRaises(ValueError):
                module.configuration('demo.example.invalid', image)

    def test_DEMO_05_api_prefix_sse_and_data_boundaries_are_preserved(self):
        module = self.module()
        config = module.configuration('demo.example.invalid', 'caddy@sha256:' + 'a' * 64)
        text = config['caddyfile']
        self.assertIn('@api path /api /api/*', text)
        self.assertNotIn('handle_path', text)
        self.assertIn('flush_interval -1', text)
        self.assertIn('output discard', text)
        compose = config['compose']
        self.assertEqual(set(compose['services']), {'edge'})
        self.assertEqual(compose['services']['edge']['ports'], ['80:80', '443:443'])
        self.assertEqual(compose['services']['edge']['logging']['driver'], 'none')
        self.assertEqual(compose['networks']['app']['name'], 'virtual_room_default')


if __name__ == '__main__':
    unittest.main()
