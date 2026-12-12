"""VM-only socket/RESP fixtures. No Docker, accounts, cloud or application load."""
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import threading
import time
import unittest


ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('phase7_redis_fixture_proxy', ROOT / 'scripts/load/phase7-redis-fixture-proxy.py')
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)
SOURCE = ROOT / 'backend/src/main/java/com/ticketing/backend/domain/queue/service/QueueService.java'
SOURCE_SHA = 'd89aa3bbb29c65fafa5d0a6e234401e5b2824c202dfe5c38dd65aadf7eab7dbf'
U0 = b'11111111-1111-4111-8111-111111111111'
U1 = b'22222222-2222-4222-8222-222222222222'
U2 = b'33333333-3333-4333-8333-333333333333'
U3 = b'44444444-4444-4444-8444-444444444444'


def wait_for(predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.01)
    raise AssertionError('fixture_wait_deadline')


def bulk(value):
    return b'$-1\r\n' if value is None else b'$' + str(len(value)).encode() + b'\r\n' + value + b'\r\n'


class FakeRedis:
    """Real sockets with a tiny independent command state machine, not a Redis proof.

    Only tests the proxy protocol/action ordering. The parent VM integration must
    exercise the pinned Lua against actual Redis and check backend attempt events.
    """
    def __init__(self, scripts, *, snapshot_noscript=False, hang=False, legacy_create=None):
        self.scripts = scripts
        self.hashes = {hashlib.sha1(value).hexdigest().encode(): key for key, value in scripts.items()}
        self.legacy_create = legacy_create
        if legacy_create is not None:
            self.hashes[hashlib.sha1(legacy_create).hexdigest().encode()] = p.CREATE
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.listener = socket.socket()
        self.listener.bind(('127.0.0.1', 0)); self.listener.listen(16); self.listener.settimeout(.1)
        self.address = self.listener.getsockname()
        self.threads, self.sockets = [], []
        self.uuid = U0
        self.session_status = b'WAITING'
        self.status_reads = 0
        self.snapshot_noscript = snapshot_noscript
        self.hang = hang
        self.create_calls = self.delete_calls = 0
        self.create_kinds = []
        self.acceptor = threading.Thread(target=self.accept)

    def __enter__(self):
        self.acceptor.start()
        return self

    def accept(self):
        while not self.stopped.is_set():
            try:
                sock, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            sock.settimeout(.1)
            with self.lock:
                self.sockets.append(sock)
                thread = threading.Thread(target=self.peer, args=(sock,))
                self.threads.append(thread)
            thread.start()

    def reply(self, parts):
        op = parts[0].upper()
        if op == b'HELLO':
            return b'%2\r\n+server\r\n+redis\r\n+proto\r\n:3\r\n'
        if op == b'PING':
            return b'+PONG\r\n'
        if op == b'EXISTS':
            return b':0\r\n'
        if op == b'HGET':
            field = parts[2]
            if field == b'status':
                self.status_reads += 1
            return bulk(None if self.uuid is None else {b'userId': b'1', b'concertId': b'1',
                        b'status': self.session_status, b'ownerClientId': b'PRIVATE_CLIENT_CANARY'}.get(field))
        if op == b'ZRANK':
            return b':0\r\n' if self.uuid is not None else b'$-1\r\n'
        if op not in (b'EVAL', b'EVALSHA'):
            return b'-ERR PRIVATE_ERROR_CANARY\r\n'
        name = self.hashes.get(parts[1]) if op == b'EVALSHA' else next((key for key, val in self.scripts.items() if val == parts[1]), None)
        if op == b'EVAL' and parts[1] == self.legacy_create:
            name = p.CREATE
        n = int(parts[2]); args = parts[3 + n:]
        if name == p.CREATE:
            self.create_calls += 1
            self.create_kinds.append(args[7:])
            if self.uuid is None:
                self.uuid = args[4]
                return bulk(b'C:0:1')
            return bulk(b'E:' + self.uuid)
        if name == p.DELETE:
            self.delete_calls += 1
            if self.uuid == args[0]:
                self.uuid = None
                return bulk(b'O')
            return bulk(b'N')
        if name == p.SNAPSHOT:
            if op == b'EVALSHA' and self.snapshot_noscript:
                self.snapshot_noscript = False
                return b'-NOSCRIPT No matching script\r\n'
            return bulk(b'N' if self.uuid is None else b'W:0:1')
        return b'-ERR PRIVATE_ERROR_CANARY\r\n'

    def peer(self, sock):
        try:
            reader = p.FrameReader(sock, self.stopped, 1)
            while not self.stopped.is_set():
                frame = reader.read(idle=True)
                if frame is None:
                    return
                parts = p.command_parts(frame)
                if self.hang:
                    self.stopped.wait(5)
                    return
                with self.lock:
                    reply = self.reply(parts)
                sock.sendall(reply)
        except (OSError, p.FixtureFailure):
            pass

    def __exit__(self, *unused):
        self.stopped.set(); self.listener.close()
        with self.lock:
            sockets, threads = list(self.sockets), list(self.threads)
        for sock in sockets:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
        self.acceptor.join(2)
        for thread in threads:
            thread.join(2)
        if self.acceptor.is_alive() or any(t.is_alive() for t in threads):
            raise AssertionError('fake_server_cleanup')


