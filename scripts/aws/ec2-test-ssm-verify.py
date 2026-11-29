"""Reuse the demo checks with only the SSM test project's verified PostgreSQL ID."""
import re
import secrets
import sys
from pathlib import Path


def verify(bundle, container, evidence):
    if not re.fullmatch('[a-f0-9]{64}', container):
        raise ValueError('invalid_test_postgres_id')
    sys.path.insert(0, str(bundle / 'demo'))
    import journey
    import operations

    # The existing CLI admits the public test and CI container names only.
    pg = operations.Database.__new__(operations.Database)
    pg.container, pg.database, pg.user = container, 'ticketing', 'ticketing'
    journey.Database = lambda: pg
    client = journey.Client()
    for email in ('user@test.com', 'admin@test.com'):
        try:
            client.request('POST', '/api/auth/login', {'email': email, 'password': secrets.token_urlsafe(32)})
        except RuntimeError as error:
            if str(error) not in ('api_status_400', 'api_status_401', 'api_status_403', 'api_status_404'):
                raise
        else:
            raise RuntimeError('development_seed_login_accepted')
    print('Both removed development seed identities denied login')
    seeded = operations.seed(pg, apply=True)
    assert seeded['demo_concerts'] == 2 and seeded['demo_seats'] == 32
    if journey.main(evidence / 'journey.json', repeat_booking=True):
        raise RuntimeError('synthetic_journey_failed')
    assert pg.query("SELECT count(*) FROM users WHERE email LIKE 'vr-demo-journey-%@example.invalid'") == '0'
    assert operations.seed(pg, apply=True)['inventory_matches']

    fingerprint = operations.fingerprints

    def fingerprint_with_flyway(db, database=None):
        tables = fingerprint(db, database)
        tables['flyway_schema_history'] = db.query(
            'SELECT version,script,checksum,success,type FROM flyway_schema_history ORDER BY installed_rank',
            database=database,
        )
        return tables

    operations.fingerprints = fingerprint_with_flyway
    result = operations.restore_check(pg, evidence / 'backups')
    assert result['temporary_database_removed'] and result['source_database_untouched']
    print(f"Private backup restored and compared across {len(operations.TABLES)} tables and Flyway history; "
          f"temporary database removed; backup bytes={result['backup_bytes']}")


if __name__ == '__main__':
    try:
        verify(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
    except Exception as error:
        print(f'SSM test verification failed with {type(error).__name__}')
        raise SystemExit(1) from None
