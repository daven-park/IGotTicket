"""CD-12 and CD-13 adapter and operator contracts with fake commands."""
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import deploy
from test_cicd import db_approval, db_release, state
from test_io import module

NOW = datetime(2026, 12, 7, 1, tzinfo=timezone.utc)
KUBECTL = ['kubectl', '--context', 'gke_igotticket-516502_asia-northeast3-a_vr-test-gke',
           '--namespace', 'vr-test-gke']


class DBApprovalIO(unittest.TestCase):
    def test_rbac_grants_only_get_on_the_db_approval_configmap(self):
        resources = module('cicd').rbac_manifest()['items']
        rules = [rule for item in resources for rule in item.get('rules', [])
                 if 'configmaps' in rule['resources'] and 'gke-db-approval' in rule.get('resourceNames', [])]
        self.assertEqual(rules, [{'apiGroups': [''], 'resources': ['configmaps'],
                                  'resourceNames': ['gke-db-approval'], 'verbs': ['get']}])

    def test_db_approval_adapter_handles_not_found_invalid_data_and_transport_errors(self):
        valid = json.dumps(db_approval())
        for raw, expected in [(b'', None), (b'{}', None),
                              (json.dumps({'data': {'approval': 'bad'}}).encode(), None),
                              (json.dumps({'data': {'approval': valid[:-1] + ', "schema": 1}'}}).encode(), None),
                              (json.dumps({'data': {'approval': valid}}).encode(), db_approval())]:
            with self.subTest(expected_valid=expected is not None):
                with patch.object(deploy.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, raw)) as run:
                    self.assertEqual(deploy.Backend().load_approval(), expected)
                self.assertEqual(run.call_args.args[0], KUBECTL + [
                    'get', 'configmap', 'gke-db-approval', '--ignore-not-found', '-o', 'json'])
        for error in [subprocess.CompletedProcess([], 1, b'', b'private'),
                      subprocess.TimeoutExpired([], 90), FileNotFoundError()]:
            with patch.object(deploy.subprocess, 'run', side_effect=[error]):
                with self.assertRaisesRegex(RuntimeError, '^kubernetes_operation_failed$'):
                    deploy.Backend().load_approval()

    def test_only_migration_rollback_exports_workflow_restore_review(self):
        for migration in (False, True):
            with tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / 'output'
                output.touch()
                response = io.StringIO()
                with patch.dict(deploy.os.environ, {'GITHUB_OUTPUT': str(output)}):
                    with contextlib.redirect_stdout(response):
                        deploy.report_failure(deploy.cicd.DeploymentFailed(
                            'rollback_not_verified', db_restore_review=migration))
                self.assertEqual(output.read_text(), 'db_restore_review=true\n' if migration else '')
                self.assertEqual(json.loads(response.getvalue())['gke_develop'],
                                 'DB_RESTORE_REVIEW' if migration else 'FAILED')
        workflow = Path(__file__).resolve().parents[2] / '.github/workflows/gke-deploy.yml'
        self.assertIn('steps.rollout.outputs.db_restore_review', workflow.read_text(encoding='utf-8'))
        self.assertIn('**DB_RESTORE_REVIEW**', workflow.read_text(encoding='utf-8'))

    def test_deploy_without_github_output_reports_without_keyerror(self):
        response = io.StringIO()
        with patch.dict(deploy.os.environ, {}, clear=True), contextlib.redirect_stdout(response):
            deploy.report_failure(deploy.cicd.DeploymentFailed(
                'rollback_not_verified', db_restore_review=True))
        self.assertEqual(json.loads(response.getvalue()),
                         {'gke_develop': 'DB_RESTORE_REVIEW', 'details_omitted': True})


