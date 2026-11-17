import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest import mock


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


if __name__ == '__main__':
    unittest.main()
