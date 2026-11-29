#!/usr/bin/env python3
"""One pre-authenticated sustained REST queue stage; no signup/login/booking/reset.

Observation is a separately reviewed read-only executable returning the documented
JSON contract. Response bodies, JWTs, session IDs and observer output never enter
reports. Real execution requires a completed manifest and explicit execution flag.
"""
import argparse
from contextlib import nullcontext
import importlib.util
import base64
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import json
import http.client
import hashlib
import math
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[2]
_diagnostic_spec = importlib.util.spec_from_file_location('phase7_diagnostics', Path(__file__).with_name('phase7-diagnostics.py'))
diagnostics = importlib.util.module_from_spec(_diagnostic_spec)
_diagnostic_spec.loader.exec_module(diagnostics)
METRICS = ('cpu_cores', 'cpu_throttled_ratio', 'memory_bytes', 'hikari_active',
           'hikari_pending', 'hikari_timeouts', 'db_cpu_ratio', 'db_connections',
           'redis_latency_ms', 'waiting', 'active', 'generator_cpu_ratio',
           'generator_memory_bytes', 'generator_saturated')
STAGES = (5, 100, 200, 300, 500, 750, 1000, 1250, 1500)
REASONS = {'window_error', 'window_latency', 'observation_failed', 'pod_changed',
           'pod_restart', 'oom', 'integrity', 'cleanup_failed', 'lifecycle_timeout',
           'interrupted', 'worker_failed', 'token_expired', 'generator_saturated', 'diagnostic_logging_failed'}
DEFAULT_CLEANUP_POLICY = dict(version='bounded-cleanup-v1', workers=8,
    requests_per_second=25, max_attempts_per_account=3,
    backoff_seconds=.5, max_backoff_seconds=2)
BOUNDED_TRACE_POLICY = dict(version='bounded-enter-v1', max_sampled_enters=64,
    bucket_seconds=10, samples_per_bucket=1)


def checked_trace_sampling(value):
    """None preserves full tracing. Bounded sampling is an explicit fixed contract."""
    if value is None:
        return None
    if (not isinstance(value, dict) or set(value) != set(BOUNDED_TRACE_POLICY)
            or value['version'] != BOUNDED_TRACE_POLICY['version']
            or any(type(value[key]) is not int for key in
                   ('max_sampled_enters', 'bucket_seconds', 'samples_per_bucket'))
            or not 1 <= value['max_sampled_enters'] <= 64
            or not 1 <= value['bucket_seconds'] <= 60
            or not 1 <= value['samples_per_bucket'] <= min(8, value['max_sampled_enters'])):
        raise ValueError('Invalid bounded trace sampling policy')
    return dict(value)


class TraceSampling:
    """One shared pre-request quota; retries and failed requests never refund slots."""
    def __init__(self, policy=None, clock=time.monotonic):
        self.policy = checked_trace_sampling(policy)
        self.clock, self.lock = clock, threading.Lock()
        self.started, self.bucket, self.bucket_samples = None, 0, 0
        self.enters = self.sampled = self.cleanup_enters = 0

    def choose(self, cleanup=False):
        if type(cleanup) is not bool:
            raise ValueError('Invalid trace sampling context')
        with self.lock:
            self.enters += 1
            self.cleanup_enters += int(cleanup)
            if self.policy is None:
                sampled = True
            elif cleanup:
                sampled = False
            else:
                now = self.clock()
                if self.started is None:
                    self.started = now
                bucket = max(self.bucket, int(max(0, now - self.started) / self.policy['bucket_seconds']))
                if bucket != self.bucket:
                    self.bucket, self.bucket_samples = bucket, 0
                sampled = (self.sampled < self.policy['max_sampled_enters']
                           and self.bucket_samples < self.policy['samples_per_bucket'])
                if sampled:
                    self.bucket_samples += 1
            self.sampled += int(sampled)
            return sampled

    def summary(self):
        with self.lock:
            return dict(mode='bounded' if self.policy else 'full', policy=dict(self.policy) if self.policy else None,
                enter_requests=self.enters, sampled_enters=self.sampled,
                unsampled_enters=self.enters-self.sampled, cleanup_enters=self.cleanup_enters,
                excluded_trace_details='UNKNOWN' if self.policy else 'not_excluded')


def percentile(values):
    return sorted(values)[max(0, math.ceil(len(values) * .95) - 1)] if values else None


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def load_tokens(path, count, required_lifetime):
    path = Path(path).resolve()
    if path == ROOT or ROOT in path.parents or path.stat().st_mode & 0o077:
        raise ValueError('Token CSV must be outside repository with permissions 600')
    rows = path.read_text().splitlines()
    if not rows or rows[0] != 'accessToken' or len(rows) - 1 < count:
        raise ValueError('Invalid token CSV or insufficient accounts')
    tokens = rows[1:count + 1]
    if len(set(tokens)) != count:
        raise ValueError('Each VU requires a distinct pre-authenticated account token')
    accounts = set()
    for token in tokens:
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
            raise ValueError("Invalid JWT encoding")
        try:
            part = token.split('.')[1]
            payload = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
            account = payload['sub']
            if not isinstance(account, str) or not account or account in accounts:
                raise ValueError()
            accounts.add(account)
            if not finite(payload['exp']) or payload['exp'] < time.time() + required_lifetime:
                raise ValueError()
        except (ValueError, KeyError, IndexError, TypeError):
            raise ValueError('Invalid JWT expiry or insufficient remaining TTL') from None
    # Expiry inspection is not signature verification; backend authenticates requests.
    return tokens


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward Authorization to another URL.


