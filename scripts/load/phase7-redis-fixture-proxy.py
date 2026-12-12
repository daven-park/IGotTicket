#!/usr/bin/env python3
"""VM-only, disposable loopback Redis fixture. No CLI, logging or raw persistence.

Use a dedicated, passwordless disposable Redis; never a forwarded/cloud Redis.
load_queue_scripts() pins the actual Java text blocks AND their reviewed content.
The proxy forwards real replies, injecting only the pinned legal create/delete Lua
through a separate connection. One controlled HTTP enter per armed user/concert is
required. Parent fixture must also verify server diagnostics' actual attempt.
RESP2/3 standalone command/reply is supported; PubSub, transactions and tracking
are rejected. No server credentials, response bodies, keys or IDs enter summary().
"""

import hashlib
import re
import socket
import threading
import time
import textwrap
from pathlib import Path

MAX_FRAME = 256 * 1024
MAX_BULK = 128 * 1024
MAX_ITEMS = 1024
MAX_DEPTH = 8
MAX_NODES = 4096
PINNED_SCRIPTS = {
    'CREATE_WAITING_SESSION_SCRIPT': 'ebe6524d6e778d8d7902312e325a547581948ec08b8921981196e829f9f56c6a',
    'DELETE_SESSION_SCRIPT': 'a1152393b937ff93d72efe994c70bcbc9eb8ac032519cbaf1df15f0bc2f4c7c5',
    'READ_STATUS_SNAPSHOT_SCRIPT': 'cdeb1d3285779da87ba617224f6c735c33977477ffdac09c8fcffedaf6494643',
}
CREATE, DELETE, SNAPSHOT = PINNED_SCRIPTS
# The diagnostic image at abeb77963f3d still sends the pre-P5 script.
# These digests only recognize incoming commands. Control calls replay the current pin.
LEGACY_CREATE_SHA1 = b'ccce831d2e6b15c5057deb671b7cd429411932ab'
LEGACY_CREATE_SHA256 = '463d0d729b0ac114b7afda9d003fb668f1f0dceb8e215b4760fade11b34d39de'
UUID = re.compile(rb'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
DENIED = {b'SUBSCRIBE', b'PSUBSCRIBE', b'SSUBSCRIBE', b'MONITOR', b'SYNC', b'PSYNC',
          b'MULTI', b'EXEC', b'WATCH', b'UNWATCH', b'DISCARD', b'FLUSHALL', b'FLUSHDB',
          b'CONFIG', b'SHUTDOWN', b'REPLICAOF', b'SLAVEOF', b'MIGRATE', b'MODULE', b'DEBUG'}
CODES = frozenset({
    'fixture_input', 'fixture_script_pin', 'fixture_protocol', 'fixture_frame_limit',
    'fixture_timeout', 'fixture_stopped', 'fixture_upstream_eof', 'fixture_io',
    'fixture_command_denied', 'fixture_connection_limit', 'fixture_already_armed',
    'fixture_plan_incomplete', 'fixture_control_reply', 'fixture_target_mismatch',
    'fixture_unseeded', 'fixture_sequence', 'fixture_waiting_required',
    'fixture_cleanup_incomplete', 'fixture_internal',
})


class FixtureFailure(ValueError):
    def __init__(self, code):
        self.code = code if code in CODES else 'fixture_internal'
        super().__init__(self.code)


def require(value, code='fixture_input'):
    if not value:
        raise FixtureFailure(code)


def load_queue_scripts(source, expected_source_sha256):
    """Read reviewed source, never execute it. No arbitrary Lua can be injected."""
    require(isinstance(expected_source_sha256, str) and
            re.fullmatch(r'[0-9a-f]{64}', expected_source_sha256))
    try:
        path = Path(source)
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1024 * 1024)
        with path.open('rb') as stream:
            raw = stream.read(1024 * 1024 + 1)
        require(len(raw) <= 1024 * 1024, 'fixture_script_pin')
    except OSError:
        raise FixtureFailure('fixture_script_pin') from None
    require(hashlib.sha256(raw).hexdigest() == expected_source_sha256, 'fixture_script_pin')
    try:
        body = raw.decode('utf-8')
        scripts = {}
        for name in PINNED_SCRIPTS:
            found = re.findall(r'\b' + name + r'\s*=\s*new DefaultRedisScript<>\("""\n(.*?)""", String.class\);', body, re.S)
            require(len(found) == 1, 'fixture_script_pin')
            scripts[name] = textwrap.dedent(found[0]).encode('utf-8')
        return checked_scripts(scripts)
    except UnicodeError:
        raise FixtureFailure('fixture_script_pin') from None


