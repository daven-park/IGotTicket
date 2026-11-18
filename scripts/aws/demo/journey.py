"""One synthetic user, sequential live API journey. Credentials stay on EC2 in memory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import time
import urllib.error
import urllib.request
import uuid

from operations import Database


class Client:
    def __init__(self, base='http://127.0.0.1:8080'):
        if base != 'http://127.0.0.1:8080':
            raise ValueError('loopback_api_required')
        self.base, self.token = base, None
        self.completed_cycles = 0

    def request(self, method, path, data=None, headers=None):
        outgoing = {'Content-Type': 'application/json'}
        if self.token:
            outgoing['Authorization'] = 'Bearer ' + self.token
        outgoing.update(headers or {})
        request = urllib.request.Request(self.base + path, method=method, headers=outgoing,
                                         data=None if data is None else json.dumps(data).encode())
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                body = response.read(262144)
                if not body:
                    return None
                result = json.loads(body)
                if result.get('success') is not True:
                    raise RuntimeError('api_failure_response')
                return result.get('data')
        except urllib.error.HTTPError as error:
            raise RuntimeError('api_status_' + str(error.code)) from None

    def stream_status(self, session):
        request = urllib.request.Request(self.base + '/api/queue/status/' + session,
                                         headers={'Authorization': 'Bearer ' + self.token})
        with urllib.request.urlopen(request, timeout=10) as response:
            for _ in range(20):
                line = response.readline(65536)
                if line.startswith(b'data:'):
                    state = json.loads(line[5:]).get('status')
                    if state not in ('WAITING', 'READY'):
                        raise RuntimeError('unexpected_stream_status')
                    return
        raise RuntimeError('status_stream_missing')


def cleanup_owned_user(pg, identifier, email_sha256):
    if type(identifier) is not int or identifier < 1 or not re.fullmatch(r'[a-f0-9]{64}', email_sha256):
        raise ValueError('invalid_owned_account')
    digest = "encode(sha256(convert_to(lower(email),'UTF8')),'hex')"
    output = pg.query(f"""BEGIN;
DO $cleanup$ BEGIN
 PERFORM id FROM users WHERE id={identifier} AND {digest}='{email_sha256}' AND role='USER' FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'cleanup_account_identity_mismatch'; END IF;
 IF EXISTS(SELECT 1 FROM bookings WHERE user_id={identifier} AND status<>'CANCELLED') THEN
   RAISE EXCEPTION 'cleanup_requires_cancelled_bookings';
 END IF;
END; $cleanup$;
DELETE FROM bookings WHERE user_id={identifier} AND status='CANCELLED';
WITH removed AS (DELETE FROM users WHERE id={identifier} AND {digest}='{email_sha256}' AND role='USER' RETURNING id)
 SELECT count(*) FROM removed;
