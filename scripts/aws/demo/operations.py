"""Bounded EC2 demo operations. Run on the host; never log credentials or database rows."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import uuid


TABLES = ('users', 'concerts', 'seats', 'bookings', 'inquiries')


def command(args, stage, **kwargs):
    try:
        result = subprocess.run(args, capture_output='stdout' not in kwargs, timeout=180, **kwargs)
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError(stage) from None
    if result.returncode:
        raise RuntimeError(stage)
    return result.stdout


class Database:
    def __init__(self, container='ticketing-postgres', database='ticketing', user=None):
        if not re.fullmatch(r'(ticketing-postgres|vr-demo-ci-[a-f0-9]{12})', container) or database != 'ticketing':
            raise ValueError('unreviewed_database_target')
        self.container, self.database = container, database
        if user is None:
            cfg = json.loads(command(['docker', 'inspect', container], 'postgres_inspect_failed'))[0]
            env = dict(x.split('=', 1) for x in cfg['Config']['Env'] if '=' in x)
            user = env['POSTGRES_USER']
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', user):
            raise ValueError('invalid_database_user')
        self.user = user

    def query(self, sql, database=None):
        name = database or self.database
        if name != self.database and not re.fullmatch(r'vr_restore_[a-f0-9]{32}', name):
            raise ValueError('unreviewed_query_database')
        return command(['docker', 'exec', '-i', self.container, 'psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1',
                        '-U', self.user, '-d', name, '-At'], 'database_command_failed', input=sql.encode()).decode().strip()


def promote(pg, identifier, expected_email_sha256, apply=False):
    if type(identifier) is not int or identifier < 1 or not re.fullmatch(r'[a-f0-9]{64}', expected_email_sha256):
        raise ValueError('invalid_account_identity')
    digest = "encode(sha256(convert_to(lower(email), 'UTF8')), 'hex')"
    value = pg.query(f"SELECT json_build_object('role',role,'email_sha256',{digest}) FROM users WHERE id = {identifier}")
    if not value:
        raise RuntimeError('account_not_found')
    row = json.loads(value)
    if row['email_sha256'] != expected_email_sha256:
        raise RuntimeError('account_identity_mismatch')
    if row['role'] not in ('USER', 'ADMIN'):
        raise RuntimeError('unexpected_account_role')
    changed = False
    if apply and row['role'] == 'USER':
        count = pg.query(f"WITH changed AS (UPDATE users SET role = 'ADMIN', updated_at = CURRENT_TIMESTAMP "
                         f"WHERE id = {identifier} AND {digest} = '{expected_email_sha256}' AND role = 'USER' "
                         "RETURNING id) SELECT count(*) FROM changed")
        if count != '1':
            raise RuntimeError('account_changed_during_promotion')
        changed = True
    return {'operation': 'promote', 'matched': True, 'apply': apply, 'changed': changed,
            'new_login_required': changed, 'credentials_created': False}


def seed(pg, apply=False):
    if not apply:
        return {'operation': 'seed', 'apply': False, 'changed': False}
    output = pg.query(Path(__file__).with_name('seed.sql').read_text())
    result = json.loads(output.splitlines()[-1])
    if result['demo_concerts'] != 2 or result['demo_seats'] != 32 or not result['inventory_matches']:
        raise RuntimeError('demo_inventory_mismatch')
    return result


def fingerprints(pg, database=None):
    return {table: pg.query("SELECT json_build_object('count',count(*),'digest',"
                           "md5(coalesce(string_agg(md5(row_to_json(t)::text),'' ORDER BY t.id),''))) "
                           f'FROM public.{table} t', database=database) for table in TABLES}


def drop_owned_restore(pg, name, created_by_this_run):
    if not re.fullmatch(r'vr_restore_[a-f0-9]{32}', name):
        raise ValueError('invalid_restore_database')
    if not created_by_this_run:
        raise RuntimeError('restore_database_not_owned')
    pg.query(f'DROP DATABASE "{name}" WITH (FORCE)')


def restore_check(pg, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    if directory.stat().st_mode & 0o077:
        raise RuntimeError('backup_directory_not_private')
    if shutil.disk_usage(directory).free < 1024**3:
        raise RuntimeError('backup_disk_headroom_required')
    name = 'vr_restore_' + uuid.uuid4().hex
    path = directory / (datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + name + '.dump')
    before = fingerprints(pg)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as output:
        command(['docker', 'exec', pg.container, 'pg_dump', '-Fc', '-U', pg.user, '-d', pg.database],
                'backup_failed', stdout=output, stderr=subprocess.PIPE)
    size = path.stat().st_size
    if not 0 < size <= 64 * 1024**2:
        raise RuntimeError('backup_outside_demo_size_limit')
    if before != fingerprints(pg):
        raise RuntimeError('source_changed_during_backup')
    created = False
    try:
        pg.query(f'CREATE DATABASE "{name}" TEMPLATE template0')
        created = True
        with open(path, 'rb') as source:
            command(['docker', 'exec', '-i', pg.container, 'pg_restore', '--exit-on-error', '--no-owner',
                     '--no-privileges', '-U', pg.user, '-d', name], 'restore_failed', stdin=source)
        if fingerprints(pg, database=name) != before:
            raise RuntimeError('restored_data_mismatch')
    finally:
        if created:
            drop_owned_restore(pg, name, created_by_this_run=True)
    return {'operation': 'restore-check', 'backup_bytes': size, 'restored_tables': len(TABLES),
            'fingerprints_equal': True, 'temporary_database_removed': True, 'source_database_untouched': True,
            'off_host_backup': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['seed', 'promote', 'restore-check'])
    parser.add_argument('--container', default='ticketing-postgres')
    parser.add_argument('--user')
    parser.add_argument('--user-id', type=int)
    parser.add_argument('--email-sha256')
    parser.add_argument('--backup-directory', default='/opt/virtual_room/backups')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    os.umask(0o077)
    pg = Database(container=args.container, user=args.user)
    if args.operation == 'seed':
        result = seed(pg, args.apply)
    elif args.operation == 'promote':
        result = promote(pg, args.user_id, args.email_sha256 or '', args.apply)
    else:
        result = restore_check(pg, args.backup_directory) if args.apply else {'operation': 'restore-check', 'apply': False}
    print(json.dumps(result))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'operation': 'failed', 'classification': str(error) if type(error) in (RuntimeError, ValueError) else type(error).__name__}))
        raise SystemExit(1)