class DBReleaseTool(unittest.TestCase):
    def setUp(self):
        self.tool = module('db_release')
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name).resolve()

    def test_db_release_backup_streams_both_databases_and_records_sha256(self):
        dumps = {'ticketing': b'PGDMP\x00core', 'practice': b'PGDMP\x00game'}
        commands = []

        def run(command, **kwargs):
            if command[0] == 'git':
                return subprocess.CompletedProcess(command, 128, b'', b'fatal: not a git repository')
            self.assertEqual(command[:len(KUBECTL)], KUBECTL)
            args = command[len(KUBECTL):]
            database = args[-1]
            self.assertEqual(args, ['exec', 'data-0', '-c', 'postgres', '--',
                                    'pg_dump', '--format=custom', '--no-password', '-U', 'postgres', '-d', database])
            commands.append(database)
            kwargs['stdout'].write(dumps[database])
            return subprocess.CompletedProcess(command, 0)

        summary = self.tool.backup(self.directory, now=NOW, run=run)
        self.assertEqual(commands, ['ticketing', 'practice'])
        expected = []
        for label, database in [('core', 'ticketing'), ('game', 'practice')]:
            path = self.directory / f'{label}-20261207T010000Z.dump'
            self.assertEqual(path.read_bytes(), dumps[database])
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            expected.append(dict(database=label, sha256=hashlib.sha256(dumps[database]).hexdigest(),
                                 bytes=len(dumps[database]), backed_up_at='2026-12-07T01:00:00Z'))
        self.assertEqual(summary, {'backups': expected})

    def test_db_release_approve_writes_the_configmap_from_live_state(self):
        release_file = self.directory / 'release.json'
        release_file.write_text(json.dumps(db_release()))
        backup_summary = self.directory / 'backup-summary.json'
        backups = db_approval()['backups']
        backups[0]['backed_up_at'] = '2026-12-04T01:00:00Z'
        backup_summary.write_text(json.dumps({'backups': backups}))
        live = state()
        live['verified']['migration_fingerprint'] = 'f' * 64
        commands = []

        def run(command, **kwargs):
            self.assertEqual(command[:len(KUBECTL)], KUBECTL)
            args = command[len(KUBECTL):]
            commands.append(args)
            if args[0] == 'get':
                self.assertEqual(args, ['get', 'configmap', 'gke-release-state', '-o', 'json'])
                return subprocess.CompletedProcess(command, 0, json.dumps({
                    'data': {'state.json': json.dumps(live)}}).encode())
            self.assertEqual(args, ['apply', '-f', '-'])
            return subprocess.CompletedProcess(command, 0)

        with patch.object(self.tool.subprocess, 'run', side_effect=run) as fake:
            result = self.tool.approve(release_file, backup_summary, 'operator', now=NOW, run=fake)
        self.assertEqual([args[0] for args in commands], ['get', 'apply'])
        applied = json.loads(fake.call_args.kwargs['input'])
        self.assertEqual(result, applied)
        self.assertEqual({key: value for key, value in applied.items() if key != 'data'},
                         {'apiVersion': 'v1', 'kind': 'ConfigMap',
                          'metadata': {'name': 'gke-db-approval', 'namespace': 'vr-test-gke'}})
        self.assertEqual(set(applied['data']), {'approval'})
        self.assertEqual(json.loads(applied['data']['approval']),
                         {**db_approval(), 'from_fingerprint': 'f' * 64, 'backups': backups,
                          'approved_at': '2026-12-07T01:00:00Z'})

    def test_db_release_approve_rejects_a_stale_backup_summary(self):
        release_file = self.directory / 'release.json'
        release_file.write_text(json.dumps(db_release()))
        backup_summary = self.directory / 'backup-summary.json'
        for stamp in ('2026-12-04T00:59:59.999999999Z', '2026-12-07T01:00:00.000000001Z'):
            with self.subTest(backed_up_at=stamp):
                backups = db_approval()['backups']
                backups[1]['backed_up_at'] = stamp
                backup_summary.write_text(json.dumps({'backups': backups}))
                run = Mock()
                with self.assertRaisesRegex(ValueError, '^db_backup_outside_validity_period$'):
                    self.tool.approve(release_file, backup_summary, 'operator', now=NOW, run=run)
                run.assert_not_called()

    def test_db_release_restore_requires_the_matching_checksum(self):
        dump = self.directory / 'game-20261207T010000Z.dump'
        raw = b'PGDMP\x00synthetic'
        dump.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        backup_summary = self.directory / 'backup-summary.json'
        backups = db_approval()['backups']
        backups[1].update(sha256=sha, bytes=len(raw))
        backup_summary.write_text(json.dumps({'backups': backups}))
        commands = []

        def run(command, **kwargs):
            commands.append(command)
            self.assertEqual(kwargs['stdin'].read(), raw)
            return subprocess.CompletedProcess(command, 0)

        with self.assertRaisesRegex(ValueError, '^backup_checksum_mismatch$'):
            self.tool.restore(dump, 'game', '0' * 64, backup_summary=backup_summary, run=run)
        self.assertEqual(commands, [])
        self.tool.restore(dump, 'game', sha, backup_summary=backup_summary, run=run)
        self.assertEqual(commands, [KUBECTL + ['exec', '-i', 'data-0', '-c', 'postgres', '--',
                         'pg_restore', '--clean', '--if-exists', '--single-transaction', '--no-password',
                         '-U', 'postgres', '-d', 'practice']])

    def test_db_release_restore_refuses_a_dump_for_another_database(self):
        raw = b'PGDMP\x00synthetic'
        sha = hashlib.sha256(raw).hexdigest()
        backup_summary = self.directory / 'backup-summary.json'
        for filename_label, summary_label in [('core', 'game'), ('game', 'core')]:
            with self.subTest(filename_label=filename_label, summary_label=summary_label):
                dump = self.directory / f'{filename_label}-20261207T010000Z.dump'
                dump.write_bytes(raw)
                backups = db_approval()['backups']
                entry = next(row for row in backups if row['database'] == summary_label)
                entry.update(sha256=sha, bytes=len(raw))
                backup_summary.write_text(json.dumps({'backups': backups}))
                run = Mock()
                with self.assertRaisesRegex(ValueError, '^backup_database_mismatch$'):
                    self.tool.restore(dump, 'game', sha, backup_summary=backup_summary, run=run)
                run.assert_not_called()

    def test_db_release_refuses_unignored_worktree_backup(self):
        out = self.directory / 'unignored'
        commands = []

        def run(command, **kwargs):
            self.assertEqual(command[0], 'git')
            commands.append(command)
            if 'rev-parse' in command:
                return subprocess.CompletedProcess(command, 0, (str(self.directory) + '\n').encode())
            self.assertIn('check-ignore', command)
            return subprocess.CompletedProcess(command, 1)

        with self.assertRaisesRegex(ValueError, '^backup_directory_must_be_git_ignored$'):
            self.tool.backup(out, now=NOW, run=run)
        self.assertEqual(len(commands), 2)
        self.assertFalse(out.exists())
