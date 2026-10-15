import fcntl
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]
def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

d = load('deploy', 'deploy-phase7-runner.py')
r = load('remote_deploy_test', 'phase7-remote-generator.py')


@unittest.skipUnless(os.path.isdir('/proc'), 'Linux VM required')
class RunnerDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.source = self.base / 'source'; self.source.mkdir(mode=0o700)
        self.target = self.base / 'runner'; self.target.mkdir(mode=0o700)
        for name in d.source_names():
            (self.source / name).write_text('new '+name)
        (self.target / d.source_names()[0]).write_text('old')
        self.before = d.inventory(self.target)
        self.value = d.manifest(self.source, 'a'*40, 'b'*64)
        self.worker = patch.object(d, 'worker_count', return_value=0); self.worker.start()
    def tearDown(self):
        self.worker.stop(); self.temp.cleanup()
    def install(self, checkpoint=lambda _:None):
        return d.install(self.source, self.target, self.value, checkpoint)
    def assert_restored(self, result):
        self.assertFalse(result['passed']); self.assertEqual(d.inventory(self.target), self.before)
        self.assertTrue(result['temporary_stage_removed'])
    def test_directory_exchange_retains_exact_private_backup_and_all_sources(self):
        self.target.chmod(0o755)
        result = self.install()
        self.assertTrue(result['passed'], result)
        self.assertEqual(d.inventory(self.target), self.value['files'])
        backup = Path(result['backup_directory'])
        self.assertEqual(d.inventory(backup), self.before)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o700)
        self.assertEqual(len(result['files']),len(d.source_names()))
    def test_failure_records_fixed_code_location_time_and_worker_actual_limit(self):
        with patch.object(d,'worker_count',return_value=2):
            result=self.install()
        self.assertEqual(result['worker_gates'],[{'actual':2,'limit':0}])
        self.assertIn('observed_at',result['failure'])
        self.assertTrue(result['failure']['locations'])
        self.assertEqual(result['failure']['locations'][0]['file'],'deploy-phase7-runner.py')
        def fail(point):raise ValueError('runner_PRIVATE-SENTINEL')
        result=self.install(fail)
        self.assertEqual(result['failure']['code'],'runner_transaction_failed')
        self.assertNotIn('PRIVATE-SENTINEL',json.dumps(result))
    def test_successful_install_can_restore_exact_old_set_and_permissions(self):
        self.target.chmod(0o755)
        previous=self.install()
        result=d.restore(self.target,previous)
        self.assertTrue(result['passed'],result)
        self.assertEqual(d.inventory(self.target),self.before)
        self.assertEqual(self.target.stat().st_mode & 0o777,0o755)
        self.assertEqual(d.inventory(Path(result['displaced_directory'])),self.value['files'])
    def test_restore_rejects_changed_installed_set_and_active_worker(self):
        previous=self.install()
        with patch.object(d,'worker_count',return_value=1):
            self.assertEqual(d.restore(self.target,previous)['failure']['code'],'runner_worker_active')
        (self.target/d.source_names()[0]).write_text('corrupt')
        self.assertEqual(d.restore(self.target,previous)['failure']['code'],'runner_baseline_changed')
    def test_restore_failure_recovers_new_set_and_preserves_private_old_backup(self):
        self.target.chmod(0o755);previous=self.install()
        def fail(point):
            if point=='after_restore':raise OSError('PRIVATE-SENTINEL')
        result=d.restore(self.target,previous,fail)
        self.assertFalse(result['passed']);self.assertEqual(result['rollback'],'restore_aborted_original_preserved')
        self.assertEqual(d.inventory(self.target),self.value['files'])
        self.assertEqual(Path(previous['backup_directory']).stat().st_mode & 0o777,0o700)
    def test_restore_recovery_failure_keeps_both_sets_and_records_failure(self):
        previous=self.install()
        def fail(point):
            if point in ('after_restore','before_restore_recovery'):raise OSError('PRIVATE-SENTINEL')
        result=d.restore(self.target,previous,fail)
        self.assertEqual(result['rollback'],'failed')
        self.assertTrue(Path(previous['backup_directory']).exists())
        self.assertNotIn('PRIVATE-SENTINEL',json.dumps(result))
    def test_partial_copy_and_rename_failure_preserve_previous_set(self):
        def fail(point):
            if point=='copy': raise OSError('PRIVATE-SENTINEL')
        self.assert_restored(self.install(fail))
        with patch.object(d,'exchange',side_effect=OSError('PRIVATE-SENTINEL')):
            result=self.install();self.assert_restored(result)
            self.assertNotIn('PRIVATE-SENTINEL',json.dumps(result))
    def test_after_exchange_failure_restores_whole_previous_directory(self):
        def fail(point):
            if point=='after_exchange':raise ValueError('runner_injected_failure')
        result=self.install(fail);self.assert_restored(result)
        self.assertEqual(result['rollback'],'restored')
    def test_hash_mismatch_in_source_stage_and_installed_set(self):
        (self.source / d.source_names()[0]).write_text('corrupt')
        result=self.install();self.assert_restored(result)
        self.assertEqual(result['failure']['code'],'runner_source_hash_mismatch')
        (self.source / d.source_names()[0]).write_text('new '+d.source_names()[0])
        def corrupt(point):
            if point=='copy':
                stage=next(self.base.glob('.runner.backup-*'))
                for item in stage.iterdir():item.write_text('corrupt')
        self.assert_restored(self.install(corrupt))
        def corrupt_installed(point):
            if point=='after_exchange':(self.target / d.source_names()[0]).write_text('corrupt')
        self.assert_restored(self.install(corrupt_installed))
    def test_recovery_failure_preserves_both_directories_and_specific_code(self):
        def fail(point):
            if point in ('after_exchange','before_rollback'):raise OSError('PRIVATE-SENTINEL')
        result=self.install(fail)
        self.assertFalse(result['passed']);self.assertEqual(result['rollback'],'failed')
        self.assertEqual(d.inventory(Path(result['preserved_directory'])),self.before)
        self.assertEqual(result['recovery_failure']['code'],'runner_rollback_failed')
        self.assertNotIn('PRIVATE-SENTINEL',json.dumps(result))
    def test_worker_appearing_before_exchange_blocks_install(self):
        with patch.object(d,'worker_count',side_effect=[0,1]):
            result=self.install();self.assert_restored(result)
            self.assertEqual(result['failure']['code'],'runner_worker_active')
    def test_active_worker_and_shared_lease_block_install(self):
        with patch.object(d,'worker_count',return_value=1):self.assert_restored(self.install())
        with (self.base/'.runner.deploy.lock').open('r+') as lease:
            fcntl.flock(lease,fcntl.LOCK_SH)
            result=self.install();self.assert_restored(result)
            self.assertEqual(result['failure']['code'],'runner_busy')
    def test_manifest_missing_source_and_unexpected_target_rejected(self):
        self.value['files'].pop(d.source_names()[-1])
        with self.assertRaisesRegex(ValueError,'runner_manifest_contract'):self.install()
        self.value=d.manifest(self.source,'a'*40,'b'*64)
        (self.target/'unexpected').write_text('PRIVATE-SENTINEL')
        result=self.install();self.assertEqual(result['failure']['code'],'runner_unexpected_entry')
    def test_symlink_and_lock_permissions_rejected(self):
        first=self.source/d.source_names()[0];first.unlink();first.symlink_to(self.target/d.source_names()[0])
        self.assert_restored(self.install())
        (self.base/'.runner.deploy.lock').chmod(0o644)
        self.assertEqual(self.install()['failure']['code'],'runner_lock_ownership')
    def test_cleanup_failure_is_reported_without_raw_exception(self):
        def fail(point):raise OSError('PRIVATE-SENTINEL')
        with patch.object(d.shutil,'rmtree',side_effect=OSError('PRIVATE-SENTINEL')):
            result=self.install(fail)
        self.assertEqual(result['cleanup_failure']['code'],'runner_stage_cleanup_failed')
        self.assertFalse(result['temporary_stage_removed']);self.assertNotIn('PRIVATE-SENTINEL',json.dumps(result))
    def test_locked_hello_matches_sources_and_blocks_install_until_worker_exits(self):
        for name in d.source_names():shutil.copyfile(ROOT/name,self.target/name)
        process=subprocess.Popen(['python3','-c',r.bootstrap_code(self.target)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            hello=json.loads(process.stdout.readline());self.assertEqual(hello['kind'],'hello')
            self.assertEqual(hello['sha256'],{n:d.digest(self.target/n) for n in d.source_names()})
            result=self.install();self.assertEqual(result['failure']['code'],'runner_busy')
        finally:
            process.communicate('',timeout=10)
        self.assertEqual(process.returncode,2)  # EOF before configuration; no load.
    def test_exclusive_lease_blocks_hello_and_direct_worker_cannot_bypass(self):
        lock=self.base/'.runner.deploy.lock';lock.touch(mode=0o600)
        with lock.open('r+') as lease:
            fcntl.flock(lease,fcntl.LOCK_EX)
            proc=subprocess.run(['python3','-c',r.bootstrap_code(self.target)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,2);self.assertEqual(json.loads(proc.stdout)['code'],'runner_busy')
        proc=subprocess.run(['python3',str(ROOT/'phase7-remote-generator.py'),'--worker'],capture_output=True,text=True,input='PRIVATE-SENTINEL')
        self.assertEqual(proc.returncode,2);self.assertEqual(proc.stdout+proc.stderr,'')
