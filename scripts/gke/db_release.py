"""Operator-only backup, approval and guarded restore for the GKE test databases."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import cicd

DATABASES = {'core': 'ticketing', 'game': 'practice'}
KUBECTL = ['kubectl', '--context', f'gke_{cicd.PROJECT}_{cicd.ZONE}_{cicd.CLUSTER}',
           '--namespace', cicd.NAMESPACE]
POSTGRES = ['data-0', '-c', 'postgres', '--']


def kubectl(run, *args, **kwargs):
    try:
        result = run([*KUBECTL, *args], stderr=subprocess.DEVNULL, **kwargs)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError('kubernetes_operation_failed') from None
    if result.returncode:
        raise RuntimeError('kubernetes_operation_failed')
    return result.stdout


def check_backup_destination(out, paths, run):
    existing = out
    while not existing.exists():
        existing = existing.parent
    env = {key: value for key, value in os.environ.items()
           if key not in {'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR', 'GIT_CEILING_DIRECTORIES'}}
    result = run(['git', '-C', str(existing), 'rev-parse', '--show-toplevel'],
                 capture_output=True, env={**env, 'LC_ALL': 'C'}, timeout=10)
    if result.returncode == 128 and result.stderr.startswith(b'fatal: not a git repository'):
        return
    if result.returncode:
        raise RuntimeError('backup_worktree_check_failed')

    root = Path(os.fsdecode(result.stdout.rstrip(b'\n')))
    if out == root:
        raise ValueError('backup_directory_must_be_git_ignored')
    for path in [str(out.relative_to(root)) + '/', *(str(p.relative_to(root)) for p in paths)]:
        result = run(['git', '-C', str(root), 'check-ignore', '--quiet', '--', path],
                     capture_output=True, env=env, timeout=10)
        if result.returncode == 1:
            raise ValueError('backup_directory_must_be_git_ignored')
        if result.returncode:
            raise RuntimeError('backup_worktree_check_failed')


def checksum(stream, *, copy_to=None):
    size = 0
    digest = hashlib.sha256()
    while chunk := stream.read(1024 * 1024):
        digest.update(chunk)
        size += len(chunk)
        if copy_to is not None:
            copy_to.write(chunk)
    return digest.hexdigest(), size


def backup(out, *, now, run):
    out = out.expanduser().resolve()
    now = now.astimezone(timezone.utc)
    stamp = now.strftime('%Y%m%dT%H%M%SZ')
    backed_up_at = now.isoformat().replace('+00:00', 'Z')
    paths = {label: out / f'{label}-{stamp}.dump' for label in DATABASES}
    check_backup_destination(out, paths.values(), run)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    entries, created = [], []
    try:
        for label, database in DATABASES.items():
            path = paths[label]
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
            created.append(path)
            with os.fdopen(fd, 'r+b') as dump:
                kubectl(run, 'exec', *POSTGRES, 'pg_dump', '--format=custom', '--no-password',
                        '-U', 'postgres', '-d', database, stdin=subprocess.DEVNULL, stdout=dump)
                dump.seek(0)
                sha256, size = checksum(dump)
            entries.append({'database': label, 'sha256': sha256, 'bytes': size,
                            'backed_up_at': backed_up_at})
        cicd.validate_backups(entries)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return {'backups': entries}


def read_backup_summary(path, *, now=None):
    summary = cicd.strict_json(path.read_bytes())
    if not isinstance(summary, dict) or set(summary) != {'backups'}:
        raise ValueError('invalid_db_backups')
    backups = summary['backups']
    cicd.validate_backups(backups, now=now)
    return backups


def approve(release_file, backup_summary, approved_by, *, now, run):
    release = cicd.strict_json(release_file.read_bytes())
    cicd.validate_manifest(release)
    backups = read_backup_summary(backup_summary, now=now)

    record = json.loads(kubectl(run, 'get', 'configmap', 'gke-release-state', '-o', 'json',
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=90))
    state = cicd.strict_json(record['data']['state.json'])
    cicd.validate_state(state)
    approval = {
        'schema': 1,
        'from_fingerprint': state['verified']['migration_fingerprint'],
        'to_fingerprint': release['migration_fingerprint'],
        'source_sha': release['source_sha'],
        'backups': backups,
        'approved_by': approved_by,
        'approved_at': now.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z'),
    }
    cicd.validate_db_approval(approval, now)
    configmap = {
        'apiVersion': 'v1',
        'kind': 'ConfigMap',
        'metadata': {'name': cicd.DB_APPROVAL, 'namespace': cicd.NAMESPACE},
        'data': {'approval': json.dumps(approval, sort_keys=True)},
    }
    kubectl(run, 'apply', '-f', '-', input=json.dumps(configmap).encode(), stdout=subprocess.DEVNULL, timeout=90)
    return configmap


def restore(dump, database, confirm, *, backup_summary, run):
    if (database not in DATABASES or not dump.name.startswith(database + '-')
            or dump.suffix != '.dump'):
        raise ValueError('backup_database_mismatch')
    if not cicd.is_hex(confirm, cicd.HEX64):
        raise ValueError('backup_checksum_mismatch')
    backups = read_backup_summary(backup_summary)
    entry = next(row for row in backups if row['database'] == database)
    # Verify and restore the same private snapshot even if the original file changes.
    with dump.open('rb') as source, tempfile.TemporaryFile() as snapshot:
        sha256, size = checksum(source, copy_to=snapshot)
        if not size or sha256 != confirm:
            raise ValueError('backup_checksum_mismatch')
        if entry['sha256'] != sha256:
            raise ValueError('backup_database_mismatch')
        snapshot.seek(0)
        kubectl(run, 'exec', '-i', *POSTGRES, 'pg_restore', '--clean', '--if-exists',
                '--single-transaction', '--no-password', '-U', 'postgres', '-d', DATABASES[database],
                stdin=snapshot, stdout=subprocess.DEVNULL)
    return {'database': database, 'sha256': sha256, 'status': 'RESTORED'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    backup_args = commands.add_parser('backup')
    backup_args.add_argument('--out', type=Path, required=True)
    approve_args = commands.add_parser('approve')
    approve_args.add_argument('--release', type=Path, required=True)
    approve_args.add_argument('--backup-summary', type=Path, required=True)
    approve_args.add_argument('--approved-by', required=True)
    restore_args = commands.add_parser('restore', description='Stop application writes before restoring.')
    restore_args.add_argument('--dump', type=Path, required=True)
    restore_args.add_argument('--database', choices=tuple(DATABASES), required=True)
    restore_args.add_argument('--backup-summary', type=Path, required=True)
    restore_args.add_argument('--confirm', required=True, help='SHA-256 recorded in the backup summary')
    args = parser.parse_args()
    if os.environ.get('CI') or os.environ.get('GITHUB_ACTIONS'):
        parser.exit(1, 'operator_machine_required\n')
    try:
        now = datetime.now(timezone.utc)
        if args.command == 'backup':
            result = backup(args.out, now=now, run=subprocess.run)
        elif args.command == 'approve':
            result = approve(args.release, args.backup_summary, args.approved_by, now=now, run=subprocess.run)
        else:
            result = restore(args.dump, args.database, args.confirm,
                             backup_summary=args.backup_summary, run=subprocess.run)
    except ValueError as error:
        code = str(error)
        if code in {'backup_checksum_mismatch', 'backup_database_mismatch',
                    'backup_directory_must_be_git_ignored', 'db_backup_outside_validity_period'}:
            parser.exit(1, code + '\n')
        parser.exit(1, args.command + '_failed\n')
    except (OSError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
        parser.exit(1, args.command + '_failed\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
