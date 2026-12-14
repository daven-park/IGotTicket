"""CD-01..08 pure authorization and deployment transaction contracts, no cloud calls."""
import copy
from datetime import datetime, timezone
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
SHA, OTHER = 'a' * 40, 'b' * 40
IMAGES = {n: 'asia-northeast3-docker.pkg.dev/igotticket-516502/vr-test/' + n + '@sha256:' + 'a' * 64
          for n in ('core', 'game', 'frontend')}
NEW_IMAGES = {k: v[:-64] + 'b' * 64 for k, v in IMAGES.items()}


def release():
    return dict(schema=1, repository_id='1244380804', branch='develop', source_sha=OTHER,
                run_id='12', images=copy.deepcopy(NEW_IMAGES), migration_fingerprint='c' * 64)


def state():
    return dict(schema=1, phase='verified', verified=dict(source_sha=SHA, images=copy.deepcopy(IMAGES),
                migration_fingerprint='c' * 64), pending=None)


def db_release():
    return {**release(), 'migration_fingerprint': 'd' * 64}


def db_approval():
    return dict(schema=1, from_fingerprint='c' * 64, to_fingerprint='d' * 64, source_sha=OTHER,
                backups=[dict(database=name, sha256='e' * 64, bytes=42,
                              backed_up_at='2026-12-06T23:45:00Z') for name in ('core', 'game')],
                approved_by='operator', approved_at='2026-12-07T00:00:00Z')


class Backend:
    def __init__(self, fail_new=False, fail_rollback=False, drift=False, approval=None):
        self.images = copy.deepcopy(IMAGES)
        self.writes, self.patches = [], []
        self.fail_new, self.fail_rollback, self.drift = fail_new, fail_rollback, drift
        self.approval, self.approval_reads = approval, 0

    def load_approval(self):
        self.approval_reads += 1
        return self.approval

    def write_state(self, value):
        self.writes.append(copy.deepcopy(value))

    def current_images(self):
        if self.drift and self.patches:
            return {**self.images, 'core': self.images['core'][:-64] + 'd' * 64}
        return copy.deepcopy(self.images)

    def patch_images(self, value, source_sha):
        self.patches.append(copy.deepcopy(value)); self.images = copy.deepcopy(value)

    def wait_ready(self):
        if (self.fail_new and self.images == NEW_IMAGES) or (self.fail_rollback and self.images == IMAGES):
            raise RuntimeError('synthetic_readiness_failure')

    def smoke(self):
        return True