def checked_scripts(scripts):
    require(isinstance(scripts, dict) and set(scripts) == set(PINNED_SCRIPTS), 'fixture_script_pin')
    for name, digest in PINNED_SCRIPTS.items():
        require(type(scripts[name]) is bytes and hashlib.sha256(scripts[name]).hexdigest() == digest,
                'fixture_script_pin')
    return dict(scripts)


def encode_command(parts):
    require(isinstance(parts, (list, tuple)) and 0 < len(parts) <= MAX_ITEMS, 'fixture_protocol')
    require(all(type(p) is bytes and len(p) <= MAX_BULK for p in parts), 'fixture_frame_limit')
    require(sum(len(p) + len(str(len(p))) + 5 for p in parts) + len(str(len(parts))) + 3 <= MAX_FRAME,
            'fixture_frame_limit')
    raw = b'*' + str(len(parts)).encode() + b'\r\n'
    raw += b''.join(b'$' + str(len(p)).encode() + b'\r\n' + p + b'\r\n' for p in parts)
    require(len(raw) <= MAX_FRAME, 'fixture_frame_limit')
    return raw


class FrameReader:
    """Bounded framing; replies remain exact bytes, not reconstructed RESP values."""
    def __init__(self, sock, stopped, timeout=6):
        self.sock, self.stopped, self.timeout = sock, stopped, timeout
        self.buffer = bytearray()

    def read(self, idle=False):
        deadline = None if idle and not self.buffer else time.monotonic() + self.timeout
        raw = bytearray()
        nodes = [0]

        def take(n):
            nonlocal deadline
            require(n >= 0 and len(raw) + n <= MAX_FRAME, 'fixture_frame_limit')
            while len(self.buffer) < n:
                if self.stopped.is_set():
                    raise FixtureFailure('fixture_stopped')
                if deadline is not None and time.monotonic() >= deadline:
                    raise FixtureFailure('fixture_timeout')
                try:
                    chunk = self.sock.recv(min(65536, MAX_FRAME - len(self.buffer)))
                except socket.timeout:
                    continue
                if not chunk:
                    if idle and not raw and not self.buffer:
                        return None
                    raise FixtureFailure('fixture_upstream_eof')
                if deadline is None:
                    deadline = time.monotonic() + self.timeout
                self.buffer.extend(chunk)
                require(len(self.buffer) <= MAX_FRAME, 'fixture_frame_limit')
            result = bytes(self.buffer[:n]); del self.buffer[:n]
            raw.extend(result)
            return result

        def line():
            row = bytearray()
            while not row.endswith(b'\r\n'):
                require(len(row) < 4096, 'fixture_frame_limit')
                part = take(1)
                require(part is not None, 'fixture_protocol')
                row.extend(part)
            return bytes(row[:-2])

        def count(value):
            require(re.fullmatch(rb'-?(?:0|[1-9][0-9]*)', value) is not None, 'fixture_protocol')
            require(len(value) <= 12, 'fixture_frame_limit')
            return int(value)

        def frame(depth):
            require(depth <= MAX_DEPTH, 'fixture_frame_limit')
            nodes[0] += 1
            require(nodes[0] <= MAX_NODES, 'fixture_frame_limit')
            kind = take(1)
            if kind is None:
                return None, None
            require(kind in (b'+', b'-', b':', b'$', b'*', b'_', b'#', b',', b'(', b'!', b'=', b'%', b'~', b'>', b'|'), 'fixture_protocol')
            header = line()
            if kind in (b'$', b'!', b'='):
                size = count(header)
                if size == -1 and kind == b'$':
                    return kind, None
                require(0 <= size <= MAX_BULK, 'fixture_frame_limit')
                value = take(size)
                require(take(2) == b'\r\n', 'fixture_protocol')
                return kind, value
            if kind in (b'*', b'%', b'~', b'>', b'|'):
                size = count(header)
                if size == -1 and kind == b'*':
                    return kind, None
                require(0 <= size <= MAX_ITEMS, 'fixture_frame_limit')
                values = [frame(depth + 1) for _ in range(size * (2 if kind in (b'%', b'|') else 1))]
                return kind, values
            if kind == b':':
                require(re.fullmatch(rb'-?[0-9]{1,20}', header) is not None, 'fixture_protocol')
            if kind == b'_':
                require(header == b'', 'fixture_protocol')
            if kind == b'#':
                require(header in (b't', b'f'), 'fixture_protocol')
            return kind, header

        kind, value = frame(0)
        return None if kind is None else (kind, value, bytes(raw))


