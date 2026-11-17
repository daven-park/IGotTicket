#!/usr/bin/env python3
"""Linux VM directory transaction. No worker, account, token, or load is started.

The caller supplies a reviewed archive/revision manifest. A successful install
retains the previous directory as a private backup. Never run on an active worker.
"""
import argparse
import ast
import ctypes
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import traceback


CODES = frozenset({
    'runner_manifest_contract', 'runner_file_ownership', 'runner_directory_symlink',
    'runner_directory_ownership', 'runner_unexpected_entry', 'runner_atomic_exchange_unavailable',
    'runner_source_target_overlap', 'runner_lock_ownership', 'runner_busy', 'runner_worker_active',
    'runner_source_hash_mismatch', 'runner_stage_hash_mismatch', 'runner_baseline_changed',
    'runner_stage_changed', 'runner_installed_hash_mismatch', 'runner_rollback_identity_changed',
    'runner_rollback_hash_mismatch', 'runner_cleanup_identity_changed',
})


def diagnostic(error, code=None):
    return {'code': code or (str(error) if type(error) is ValueError and str(error) in CODES else 'runner_transaction_failed'),
            'class': type(error).__name__, 'errno': getattr(error, 'errno', None),
            'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'locations': [{'file': 'deploy-phase7-runner.py', 'function': frame.name, 'line': frame.lineno}
                          for frame in traceback.extract_tb(error.__traceback__)
                          if Path(frame.filename).name == 'deploy-phase7-runner.py']}