COMMIT;""")
    if output.strip() != '1':
        raise RuntimeError('owned_account_cleanup_not_confirmed')


def exit_session(client, session):
    try:
        client.request('POST', '/api/queue/exit', {'uuid': session})
    except RuntimeError as error:
        if str(error) != 'api_status_404':
            raise
    try:
        client.request('GET', '/api/queue/status/' + session + '/snapshot')
    except RuntimeError as error:
        if str(error) == 'api_status_404':
            return
        raise
    raise RuntimeError('demo_session_cleanup_failed')


def exercise(client, concert, repeat_booking=False):
    seats = client.request('GET', '/api/concerts/' + str(concert['id']) + '/seats')
    seat = next((row for row in seats if row['status'] == 'AVAILABLE'), None)
    if not seat:
        raise RuntimeError('demo_available_seat_missing')
    initial = client.request('GET', '/api/concerts/' + str(concert['id']))['availableSeats']
    completed = 0
    for _ in range(2 if repeat_booking else 1):
        session = None
        try:
            entered = client.request('POST', '/api/queue/enter', {'concertId': concert['id'], 'clientId': uuid.uuid4().hex})
            session = entered['uuid']
            client.stream_status(session)
            for _ in range(20):
                status = client.request('GET', '/api/queue/status/' + session + '/snapshot')
                if status['status'] == 'READY':
                    break
                time.sleep(1)
            else:
                raise RuntimeError('demo_queue_not_ready')
            grant = client.request('GET', '/api/queue/token/' + session,
                                   headers={'X-Queue-Client-Id': entered['ownerClientId']})
            booking = client.request('POST', '/api/bookings', {'concertId': concert['id'], 'seatId': seat['id']},
                                     headers={'X-Queue-Token': grant['token']})
            if booking['status'] != 'CONFIRMED':
                raise RuntimeError('booking_not_confirmed')
            history = client.request('GET', '/api/bookings/me')
            if not any(row['id'] == booking['id'] and row['status'] == 'CONFIRMED' for row in history):
                raise RuntimeError('booking_history_missing')
            if client.request('GET', '/api/concerts/' + str(concert['id']))['availableSeats'] != initial - 1:
                raise RuntimeError('reserved_inventory_mismatch')
            client.request('DELETE', '/api/bookings/' + str(booking['id']))
            if client.request('GET', '/api/concerts/' + str(concert['id']))['availableSeats'] != initial:
                raise RuntimeError('cancelled_inventory_mismatch')
            completed += 1
            client.completed_cycles += 1
        finally:
            if session:
                exit_session(client, session)
    return completed


def main(output, repeat_booking):
    os.umask(0o077)
    client, pg = Client(), Database()
    email = 'vr-demo-journey-' + uuid.uuid4().hex + '@example.invalid'
    password = secrets.token_urlsafe(32)
    email_digest = hashlib.sha256(email.encode()).hexdigest()
    identifier, refresh, failure = None, None, None
    completed, cleanup = 0, False
    journal = Path(str(output) + '.ownership.json')
    journal_created = False
    if journal.exists():
        raise RuntimeError('prior_owned_cleanup_pending')
    try:
        user = client.request('POST', '/api/auth/signup', {'email': email, 'password': password, 'name': 'Demo Journey'})
        identifier = user['id']
        fd = os.open(journal, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as record:
            json.dump({'owned_user_id': identifier, 'email_sha256': email_digest}, record)
        journal_created = True
        login = client.request('POST', '/api/auth/login', {'email': email, 'password': password})
        password = None
        client.token, refresh = login['accessToken'], login['refreshToken']
        concerts = client.request('GET', '/api/concerts?size=100')['content']
        concert = next((row for row in concerts if row['title'] == 'Virtual Room Demo: Stage A'
                        and row['artist'] == 'Virtual Room Demo Ensemble' and row['venue'] == 'Virtual Room Demo Hall'), None)
        if not concert:
            raise RuntimeError('owned_demo_concert_missing')
        completed = exercise(client, concert, repeat_booking=repeat_booking)
    except Exception as error:
        completed = client.completed_cycles
        failure = str(error) if type(error) is RuntimeError else type(error).__name__
    finally:
        try:
            if client.token:
                for booking in client.request('GET', '/api/bookings/me'):
                    if booking['status'] == 'CONFIRMED':
                        client.request('DELETE', '/api/bookings/' + str(booking['id']))
                client.request('POST', '/api/auth/logout', {'refreshToken': refresh})
            if identifier:
                cleanup_owned_user(pg, identifier, email_digest)
            if journal_created:
                journal.unlink()
            cleanup = True
        except Exception:
            failure = failure or 'owned_journey_cleanup_failed'
        client.token, refresh, password = None, None, None
    result = {'status': 'PASS' if failure is None and cleanup else 'FAIL', 'classification': failure,
              'synthetic_users': 1, 'completed_booking_cancel_cycles': completed, 'cleanup_confirmed': cleanup,
              'credentials_persisted': False, 'load_test': False, 'browser_journey': False}
    Path(output).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--repeat-booking', action='store_true')
    args = parser.parse_args()
    try:
        raise SystemExit(main(args.output, args.repeat_booking))
    except Exception as error:
        print(json.dumps({'status': 'FAIL', 'classification': type(error).__name__}))
        raise SystemExit(1)