class Client:
    def __init__(self, address):
        self.sock = socket.create_connection(address, timeout=1)
        self.sock.settimeout(.1)
        self.reader = p.FrameReader(self.sock, threading.Event(), 2)

    def request(self, parts):
        self.sock.sendall(p.encode_command(parts))
        return self.reader.read(idle=True)

    def close(self):
        self.sock.close()


class RedisFixtureProxyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scripts = p.load_queue_scripts(SOURCE, SOURCE_SHA)

    def proxy(self, upstream, **kwargs):
        return p.RedisFixtureProxy(upstream, scripts=self.scripts, allowed_user_ids={1}, allowed_concert_ids={1}, **kwargs)

    def eval(self, name, keys, args, *, sha=True):
        return [b'EVALSHA' if sha else b'EVAL', hashlib.sha1(self.scripts[name]).hexdigest().encode() if sha else self.scripts[name], str(len(keys)).encode(), *keys, *args]

    def create(self, uid):
        return self.eval(p.CREATE, [b'queue:{1}:sequence', b'queue:session:' + uid, b'queue:{1}:waiting',
                         b'queue:{1}:user:1:session', b'queue:{1}:waiting:expires'],
                         [b'1', b'1', b'2026-10-26T00:00:00Z', b'PRIVATE_CLIENT_CANARY', uid,
                          b'1792973000000', b'queue:session:'])

    def snapshot(self, uid, sha=True):
        return self.eval(p.SNAPSHOT, [b'queue:session:' + uid, b'queue:{1}:waiting'], [uid], sha=sha)

    def run_retry(self, outcome, *, noscript=False, kind=None, legacy_create=None, sha=True):
        with FakeRedis(self.scripts, snapshot_noscript=noscript, legacy_create=legacy_create) as upstream:
            with self.proxy(upstream.address) as proxy:
                proxy.arm_retry(1, 1, outcome=outcome)
                client = Client(proxy.address)
                try:
                    for candidate in (U1, U2, U3):
                        command = self.create(candidate)
                        if kind is not None:
                            command.append(kind)
                        if legacy_create is not None:
                            command[:2] = ([b'EVALSHA', hashlib.sha1(legacy_create).hexdigest().encode()]
                                           if sha else [b'EVAL', legacy_create])
                        reply = client.request(command); self.assertEqual(reply[0], b'$')
                        existing = reply[1][2:]
                        for field in (b'userId', b'concertId', b'status', b'ownerClientId'):
                            client.request([b'HGET', b'queue:session:' + existing, field])
                        self.assertEqual(client.request([b'ZRANK', b'queue:{1}:waiting', existing])[1], b'0')
                        snapshot = client.request(self.snapshot(existing))
                        if snapshot[0] == b'-':
                            self.assertTrue(snapshot[1].startswith(b'NOSCRIPT '))
                            snapshot = client.request(self.snapshot(existing, sha=False))
                        self.assertEqual(snapshot[1], b'W:0:1' if candidate == U3 and outcome == 'attempt3_success' else b'N')
                    value = proxy.summary()
                    self.assertIsNone(value['first_failure']); self.assertTrue(value['scenario']['completed'])
                    self.assertEqual(value['scenario']['attempts'], 3)
                    self.assertEqual(value['scenario']['legal_deletions'], 2 if outcome == 'attempt3_success' else 3)
                    self.assertEqual(value['scenario']['legal_recreations'], 2)
                    self.assertEqual(value['scenario']['snapshot_replies'], 3)
                    self.assertIs(value['scenario']['require_waiting'], True)
                    self.assertEqual(value['scenario']['waiting_precondition'], dict(
                        attempt=2 if outcome == 'attempt3_success' else 3, zrank_seen=True, session_status='WAITING'))
                    self.assertEqual(upstream.uuid, U3 if outcome == 'attempt3_success' else None)
                    self.assertEqual(upstream.create_kinds, [[] if kind is None else [kind]] * 5)
                    self.assertNotIn('PRIVATE_', json.dumps(value)); self.assertNotIn(U0.decode(), json.dumps(value))
                    proxy.disarm()
                    self.assertEqual(proxy.summary()['scenario'], value['scenario'])
                finally:
                    client.close()
            self.assertTrue(proxy.summary()['closed']); self.assertEqual(proxy.summary()['active_connections'], 0)

    def test_third_attempt_success_keeps_actual_third_session(self):
        self.run_retry('attempt3_success')

    def test_create_retries_forward_and_replay_the_p5_concert_kind(self):
        for kind in (b'NORMAL', b'REAL'):
            with self.subTest(kind=kind):
                self.run_retry('attempt3_success', kind=kind)

    def test_create_retries_recognize_the_pinned_diagnostic_image_script(self):
        legacy_create = self.scripts[p.CREATE].split(b"local rank = redis.call('ZRANK'", 1)[0] + (
            b"return 'C:' .. redis.call('ZRANK', KEYS[3], ARGV[5]) .. ':' .. redis.call('ZCARD', KEYS[3])\n")
        for sha in (True, False):
            with self.subTest(sha=sha):
                self.run_retry('attempt3_success', legacy_create=legacy_create, sha=sha)

    def test_three_lost_snapshots_exhaust_with_no_session_left(self):
        self.run_retry('attempt3_exhausted')

    def test_real_noscript_fallback_does_not_repeat_legal_delete(self):
        self.run_retry('attempt3_exhausted', noscript=True)

    def precondition_failure(self, *, zrank, status):
        with FakeRedis(self.scripts) as upstream:
            with self.proxy(upstream.address) as proxy:
                proxy.arm_retry(1, 1, outcome='attempt3_exhausted')
                client = Client(proxy.address)
                try:
                    existing = client.request(self.create(U1))[1][2:]
                    if zrank:
                        client.request([b'ZRANK', b'queue:{1}:waiting', existing])
                    with upstream.lock:
                        upstream.session_status = status
                    self.assertIsNone(client.request(self.snapshot(existing)))
                    wait_for(lambda: proxy.summary()['first_failure'] is not None)
                    value = proxy.summary()
                    self.assertEqual(value['first_failure'], 'fixture_waiting_required')
                    self.assertEqual(value['scenario']['attempts'], 1)
                    self.assertEqual(value['scenario']['snapshot_replies'], 0)
                    self.assertEqual(value['scenario']['legal_deletions'], 0)
                    self.assertEqual(upstream.delete_calls, 0)
                    self.assertEqual(upstream.status_reads, 1 if zrank else 0)
                    self.assertNotIn('PRIVATE_', json.dumps(value)); self.assertNotIn(existing.decode(), json.dumps(value))
                    proxy.disarm()
                    self.assertEqual(proxy.summary()['scenario'], value['scenario'])
                    return value['scenario']['waiting_precondition']
                finally:
                    client.close()

    def test_missing_zrank_records_not_read_without_extra_redis_command(self):
        self.assertEqual(self.precondition_failure(zrank=False, status=b'READY'),
                         dict(attempt=1, zrank_seen=False, session_status='NOT_READ'))

    def test_ready_after_zrank_records_exact_enum_and_keeps_guard_failure(self):
        self.assertEqual(self.precondition_failure(zrank=True, status=b'READY'),
                         dict(attempt=1, zrank_seen=True, session_status='READY'))

    def test_other_absent_and_expired_preconditions_never_persist_raw_value(self):
        for value, expected in ((b'PRIVATE_STATUS_CANARY', 'OTHER'), (None, 'ABSENT'), (b'EXPIRED', 'EXPIRED')):
            self.assertEqual(self.precondition_failure(zrank=True, status=value),
                             dict(attempt=1, zrank_seen=True, session_status=expected))

    def test_source_and_individual_lua_pins_reject_tampering(self):
        with self.assertRaisesRegex(p.FixtureFailure, '^fixture_script_pin$'):
            p.load_queue_scripts(SOURCE, '0' * 64)
        altered = dict(self.scripts); altered[p.CREATE] += b' PRIVATE_CANARY'
        with self.assertRaisesRegex(p.FixtureFailure, '^fixture_script_pin$'):
            p.checked_scripts(altered)

    def test_non_loopback_and_boolean_port_rejected_before_socket(self):
        for address in (('localhost', 6379), ('::1', 6379), ('192.0.2.1', 6379), ('127.0.0.1', True)):
            with self.assertRaisesRegex(p.FixtureFailure, '^fixture_input$'):
                self.proxy(address)

    def test_startup_with_empty_user_set_and_one_time_registration(self):
        with FakeRedis(self.scripts) as upstream:
            with p.RedisFixtureProxy(upstream.address, scripts=self.scripts, allowed_user_ids=set(),
                                     allowed_concert_ids={1}) as proxy:
                client = Client(proxy.address)
                try:
                    self.assertEqual(client.request([b'PING'])[2], b'+PONG\r\n')
                    with self.assertRaisesRegex(p.FixtureFailure, '^fixture_input$'):
                        proxy.arm_retry(1, 1, outcome='attempt3_success')
                    proxy.register_users({1})
                    with self.assertRaisesRegex(p.FixtureFailure, '^fixture_input$'):
                        proxy.register_users({2})
                    proxy.arm_retry(1, 1, outcome='attempt3_success')
                finally:
                    client.close()
            self.assertEqual(proxy.summary()['first_failure'], 'fixture_plan_incomplete')

    def test_unseeded_retry_fails_without_fabricating_existing_reply(self):
        with FakeRedis(self.scripts) as upstream:
            upstream.uuid = None
            with self.proxy(upstream.address) as proxy:
                proxy.arm_retry(1, 1, outcome='attempt3_success')
                client = Client(proxy.address)
                try:
                    self.assertIsNone(client.request(self.create(U1)))
                    wait_for(lambda: proxy.summary()['first_failure'] is not None)
                    self.assertEqual(proxy.summary()['first_failure'], 'fixture_unseeded')
                    self.assertEqual(upstream.delete_calls, 0)
                    self.assertFalse(proxy.summary()['scenario']['completed'])
                finally:
                    client.close()

    def test_target_key_mismatch_stops_before_any_legal_control_write(self):
        with FakeRedis(self.scripts) as upstream:
            with self.proxy(upstream.address) as proxy:
                proxy.arm_retry(1, 1, outcome='attempt3_exhausted')
                client = Client(proxy.address)
                try:
                    parts = self.create(U1); parts[3] = b'queue:{999}:sequence'
                    self.assertIsNone(client.request(parts))
                    wait_for(lambda: proxy.summary()['first_failure'] is not None)
                    self.assertEqual(proxy.summary()['first_failure'], 'fixture_target_mismatch')
                    self.assertEqual(upstream.create_calls, 0); self.assertEqual(upstream.delete_calls, 0)
                finally:
                    client.close()

    def test_jwt_delay_is_exact_key_once_and_reply_is_not_forged(self):
        digest = 'a' * 64
        with FakeRedis(self.scripts) as upstream:
            with self.proxy(upstream.address) as proxy:
                proxy.arm_jwt_timeout(digest, delay_seconds=3.1)
                client = Client(proxy.address)
                try:
                    self.assertEqual(client.request([b'EXISTS', b'auth:revoked:' + b'b' * 64])[1], b'0')
                    began = time.monotonic()
                    client.sock.sendall(p.encode_command([b'EXISTS', b'auth:revoked:' + digest.encode()]))
                    with self.assertRaises(socket.timeout):
                        client.sock.recv(1)
                    client.reader.timeout = 5
                    self.assertEqual(client.reader.read()[2], b':0\r\n')
                    self.assertGreaterEqual(time.monotonic() - began, 3)
                    self.assertEqual(client.request([b'EXISTS', b'auth:revoked:' + digest.encode()])[2], b':0\r\n')
                    value = proxy.summary()
                    self.assertTrue(value['scenario']['completed']); self.assertEqual(value['scenario']['jwt_reply_delays'], 1)
                    self.assertNotIn(digest, json.dumps(value)); self.assertIsNone(value['first_failure'])
                finally:
                    client.close()

    def test_resp3_hello_and_pipelined_commands_keep_reply_order(self):
        with FakeRedis(self.scripts) as upstream:
            with self.proxy(upstream.address) as proxy:
                client = Client(proxy.address)
                try:
                    self.assertEqual(client.request([b'HELLO', b'3'])[0], b'%')
                    client.sock.sendall(p.encode_command([b'PING']) + p.encode_command([b'EXISTS', b'canary']))
                    self.assertEqual(client.reader.read()[2], b'+PONG\r\n')
                    self.assertEqual(client.reader.read()[2], b':0\r\n')
                finally:
                    client.close()

    def test_denied_pubsub_does_not_reach_upstream(self):
        with FakeRedis(self.scripts) as upstream:
            with self.proxy(upstream.address) as proxy:
                client = Client(proxy.address)
                try:
                    self.assertIsNone(client.request([b'SUBSCRIBE', b'PRIVATE_CHANNEL']))
                    wait_for(lambda: proxy.summary()['first_failure'] is not None)
                    self.assertEqual(proxy.summary()['first_failure'], 'fixture_command_denied')
                    self.assertEqual(proxy.summary()['forwarded_commands'], 0)
                finally:
                    client.close()

    def test_upstream_hang_has_fixed_timeout_and_closes_threads(self):
        with FakeRedis(self.scripts, hang=True) as upstream:
            with self.proxy(upstream.address, io_timeout=.1) as proxy:
                client = Client(proxy.address)
                try:
                    self.assertIsNone(client.request([b'PING']))
                    wait_for(lambda: proxy.summary()['first_failure'] is not None)
                    self.assertEqual(proxy.summary()['first_failure'], 'fixture_timeout')
                finally:
                    client.close()
            self.assertFalse(any(thread.is_alive() for thread in proxy.threads))

    def test_close_cancels_idle_partial_frame_and_marks_incomplete_plan(self):
        with FakeRedis(self.scripts) as upstream:
            proxy = self.proxy(upstream.address).start()
            proxy.arm_retry(1, 1, outcome='attempt3_exhausted')
            client = Client(proxy.address)
            client.sock.sendall(b'*2\r\n$4\r\nPI')
            wait_for(lambda: proxy.summary()['active_connections'] == 1)
            proxy.close(); client.close()
            self.assertEqual(proxy.summary()['first_failure'], 'fixture_plan_incomplete')
            self.assertFalse(any(thread.is_alive() for thread in proxy.threads))
            self.assertEqual(proxy.summary()['active_connections'], 0)

    def test_connection_limit_is_sticky_without_raw_content(self):
        with FakeRedis(self.scripts) as upstream:
            with self.proxy(upstream.address, max_connections=1) as proxy:
                first = Client(proxy.address); second = None
                try:
                    wait_for(lambda: proxy.summary()['active_connections'] == 1)
                    second = Client(proxy.address)
                    wait_for(lambda: proxy.summary()['first_failure'] is not None)
                    self.assertEqual(proxy.summary()['first_failure'], 'fixture_connection_limit')
                    self.assertEqual(first.request([b'PING'])[2], b'+PONG\r\n')
                    self.assertEqual(proxy.summary()['first_failure'], 'fixture_connection_limit')
                finally:
                    first.close()
                    if second:
                        second.close()