def ec2_profile():
    path = ROOT / 'scripts/aws/ec2_release_policy.py'
    spec = importlib.util.spec_from_file_location('ec2_release_policy', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.profile('test')


def pin_https(connection, address):
    def connect(target, timeout, source_address):
        if target[1] != 443:
            raise ValueError('Unexpected EC2 TLS port')
        return socket.create_connection((address, 443), timeout, source_address)
    connection._create_connection = connect


def ec2_https_status(origin, address, path):
    connection = http.client.HTTPSConnection(urllib.parse.urlsplit(origin).hostname, timeout=5)
    pin_https(connection, address)
    try:
        connection.request('GET', path)
        with connection.getresponse() as response:
            return response.status
    finally:
        connection.close()


def preflight_ec2(origin):
    profile = ec2_profile()
    if origin != profile['origin']:
        raise ValueError('Reviewed EC2 test origin required')
    hostname = urllib.parse.urlsplit(origin).hostname
    addresses = {row[4][0] for row in socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)}
    if addresses != {profile['address']}:
        raise ValueError('EC2 test DNS does not match policy')
    if any(ec2_https_status(origin, profile['address'], path) != 200 for path in ('/health', '/api/concerts')):
        raise ValueError('EC2 test edge is not healthy')
    return profile


class ConnectionTrace:
    """Per-thread numeric timings only; never retain URLs, headers or bodies."""
    def __init__(self, local, address=None):
        self.local = local
        self.address = address

    def wrap(self, phase, action, *args, **kwargs):
        trace = self.local.trace
        trace['phase'] = phase
        started = time.monotonic()
        try:
            return action(*args, **kwargs)
        finally:
            trace[phase + '_ms'] = round((time.monotonic() - started) * 1000, 3)

    def connection(self, base):
        tracer = self
        class TracedConnection(base):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                if tracer.address:
                    if base is not http.client.HTTPSConnection:
                        raise ValueError('HTTPS required for EC2 test')
                    pin_https(self, tracer.address)

            def connect(self):
                return tracer.wrap('connect', super().connect)

            def send(self, data):
                # Connect separately so send timing does not include connect.
                if self.sock is None and self.auto_open:
                    self.connect()
                return tracer.wrap('send', super().send, data)

            def getresponse(self):
                return tracer.wrap('response_headers', super().getresponse)
        return TracedConnection

    def handlers(self):
        tracer = self
        class HTTP(urllib.request.HTTPHandler):
            def http_open(self, req):
                return self.do_open(tracer.connection(http.client.HTTPConnection), req)
        class HTTPS(urllib.request.HTTPSHandler):
            def https_open(self, req):
                return self.do_open(tracer.connection(http.client.HTTPSConnection), req,
                                    context=self._context, check_hostname=self._check_hostname)
        return HTTP(), HTTPS()


class Transport:
    def __init__(self, base_url, timeout=5, trace_sampling=None, address=None):
        self.base_url, self.timeout = base_url, timeout
        self.deadline = None
        self.local = threading.local()
        self.trace_sampling = TraceSampling(trace_sampling)
        self.tracer = ConnectionTrace(self.local, address)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), *self.tracer.handlers())

    def request(self, method, path, token, body=None):
        self.local.failure = None
        self.local.trace = {'phase': 'prepare'}
        if path == '/api/queue/enter':
            request_id = uuid.uuid4().hex
            self.local.trace['request_id'] = request_id
            self.local.trace['request_started_at'] = time.time()
            self.local.trace['trace_sampled'] = self.trace_sampling.choose(getattr(self.local, 'cleanup', False))
            path += '?phase7Request=' + request_id
        headers = {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token}
        if self.local.trace.get('request_id'):
            flags = '01' if self.local.trace['trace_sampled'] else '00'
            headers['traceparent'] = '00-' + self.local.trace['request_id'] + '-' + uuid.uuid4().hex[:16] + '-' + flags
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        started = time.monotonic()
        remaining = self.deadline - started if self.deadline else self.timeout
        if remaining <= 0:
            return 0, {}, 0
        try:
            with self.opener.open(request, timeout=min(self.timeout, remaining)) as response:
                status = response.status
                raw = self.tracer.wrap('response_body', response.read, 65536)
        except urllib.error.HTTPError as error:
            status, raw = error.code, b''
            error.close()
        except (OSError, urllib.error.URLError, TimeoutError, http.client.HTTPException) as error:
            self.local.failure = diagnostics.exception_diagnostic(error)
            status, raw = 0, b''
        try:
            data = json.loads(raw).get('data', {}) if raw else {}
        except (ValueError, AttributeError):
            data = {}
        return status, data, (time.monotonic() - started) * 1000


class Observer:
    def __init__(self, executable):
        self.executable = str(Path(executable).resolve())
        self.deadline = None

    def __call__(self):
        # No inherited bearer credentials or API bodies; no shell, no printed stderr.
        remaining = self.deadline - time.monotonic() if self.deadline else 5
        if remaining <= 0:
            raise ValueError("Observation deadline exceeded")
        result = subprocess.run([self.executable], capture_output=True, timeout=min(5, remaining),
                                env={k: os.environ[k] for k in ('PATH', 'HOME') if k in os.environ})
        if result.returncode or len(result.stdout) > 65536:
            raise ValueError('Observation failed')
        return json.loads(result.stdout)


