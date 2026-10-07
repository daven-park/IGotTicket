import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

SPEC = importlib.util.spec_from_file_location('publisher', Path(__file__).parents[1] / 'publish-phase7-diagnostic-image.py')
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)
ENV = {'GITHUB_ACTIONS': 'true', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
       'GITHUB_REPOSITORY': 'daven-park/virtual_room_test', 'GITHUB_REF': 'refs/heads/daven-park/phase7-single-pod-capacity',
       'PHASE7_PUBLICATION_APPROVED': 'true', 'GITHUB_SHA': 'a' * 40, 'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1'}
PROFILE = {'backend_source_revision': 'b' * 40, 'backend_app_jar_sha256': 'c' * 64, 'java_agent_sha256': 'd' * 64}


class PublicationTests(unittest.TestCase):
    def test_context_denies_automatic_events_production_other_repos_and_unapproved_runs(self):
        for key, value in (('GITHUB_EVENT_NAME', 'push'), ('GITHUB_EVENT_NAME', 'pull_request'),
                           ('GITHUB_REF', 'refs/heads/main'), ('GITHUB_REPOSITORY', 'other/repo'),
                           ('PHASE7_PUBLICATION_APPROVED', 'false'), ('GITHUB_SHA', 'PRIVATE-SENTINEL'),
                           ('GITHUB_RUN_ID', '0'), ('GITHUB_RUN_ATTEMPT', '../value')):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError), patch.object(p, 'command') as command:
                p.contract({**ENV, key: value})
                command.assert_not_called()

    def test_cli_context_validation_fails_main_and_prevents_successful_skipped_parent(self):
        for ref, expected in (('refs/heads/main', 2), (ENV['GITHUB_REF'], 0)):
            with tempfile.TemporaryDirectory() as directory:
                stream = io.StringIO()
                with patch.dict(os.environ, {**ENV, 'GITHUB_REF': ref}), patch.object(p.platform, 'system', return_value='Linux'), patch.object(p.platform, 'machine', return_value='x86_64'), patch.object(p, 'command') as command, patch('sys.argv', ['publisher', 'validate', '--work-dir', directory]), contextlib.redirect_stdout(stream):
                    self.assertEqual(p.main(), expected)
                    command.assert_not_called()
                result = json.loads(stream.getvalue())
                self.assertEqual(result['passed'], expected == 0)
                self.assertEqual(result['stage'], 'context')
                if expected:
                    self.assertEqual(result['failure_code'], 'publication_context_rejected')
                self.assertTrue((Path(directory) / 'context-summary.json').is_file())
                self.assertFalse((Path(directory) / 'publication-summary.json').exists())

    def test_mac_platform_rejected(self):
        with patch.object(p.platform, 'system', return_value='Darwin'), self.assertRaisesRegex(ValueError, 'publication_platform_rejected'):
            p.contract(ENV)

    def fixture(self, work):
        result = {'source_revision': ENV['GITHUB_SHA'], 'backend_source_revision': PROFILE['backend_source_revision'],
                  'backend_app_jar_sha256': PROFILE['backend_app_jar_sha256'], 'java_agent_sha256': PROFILE['java_agent_sha256'],
                  'source_verified': True, 'prepared': True, 'passed': True, 'PRIVATE-FIELD': 'PRIVATE-SENTINEL'}
        (work / 'preparation-summary.json').write_text(json.dumps(result))

    def check_publish(self, work, report, command, manifest):
        with patch.object(p, 'contract', return_value=(PROFILE, {})), patch.object(p.image, 'sha', side_effect=[PROFILE['backend_app_jar_sha256'], PROFILE['java_agent_sha256']]), patch.object(p, 'command', side_effect=command), patch.object(p, 'manifest', side_effect=manifest), patch.object(p.image, 'build', return_value={'local_tag': 'phase7-local:test', 'local_image_id': 'sha256:' + 'e' * 64}), patch.object(p, 'verify', return_value={'RepoDigests': [p.HOST + '/' + p.REPO + '@sha256:' + 'f' * 64]}):
            p.publish(work, ENV, report)

    def test_existing_tag_rejected_before_build_push_or_login(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d); self.fixture(work)
            calls = []
            def command(stage, args, **kwargs):
                calls.append(stage); return 'PRIVATE-TOKEN'
            with self.assertRaisesRegex(ValueError, 'publication_tag_already_exists'):
                self.check_publish(work, {'passed': False}, command, lambda *a: ('sha256:' + 'f' * 64, {}))
            self.assertEqual(calls, ['authenticate'])

    def test_successful_publish_checks_manifest_and_pull_preserves_only_allowlisted_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d); self.fixture(work); calls = []
            def command(stage, args, **kwargs):
                calls.append((stage, args)); return 'PRIVATE-TOKEN' if stage == 'authenticate' else ''
            def manifest(ref, token):
                if ref.startswith('phase7-') and not any(x[0] == 'push' for x in calls):
                    raise urllib.error.HTTPError('PRIVATE-URL', 404, 'PRIVATE-MESSAGE', {}, None)
                return 'sha256:' + 'f' * 64, {'config': {'digest': 'sha256:' + 'e' * 64}}
            report = {'passed': False, 'pushed': False}
            self.check_publish(work, report, command, manifest)
            self.assertTrue(report['passed']); self.assertTrue(report['pushed'])
            self.assertTrue(report['temporary_registry_config_removed'])
            self.assertTrue(any(stage == 'pull_verify' for stage, _ in calls))
            self.assertNotIn('PRIVATE', json.dumps(report))
            self.assertRegex(report['diagnostic_image'], r'@sha256:[0-9a-f]{64}$')

    def test_push_failure_never_inherits_prepare_pass_and_cleans_auth(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d); self.fixture(work); directories = []
            def command(stage, args, **kwargs):
                if '--config' in args: directories.append(Path(args[args.index('--config') + 1]))
                if stage == 'push': raise subprocess.CalledProcessError(1, ['PRIVATE-COMMAND'], output='Unauthenticated PRIVATE-SENTINEL')
                return 'PRIVATE-TOKEN' if stage == 'authenticate' else ''
            report = {'passed': False, 'pushed': False}
            with self.assertRaises(subprocess.CalledProcessError):
                self.check_publish(work, report, command, lambda *a: (_ for _ in ()).throw(urllib.error.HTTPError('PRIVATE-URL', 404, 'PRIVATE-MESSAGE', {}, None)))
            self.assertFalse(report['passed']); self.assertFalse(report['pushed'])
            self.assertTrue(report['temporary_registry_config_removed'])
            self.assertTrue(directories); self.assertTrue(all(not x.exists() for x in directories))
            self.assertNotIn('PRIVATE', json.dumps(report))

    def test_manifest_digest_failure_preserves_completed_push_without_success(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d); self.fixture(work); count = 0
            def manifest(*args):
                nonlocal count
                count += 1
                if count == 1: raise urllib.error.HTTPError('PRIVATE', 404, 'PRIVATE', {}, None)
                return 'sha256:' + 'f' * 64, {'config': {'digest': 'sha256:' + '0' * 64}}
            report = {'passed': False, 'pushed': False}
            with self.assertRaisesRegex(ValueError, 'publication_registry_config_mismatch'):
                self.check_publish(work, report, lambda stage, *a, **k: 'PRIVATE-TOKEN' if stage == 'authenticate' else '', manifest)
            self.assertTrue(report['pushed']); self.assertFalse(report['passed'])
            self.assertTrue(report['temporary_registry_config_removed'])

    def test_cli_failure_emits_safe_stage_status_and_byte_counts(self):
        for stdout, stderr in (('Unauthenticated PRIVATE-SENTINEL', 'Forbidden PRIVATE-SENTINEL'), (b'Unauthenticated PRIVATE-SENTINEL', b'Forbidden PRIVATE-SENTINEL')):
            error = subprocess.CalledProcessError(1, ['PRIVATE-COMMAND'], output=stdout, stderr=stderr)
            error.publication_stage = 'push'
            with tempfile.TemporaryDirectory() as d:
                stream = io.StringIO()
                with patch.object(p, 'publish', side_effect=error), patch('sys.argv', ['publisher', 'publish', '--work-dir', d]), contextlib.redirect_stdout(stream):
                    self.assertEqual(p.main(), 2)
                report = json.loads(stream.getvalue())
                self.assertFalse(report['passed']); self.assertEqual(report['stage'], 'push')
                self.assertIn('authentication_failed', report['diagnostic']['command_indicators'])
                self.assertIn('permission_denied', report['diagnostic']['command_indicators'])
                self.assertNotIn('PRIVATE', stream.getvalue())
                self.assertEqual(json.loads((Path(d) / 'publication-summary.json').read_text()), report)

    def test_prepared_checksum_mismatch_stops_before_credentials(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d); self.fixture(work)
            with patch.object(p, 'contract', return_value=(PROFILE, {})), patch.object(p.image, 'sha', return_value='0' * 64), patch.object(p, 'command') as command:
                with self.assertRaisesRegex(ValueError, 'publication_prepared_checksum_mismatch'):
                    p.publish(work, ENV, {'passed': False})
                command.assert_not_called()