class FramingTests(unittest.TestCase):
    def read(self, raw):
        left, right = socket.socketpair()
        try:
            left.settimeout(.1); right.sendall(raw); right.shutdown(socket.SHUT_WR)
            return p.FrameReader(left, threading.Event(), .2).read()
        finally:
            left.close(); right.close()

    def test_binary_bulk_nested_map_set_attribute_and_push_are_exact(self):
        for raw, kind in [(b'$5\r\na\x00\r\nb\r\n', b'$'),
                          (b'%1\r\n+k\r\n~2\r\n:1\r\n_\r\n', b'%'),
                          (b'|1\r\n+k\r\n+v\r\n', b'|'),
                          (b'>2\r\n+notice\r\n$1\r\nx\r\n', b'>')]:
            result = self.read(raw)
            self.assertEqual(result[0], kind); self.assertEqual(result[2], raw)

    def test_oversize_header_depth_and_invalid_framing_rejected_without_body(self):
        for raw in (b'$131073\r\n', b'*1025\r\n', b'*1\r\n' * 10 + b'+x\r\n',
                    b'$1\r\nx!!', b'?PRIVATE_CANARY\r\n'):
            with self.assertRaises(p.FixtureFailure) as caught:
                self.read(raw)
            self.assertIn(caught.exception.code, {'fixture_frame_limit', 'fixture_protocol'})
            self.assertNotIn('PRIVATE_', str(caught.exception))

    def test_declared_length_overflow_is_rejected_before_allocation(self):
        with self.assertRaisesRegex(p.FixtureFailure, '^fixture_frame_limit$'):
            self.read(b'$999999999999999999\r\n')

    def test_aggregate_command_budget_rejected_before_join(self):
        with self.assertRaisesRegex(p.FixtureFailure, '^fixture_frame_limit$'):
            p.encode_command([b'x' * p.MAX_BULK] * 3)


if __name__ == '__main__':
    unittest.main()
