import contextlib
import base64
import importlib.util
import io
import hashlib
import json
from pathlib import Path
import tempfile
import types
import unittest
import signal
import sys
from unittest import mock


SPEC = importlib.util.spec_from_file_location('ec2_release', Path(__file__).resolve().parents[2] / 'aws/deploy-ec2-release.py')
MODULE = importlib.util.module_from_spec(SPEC)
with mock.patch.object(sys, 'path', [str(Path(SPEC.origin).parent), *sys.path]):
    SPEC.loader.exec_module(MODULE)


class Ec2ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = Path(self.directory.name)
        self.config = self.app / 'compose.json'
        self.config.write_text('{}')
        self.source = 'a' * 40
        self.old = {s: MODULE.REPOSITORY + s + ':previous' for s in MODULE.SERVICES}
        self.images = {s: MODULE.REPOSITORY + s + '@sha256:' + 'b' * 64 for s in MODULE.SERVICES}
        self.manifest = self.app / 'manifest.json'
        self.value = {'source': self.source, 'images': self.images, 'previous_images': self.old,
                      'baseline_existing_empty_schema': True, 'api_origin': 'http://43.200.227.2:8080',
                      'frontend_origin': 'http://43.200.227.2:5173',
                      'reviewed_schema_sha256': hashlib.sha256(b'3').hexdigest()}
        self.baseline = False
        self.empty = True
        self.calls = []
        self.fail_start = False
        self.deadline_after_change = False
        self.deployed = False

    def inspect(self, name):
        if name.startswith(MODULE.REPOSITORY):
            return {'Id': 'new-image', 'Config': {'Labels': {'org.opencontainers.image.revision': self.source}}}
        service = name.removeprefix('ticketing-')
        return {'Id': service + '-original', 'Image': 'new-image' if self.deployed else 'old-' + service,
                'Config': {'Image': self.old.get(service, service), 'Env': ['POSTGRES_USER=ticketing', 'POSTGRES_DB=ticketing'],
                           'Labels': {'com.docker.compose.project': 'virtual_room',
                                      'com.docker.compose.project.config_files': str(self.config)}}}

    def sql(self, query):
        if 'pg_tables' in query and 'flyway_schema_history' in query:
            return '0' if self.baseline else '1'
        if 'string_agg' in query:
            return 'bookings,concerts,inquiries,seats,users'
        if 'SELECT (SELECT count(*)' in query:
            return '0' if self.empty else '1'
        if "version='3'" in query:
            return '1'
        if "type='BASELINE'" in query:
            return '1'
        if "type='SQL'" in query:
            return '0'
        return '3'

    def fake_run(self, command, stage, **kwargs):
        self.calls.append((command, stage))
        if stage == 'application_start_failed' and self.fail_start:
            raise RuntimeError(stage)
        if stage in ('initial_backend_start_failed', 'application_start_failed'):
            self.deployed = True
            if self.deadline_after_change:
                signal.raise_signal(signal.SIGALRM)
        if stage == 'rollback_failed':
            self.deployed = False
        return b''

    def fake_process(self, command, **kwargs):
        self.assertIn('pg_dump', command)
        kwargs['stdout'].write(b'test-backup-marker')
        return types.SimpleNamespace(returncode=0)

    def execute(self, apply=False):
        self.manifest.write_text(json.dumps(self.value))
        args = ['release', '--manifest', str(self.manifest)] + (['--apply'] if apply else [])
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(MODULE, 'APP', self.app))
            stack.enter_context(mock.patch.object(MODULE, 'inspect', side_effect=self.inspect))
            stack.enter_context(mock.patch.object(MODULE, 'sql', side_effect=self.sql))
            stack.enter_context(mock.patch.object(MODULE, 'healthy', return_value=True))
            stack.enter_context(mock.patch.object(MODULE, 'wait_backend'))
            stack.enter_context(mock.patch.object(MODULE, 'wait_frontend'))
            stack.enter_context(mock.patch.object(MODULE, 'smoke'))
            stack.enter_context(mock.patch.object(MODULE, 'registry_password', return_value=b''))
            stack.enter_context(mock.patch.object(MODULE.subprocess, 'run', side_effect=self.fake_process))
            stack.enter_context(mock.patch.object(MODULE.shutil, 'disk_usage', return_value=mock.Mock(free=8 * 1024**3)))
            stack.enter_context(mock.patch.object(MODULE, 'run', side_effect=self.fake_run))
            stack.enter_context(mock.patch('sys.argv', args))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            previous_umask = MODULE.os.umask(0o077)
            self.addCleanup(MODULE.os.umask, previous_umask)
            return MODULE.main()

    def test_dry_run_does_not_pull_backup_or_start_containers(self):
        self.execute()
        self.assertEqual(self.calls, [])
        self.assertFalse((self.app / 'releases').exists())

    def test_AWS_CI_04_deadline_after_change_allows_rollback(self):
        self.deadline_after_change = True
        with self.assertRaisesRegex(RuntimeError, '^deployment_deadline_exceeded$'):
            with MODULE.deployment_deadline(600):
                self.execute(apply=True)
        self.assertFalse(self.deployed)
        self.assertTrue(any(stage == 'rollback_failed' for _, stage in self.calls))
        self.assertEqual(signal.alarm(0), 0)

    def test_AWS_CI_04_individual_command_timeout_is_sanitized(self):
        import subprocess
        with mock.patch.object(MODULE.subprocess, 'run', side_effect=subprocess.TimeoutExpired(['private-canary'], 60)) as process:
            with self.assertRaisesRegex(RuntimeError, '^command_stage_timeout$'):
                MODULE.run(['docker', 'inspect', 'private-canary'], 'command_stage')
        self.assertEqual(process.call_args.kwargs['timeout'], 60)

    def test_AWS_CI_04_regular_failure_cancels_forward_alarm_before_rollback(self):
        original = self.fake_run

        def partial_start(command, stage, **kwargs):
            if stage == 'application_start_failed':
                self.deployed = True
                raise RuntimeError('application_start_failed')
            if stage == 'rollback_failed':
                self.assertEqual(signal.alarm(0), 0)
            return original(command, stage, **kwargs)

        with mock.patch.object(self, 'fake_run', side_effect=partial_start):
            with self.assertRaisesRegex(RuntimeError, '^application_start_failed$'):
                with MODULE.deployment_deadline(600):
                    self.execute(apply=True)
        self.assertFalse(self.deployed)
        self.assertTrue(any(stage == 'rollback_failed' for _, stage in self.calls))

    def test_other_registry_is_rejected_before_docker(self):
        self.value['images']['backend'] = 'unreviewed.invalid/backend@sha256:' + 'b' * 64
        with self.assertRaisesRegex(RuntimeError, '^invalid_image$'):
            self.execute(apply=True)
        self.assertEqual(self.calls, [])

    def test_changed_deployment_is_rejected_before_mutation(self):
        self.value['previous_images'] = dict(self.old, backend='different')
        with self.assertRaisesRegex(RuntimeError, '^deployment_changed_since_review$'):
            self.execute(apply=True)
        self.assertEqual(self.calls, [])

    def test_nonempty_unversioned_database_is_not_silently_baselined(self):
        self.baseline = True
        self.empty = False
        with self.assertRaisesRegex(RuntimeError, '^baseline_requires_empty_tables$'):
            self.execute(apply=True)
        self.assertFalse((self.app / 'releases').exists())

    def test_baseline_requires_manifest_consent(self):
        self.baseline = True
        self.value['baseline_existing_empty_schema'] = False
        with self.assertRaisesRegex(RuntimeError, '^baseline_requires_explicit_review$'):
            self.execute(apply=True)

    def test_schema_drift_is_rejected_before_backup_or_mutation(self):
        self.baseline = True
        self.value['reviewed_schema_sha256'] = '0' * 64
        with self.assertRaisesRegex(RuntimeError, '^schema_changed_since_review$'):
            self.execute(apply=True)
        self.assertFalse((self.app / 'releases').exists())

    def test_subprocess_failure_does_not_expose_stderr(self):
        with mock.patch.object(MODULE.subprocess, 'run', return_value=mock.Mock(returncode=1, stderr=b'private-marker')):
            with self.assertRaisesRegex(RuntimeError, '^image_pull_failed$'):
                MODULE.run(['docker', 'pull'], 'image_pull_failed')

    def test_registry_auth_for_other_account_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError, '^unreviewed_registry_auth$'):
            MODULE.decode_registry_auth({'authorizationData': [{'proxyEndpoint': 'https://unreviewed.invalid'}]})

    def test_registry_auth_must_use_expected_username(self):
        with self.assertRaisesRegex(RuntimeError, '^invalid_registry_auth$'):
            MODULE.decode_registry_auth({'authorizationData': [{'proxyEndpoint': 'https://' + MODULE.REPOSITORY.split('/')[0],
                                                               'authorizationToken': base64.b64encode(b'unrelated').decode()}]})

    def test_DEMO_06_same_origin_https_is_allowed(self):
        self.assertIsNone(MODULE.validate_origins('https://demo.example.invalid', 'https://demo.example.invalid'))

    def test_DEMO_06_existing_http_baseline_remains_reviewed(self):
        self.assertIsNone(MODULE.validate_origins('http://43.200.227.2:5173', 'http://43.200.227.2:8080'))

    def test_DEMO_06_mixed_origins_credentials_and_paths_are_refused(self):
        pairs = [('https://demo.example.invalid', 'https://other.example.invalid'),
                 ('https://user@demo.example.invalid', 'https://user@demo.example.invalid'),
                 ('https://demo.example.invalid/api', 'https://demo.example.invalid/api'),
                 ('https://demo.example.invalid?q=x', 'https://demo.example.invalid?q=x'),
                 ('https://demo.example.invalid:443', 'https://demo.example.invalid:443'),
                 ('http://public.example.invalid', 'http://public.example.invalid')]
        for frontend, api in pairs:
            with self.assertRaisesRegex(RuntimeError, '^unreviewed_application_origins$'):
                MODULE.validate_origins(frontend, api)

    def test_DEMO_06_https_dns_must_point_only_to_current_app(self):
        answer = [(2, 1, 6, '', ('43.200.227.2', 443))]
        with mock.patch.object(MODULE.socket, 'getaddrinfo', return_value=answer):
            self.assertIsNone(MODULE.validate_dns('https://demo.example.invalid'))

    def test_DEMO_06_dns_cannot_route_release_to_private_or_other_hosts(self):
        for address in ['127.0.0.1', '169.254.169.254', '203.0.113.1']:
            answer = [(2, 1, 6, '', (address, 443))]
            with mock.patch.object(MODULE.socket, 'getaddrinfo', return_value=answer):
                with self.assertRaisesRegex(RuntimeError, '^https_dns_not_current_app$'):
                    MODULE.validate_dns('https://demo.example.invalid')

    def test_initial_baseline_is_followed_by_false_and_data_containers_are_preserved(self):
        self.baseline = True
        self.execute(apply=True)
        releases = list((self.app / 'releases').iterdir())
        self.assertEqual(len(releases), 1)
        release = releases[0]
        initial = json.loads((release / 'baseline.json').read_text())
        final = json.loads((release / 'compose.json').read_text())
        self.assertEqual(initial['services']['backend']['environment']['SPRING_FLYWAY_BASELINE_ON_MIGRATE'], 'true')
        self.assertEqual(final['services']['backend']['environment']['SPRING_FLYWAY_BASELINE_ON_MIGRATE'], 'false')
        stages = [stage for _, stage in self.calls]
        self.assertLess(stages.index('database_backup_invalid'), stages.index('initial_backend_start_failed'))
        self.assertLess(stages.index('initial_backend_start_failed'), stages.index('application_start_failed'))
        result = json.loads((release / 'result.json').read_text())
        self.assertTrue(result['data_containers_preserved'])
        for command, stage in self.calls:
            if 'start_failed' in stage:
                self.assertIn('--no-deps', command)
                self.assertNotIn('postgres', command)
                self.assertNotIn('redis', command)

    def test_seed_skip_reports_history_instead_of_this_runs_baseline_mode(self):
        self.baseline = False
        self.execute(apply=True)
        release = next((self.app / 'releases').iterdir())
        result = json.loads((release / 'result.json').read_text())
        self.assertTrue(result['development_seed_skipped'])

    def test_start_failure_rolls_back_pinned_images_without_restoring_database(self):
        self.baseline = True
        self.fail_start = True
        with self.assertRaisesRegex(RuntimeError, '^application_start_failed$'):
            self.execute(apply=True)
        rollback = [(command, stage) for command, stage in self.calls if stage == 'rollback_failed']
        self.assertEqual(len(rollback), 1)
        override = next(Path(arg) for arg in rollback[0][0] if arg.endswith('/rollback-compose.json'))
        payload = json.loads(override.read_text())
        self.assertEqual({s: payload['services'][s]['image'] for s in MODULE.SERVICES}, self.old)
        self.assertFalse(self.deployed)
        self.assertFalse(any('pg_restore' in command and '--list' not in command for command, _ in self.calls))


if __name__ == '__main__':
    unittest.main()