class CICDContracts(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('gke_cicd', HERE / 'cicd.py')
        self.m = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.m)
        self.env = dict(GITHUB_REPOSITORY_ID='1244380804', GITHUB_REPOSITORY_OWNER_ID='80505099',
            GITHUB_REF='refs/heads/develop', GITHUB_SHA=OTHER, GITHUB_EVENT_NAME='push',
            GITHUB_WORKFLOW_REF='daven-park/IGotTicket/.github/workflows/gke-develop.yml@refs/heads/develop',
            GITHUB_ACTIONS='true', RUNNER_ENVIRONMENT='github-hosted', GITHUB_RUN_ID='12')
        self.run = dict(id=12, workflow_id=7, head_sha=OTHER, head_branch='develop', event='push',
                        conclusion='success', head_repository={'id': 1244380804})
        self.workflow = dict(id=7, path='.github/workflows/gke-develop.yml')
        self.during = datetime(2026, 12, 7, 1, 0, tzinfo=timezone.utc)  # 10:00 KST Monday
        self.off = datetime(2026, 12, 6, 16, 0, tzinfo=timezone.utc)

    def test_CD_01_only_trusted_develop_push_can_publish(self):
        self.assertEqual(self.m.source_context(self.env)['source_sha'], OTHER)
        for key, value in [('GITHUB_REF', 'refs/heads/main'), ('GITHUB_EVENT_NAME', 'pull_request'),
                           ('GITHUB_REPOSITORY_ID', '1'), ('GITHUB_REPOSITORY_OWNER_ID', '2'),
                           ('GITHUB_WORKFLOW_REF', 'other.yml'),
                           ('RUNNER_ENVIRONMENT', 'self-hosted'), ('GITHUB_SHA', 'bad')]:
            with self.assertRaises(ValueError): self.m.source_context({**self.env, key: value})

    def test_CD_01_controller_is_default_branch_but_cannot_deploy_main_source(self):
        env = {**self.env, 'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_run',
               'GITHUB_WORKFLOW_REF': 'daven-park/IGotTicket/.github/workflows/gke-deploy.yml@refs/heads/main'}
        self.m.controller_context(env)
        with self.assertRaises(ValueError): self.m.controller_context(self.env)
        with self.assertRaises(ValueError): self.m.controller_context(env, verify_now=True)
        self.m.controller_context({**env, 'GITHUB_EVENT_NAME': 'workflow_dispatch'}, verify_now=True)

    def test_CD_03_manifest_accepts_only_three_immutable_app_images(self):
        self.m.validate_manifest(release())
        for key, value in [('branch', 'main'), ('repository_id', '1'), ('source_sha', 'bad')]:
            with self.assertRaises(ValueError): self.m.validate_manifest({**release(), key: value})
        for bad_image in ['core:latest', IMAGES['core'].replace('/vr-test/', '/vr-production/')]:
            bad = release(); bad['images']['core'] = bad_image
            with self.assertRaises(ValueError): self.m.validate_manifest(bad)
        bad = release(); bad['images']['postgres'] = IMAGES['core']
        with self.assertRaises(ValueError): self.m.validate_manifest(bad)
        with self.assertRaises(ValueError): self.m.validate_manifest({**release(), 'env': {}})

    def test_CD_04_run_matches_repository_workflow_branch_and_current_head(self):
        self.m.validate_run(self.run, self.workflow, OTHER, release())
        for key, value in [('event', 'pull_request'), ('head_branch', 'main'), ('conclusion', 'failure'),
                           ('head_repository', {'id': 1}), ('head_sha', SHA), ('workflow_id', 8)]:
            with self.assertRaises(ValueError): self.m.validate_run({**self.run, key: value}, self.workflow, OTHER, release())
        with self.assertRaises(ValueError): self.m.validate_run(self.run, {'id': 7, 'path': '.github/workflows/other.yml'}, OTHER, release())
        with self.assertRaises(ValueError): self.m.validate_run(self.run, self.workflow, SHA, release())

    def test_CD_04_zip_never_extracts_paths_or_extra_content(self):
        def packed(files):
            b = io.BytesIO()
            with zipfile.ZipFile(b, 'w') as z:
                for name, content in files: z.writestr(name, content)
            return b.getvalue()
        raw = json.dumps(release())
        self.assertEqual(self.m.read_artifact(packed([('release.json', raw)])), release())
        for files in [[('../release.json', raw)], [('release.json', raw), ('run.sh', 'bad')],
                      [('release.json', 'x' * 20000)], [('release.json', '{}')]]:
            with self.assertRaises(ValueError): self.m.read_artifact(packed(files))

    def test_CD_05_patch_changes_only_app_images_and_source_annotation(self):
        patches = self.m.image_patches(release())
        self.assertEqual(set(patches), {'core', 'game'})
        for patch in patches.values():
            self.assertEqual(set(patch), {'spec'})
            self.assertEqual(set(patch['spec']), {'template'})
            self.assertEqual(set(patch['spec']['template']['spec']), {'containers'})
        self.assertEqual({x['name'] for x in patches['core']['spec']['template']['spec']['containers']}, {'core', 'frontend'})

    def test_CD_05_success_records_verified_release(self):
        b = Backend()
        self.assertEqual(self.m.deploy(release(), state(), self.during, 1, b), 'VERIFIED')
        self.assertEqual(b.patches, [NEW_IMAGES])
        self.assertEqual(b.writes[-1]['phase'], 'verified')
        self.assertEqual(b.writes[-1]['verified']['source_sha'], OTHER)

    def test_CD_05_unknown_manual_drift_is_not_overwritten(self):
        b = Backend(); b.images['core'] = b.images['core'][:-64] + 'd' * 64
        with self.assertRaises(ValueError): self.m.deploy(release(), state(), self.during, 1, b)
        self.assertEqual(b.patches, []); self.assertEqual(b.writes, [])

    def test_CD_05_verified_image_is_noop(self):
        b = Backend(); same = {**release(), 'source_sha': SHA, 'images': IMAGES}
        self.assertEqual(self.m.deploy(same, state(), self.during, 1, b), 'UNCHANGED')
        self.assertEqual(b.patches, []); self.assertEqual(b.writes, [])

    def test_CD_06_schema_change_holds_before_any_cluster_write(self):
        b = Backend(); changed = {**release(), 'migration_fingerprint': 'd' * 64}
        self.assertEqual(self.m.deploy(changed, state(), self.during, 1, b), 'DB_REVIEW_REQUIRED')
        self.assertEqual(b.patches, []); self.assertEqual(b.writes, [])

    def test_db_change_without_approval_still_requires_review(self):
        b = Backend()
        self.assertEqual(self.m.deploy(db_release(), state(), self.during, 1, b), 'DB_REVIEW_REQUIRED')
        self.assertEqual(b.approval_reads, 1)
        self.assertEqual((b.writes, b.patches), ([], []))

    def test_db_change_without_approval_blocks_verify_now(self):
        b = Backend()
        self.assertEqual(self.m.deploy(db_release(), state(), self.off, 1, b, verify_now=True),
                         'DB_REVIEW_REQUIRED')
        self.assertEqual((b.approval_reads, b.writes, b.patches), (1, [], []))

    def test_db_change_after_rollback_without_approval_still_requires_review(self):
        b = Backend()
        candidate = db_release()
        rolled_back = {**state(), 'phase': 'rolled_back', 'pending': candidate}
        self.assertEqual(self.m.deploy(candidate, rolled_back, self.during, 1, b), 'DB_REVIEW_REQUIRED')
        self.assertEqual((b.approval_reads, b.writes, b.patches), (1, [], []))

    def test_db_change_with_matching_fresh_approval_rolls_out(self):
        b = Backend(approval=db_approval())
        self.assertEqual(self.m.deploy(db_release(), state(), self.off, 1, b, verify_now=True),
                         'DB_REVIEW_REQUIRED')
        self.assertEqual(self.m.deploy(db_release(), state(), self.during, 0, b), 'DEFERRED')
        self.assertEqual(b.patches, [])
        self.assertEqual(self.m.deploy(db_release(), b.writes[-1], self.during, 1, b), 'VERIFIED')
        self.assertEqual(b.patches, [NEW_IMAGES])
        self.assertEqual([s['phase'] for s in b.writes], ['pending', 'deploying', 'verified'])
        self.assertEqual(b.writes[-1]['verified'], self.m.verified_part(db_release()))
        self.assertEqual(self.m.deploy(db_release(), b.writes[-1], self.during, 1, b), 'UNCHANGED')
        self.assertEqual(b.approval_reads, 3)

    def test_db_approval_rejects_mismatched_fingerprints_or_source(self):
        for field, value in [('from_fingerprint', 'e' * 64), ('to_fingerprint', 'f' * 64), ('source_sha', SHA)]:
            with self.subTest(field=field):
                b = Backend(approval={**db_approval(), field: value})
                self.assertEqual(self.m.deploy(db_release(), state(), self.during, 1, b), 'DB_REVIEW_REQUIRED')
                self.assertEqual((b.approval_reads, b.writes, b.patches), (1, [], []))

    def test_db_approval_rejects_uppercase_hex(self):
        self.m.validate_db_approval(db_approval(), self.during)
        for field in ('from_fingerprint', 'to_fingerprint', 'source_sha', 'sha256'):
            with self.subTest(field=field):
                approval = db_approval()
                record = approval['backups'][0] if field == 'sha256' else approval
                record[field] = record[field].upper()
                with self.assertRaises(ValueError):
                    self.m.validate_db_approval(approval, self.during)

    def test_db_approval_rejects_stale_or_future_timestamps(self):
        for stamp, expected in [('2026-12-04T00:59:59.999999999Z', 'DB_REVIEW_REQUIRED'),
                                ('2026-12-07T01:00:00.000000001Z', 'DB_REVIEW_REQUIRED'),
                                ('2026-12-04T01:00:00Z', 'VERIFIED'),
                                ('2026-12-07T01:00:00+00:00', 'VERIFIED')]:
            with self.subTest(stamp=stamp):
                b = Backend(approval={**db_approval(), 'approved_at': stamp})
                self.assertEqual(self.m.deploy(db_release(), state(), self.during, 1, b), expected)

    def test_db_approval_rejects_malformed_records(self):
        row = db_approval()['backups'][0]
        for fields in [dict(extra=1), dict(schema=True), dict(source_sha='x' * 40),
                       dict(approved_by=' '), dict(approved_at='2026-12-07 00:00:00Z'),
                       dict(approved_at='2026-12-07T09:00:00+09:00'),
                       dict(backups=[row, row]), dict(backups=[row]),
                       dict(backups=[{k: v for k, v in row.items() if k != 'backed_up_at'},
                                     db_approval()['backups'][1]]),
                       dict(backups=[{**row, 'backed_up_at': '2026-12-07T09:00:00+09:00'},
                                     db_approval()['backups'][1]]),
                       dict(backups=[{**row, 'bytes': True}, db_approval()['backups'][1]]),
                       dict(backups=[{**row, 'extra': 1}, db_approval()['backups'][1]])]:
            with self.subTest(fields=tuple(fields)):
                b = Backend(approval={**db_approval(), **fields})
                self.assertEqual(self.m.deploy(db_release(), state(), self.during, 1, b), 'DB_REVIEW_REQUIRED')
                self.assertEqual((b.approval_reads, b.writes, b.patches), (1, [], []))

    def test_failed_approved_migration_rolls_back_images_and_reports_restore_review(self):
        for fails, reason, phase in [(False, 'previous_release_restored_db_migrated', 'rolled_back'),
                                     (True, 'rollback_not_verified', 'failed')]:
            with self.subTest(rollback_fails=fails):
                b = Backend(fail_new=True, fail_rollback=fails, approval=db_approval())
                with self.assertRaisesRegex(self.m.DeploymentFailed, '^' + reason + '$') as failure:
                    self.m.deploy(db_release(), state(), self.during, 1, b)
                self.assertTrue(failure.exception.db_restore_review)
                self.assertEqual(b.patches, [NEW_IMAGES, IMAGES])
                self.assertEqual(b.writes[-1], self.m.release_state(phase, state()['verified'], db_release()))

    def test_interrupted_db_migration_rollback_still_requires_restore_review(self):
        interrupted = {**state(), 'phase': 'deploying', 'pending': db_release()}
        for images, patches in [(NEW_IMAGES, [IMAGES]), (IMAGES, [])]:
            with self.subTest(images_patched=bool(patches)):
                b = Backend(fail_new=True)
                b.images = copy.deepcopy(images)
                with self.assertRaisesRegex(self.m.DeploymentFailed, '^previous_release_restored_db_migrated$') as failure:
                    self.m.reconcile(interrupted, 1, b)
                self.assertTrue(failure.exception.db_restore_review)
                self.assertEqual(b.patches, patches)
                self.assertEqual(b.writes[-1]['phase'], 'rolled_back')

    def test_CD_06_failed_rollout_restores_previous_images(self):
        b = Backend(fail_new=True)
        with self.assertRaises(self.m.DeploymentFailed): self.m.deploy(release(), state(), self.during, 1, b)
        self.assertEqual(b.patches, [NEW_IMAGES, IMAGES])
        self.assertEqual(b.writes[-1]['phase'], 'rolled_back')
        self.assertEqual(b.writes[-1]['verified']['images'], IMAGES)

    def test_CD_06_failed_rollback_cannot_be_reported_verified(self):
        b = Backend(fail_new=True, fail_rollback=True)
        with self.assertRaises(self.m.DeploymentFailed): self.m.deploy(release(), state(), self.during, 1, b)
        self.assertEqual(b.writes[-1]['phase'], 'failed')

    def test_CD_06_midflight_manual_change_is_preserved(self):
        b = Backend(fail_new=True, drift=True)
        with self.assertRaises(self.m.DeploymentFailed): self.m.deploy(release(), state(), self.during, 1, b)
        self.assertEqual(b.patches, [NEW_IMAGES])
        self.assertEqual(b.writes[-1]['phase'], 'failed')

    def test_CD_07_zero_worker_queues_without_image_change(self):
        b = Backend()
        self.assertEqual(self.m.deploy(release(), state(), self.during, 0, b), 'DEFERRED')
        self.assertEqual(b.patches, []); self.assertEqual(b.writes[-1]['phase'], 'pending')

    def test_CD_07_off_hours_and_late_window_queue_without_image_change(self):
        for when in [self.off, datetime(2026, 12, 7, 8, 31, tzinfo=timezone.utc),
                     datetime(2026, 12, 5, 1, 0, tzinfo=timezone.utc)]:
            b = Backend()
            self.assertEqual(self.m.deploy(release(), state(), when, 1, b), 'DEFERRED')
            self.assertEqual(b.patches, [])

    def test_CD_07_manual_verification_never_wakes_a_worker(self):
        b = Backend()
        self.assertEqual(self.m.deploy(release(), state(), self.off, 0, b, verify_now=True), 'DEFERRED')
        self.assertEqual(b.patches, [])
        b = Backend()
        self.assertEqual(self.m.deploy(release(), state(), self.off, 1, b, verify_now=True), 'VERIFIED')

    def test_CD_07_queued_release_can_be_verified_in_next_window(self):
        b = Backend(); self.m.deploy(release(), state(), self.off, 0, b)
        queued = b.writes[-1]; self.m.deploy(release(), queued, self.during, 1, b)
        self.assertEqual(b.writes[-1]['phase'], 'verified')

    def test_CD_06_interrupted_transaction_is_recovered_before_new_work(self):
        interrupted = state(); interrupted.update(phase='deploying', pending=release())
        b = Backend(); b.images = copy.deepcopy(NEW_IMAGES)
        self.assertEqual(self.m.deploy(release(), interrupted, self.during, 1, b), 'VERIFIED')
        self.assertEqual(b.writes[-1]['verified']['images'], NEW_IMAGES)

    def test_CD_07_interrupted_off_hours_transaction_waits_without_false_rollback(self):
        interrupted = state(); interrupted.update(phase='deploying', pending=release())
        b = Backend(fail_new=True); b.images = copy.deepcopy(NEW_IMAGES)
        self.assertEqual(self.m.deploy(release(), interrupted, self.off, 0, b), 'DEFERRED')
        self.assertEqual(b.patches, []); self.assertEqual(b.writes, [])

    def test_CD_06_same_failed_release_is_not_retried_automatically(self):
        failed = state(); failed.update(phase='rolled_back', pending=release())
        b = Backend()
        self.assertEqual(self.m.deploy(release(), failed, self.during, 1, b), 'PREVIOUSLY_FAILED')
        self.assertEqual(b.patches, [])

    def test_CD_06_interrupted_release_recovers_without_a_new_artifact(self):
        interrupted = state(); interrupted.update(phase='deploying', pending=release())
        b = Backend(); b.images = copy.deepcopy(NEW_IMAGES)
        recovered, changed = self.m.reconcile(interrupted, 1, b)
        self.assertTrue(changed)
        self.assertEqual(recovered['phase'], 'verified')
        self.assertEqual(recovered['verified']['images'], NEW_IMAGES)

    def test_CD_06_interruption_before_image_patch_preserves_verified_runtime(self):
        interrupted = state(); interrupted.update(phase='deploying', pending=release())
        b = Backend()
        recovered, changed = self.m.reconcile(interrupted, 1, b)
        self.assertTrue(changed)
        self.assertEqual(recovered['phase'], 'rolled_back')
        self.assertEqual(b.patches, [])

    def test_CD_03_fingerprint_detects_sql_change_but_not_checkout_newlines(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); folder = root / 'backend/src/main/resources/db/migration'; folder.mkdir(parents=True)
            path = folder / 'V1__test.sql'; path.write_bytes(b'SELECT 1;\n')
            first = self.m.migration_fingerprint(root)
            path.write_bytes(b'SELECT 1;\r\n'); self.assertEqual(self.m.migration_fingerprint(root), first)
            path.write_bytes(b'SELECT 2;\n'); self.assertNotEqual(self.m.migration_fingerprint(root), first)

    def test_CD_06_standalone_game_sql_is_part_of_migration_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('backend', 'practice-game'):
                folder = root / name / 'src/main/resources/db/migration'; folder.mkdir(parents=True)
                (folder / 'V1__initial.sql').write_text('SELECT 1;', encoding='utf-8')
            first = self.m.migration_fingerprint(root)
            (root / 'practice-game/src/main/resources/db/migration/V1__initial.sql').write_text('SELECT 2;', encoding='utf-8')
            self.assertNotEqual(self.m.migration_fingerprint(root), first)


if __name__ == '__main__': unittest.main()
