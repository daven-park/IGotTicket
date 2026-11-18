"""Exercise seed idempotence and restore with a disposable, network-isolated CI database."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import uuid

from operations import Database, command, promote, restore_check, seed
from journey import cleanup_owned_user


def main(output):
    os.umask(0o077)
    container = 'vr-demo-ci-' + uuid.uuid4().hex[:12]
    created = False
    try:
        command(['docker', 'run', '-d', '--name', container, '--network', 'none', '-e', 'POSTGRES_HOST_AUTH_METHOD=trust',
                 '-e', 'POSTGRES_DB=ticketing', 'postgres:16'], 'isolated_database_start_failed')
        created = True
        pg = Database(container=container, user='postgres')
        for attempt in range(45):
            try:
                pg.query('SELECT 1')
                break
            except RuntimeError:
                time.sleep(1)
        else:
            raise RuntimeError('isolated_database_not_ready')
        migrations = Path(__file__).resolve().parents[3] / 'backend/src/main/resources/db/migration'
        pg.query((migrations / 'V1__initial_schema.sql').read_text())
        pg.query((migrations / 'V3__reconcile_concert_seat_inventory.sql').read_text())
        pg.query('ALTER TABLE bookings RENAME CONSTRAINT uk_bookings_seat TO legacy_hibernate_booking_seat')
        pg.query((migrations / 'V4__allow_rebooking_cancelled_seats.sql').read_text())
        if pg.query("SELECT count(*) FROM pg_index WHERE indrelid='public.bookings'::regclass "
                    "AND indisunique AND pg_get_expr(indpred,indrelid) LIKE '%CONFIRMED%'") != '1':
            raise RuntimeError('legacy_constraint_migration_failed')
        first, second = seed(pg, True), seed(pg, True)
        if first != second:
            raise RuntimeError('seed_not_idempotent')
        # Synthetic local-only row, no password or access token is created or printed.
        identifier = int(pg.query("INSERT INTO users(email,password,name,role,created_at,updated_at) "
                                  "VALUES('owner@example.invalid','<REQUIRED_SECRET>','CI Owner','USER',now(),now()) RETURNING id"))
        digest = hashlib.sha256(b'owner@example.invalid').hexdigest()
        preview = promote(pg, identifier, digest, False)
        changed = promote(pg, identifier, digest, True)
        repeated = promote(pg, identifier, digest, True)
        if preview['changed'] or not changed['changed'] or repeated['changed']:
            raise RuntimeError('promotion_contract_failed')
        account = int(pg.query("INSERT INTO users(email,password,name,role,created_at,updated_at) "
                               "VALUES('journey@example.invalid','<REQUIRED_SECRET>','CI Journey','USER',now(),now()) RETURNING id"))
        account_digest = hashlib.sha256(b'journey@example.invalid').hexdigest()
        booking = int(pg.query(f"INSERT INTO bookings(user_id,concert_id,seat_id,status,total_price,booked_at) "
                               f"SELECT {account},concert_id,id,'CONFIRMED',price,now() FROM seats ORDER BY id LIMIT 1 RETURNING id"))
        try:
            cleanup_owned_user(pg, account, account_digest)
        except RuntimeError:
            pass
        else:
            raise RuntimeError('confirmed_booking_cleanup_not_refused')
        if pg.query(f'SELECT count(*) FROM users WHERE id={account}') != '1':
            raise RuntimeError('cleanup_changed_confirmed_account')
        pg.query(f"UPDATE bookings SET status='CANCELLED',cancelled_at=now() WHERE id={booking}")
        cleanup_owned_user(pg, account, account_digest)
        if pg.query(f'SELECT count(*) FROM users WHERE id={account}') != '0':
            raise RuntimeError('owned_cleanup_failed')
        with tempfile.TemporaryDirectory(prefix='demo-restore-') as directory:
            recovery = restore_check(pg, directory)
        edge_spec = importlib.util.spec_from_file_location('demo_edge', Path(__file__).with_name('edge-config.py'))
        edge = importlib.util.module_from_spec(edge_spec)
        edge_spec.loader.exec_module(edge)
        pin = Path(__file__).resolve().parents[3] / 'deploy/aws-demo/image.json'
        candidate = json.loads(pin.read_text())['caddy_image'] if pin.is_file() else 'caddy:2-alpine'
        command(['docker', 'pull', candidate], 'official_edge_image_pull_failed')
        image = json.loads(command(['docker', 'image', 'inspect', candidate], 'official_edge_image_inspect_failed'))[0]
        digest = next(item for item in image['RepoDigests'] if item.startswith('caddy@sha256:'))
        site = Path(__file__).resolve().parents[3] / 'deploy/aws-demo/site.json'
        hostname = json.loads(site.read_text())['hostname'] if site.is_file() else 'demo.example.invalid'
        config = edge.configuration(hostname, digest)
        with tempfile.TemporaryDirectory(prefix='demo-edge-') as directory:
            path = Path(directory) / 'Caddyfile'
            path.write_text(config['caddyfile'])
            command(['docker', 'run', '--rm', '--network', 'none', '-v', str(path) + ':/etc/caddy/Caddyfile:ro',
                     digest, 'caddy', 'validate', '--config', '/etc/caddy/Caddyfile', '--adapter', 'caddyfile'], 'edge_configuration_invalid')
        result = {'status': 'PASS', 'seed': first, 'idempotent': True, 'promotion_identity_checked': True,
                  'confirmed_booking_cleanup_refused': True, 'owned_cleanup_confirmed': True, 'recovery': recovery,
                  'edge_configuration_valid': True, 'edge_image': digest, 'certificate_requested': False,
                  'legacy_hibernate_constraint_migrated': True}
        Path(output).write_text(json.dumps(result, indent=2) + '\n')
    finally:
        if created:
            command(['docker', 'rm', '-f', '-v', container], 'isolated_database_cleanup_failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    try:
        main(args.output)
    except Exception as error:
        Path(args.output).write_text(json.dumps({'status': 'FAIL', 'classification': str(error) if type(error) is RuntimeError else type(error).__name__}))
        raise SystemExit(1)