def validate_observation(sample):
    if not isinstance(sample, dict):
        raise ValueError('Observation contract invalid')
    for key in ('observed_at', 'restarts', 'oom_events', 'residual_sessions', 'error_rate', *METRICS):
        if not finite(sample.get(key)):
            raise ValueError('Observation contract invalid')
    for key in ('ready', 'health_up', 'integrity_ok', 'metrics_recovered'):
        if type(sample.get(key)) is not bool:
            raise ValueError('Observation contract invalid')
    if not isinstance(sample.get('pod_uid'), str) or not sample['pod_uid']:
        raise ValueError('Observation contract invalid')
    for key in ('restarts', 'oom_events', 'residual_sessions', 'waiting', 'active', 'hikari_timeouts'):
        if type(sample[key]) is not int:
            raise ValueError('Observation counter invalid')
    for key in ('error_rate', 'cpu_throttled_ratio', 'generator_cpu_ratio', 'generator_saturated'):
        if sample[key] > 1:
            raise ValueError('Observation ratio invalid')
    age = time.time() - sample['observed_at']
    if not -5 <= age <= 15:
        raise ValueError('Observation stale')
    if 'db_observed_at' in sample:
        if not finite(sample['db_observed_at']) or not -5 <= time.time() - sample['db_observed_at'] <= 240:
            raise ValueError('Cloud SQL observation stale')
    return sample