def command_parts(frame):
    require(frame[0] == b'*' and isinstance(frame[1], list) and 0 < len(frame[1]) <= MAX_ITEMS,
            'fixture_protocol')
    require(all(kind == b'$' and type(value) is bytes for kind, value in frame[1]), 'fixture_protocol')
    return [value for _, value in frame[1]]


def endpoint(value, listen=False):
    require(isinstance(value, tuple) and len(value) == 2 and value[0] == '127.0.0.1'
            and type(value[1]) is int and (0 if listen else 1) <= value[1] <= 65535)
    return value


class RedisFixtureProxy:
    def __init__(self, upstream, *, scripts, allowed_user_ids, allowed_concert_ids,
                 listen=('127.0.0.1', 0), io_timeout=6, max_connections=16):
        self.upstream, self.listen = endpoint(upstream), endpoint(listen, True)
        self.scripts = checked_scripts(scripts)
        self.script_sha1 = {hashlib.sha1(v).hexdigest().encode(): k for k, v in self.scripts.items()}
        self.script_sha1[LEGACY_CREATE_SHA1] = CREATE
        require(type(io_timeout) in (int, float) and 0.05 <= io_timeout <= 10)
        require(type(max_connections) is int and 1 <= max_connections <= 32)
        for ids in (allowed_user_ids, allowed_concert_ids):
            require(isinstance(ids, (set, frozenset)) and len(ids) <= 128
                    and all(type(x) is int and 0 < x < 2**63 for x in ids))
        require(bool(allowed_concert_ids))
        self.users = {str(x).encode() for x in allowed_user_ids}
        self.concerts = {str(x).encode() for x in allowed_concert_ids}
        self.io_timeout, self.max_connections = io_timeout, max_connections
        self.stopped = threading.Event()
        self.lock, self.plan_lock = threading.RLock(), threading.RLock()
        self.sockets, self.threads = set(), []
        self.listener = self.acceptor = None
        self.address = None
        self.first_failure = None
        self.plan = None
        self.last_scenario = None
        self.total_connections = self.active_connections = self.commands = 0
        self.closed = False

    def fail(self, code):
        with self.lock:
            if self.first_failure is None:
                self.first_failure = code if code in CODES else 'fixture_internal'

    def start(self):
        require(self.listener is None and not self.closed)
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind(self.listen); listener.listen(self.max_connections); listener.settimeout(.2)
            self.address = listener.getsockname()
            require(self.address != self.upstream)
        except BaseException:
            listener.close()
            raise FixtureFailure('fixture_io') from None
        self.listener = listener
        self.acceptor = threading.Thread(target=self._accept, name='phase7-redis-fixture-accept')
        self.acceptor.start()
        return self

    def __enter__(self):
        return self.start()

    def __exit__(self, *unused):
        self.close()

    def _register(self, sock):
        sock.settimeout(.2)
        with self.lock:
            require(not self.stopped.is_set(), 'fixture_stopped')
            self.sockets.add(sock)
        return sock

    def _dispose(self, sock):
        if sock is None:
            return
        with self.lock:
            self.sockets.discard(sock)
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        sock.close()

    def _send(self, sock, data):
        view = memoryview(data)
        deadline = time.monotonic() + self.io_timeout
        while view:
            require(not self.stopped.is_set(), 'fixture_stopped')
            require(time.monotonic() < deadline, 'fixture_timeout')
            try:
                count = sock.send(view)
            except socket.timeout:
                continue
            require(count > 0, 'fixture_io')
            view = view[count:]

    def _connect(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.io_timeout); sock.connect(self.upstream)
            return self._register(sock)
        except BaseException:
            sock.close()
            raise

    def _control(self, parts):
        sock = None
        try:
            sock = self._connect(); self._send(sock, encode_command(parts))
            reply = FrameReader(sock, self.stopped, self.io_timeout).read()
            require(reply is not None and reply[0] not in (b'-', b'!', b'>', b'|'), 'fixture_control_reply')
            return reply[1]
        finally:
            self._dispose(sock)

    def _accept(self):
        while not self.stopped.is_set():
            try:
                client, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                if not self.stopped.is_set():
                    self.fail('fixture_io')
                break
            with self.lock:
                # Bound lifetime thread storage as well as simultaneous sockets.
                self.threads = [t for t in self.threads if t.is_alive()]
                if self.active_connections >= self.max_connections:
                    client.close(); self.fail('fixture_connection_limit'); continue
                self.total_connections += 1; self.active_connections += 1
                identity = self.total_connections
                thread = threading.Thread(target=self._serve, args=(client, identity), name='phase7-redis-fixture-peer')
                self.threads.append(thread)
                thread.start()

    def _script(self, parts):
        if len(parts) < 3 or parts[0].upper() not in (b'EVAL', b'EVALSHA'):
            return None
        if parts[0].upper() == b'EVALSHA':
            name = self.script_sha1.get(parts[1].lower())
        else:
            name = next((k for k, v in self.scripts.items() if v == parts[1]), None)
            if name is None and hashlib.sha256(parts[1]).hexdigest() == LEGACY_CREATE_SHA256:
                name = CREATE
        if name is None:
            return None
        require(re.fullmatch(rb'[0-9]{1,3}', parts[2]) is not None, 'fixture_protocol')
        n = int(parts[2]); require(n <= len(parts) - 3, 'fixture_protocol')
        return name, parts[3:3 + n], parts[3 + n:]

    def _target_create(self, keys, args, p):
        if len(keys) != 5 or len(args) not in (7, 8):
            return False
        if args[0] != p['user'] or args[1] != p['concert']:
            return False
        q = b'queue:{' + p['concert'] + b'}:'
        expected = [q + b'sequence', b'queue:session:' + args[4], q + b'waiting',
                    q + b'user:' + p['user'] + b':session', q + b'waiting:expires']
        require(keys == expected and UUID.fullmatch(args[4]) and args[6] == b'queue:session:', 'fixture_target_mismatch')
        require(len(args) == 7 or args[7] in (b'NORMAL', b'REAL'), 'fixture_target_mismatch')
        return True

    def _delete(self, p):
        q = b'queue:{' + p['concert'] + b'}:'
        u = p['existing']
        if p['require_waiting']:
            # Preserve the original short circuit: no extra Redis read without
            # an observed ZRANK. Record only fixed enums, never the actual value.
            observed = dict(attempt=p['attempts'], zrank_seen=p['zranks'] > 0, session_status='NOT_READ')
            p['waiting_precondition'] = observed
            require(observed['zrank_seen'], 'fixture_waiting_required')
            status = self._control([b'HGET', b'queue:session:' + u, b'status'])
            observed['session_status'] = (
                'ABSENT' if status is None else
                {b'WAITING': 'WAITING', b'READY': 'READY', b'EXPIRED': 'EXPIRED'}.get(status, 'OTHER')
                if type(status) is bytes else 'OTHER')
            require(status == b'WAITING', 'fixture_waiting_required')
        keys = [q + b'waiting', q + b'active', q + b'waiting:expires', q + b'ready:expires',
                b'queue:session:' + u, q + b'user:' + p['user'] + b':session']
        value = self._control([b'EVAL', self.scripts[DELETE], b'6', *keys, u, b'queue:token:'])
        require(value == b'O', 'fixture_control_reply')
        p['deletions'] += 1; p['phase'] = 'snapshot_deleted'

    def _before(self, parts, identity):
        action = None
        with self.plan_lock:
            p = self.plan
            if not p or p['completed']:
                return None
            if p['mode'] == 'jwt_timeout':
                if parts[0].upper() == b'EXISTS' and parts[1:] == [p['key']]:
                    require(not p['matched'], 'fixture_sequence')
                    p['matched'] = True; action = 'jwt'
                return action
            script = self._script(parts)
            if script:
                name, keys, args = script
                if name == CREATE and self._target_create(keys, args, p):
                    require(p['phase'] in ('create', 'next_create'), 'fixture_sequence')
                    if p['owner'] is None:
                        p['owner'] = identity
                    require(p['owner'] == identity, 'fixture_sequence')
                    if p['phase'] == 'next_create':
                        value = self._control([b'EVAL', self.scripts[CREATE], b'5', *keys, *args])
                        require(type(value) is bytes and value.startswith(b'C:'), 'fixture_control_reply')
                        p['recreations'] += 1
                    action = 'create'
                elif name == SNAPSHOT and p.get('existing') is not None:
                    if keys == [b'queue:session:' + p['existing'], b'queue:{' + p['concert'] + b'}:waiting'] and args == [p['existing']]:
                        require(identity == p['owner'] and p['phase'] in ('snapshot', 'snapshot_deleted'), 'fixture_sequence')
                        if p['phase'] == 'snapshot' and (p['attempts'] < 3 or p['mode'] == 'attempt3_exhausted'):
                            self._delete(p)
                        action = 'snapshot'
            if p.get('existing') is not None and parts[0].upper() == b'ZRANK' and parts[1:] == [b'queue:{' + p['concert'] + b'}:waiting', p['existing']]:
                require(identity == p['owner'] and p['phase'] == 'snapshot', 'fixture_sequence')
                p['zranks'] += 1
        return action

    def _after(self, action, reply):
        if action is None:
            return
        if action == 'jwt':
            # Let monitors read summary and finally close sockets during the delay.
            with self.plan_lock:
                p = self.plan
                require(p is not None and p['mode'] == 'jwt_timeout' and p['matched'], 'fixture_sequence')
                require(reply[0] == b':' and reply[1] in (b'0', b'1'), 'fixture_control_reply')
                delay = p['delay']
            require(not self.stopped.wait(delay), 'fixture_stopped')
            with self.plan_lock:
                require(self.plan is p, 'fixture_sequence')
                p['completed'] = True; p['delays'] = 1
            return
        with self.plan_lock:
            p = self.plan
            require(p is not None, 'fixture_sequence')
            kind, value, _ = reply
            if kind in (b'-', b'!'):
                # The client may retry EVAL after a genuine NOSCRIPT EVALSHA reply.
                require(action != 'jwt' and type(value) is bytes and value.startswith(b'NOSCRIPT '), 'fixture_control_reply')
                return
            if action == 'create':
                require(kind == b'$' and type(value) is bytes and value.startswith(b'E:')
                        and UUID.fullmatch(value[2:]), 'fixture_unseeded')
                p['attempts'] += 1; require(p['attempts'] <= 3, 'fixture_sequence')
                p['existing'] = value[2:]; p['zranks'] = 0; p['phase'] = 'snapshot'
            elif action == 'snapshot':
                require(kind == b'$' and type(value) is bytes, 'fixture_control_reply')
                p['snapshots'] += 1
                if p['phase'] == 'snapshot_deleted':
                    require(value == b'N', 'fixture_control_reply')
                    p['completed'] = p['attempts'] == 3
                    p['phase'] = 'done' if p['completed'] else 'next_create'
                else:
                    require(p['attempts'] == 3 and value.startswith(b'W:' if p['require_waiting'] else (b'W:', b'S:')),
                            'fixture_control_reply')
                    p['completed'] = True; p['phase'] = 'done'

    def _serve(self, client, identity):
        upstream = None
        try:
            self._register(client); upstream = self._connect()
            requests = FrameReader(client, self.stopped, self.io_timeout)
            replies = FrameReader(upstream, self.stopped, self.io_timeout)
            while not self.stopped.is_set():
                frame = requests.read(idle=True)
                if frame is None:
                    break
                parts = command_parts(frame)
                op = parts[0].upper()
                require(op not in DENIED and not (op == b'CLIENT' and len(parts) > 1 and parts[1].upper() == b'TRACKING'),
                        'fixture_command_denied')
                action = self._before(parts, identity)
                self._send(upstream, frame[2])
                for _ in range(MAX_ITEMS):
                    reply = replies.read()
                    require(reply is not None, 'fixture_upstream_eof')
                    if reply[0] not in (b'>', b'|'):
                        break
                    self._send(client, reply[2])
                else:
                    raise FixtureFailure('fixture_frame_limit')
                self._after(action, reply)
                self._send(client, reply[2])
                with self.lock:
                    self.commands += 1
        except FixtureFailure as error:
            if error.code != 'fixture_stopped':
                self.fail(error.code)
        except (OSError, TimeoutError):
            if not self.stopped.is_set():
                self.fail('fixture_io')
        except Exception:
            self.fail('fixture_internal')
        finally:
            self._dispose(upstream); self._dispose(client)
            with self.lock:
                self.active_connections -= 1

    def _arm(self, plan):
        with self.plan_lock:
            require(self.listener is not None and not self.closed and not self.stopped.is_set())
            require(self.plan is None or self.plan['completed'], 'fixture_already_armed')
            require(self.first_failure is None, 'fixture_plan_incomplete')
            self.plan = plan

    def register_users(self, user_ids):
        """Parent derives these IDs from its own actual fixture signup/JWT subjects.

        Startup/signup/login can pass transparently with an initially empty set.
        User registration is allowed once, before arming, without any Redis I/O.
        """
        require(isinstance(user_ids, (set, frozenset)) and 0 < len(user_ids) <= 128
                and all(type(x) is int and 0 < x < 2**63 for x in user_ids))
        with self.plan_lock:
            require(not self.users and self.plan is None and not self.closed)
            self.users = {str(x).encode() for x in user_ids}

    def arm_retry(self, user_id, concert_id, *, outcome, require_waiting=True):
        require(type(user_id) is int and type(concert_id) is int)
        user, concert = str(user_id).encode(), str(concert_id).encode()
        require(user in self.users and concert in self.concerts and type(require_waiting) is bool)
        require(outcome in ('attempt3_success', 'attempt3_exhausted'))
        self._arm(dict(mode=outcome, user=user, concert=concert, require_waiting=require_waiting,
                       completed=False, attempts=0, deletions=0, recreations=0,
                       phase='create', owner=None, existing=None, zranks=0, snapshots=0))

    def arm_jwt_timeout(self, revocation_key_sha256, *, delay_seconds=3.5):
        require(isinstance(revocation_key_sha256, str) and re.fullmatch(r'[0-9a-f]{64}', revocation_key_sha256))
        require(type(delay_seconds) in (int, float) and 3.1 <= delay_seconds <= 5)
        self._arm(dict(mode='jwt_timeout', key=b'auth:revoked:' + revocation_key_sha256.encode(),
                       delay=delay_seconds, matched=False, delays=0, completed=False))

    def disarm(self):
        with self.plan_lock:
            if self.plan is not None and not self.plan['completed']:
                self.fail('fixture_plan_incomplete')
            if self.plan is not None:
                self.last_scenario = self._safe_scenario(self.plan)
            self.plan = None

    @staticmethod
    def _safe_scenario(p):
        observed = p.get('waiting_precondition')
        safe = None
        if isinstance(observed, dict):
            attempt, zrank, status = observed.get('attempt'), observed.get('zrank_seen'), observed.get('session_status')
            safe = dict(attempt=attempt if type(attempt) is int and 0 <= attempt <= 3 else None,
                        zrank_seen=zrank if type(zrank) is bool else None,
                        session_status=status if status in ('WAITING', 'READY', 'EXPIRED', 'ABSENT', 'OTHER', 'NOT_READ') else 'OTHER')
        return dict(mode=p['mode'], completed=p['completed'], attempts=p.get('attempts', 0),
                    legal_deletions=p.get('deletions', 0), legal_recreations=p.get('recreations', 0),
                    snapshot_replies=p.get('snapshots', 0), require_waiting=p.get('require_waiting'),
                    jwt_reply_delays=p.get('delays', 0), waiting_precondition=safe)

    def summary(self):
        with self.plan_lock, self.lock:
            p = self.plan
            scenario = self.last_scenario if p is None else self._safe_scenario(p)
            return dict(schema=1, scope='disposable_vm_redis_fixture', first_failure=self.first_failure,
                        scenario=scenario, forwarded_commands=self.commands,
                        active_connections=self.active_connections, connections_total=self.total_connections,
                        closed=self.closed, raw_output_stored=False, live_proof=False)

    def close(self):
        if self.closed:
            return
        self.stopped.set()
        if self.listener is not None:
            self.listener.close()
        with self.lock:
            sockets = list(self.sockets)
        for sock in sockets:
            self._dispose(sock)
        deadline = time.monotonic() + self.io_timeout + 1
        if self.acceptor is not None:
            self.acceptor.join(max(0, deadline - time.monotonic()))
        with self.lock:
            threads = list(self.threads)
        for thread in threads:
            thread.join(max(0, deadline - time.monotonic()))
        if any(t.is_alive() for t in threads) or (self.acceptor is not None and self.acceptor.is_alive()):
            self.fail('fixture_cleanup_incomplete')
        with self.plan_lock:
            if self.plan is not None and not self.plan['completed']:
                self.fail('fixture_plan_incomplete')
        self.closed = True
