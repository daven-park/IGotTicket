import contextlib
import importlib.util
import io
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


SPEC = importlib.util.spec_from_file_location('ec2_release', Path(__file__).resolve().parents[2] / 'aws/deploy-ec2-release.py')
MODULE = importlib.util.module_from_spec(SPEC)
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

    def inspect(self, name):
        if name.startswith(MODULE.REPOSITORY):
            return {'Id': 'new-image', 'Config': {'Labels': {'org.opencontainers.image.revision': self.source}}}
        service = name.removeprefix('ticketing-')
        return {'Id': service + '-original', 'Image': 'new-image',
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
        return '3'

    def fake_run(self, command, stage, **kwargs):
        self.calls.append((command, stage))
        if stage == 'application_start_failed' and self.fail_start:
            raise RuntimeError(stage)
        return b''

    def execute(self, apply=False):
        self.manifest.write_text(json.dumps(self.value))
        args = ['release', '--manifest', str(self.manifest)] + (['--apply'] if apply else [])
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(MODULE, 'APP', self.app))
            stack.enter_context(mock.patch.object(MODULE, 'inspect', side_effect=self.inspect))
            stack.enter_context(mock.patch.object(MODULE, 'sql', side_effect=self.sql))
            stack.enter_context(mock.patch.object(MODULE, 'healthy', return_value=True))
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


if __name__ == '__main__':
    unittest.main()