class Runner:
    def __init__(self, tokens, transport, observer, *, concert_id=1, warmup=60,
                 duration=300, recovery=300, poll=2, max_wait=120, window=60,
                 monitor_interval=1, observation_interval=5, event_sink=None,
                 cleanup_workers=DEFAULT_CLEANUP_POLICY['workers'],
                 cleanup_rps=DEFAULT_CLEANUP_POLICY['requests_per_second'],
                 cleanup_max_attempts=DEFAULT_CLEANUP_POLICY['max_attempts_per_account'],
                 cleanup_backoff=DEFAULT_CLEANUP_POLICY['backoff_seconds'],
                 cleanup_max_backoff=DEFAULT_CLEANUP_POLICY['max_backoff_seconds']):
        if (type(cleanup_workers) is not int or cleanup_workers < 1
                or type(cleanup_max_attempts) is not int or cleanup_max_attempts < 1
                or not finite(cleanup_rps) or cleanup_rps <= 0
                or not finite(cleanup_backoff) or not finite(cleanup_max_backoff)
                or cleanup_max_backoff < cleanup_backoff):
            raise ValueError('Invalid cleanup policy')
        self.cleanup_policy = dict(version=DEFAULT_CLEANUP_POLICY['version'],
            workers=cleanup_workers, requests_per_second=cleanup_rps,
            max_attempts_per_account=cleanup_max_attempts,
            backoff_seconds=cleanup_backoff, max_backoff_seconds=cleanup_max_backoff)
        self.cleanup_slots = threading.BoundedSemaphore(cleanup_workers)
        self.cleanup_rate_lock = threading.Lock()
        self.cleanup_budget_lock = threading.Lock()
        self.cleanup_deadline = None
        self.cleanup_next_request = 0
        self.cleanup_attempts = Counter()  # Private account-index ledger, never serialized.
        self.cleanup_retry_after = {}
        self.cleanup_exhausted = set()
        self.tokens, self.transport, self.observer = tokens, transport, observer
        self.concert_id = concert_id
        self.warmup, self.duration, self.recovery = warmup, duration, recovery
        self.poll, self.max_wait, self.window = poll, max_wait, window
        self.monitor_interval, self.observation_interval = monitor_interval, observation_interval
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.reason = None
        self.stop_trigger = None
        self.request_local = threading.local()
        self.counts = Counter()
        self.recent = deque()
        self.latencies = {'warmup': [], 'measurement': []}
        self.ready_times = []
        self.window_samples = []
        self.observations = []
        self.observation_failures = Counter()
        self.events = []
        self.events_dropped = 0
        self.event_sink = event_sink
        self.event_lock = threading.Lock()
        self.pending = {}  # private in-memory session ledger; never serialize
        self.uncertain = set()
        self.started = None
        self.load_finished = None
        self.recovery_deadline = None
        self.hard_deadline = None

    def event(self, kind, **fields):
        record = dict(epoch_seconds=time.time(), elapsed_seconds=round(time.monotonic() - self.started, 3) if self.started else 0,
                      phase='preparation' if not self.started else ('recovery' if self.recovery_deadline else ('warmup' if time.monotonic() - self.started < self.warmup else 'measurement')),
                      event=kind, **fields)
        if hasattr(self.observer, 'note_event'):
            self.observer.note_event(record)
        with self.event_lock:
            if len(self.events) >= 1000:
                self.events_dropped += 1
                self.events.pop(0)
            self.events.append(record)
            if self.event_sink:
                try:
                    self.event_sink(record)
                except Exception:
                    self.event_sink = None
                    self.events.append(dict(epoch_seconds=time.time(), event='diagnostic_logging_failed'))
                    with self.lock:
                        if self.reason is None:
                            self.reason = 'diagnostic_logging_failed'
                    self.stop.set()

    def abort(self, reason, trigger=None):
        assert reason in REASONS
        first = False
        with self.lock:
            if self.reason is None:
                self.reason = reason
                self.stop_trigger = dict(trigger) if isinstance(trigger, dict) else None
                first = True
        if first:
            self.event('stop_requested', reason=reason, trigger=self.stop_trigger,
                       last_window=dict(self.window_samples[-1]) if self.window_samples else None,
                       last_observation=dict(self.observations[-1]) if self.observations else None)
        self.stop.set()

    def request(self, method, path, token, body=None, cleanup=False, expected=()):
        if isinstance(self.transport, Transport):
            self.transport.local.cleanup = bool(cleanup or self.stop.is_set() or self.recovery_deadline is not None)
        try:
            status, data, latency = self.transport.request(method, path, token, body)
        finally:
            if isinstance(self.transport, Transport):
                self.transport.local.cleanup = False
        operation = 'exit' if path == '/api/queue/exit' else ('enter' if path == '/api/queue/enter' else 'snapshot')
        trace = getattr(getattr(self.transport, 'local', None), 'trace', None)
        nonce = trace.get('request_id') if isinstance(trace, dict) and operation == 'enter' else None
        category = diagnostics.safe_diagnostic(getattr(getattr(self.transport, 'local', None), 'failure', None))['category']
        transport_code = {'timeout': 'TIMEOUT', 'dns_error': 'DNS_ERROR', 'tls_error': 'TLS_ERROR',
                          'os_error': 'OS_ERROR', 'network_error': 'NETWORK_ERROR'}.get(category, 'TRANSPORT_ERROR')
        self.request_local.trigger = dict(operation=operation, http_status=status,
            transport_code=transport_code if status == 0 else 'HTTP_RESPONSE', server_cause='UNKNOWN')
        if isinstance(nonce, str) and re.fullmatch(r'[0-9a-f]{32}', nonce) and nonce != '0' * 32:
            self.request_local.trigger['request_id'] = nonce
            if type(trace.get('trace_sampled')) is bool:
                self.request_local.trigger['trace_sampled'] = trace['trace_sampled']
        if status == 0 or status >= 400:
            operation = 'exit' if path == '/api/queue/exit' else ('enter' if path == '/api/queue/enter' else 'snapshot')
            self.event('http_expected' if status in expected or status == 429 else 'http_failure', operation=operation, http_status=status, latency_ms=round(latency, 3), cleanup=cleanup,
                       diagnostic=getattr(getattr(self.transport, 'local', None), 'failure', None),
                       transport_trace=getattr(getattr(self.transport, 'local', None), 'trace', None))
        elif path == '/api/queue/enter':
            self.event('http_trace', operation='enter', http_status=status, latency_ms=round(latency, 3),
                       cleanup=cleanup, transport_trace=getattr(getattr(self.transport, 'local', None), 'trace', None))
        instant = time.monotonic()
        elapsed = instant - self.started
        phase = 'warmup' if elapsed < self.warmup else 'measurement'
        if elapsed >= self.warmup + self.duration:
            cleanup = True
        with self.lock:
            self.counts['requests'] += 1
            self.counts['http_429'] += status == 429
            self.counts['http_5xx'] += status >= 500
            self.counts['transport_timeout_or_error'] += status == 0
            if not cleanup:
                self.recent.append((instant, latency, status == 0 or status >= 500))
                self.latencies[phase].append(latency)
                self.counts[phase + '_requests'] += 1
        if status == 401:
            self.abort('token_expired', getattr(self.request_local, 'trigger', None))
        return status, data

    @staticmethod
    def session_id(data):
        try:
            return str(uuid.UUID(data['uuid']))
        except (ValueError, KeyError, TypeError, AttributeError):
            return None

    def begin_cleanup_budget(self):
        with self.cleanup_budget_lock:
            first = self.cleanup_deadline is None
            if first:
                self.cleanup_deadline = min(time.monotonic() + self.recovery,
                    self.hard_deadline or float('inf'))
                if isinstance(self.transport, Transport):
                    self.transport.deadline = self.cleanup_deadline
            deadline = self.cleanup_deadline
        if first:
            self.event('cleanup_budget_started', limit_seconds=self.recovery,
                       policy=dict(self.cleanup_policy))
        return deadline

    def claim_cleanup_attempt(self, index):
        deadline = self.begin_cleanup_budget()
        with self.lock:
            if (time.monotonic() >= deadline or index in self.cleanup_exhausted
                    or self.cleanup_attempts[index] >= self.cleanup_policy['max_attempts_per_account']
                    or time.monotonic() < self.cleanup_retry_after.get(index, 0)):
                return False
            self.cleanup_attempts[index] += 1
            self.counts['cleanup_attempts_started'] += 1
        return True

    def finish_cleanup_attempt(self, index):
        exhausted = False
        with self.lock:
            if index in self.pending or index in self.uncertain:
                self.counts['cleanup_attempts_failed'] += 1
                attempt = self.cleanup_attempts[index]
                delay = min(self.cleanup_policy['max_backoff_seconds'],
                    self.cleanup_policy['backoff_seconds'] * 2 ** min(attempt - 1, 30))
                self.cleanup_retry_after[index] = time.monotonic() + delay
                if attempt >= self.cleanup_policy['max_attempts_per_account']:
                    exhausted = index not in self.cleanup_exhausted
                    self.cleanup_exhausted.add(index)
                    self.counts['cleanup_accounts_exhausted'] += int(exhausted)
            else:
                self.counts['cleanup_attempts_succeeded'] += 1
        if exhausted:
            self.event('cleanup_attempt_limit_reached', max_attempts=self.cleanup_policy['max_attempts_per_account'])

    def cleanup_request(self, method, path, token, body=None, expected=()):
        """A single shared, spaced HTTP budget, including exit and deletion checks."""
        deadline = self.begin_cleanup_budget()
        if not self.cleanup_slots.acquire(timeout=max(0, deadline - time.monotonic())):
            return None
        try:
            with self.cleanup_rate_lock:
                delay = max(0, self.cleanup_next_request - time.monotonic())
                if delay:
                    with self.lock:
                        self.counts['cleanup_rate_waits'] += 1
                    time.sleep(min(delay, max(0, deadline - time.monotonic())))
                if time.monotonic() >= deadline:
                    return None
                self.cleanup_next_request = time.monotonic() + 1 / self.cleanup_policy['requests_per_second']
            if time.monotonic() >= deadline:
                return None
            operation = 'enter' if path == '/api/queue/enter' else 'exit' if path == '/api/queue/exit' else 'snapshot'
            with self.lock:
                self.counts['cleanup_' + operation + '_requests'] += 1
            return self.request(method, path, token, body, cleanup=True, expected=expected)
        finally:
            self.cleanup_slots.release()

    def cleanup(self, index, cleanup_metrics=True, attempt_claimed=False):
        token = self.tokens[index]
        with self.lock:
            session = self.pending.get(index)
        if session is None:
            return True
        claimed = attempt_claimed
        def send(method, path, body=None, expected=()):
            nonlocal claimed
            if cleanup_metrics or self.stop.is_set() or self.recovery_deadline is not None:
                if not claimed:
                    if not self.claim_cleanup_attempt(index):
                        return None
                    claimed = True
                return self.cleanup_request(method, path, token, body, expected)
            return self.request(method, path, token, body, cleanup=False, expected=expected)
        try:
            # Exit response loss is resolved only by the subsequent authenticated 404.
            if send('POST', '/api/queue/exit', {'uuid': session}) is None:
                return False
            result = send('GET', f'/api/queue/status/{session}/snapshot', expected=(404,))
            if result is not None and result[0] == 404:
                with self.lock:
                    self.pending.pop(index, None)
                    self.counts['cleanup_verified'] += 1
                return True
            self.abort('cleanup_failed', getattr(self.request_local, 'trigger', None))
            return False
        finally:
            if claimed and not attempt_claimed:
                self.finish_cleanup_attempt(index)

    def lifecycle(self, index):
        token = self.tokens[index]
        started = time.monotonic()
        session = None
        try:
            with self.lock:
                self.uncertain.add(index)
            status, data = self.request('POST', '/api/queue/enter', token,
                                        {'concertId': self.concert_id, 'clientId': f'phase7-{index}'})
            session = self.session_id(data)
            if status in (200, 201) and session:
                with self.lock:
                    self.pending[index] = session
                    self.uncertain.discard(index)
                    self.counts['entered'] += 1
            elif status == 429:
                with self.lock:
                    self.uncertain.discard(index)
                self.stop.wait(self.poll)
                return
            elif status == 0 or status >= 500:
                # Lost enter response may have created a session. Resolve only in
                # final recovery, using the same account/concert/client identity.
                self.abort('cleanup_failed', getattr(self.request_local, 'trigger', None))
                return
            else:
                if status not in (200, 201):
                    with self.lock:
                        self.uncertain.discard(index)
                self.abort('integrity', getattr(self.request_local, 'trigger', None))
                return
            while not self.stop.is_set():
                status, data = self.request('GET', f'/api/queue/status/{session}/snapshot', token)
                if status == 200 and isinstance(data, dict) and data.get('status') == 'READY':
                    with self.lock:
                        phase = 'warmup' if time.monotonic() - self.started < self.warmup else 'measurement'
                        if time.monotonic() - self.started < self.warmup + self.duration:
                            self.counts[phase + '_completed'] += 1
                        self.ready_times.append((time.monotonic() - started) * 1000)
                    return
                if status == 200 and isinstance(data, dict) and data.get('status') == 'WAITING':
                    if time.monotonic() - started >= self.max_wait:
                        self.abort('lifecycle_timeout', getattr(self.request_local, 'trigger', None))
                        return
                elif status not in (0, 429) and status < 500:
                    self.abort('integrity', getattr(self.request_local, 'trigger', None))
                    return
                self.stop.wait(self.poll)
        finally:
            verified = self.cleanup(index, cleanup_metrics=self.stop.is_set())
            if verified and not self.stop.is_set() and session is not None:
                with self.lock:
                    self.counts['completed_lifecycles'] += 1

    def worker(self, index, deadline):
        try:
            while time.monotonic() < deadline and not self.stop.is_set():
                self.lifecycle(index)
                self.stop.wait(.05)
        except Exception as error:
            self.event('worker_exception', diagnostic=diagnostics.exception_diagnostic(error))
            self.abort('worker_failed')  # Never print exception/body/token.

    def observe(self, baseline=None):
        raw_sample = None
        try:
            raw_sample = self.observer()
            if getattr(self.observer, 'uses_runner_error_window', False):
                with self.lock:
                    rows = [row for row in self.recent if row[0] >= time.monotonic() - self.window]
                raw_sample['error_rate'] = sum(row[2] for row in rows) / len(rows) if rows else 0
            sample = validate_observation(raw_sample)
            request_evidence = diagnostics.safe_request_metrics(raw_sample.get('request_evidence'))
            if raw_sample.get('request_evidence') is not None and not request_evidence:
                raise ValueError('Request evidence numeric contract invalid')
            redis_stats = diagnostics.safe_redis_stats(raw_sample.get('redis_stats'))
            if raw_sample.get('redis_stats') is not None and not redis_stats:
                raise ValueError('Redis evidence numeric contract invalid')
        except Exception as error:
            # Fixed diagnostic codes only; never publish arbitrary exception text.
            detail = {
                'Observation stale': 'fast_metric_stale',
                'Cloud SQL observation stale': 'db_metric_stale',
                'Redis latency interval unavailable or counters reset': 'redis_interval_unavailable',
                'Container counters reset': 'container_counter_reset',
                'Read-only Redis observation failed': 'redis_read_failed',
                'Request evidence numeric contract invalid': 'observer_requests_contract_failed',
                'Redis evidence numeric contract invalid': 'observer_redis_stats_contract_failed',
            }.get(str(error), 'observer_call_or_contract_failed')
            if re.fullmatch(r'observer_(pod|cgroup|app|redis|cloudsql|generator|tracing|requests|redis_stats|numeric)_(timeout|command_failed|network_failed|contract_failed)', str(error)):
                detail = str(error)
            if any(str(error) == 'observer_' + component + '_' + reason for component in ('requests', 'redis_stats') for reason in diagnostics.SAFE_EVIDENCE_REASONS):
                detail = str(error)
            if str(error).startswith('observer_tracing_') and str(error).removeprefix('observer_tracing_') in diagnostics.SAFE_TRACING_REASONS:
                detail = str(error)
            with self.lock:
                self.observation_failures[detail] += 1
            self.event('observation_failure', code=detail,
                       tracing_metrics=diagnostics.safe_tracing_metrics(getattr(error, 'tracing_metrics', None)),
                       request_evidence=diagnostics.safe_request_metrics(getattr(error, 'evidence_metrics', None)),
                       diagnostic=diagnostics.safe_diagnostic(getattr(error, 'diagnostic', diagnostics.exception_diagnostic(error))),
                       fast_age_seconds=time.time() - raw_sample['observed_at'] if isinstance(raw_sample, dict) and finite(raw_sample.get('observed_at')) else None,
                       component_seconds={key: value for key, value in getattr(self.observer, 'timings', {}).items()
                                          if key in ('pod', 'cgroup', 'app', 'redis', 'cloudsql', 'generator', 'tracing', 'requests', 'redis_stats') and finite(value) and value >= 0})
            self.abort('observation_failed')
            return None
        if not sample['integrity_ok']:
            self.abort('integrity', getattr(self.request_local, 'trigger', None))
        if sample['generator_saturated']:
            self.abort('generator_saturated')
        if baseline:
            if sample['pod_uid'] != baseline['pod_uid']:
                self.abort('pod_changed')
            if sample['restarts'] != baseline['restarts']:
                self.abort('pod_restart')
            if sample['oom_events'] != baseline['oom_events']:
                self.abort('oom')
        with self.lock:
            self.observations.append({k: sample[k] for k in (
                'observed_at', 'restarts', 'oom_events', 'residual_sessions', 'error_rate',
                'ready', 'health_up', 'integrity_ok', 'metrics_recovered', *METRICS)})
            if isinstance(raw_sample.get('tracing_metrics'), dict):
                self.observations[-1]['tracing_metrics'] = diagnostics.safe_tracing_metrics(raw_sample['tracing_metrics'])
            if request_evidence:
                self.observations[-1]['request_evidence'] = request_evidence
            if redis_stats:
                self.observations[-1]['redis_stats'] = redis_stats
            if 'db_observed_at' in sample:
                self.observations[-1]['db_observed_at'] = sample['db_observed_at']
            for key in ('db_application_connections', 'db_management_connections', 'hikari_idle', 'hikari_total', 'hikari_max', 'hikari_min'):
                if key in sample and finite(sample[key]) and sample[key] >= 0:
                    self.observations[-1][key] = sample[key]
            if 'component_seconds' in sample:
                self.observations[-1]['component_seconds'] = {key: value for key, value in sample['component_seconds'].items()
                    if key in ('pod', 'cgroup', 'app', 'redis', 'cloudsql', 'generator', 'tracing', 'requests', 'redis_stats') and finite(value) and value >= 0}
        if self.recovery_deadline:
            self.event('recovery_sample', ready=sample['ready'], health_up=sample['health_up'],
                       residual_sessions=sample['residual_sessions'], metrics_recovered=sample['metrics_recovered'],
                       checks={key: value for key, value in raw_sample.get('recovery_checks', {}).items()
                               if key in ('db_cpu', 'db_connections', 'hikari_pending', 'hikari_active', 'hikari_timeouts',
                                          'cpu_cores', 'memory_bytes', 'waiting', 'active', 'post_load_db_sample',
                                          'db_application_connections', 'db_management_connections', 'hikari_total', 'hikari_idle')
                               and isinstance(value, dict) and set(value) == {'actual', 'limit', 'passed'}
                               and finite(value['actual']) and finite(value['limit']) and type(value['passed']) is bool})
        return sample

    def check_window(self, instant):
        with self.lock:
            while self.recent and self.recent[0][0] < instant - self.window:
                self.recent.popleft()
            rows = list(self.recent)
        # Evaluate a complete trailing window, every second, including warm-up.
        if instant - self.started < self.window or not rows:
            return
        latency = percentile([row[1] for row in rows])
        rate = sum(row[2] for row in rows) / len(rows)
        self.window_samples.append({'elapsed_seconds': instant - self.started,
                                    'requests': len(rows), 'error_rate': rate, 'p95_ms': latency})
        if rate > .01:
            self.abort('window_error')
        elif latency > 2000:
            self.abort('window_latency')

    def recover_account(self, index):
        if not self.claim_cleanup_attempt(index):
            return
        try:
            if index in self.uncertain:
                result = self.cleanup_request('POST', '/api/queue/enter', self.tokens[index],
                    {'concertId': self.concert_id, 'clientId': f'phase7-{index}'})
                if result is None:
                    return
                status, data = result
                session = self.session_id(data)
                if status in (200, 201) and session:
                    with self.lock:
                        self.pending[index] = session
                        self.uncertain.discard(index)
            if time.monotonic() < self.recovery_deadline:
                self.cleanup(index, attempt_claimed=True)
        except Exception as error:
            self.event('cleanup_exception', diagnostic=diagnostics.exception_diagnostic(error))
            self.abort('cleanup_failed', getattr(self.request_local, 'trigger', None))
        finally:
            self.finish_cleanup_attempt(index)

    def recover(self, baseline):
        # The same deadline covers stop-time finally cleanup and later retries.
        if hasattr(self.observer, 'recovery_started'):
            self.observer.recovery_started = time.time()
        self.recovery_deadline = self.begin_cleanup_budget()
        if isinstance(self.transport, Transport):
            self.transport.deadline = self.recovery_deadline
        if isinstance(self.observer, Observer):
            self.observer.deadline = self.recovery_deadline
        active = {}
        next_observation = 0
        workers = min(self.cleanup_policy['workers'], max(1, len(self.tokens)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            while time.monotonic() < self.recovery_deadline:
                for future in list(active):
                    if future.done():
                        future.result()
                        active.pop(future)
                now = time.monotonic()
                with self.lock:
                    indices = set(self.pending) | self.uncertain
                    busy = set(active.values())
                    eligible = sorted((i for i in indices - busy - self.cleanup_exhausted
                        if now >= self.cleanup_retry_after.get(i, 0)),
                        key=lambda i: (self.cleanup_attempts[i], i))
                for index in eligible[:workers - len(active)]:
                    active[pool.submit(self.recover_account, index)] = index
                # Observe while bounded cleanup is in flight; never wait for an entire VU-sized round.
                if now >= next_observation:
                    sample = self.observe(baseline)
                    next_observation = time.monotonic() + self.observation_interval
                    if (time.monotonic() < self.recovery_deadline and sample
                            and not active and not self.pending and not self.uncertain and sample['ready']
                            and sample['health_up'] and sample['residual_sessions'] == 0
                            and sample['error_rate'] <= .01 and sample['metrics_recovered']
                            and sample['integrity_ok'] and sample['pod_uid'] == baseline['pod_uid']
                            and sample['restarts'] == baseline['restarts']
                            and sample['oom_events'] == baseline['oom_events']
                            and not sample['generator_saturated']):
                        self.event('recovery_passed')
                        return True
                remaining = self.recovery_deadline - time.monotonic()
                if remaining <= 0:
                    break
                delay = min(self.observation_interval, remaining, max(.001, next_observation - time.monotonic()))
                if active:
                    wait(active, timeout=delay, return_when=FIRST_COMPLETED)
                else:
                    time.sleep(delay)
        self.event('recovery_failed', pending_cleanup_count=len(self.pending), uncertain_enter_count=len(self.uncertain))
        return False

    def observation_loop(self, baseline):
        while not self.stop.is_set():
            next_sample = time.monotonic() + self.observation_interval
            self.observe(baseline)
            self.stop.wait(max(0, next_sample - time.monotonic()))

    def run(self):
        self.started = time.monotonic()
        self.hard_deadline = self.started + self.warmup + self.duration + self.recovery
        if isinstance(self.transport, Transport):
            self.transport.deadline = self.hard_deadline
        if isinstance(self.observer, Observer):
            self.observer.deadline = self.hard_deadline
        baseline = self.observe()
        if self.stop.is_set() or not baseline or not baseline['ready'] or not baseline['health_up'] or baseline['residual_sessions']:
            self.abort('observation_failed')
            return self.summary(False)
        deadline = self.started + self.warmup + self.duration
        recovered = False
        try:
            with ThreadPoolExecutor(max_workers=len(self.tokens) + 1) as pool:
                monitor = None
                futures = []
                try:
                    monitor = pool.submit(self.observation_loop, baseline)
                    for i in range(len(self.tokens)):
                        futures.append(pool.submit(self.worker, i, deadline))
                except Exception as error:
                    self.event('generator_worker_start_failed', diagnostic=diagnostics.exception_diagnostic(error))
                    self.abort('worker_failed')
                while time.monotonic() < deadline and not self.stop.is_set():
                    instant = time.monotonic()
                    self.check_window(instant)
                    self.stop.wait(self.monitor_interval)
                self.begin_cleanup_budget()
                self.stop.set()
                for future in futures:
                    future.result()
                if monitor:
                    monitor.result()
                self.check_window(min(deadline, time.monotonic()))
        finally:
            self.load_finished = time.monotonic()
            self.stop.set()
            recovered = self.recover(baseline)
        return self.summary(recovered)

    def summary(self, recovered):
        measured_seconds = max(0, min(self.duration, (self.load_finished or self.started) - self.started - self.warmup))
        sampled = self.stop_trigger.get('trace_sampled') if isinstance(self.stop_trigger, dict) else None
        return {'schema_version': 1, 'started_epoch_seconds': time.time() - (time.monotonic() - self.started),
                'measurement_seconds': measured_seconds, 'warmup_seconds': self.warmup,
                'configured_measurement_seconds': self.duration, 'recovery_limit_seconds': self.recovery,
                'vus': len(self.tokens), 'stop_reason': self.reason, 'stop_trigger': self.stop_trigger,
                'trace_sampling': self.transport.trace_sampling.summary() if isinstance(self.transport, Transport) else None,
                'first_stop_trace_sampled': sampled if type(sampled) is bool else 'UNKNOWN',
                'recovery_passed': recovered,
                'recovery_policy_version': getattr(self.observer, 'recovery_policy_version', 'external-reviewed-contract'),
                'cleanup_policy': dict(self.cleanup_policy),
                'cleanup_attempted_accounts': len(self.cleanup_attempts),
                'cleanup_attempt_exhausted_accounts': len(self.cleanup_exhausted),
                'pending_cleanup_count': len(self.pending), 'uncertain_enter_count': len(self.uncertain),
                'stage_passed': self.reason is None and recovered and self.counts['measurement_completed'] > 0,
                'counts': dict(self.counts), 'observation_failure_counts': dict(self.observation_failures),
                'diagnostic_events': list(self.events), 'diagnostic_events_dropped': self.events_dropped,
                'warmup_p95_ms': percentile(self.latencies['warmup']),
                'measurement_p95_ms': percentile(self.latencies['measurement']),
                'ready_observed_p95_ms': percentile(self.ready_times),
                'measurement_rps': self.counts['measurement_requests'] / measured_seconds if measured_seconds else 0,
                'windows': self.window_samples, 'observations': self.observations}


def validate_manifest(manifest, local, *, ec2=False):
    checked_trace_sampling(manifest.get('trace_sampling'))
    url = urllib.parse.urlsplit(manifest['base_url'])
    if not url.hostname or url.scheme not in ('http', 'https') or url.username or url.password or url.query or url.fragment or url.path not in ('', '/'):
        raise ValueError('Use a plain HTTP(S) origin without credentials/query/path')
    if manifest['vus'] not in STAGES or type(manifest['vus']) is not int:
        raise ValueError('Run exactly one supported VU stage')
    if type(manifest['concert_id']) is not int or manifest['concert_id'] <= 0:
        raise ValueError('Invalid concert ID')
    if not re.fullmatch(r'[A-Za-z0-9-]{1,60}', manifest['run_id']):
        raise ValueError('Invalid run ID')
    if local:
        if url.hostname not in ('127.0.0.1', '::1'):
            raise ValueError('Local mock mode only permits literal loopback addresses')
    else:
        for key in ('approval_reference', 'revision', 'image', 'pod_resources', 'db_spec',
                    'redis_spec', 'admission_policy', 'generator_location', 'account_run_id'):
            if not manifest.get(key):
                raise ValueError('Complete fixed conditions and approval reference before execution')
        if (manifest.get('environment') != ('ec2-test' if ec2 else 'gke-dev')
                or manifest.get('backend_replicas') != 1 or type(manifest.get('backend_replicas')) is not int
                or manifest.get('hpa_enabled') is not False
                or manifest.get('max_runtime_seconds') != 660):
            raise ValueError('Invalid dev/budget/single-pod execution gate')
        if manifest.get('cost_policy') != 'user-managed-no-agent-ceiling':
            if (not finite(manifest.get('cost_ceiling')) or manifest['cost_ceiling'] <= 0
                    or not manifest.get('cost_currency')):
                raise ValueError('Specify a budget or explicit user-managed cost policy')
        if ec2 and (manifest['vus'] != 5 or url.scheme != 'https'
                    or not re.fullmatch(r'[0-9a-f]{40}', manifest['revision'])
                    or not re.fullmatch(r'sha256:[0-9a-f]{64}', manifest['image'])
                    or manifest.get('trace_sampling') is not None):
            raise ValueError('EC2 test requires a pinned revision, image and one approved 5 VU stage')
        if manifest['vus'] != 5:
            previous = json.loads(Path(manifest['previous_recovery_evidence']).read_text())
            expected = STAGES[STAGES.index(manifest['vus']) - 1]
            if (previous.get('vus') != expected or previous.get('stage_passed') is not True
                    or previous.get('recovery_passed') is not True):
                raise ValueError('A prior passing probe/stage recovery record is required')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest')
    parser.add_argument('--tokens')
    observers = parser.add_mutually_exclusive_group()
    observers.add_argument('--observer')
    observers.add_argument('--gke-observer-config')
    parser.add_argument('--output')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--local-mock', action='store_true')
    mode.add_argument('--execute-approved-stage', action='store_true')
    mode.add_argument('--preflight-ec2-origin')
    mode.add_argument('--execute-approved-ec2-stage', action='store_true')
    args = parser.parse_args()
    stage_inputs = (args.manifest, args.tokens, args.output, args.observer or args.gke_observer_config)
    if args.preflight_ec2_origin is not None:
        if any(value is not None for value in stage_inputs):
            parser.error('EC2 preflight accepts only the test origin')
    elif not all(stage_inputs):
        parser.error('Execution requires a manifest, tokens, an observer, and an output path')
    try:
        if args.preflight_ec2_origin is not None:
            preflight_ec2(args.preflight_ec2_origin)
            print('Reviewed EC2 test edge preflight passed')
            return 0
        ec2 = args.execute_approved_ec2_stage
        if ec2 and not args.observer:
            raise ValueError('EC2 test requires a separately reviewed EC2 observer')
        manifest = validate_manifest(json.loads(Path(args.manifest).read_text()), args.local_mock, ec2=ec2)
        if manifest.get('trace_sampling') is not None:
            raise ValueError('Bounded tracing requires the session controller and evidence sink')
        address = preflight_ec2(manifest['base_url'])['address'] if ec2 else None
        tokens = load_tokens(args.tokens, manifest['vus'], 720)
        output = Path(args.output)
        if output.exists():
            raise ValueError('Output exists; use a new evidence path')
        context = nullcontext()
        if args.gke_observer_config:
            if args.local_mock:
                raise ValueError('GKE observer cannot be used in local mock mode')
            spec = importlib.util.spec_from_file_location('phase7_gke', Path(__file__).with_name('phase7-gke-observer.py'))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            config = json.loads(Path(args.gke_observer_config).read_text())
            if config.get('trace_sampling') is not None:
                raise ValueError('Bounded tracing requires the session controller and evidence sink')
            if config['baseline']['pod']['image_id'] != manifest['image']:
                raise ValueError('Manifest image differs from frozen observation')
            subjects = []
            for token in tokens:
                part = token.split('.')[1]
                subjects.append(json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))['sub'])
            observer = module.GkeObserver(config, subjects, manifest['concert_id'])
            context = module.env.port_forward(observer.origin, True)
        else:
            observer = Observer(args.observer)
        stage = Runner(tokens, Transport(manifest['base_url'].rstrip('/'), address=address), observer,
                       concert_id=manifest['concert_id'],
                       max_wait=max(120, math.ceil(manifest['vus'] / manifest['admission_policy']['admit-rate-per-second']) + 60))
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stage.abort('interrupted'))
        with context:
            summary = stage.run()
        # Only selected, type-validated fields. Never serialize the supplied manifest.
        summary['run_id'] = manifest['run_id']
        summary['manifest_sha256'] = hashlib.sha256(Path(args.manifest).read_bytes()).hexdigest()
        serialized = json.dumps(summary, indent=2, allow_nan=False)
        if re.search(r'eyJ[A-Za-z0-9_-]+\.', serialized) or any(token in serialized for token in tokens):
            raise ValueError('Refusing credential-bearing summary')
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x') as report:
            report.write(serialized + '\n')
        print('Stage passed' if summary['stage_passed'] else 'Stage failed; no next stage authorized')
        return 0 if summary['stage_passed'] else 1
    except Exception:
        # Deliberately suppress exception text: malformed files/HTTP adapters may contain secrets.
        print('Runner failed validation or execution; inspect inputs locally without logging credentials')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