def source_names():
    tree = ast.parse(Path(__file__).with_name('phase7-remote-generator.py').read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SOURCES' for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('runner_manifest_contract')


def manifest(source, revision, archive_sha256):
    return {'schema_version': 1, 'source_revision': revision, 'archive_sha256': archive_sha256,
            'files': {name: digest(Path(source) / name) for name in source_names()}}


def digest(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as handle:
        st = os.fstat(handle.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1 or st.st_size > 1024 * 1024:
            raise ValueError('runner_file_ownership')
        return hashlib.sha256(handle.read()).hexdigest()


def checked_manifest(value):
    if (set(value) != {'schema_version', 'source_revision', 'archive_sha256', 'files'}
            or value['schema_version'] != 1 or not re.fullmatch('[0-9a-f]{40}', value['source_revision'])
            or not re.fullmatch('[0-9a-f]{64}', value['archive_sha256'])
            or set(value['files']) != set(source_names())
            or any(not re.fullmatch('[0-9a-f]{64}', sha) for sha in value['files'].values())):
        raise ValueError('runner_manifest_contract')
    return value


def owned_directory(path):
    if path.resolve() != path.absolute():
        raise ValueError('runner_directory_symlink')
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o022:
        raise ValueError('runner_directory_ownership')
    return (st.st_dev, st.st_ino)


def inventory(path):
    owned_directory(path)
    result = {}
    for item in path.iterdir():
        if item.name == '__pycache__':
            owned_directory(item)
            for cache in item.iterdir():
                if not cache.name.endswith('.pyc'):
                    raise ValueError('runner_unexpected_entry')
                digest(cache)
        elif item.name in source_names():
            result[item.name] = digest(item)
        else:
            raise ValueError('runner_unexpected_entry')
    return result


def worker_count():
    count = 0
    for proc in Path('/proc').iterdir():
        if not proc.name.isdecimal():
            continue
        try:
            args = (proc / 'cmdline').read_bytes().split(b'\0')
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if b'--worker' in args and any(Path(os.fsdecode(a)).name == 'phase7-remote-generator.py' for a in args):
            count += 1
    return count


def exchange(left, right):
    """One renameat2(RENAME_EXCHANGE); same filesystem required, no filewise fallback."""
    libc = ctypes.CDLL(None, use_errno=True)
    rename = getattr(libc, 'renameat2', None)
    if rename is None:
        raise ValueError('runner_atomic_exchange_unavailable')
    if rename(-100, os.fsencode(left), -100, os.fsencode(right), 2):
        raise OSError(ctypes.get_errno(), 'runner_exchange_failed')


def install(source, target, value, checkpoint=lambda _: None):
    value = checked_manifest(value)
    source, target = Path(source).absolute(), Path(target).absolute()
    parent = target.parent
    owned_directory(parent)
    owned_directory(source)
    old_identity = owned_directory(target)
    old_mode = target.stat().st_mode & 0o777
    if source == target or source.is_relative_to(target) or target.is_relative_to(source):
        raise ValueError('runner_source_target_overlap')
    lock_path = parent / ('.' + target.name + '.deploy.lock')
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    stage = None
    swapped = False
    committed = False
    result = {'schema_version': 1, 'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'source_revision': value['source_revision'], 'archive_sha256': value['archive_sha256'],
              'source_count': len(value['files']), 'passed': False, 'rollback': 'not_needed',
              'worker_started': False, 'raw_output_stored': False}
    phase = 'lock'
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1 or st.st_mode & 0o077:
            raise ValueError('runner_lock_ownership')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('runner_busy') from None
        phase = 'baseline'
        observed_workers = worker_count()
        result.setdefault('worker_gates', []).append({'actual': observed_workers, 'limit': 0})
        if observed_workers:
            raise ValueError('runner_worker_active')
        before = inventory(target)
        stage = Path(tempfile.mkdtemp(prefix='.' + target.name + '.backup-', dir=parent))
        stage_identity = owned_directory(stage)
        phase = 'stage'
        for name, expected in value['files'].items():
            if digest(source / name) != expected:
                raise ValueError('runner_source_hash_mismatch')
            # Copy bytes through O_NOFOLLOW reads; validate copied bytes again.
            source_fd = os.open(source / name, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(source_fd, 'rb') as handle, (stage / name).open('xb') as output:
                output.write(handle.read(1024 * 1024 + 1))
                output.flush()
                os.fsync(output.fileno())
            (stage / name).chmod(0o600)
            checkpoint('copy')
        if inventory(stage) != value['files']:
            raise ValueError('runner_stage_hash_mismatch')
        stage_fd = os.open(stage, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(stage_fd)
        finally:
            os.close(stage_fd)
        phase = 'exchange'
        checkpoint('before_exchange')
        observed_workers = worker_count()
        result.setdefault('worker_gates', []).append({'actual': observed_workers, 'limit': 0})
        if observed_workers:
            raise ValueError('runner_worker_active')
        if owned_directory(target) != old_identity or inventory(target) != before:
            raise ValueError('runner_baseline_changed')
        if owned_directory(stage) != stage_identity:
            raise ValueError('runner_stage_changed')
        exchange(stage, target)
        swapped = True
        stage.chmod(0o700)
        checkpoint('after_exchange')
        phase = 'verify'
        if (owned_directory(target) != stage_identity or inventory(target) != value['files']
                or owned_directory(stage) != old_identity or inventory(stage) != before):
            raise ValueError('runner_installed_hash_mismatch')
        checkpoint('verified')
        parent_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
        committed = True
        result.update(passed=True, files=value['files'], backup_directory=str(stage), backup_files=before,
                      installed_identity=list(stage_identity), backup_identity=list(old_identity), backup_original_mode=old_mode)
    except Exception as error:
        result['failure'] = dict(diagnostic(error), phase=phase)
        if swapped:
            try:
                checkpoint('before_rollback')
                if owned_directory(target) != stage_identity or owned_directory(stage) != old_identity:
                    raise ValueError('runner_rollback_identity_changed')
                exchange(stage, target)
                swapped = False
                target.chmod(old_mode)
                if inventory(target) != before:
                    raise ValueError('runner_rollback_hash_mismatch')
                result['rollback'] = 'restored'
            except Exception as recovery:
                result['rollback'] = 'failed'
                result['recovery_failure'] = diagnostic(recovery, 'runner_rollback_failed')
                result['preserved_directory'] = str(stage)
    finally:
        if stage is not None and not committed and not swapped and result['rollback'] != 'failed':
            try:
                if owned_directory(stage) != stage_identity:
                    raise ValueError('runner_cleanup_identity_changed')
                shutil.rmtree(stage)
            except Exception as cleanup:
                result['cleanup_failure'] = diagnostic(cleanup, 'runner_stage_cleanup_failed')
        result['temporary_stage_removed'] = stage is None or not stage.exists()
        os.close(fd)
    return result


def restore(target, previous, checkpoint=lambda _: None):
    """Restore a successful install's exact backup; never overwrite unknown state."""
    target = Path(target).absolute()
    backup = Path(previous['backup_directory']).absolute()
    if (previous.get('passed') is not True or backup.parent != target.parent
            or not backup.name.startswith('.' + target.name + '.backup-')
            or set(previous['files']) != set(source_names())
            or not set(previous['backup_files']) <= set(source_names())
            or not previous['backup_files']
            or any(not re.fullmatch('[0-9a-f]{64}', value) for value in [*previous['files'].values(), *previous['backup_files'].values()])
            or previous['backup_original_mode'] not in (0o700, 0o750, 0o755)):
        raise ValueError('runner_manifest_contract')
    owned_directory(target.parent)
    fd = os.open(target.parent / ('.' + target.name + '.deploy.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    result = {'schema_version': 1, 'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'passed': False, 'rollback': 'not_needed', 'worker_started': False, 'raw_output_stored': False}
    swapped = False
    phase = 'restore_lock'
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1 or st.st_mode & 0o077:
            raise ValueError('runner_lock_ownership')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('runner_busy') from None
        phase = 'restore_baseline'
        result['worker_gates'] = [{'actual': worker_count(), 'limit': 0}]
        if result['worker_gates'][0]['actual']:
            raise ValueError('runner_worker_active')
        if (list(owned_directory(target)) != previous['installed_identity'] or inventory(target) != previous['files']
                or list(owned_directory(backup)) != previous['backup_identity'] or inventory(backup) != previous['backup_files']):
            raise ValueError('runner_baseline_changed')
        checkpoint('before_restore')
        if (list(owned_directory(target)) != previous['installed_identity'] or inventory(target) != previous['files']
                or list(owned_directory(backup)) != previous['backup_identity'] or inventory(backup) != previous['backup_files']):
            raise ValueError('runner_baseline_changed')
        phase = 'restore_exchange'
        exchange(target, backup)
        swapped = True
        target.chmod(previous['backup_original_mode'])
        checkpoint('after_restore')
        if inventory(target) != previous['backup_files'] or inventory(backup) != previous['files']:
            raise ValueError('runner_rollback_hash_mismatch')
        parent_fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
        result.update(passed=True, rollback='restored', restored_files=previous['backup_files'], displaced_directory=str(backup))
    except Exception as error:
        result['failure'] = dict(diagnostic(error), phase=phase)
        if swapped:
            try:
                checkpoint('before_restore_recovery')
                if (list(owned_directory(target)) != previous['backup_identity']
                        or list(owned_directory(backup)) != previous['installed_identity']):
                    raise ValueError('runner_rollback_identity_changed')
                exchange(target, backup)
                backup.chmod(0o700)
                if inventory(target) != previous['files']:
                    raise ValueError('runner_rollback_hash_mismatch')
                result['rollback'] = 'restore_aborted_original_preserved'
            except Exception as recovery:
                result['rollback'] = 'failed'
                result['recovery_failure'] = diagnostic(recovery, 'runner_rollback_failed')
    finally:
        os.close(fd)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source')
    parser.add_argument('--target', required=True)
    parser.add_argument('--manifest')
    parser.add_argument('--restore-report')
    args = parser.parse_args()
    if args.restore_report and not args.source and not args.manifest:
        result = restore(args.target, json.loads(Path(args.restore_report).read_text()))
    elif args.source and args.manifest and not args.restore_report:
        result = install(args.source, args.target, json.loads(Path(args.manifest).read_text()))
    else:
        raise ValueError('runner_manifest_contract')
    print(json.dumps(result))
    return 0 if result['passed'] else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({'passed': False, 'failure': dict(diagnostic(error, 'runner_preparation_failed'), phase='preparation'), 'raw_output_stored': False}))
        raise SystemExit(2)
