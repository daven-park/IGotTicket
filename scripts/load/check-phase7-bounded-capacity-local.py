#!/usr/bin/env python3
"""VM-only disposable HTTP/Collector experiment. No cloud endpoints or capacity claim.

The outer operator owns service restoration and existing-runner fences. This tool
owns only its new runtime, containers, loopback connections and evidence directory.
"""
import argparse
import base64
from collections import Counter
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
from types import SimpleNamespace
import urllib.request
import uuid


ROOT = Path(__file__).resolve().parents[2]


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


runner = module('capacity_runner', 'run-phase7-queue.py')
stream = module('capacity_stream', 'phase7-trace-stream.py')
preservation = module('capacity_preservation', 'preserve-phase7-traces.py')
counter = module('capacity_counter', 'phase7-collector-counters.py')
tracing = module('capacity_tracing', 'phase7-tracing-observer.py')
events = module('capacity_events', 'collect-phase7-request-diagnostics.py')
numeric = module('capacity_numeric', 'collect-phase7-numeric.py')
gke = module('capacity_budget', 'phase7-gke-observer.py')


class FixtureFailure(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(condition, code):
    if not condition:
        raise FixtureFailure(code)


def safe_failure(error, phase):
    # Exception messages/argv/RESP/body are deliberately not serialized.
    code = error.code if isinstance(error, FixtureFailure) else 'fixture_operation_failed'
    if isinstance(error, (numeric.NumericFailure, preservation.PreservationFailure)):
        code = error.code
    if isinstance(error, stream.TraceStreamFailure):
        code = error.safe_reason
    extra = {}
    for name, filename in (('capacity_vm_runtime','phase7-vm-fixture-runtime.py'),
                           ('capacity_vm_proxy','phase7-redis-fixture-proxy.py')):
        if type(error).__module__ == name and type(error).__name__ == 'FixtureFailure':
            helper = module(name+'_codes', filename)
            allowed = ({'fixture_'+v for v in helper.CODES} if name.endswith('runtime') else helper.CODES)
            if error.code in allowed:
                code = error.code
                for key in ('returncode','stdout_bytes','stderr_bytes'):
                    value = getattr(error, key, None)
                    if type(value) is int:
                        extra[key] = value
                cleanup = getattr(error, 'cleanup_failure', None)
                if isinstance(cleanup, dict) and cleanup.get('code') in allowed:
                    extra['cleanup_failure'] = {k:cleanup[k] for k in ('code','returncode','stdout_bytes','stderr_bytes')
                                                if k in cleanup and (k == 'code' or type(cleanup[k]) is int)}
    return dict(phase=phase, code=code, error_class=type(error).__name__, **extra,
                observed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                locations=[dict(file=Path(f.filename).name, function=f.name, line=f.lineno)
                           for f in traceback.extract_tb(error.__traceback__)
                           if Path(f.filename).name in {Path(__file__).name,
                               'phase7-vm-fixture-runtime.py', 'phase7-redis-fixture-proxy.py'}])


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False) + '\n').encode()
    with path.open('xb') as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    need(path.read_bytes() == raw, 'fixture_evidence_write')
    return hashlib.sha256(raw).hexdigest()


class RequestLog:
    """Consume complete bounded lines continuously; retain only strict parsed fields."""
    def __init__(self):
        self.lock = threading.Lock()
        self.rows = {}
        self.numeric = numeric.NumericEvidence()
        self.failure = None
        self.raw_bytes_discarded = self.numeric_records = 0
        self.closed = False

    def line(self, raw):
        need(isinstance(raw, bytes) and len(raw) <= 65536 and raw.endswith(b'\n'),
             'fixture_log_line')
        text = raw.decode('utf-8').rstrip('\r\n')
        with self.lock:
            self.raw_bytes_discarded += len(raw)
            event = events.parse_line(text)
            if event:
                nonce = event[0]
                need(len(self.rows) < 10000 or nonce in self.rows, 'fixture_request_limit')
                row = self.rows.setdefault(nonce, dict(request_id=nonce, events=[]))
                events.apply_event(row, event)
            if 'phase7_numeric ' in text:
                body = text.split('phase7_numeric ', 1)[1]
                row = numeric.read(body)
                if not self.numeric.sequence:
                    if row['kind'] == 'heartbeat':
                        self.numeric.bootstrap(body)
                else:
                    self.numeric.feed([body])
                self.numeric_records += 1

    def follow(self, pipe):
        try:
            while True:
                raw = pipe.readline(65537)
                if not raw:
                    break
                self.line(raw)
        except Exception as error:
            self.failure = safe_failure(error, 'app_log_reader')
        finally:
            self.closed = True

    def check(self, clients, require_numeric=True):
        need(self.failure is None, 'fixture_log_reader_failed')
        need(not self.closed, 'fixture_log_reader_eof')
        with self.lock:
            if require_numeric:
                self.numeric.ready(int(time.time()*1000))
            for nonce, expected in clients.items():
                row = self.rows.get(nonce, {})
                need('start_epoch_ms' in row and row.get('completion') == 'RETURNED'
                     and row.get('status') == expected['status'], 'fixture_request_coverage')
            need(not set(self.rows)-set(clients), 'fixture_unknown_server_request')


class LocalFiles:
    def __init__(self, directory, collector, metrics_port=8888, binary=None, config=None):
        self.directory, self.collector = directory, collector
        self.metrics_port = metrics_port
        self.uid = str(uuid.uuid4())  # VM lifecycle ID; never a claim about a GKE Pod.
        self.identity = None
        self.binary, self.config = binary, config
        self.binary_state = binary.stat() if binary is not None else None

    def fence(self):
        need(self.collector.poll() is None, 'fixture_collector_exited')
        if self.binary is not None:
            state = self.binary.stat()
            need(not self.binary.is_symlink() and (state.st_dev,state.st_ino,state.st_size,state.st_mtime_ns)
                 == (self.binary_state.st_dev,self.binary_state.st_ino,self.binary_state.st_size,
                     self.binary_state.st_mtime_ns), 'fixture_collector_binary_changed')
            need(self.collector.args == [str(self.binary),'--config',str(self.config)]
                 and not self.config.is_symlink()
                 and hashlib.sha256(self.config.read_bytes()).hexdigest() == counter.CONFIG_SHA,
                 'fixture_collector_config_changed')

    def inventory(self, timeout):
        self.fence()
        files = []
        for path in sorted(self.directory.iterdir()):
            need(path.is_file() and not path.is_symlink() and stream.TRACE_NAME.fullmatch(path.name),
                 'fixture_trace_inventory')
            state = path.stat()
            files.append(dict(name=path.name, identity=f'{state.st_dev}:{state.st_ino}', size=state.st_size))
        need(len(files) <= 3, 'fixture_trace_inventory')
        return self.uid, files

    def read(self, file, offset, count, timeout):
        need(stream.TRACE_NAME.fullmatch(file['name']) and 0 <= count <= stream.CHUNK_BYTES
             and type(offset) is int and offset >= 0, 'fixture_trace_read')
        path = self.directory/file['name']
        need(not path.is_symlink(), 'fixture_trace_identity')
        with path.open('rb') as source:
            before = os.fstat(source.fileno())
            need(file['identity'] == f'{before.st_dev}:{before.st_ino}', 'fixture_trace_identity')
            source.seek(offset)
            raw = source.read(count)
            after = os.fstat(source.fileno())
            current = path.stat()
            need((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino)
                 == (current.st_dev, current.st_ino) and min(after.st_size, current.st_size) >= offset+count
                 and len(raw) == count, 'fixture_trace_identity')
        self.fence()
        return raw

    def metrics(self):
        self.fence()
        need(self.binary is not None and self.config is not None, 'fixture_counter_runtime_unverified')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f'http://127.0.0.1:{self.metrics_port}/metrics', timeout=3) as response:
            raw = response.read(1024*1024+1)
        need(len(raw) <= 1024*1024, 'fixture_metrics_size')
        text = raw.decode()
        counts = counter.strict_counters(text)
        values = tracing.metrics(text)
        need(not any(v is not None and v > 0 for k, v in counts.items()
                     if k not in ('accepted', 'sent')), 'fixture_collector_counter_failure')
        # Empty lazy series are UNKNOWN, never fabricated zero.
        return counts, values, counter.provenance(text, counts)

    def snapshot(self, timeout):
        need(self.identity is not None, 'fixture_preservation_identity_unbound')
        _, files = self.inventory(timeout)
        counts, _, provenance = self.metrics()
        result = dict(identity=self.identity, files=files, counters=counts)
        if provenance:
            result['counter_provenance'] = provenance
        return result


class SyntheticQuotaClock:
    """Accelerates quota buckets only. HTTP/export clocks remain real and are measured."""
    def __init__(self):
        self.calls = 0

    def __call__(self):
        value = self.calls * runner.BOUNDED_TRACE_POLICY['bucket_seconds']
        self.calls += 1
        return value


class DrainWindow:
    """Three complete, identical observations spanning real 0/10/20 seconds."""
    def __init__(self):
        self.key = None
        self.started = self.last = None
        self.samples = 0

    def observe(self, key, now, complete):
        if not complete:
            self.key, self.started, self.last, self.samples = None, None, None, 0
            return False
        if self.started is None or key != self.key:
            self.key, self.started, self.last, self.samples = key, now, now, 1
        elif now-self.last >= 10:
            self.last, self.samples = now, self.samples+1
        return self.samples >= 3 and now-self.started >= 20


class Fixture:
    def __init__(self, runtime, collector_binary, evidence, proxy_module, retry_seed_state="natural", through_case="all"):
        self.runtime, self.collector_binary, self.evidence = runtime, collector_binary, evidence
        self.proxy_module = proxy_module
        need(retry_seed_state in ("natural", "waiting", "ready") and through_case in ("all", "retry"),
             "fixture_invalid_replay_mode")
        self.retry_seed_state, self.through_case = retry_seed_state, through_case
        self.clients, self.tokens, self.user_ids = {}, [], []
        self.pending, self.workers = {}, []
        self.lock = threading.Lock()
        self.log = RequestLog()
        self.report = dict(schema=1, passed=False, local_only=True, capacity_proven=False,
                           general_live_retention_implemented=False, sdk_loss='UNKNOWN', raw_output_stored=False,
                           first_failure=None, secondary_failures=[], cases={}, milestones=[],
                           requested_scope=through_case, completed_requested_scope=False, full_fixture_completed=False,
                           fixture_controls=dict(retry_seed_state=retry_seed_state,
                               scheduler_override='false' if retry_seed_state == 'waiting' else None,
                               production_settings_changed=False))
        self.phase = 'prepare'
        self.files = self.incremental = self.collector = self.proxy = None
        self.transport = self.cleanup_runner = None
        self.stop_event = threading.Event()
        self.started = time.monotonic()
        self.calibration = None
        self.inflight = {}
        self.sql_lock = None
        self.recorded_errors = []  # Keep strong references; CPython may reuse released IDs.

    def failure(self, error):
        if any(previous is error for previous in self.recorded_errors):
            return
        self.recorded_errors.append(error)
        item = safe_failure(error, self.phase)
        if self.report['first_failure'] is None:
            self.report['first_failure'] = item
        else:
            self.report['secondary_failures'].append(item)

    @contextmanager
    def secondary_cleanup(self, action):
        primary = None
        try:
            yield
        except Exception as error:
            primary = error
            self.failure(error)
            raise
        finally:
            try:
                action()
            except Exception as error:
                if primary is None:
                    raise
                self.failure(error)

    def milestone(self, name):
        _, files = self.files.inventory(4)
        counts, values, _ = self.files.metrics()
        raw = self.runtime.command(['du', '-sk', str(self.files.directory)])
        size = int(raw.decode().split()[0])
        row = dict(phase=name, elapsed_seconds=round(time.monotonic()-self.started, 6),
                   logical_bytes=sum(f['size'] for f in files), du_kib=size,
                   file_count=len(files), counters=counts, uptime_seconds=values['otelcol_process_uptime'],
                   unique_spans=len(self.incremental.spans), known_sampled=len(self.incremental.known))
        with self.lock:
            row.update(http_inflight=len(self.inflight), selected_http_inflight=sum(self.inflight.values()),
                       inflight_observed_monotonic=time.monotonic())
        self.report['milestones'].append(row)
        return row

    def fence(self):
        need(time.monotonic()-self.started < 1200, 'fixture_deadline')
        need(self.log.failure is None and not self.log.closed, 'fixture_log_reader_failed')
        state = json.loads(self.runtime.command(['docker', 'inspect', self.app_id]))[0]
        need(state['State']['Running'] and not state['State']['OOMKilled'] and state['RestartCount'] == 0,
             'fixture_app_restart_or_oom')
        with self.log.lock:
            self.log.numeric.ready(int(time.time()*1000))
        counts, values, _ = self.files.metrics()
        self.incremental.poll(counters=values)
        return counts, values

    def request(self, index, transport=None):
        t = transport or self.transport
        status, data, elapsed = t.request('POST', '/api/queue/enter', self.tokens[index],
                                          dict(concertId=1, clientId=f'fixture-{index}'))
        trace = dict(t.local.trace)
        nonce = trace['request_id']
        with self.lock:
            need(nonce not in self.clients, 'fixture_duplicate_client_nonce')
            self.clients[nonce] = dict(status=status, selected=trace['trace_sampled'], elapsed_ms=elapsed,
                response_contract_valid=enter_response_valid(status, data),
                transport_failure=(runner.diagnostics.safe_diagnostic(t.local.failure)
                                   if getattr(t.local, 'failure', None) is not None else None))
            if status in (200, 201) and isinstance(data.get('uuid'), str):
                self.pending[index] = data['uuid']
        return nonce, status

    def quota_transport(self, synthetic=False, barrier=None):
        t = runner.Transport(self.base_url, timeout=10, trace_sampling=runner.BOUNDED_TRACE_POLICY)
        if synthetic:
            t.trace_sampling.clock = SyntheticQuotaClock()
        original = t.trace_sampling.choose

        def choose(cleanup=False):
            selected = original(cleanup)  # Lock is released before any barrier wait.
            nonce = t.local.trace['request_id']
            if selected:
                self.incremental.note(dict(event='http_trace', operation='enter',
                                           transport_trace=dict(request_id=nonce)))
            if barrier and not cleanup:
                barrier.wait(timeout=20)
            return selected
        t.trace_sampling.choose = choose
        original_opener = t.opener
        t.fixture_peak_inflight = dict(all=0, selected=0)
        owner = self

        class Response:
            def __init__(self, response, nonce):
                self.response, self.nonce = response, nonce

            def __enter__(self):
                self.response.__enter__()
                return self.response

            def __exit__(self, *args):
                try:
                    return self.response.__exit__(*args)
                finally:
                    with owner.lock:
                        owner.inflight.pop(self.nonce)

        class Opener:
            def open(self, request, timeout):
                nonce = t.local.trace.get('request_id')
                if nonce:
                    with owner.lock:
                        owner.inflight[nonce] = t.local.trace['trace_sampled']
                        t.fixture_peak_inflight['all'] = max(t.fixture_peak_inflight['all'],len(owner.inflight))
                        t.fixture_peak_inflight['selected'] = max(t.fixture_peak_inflight['selected'],
                            sum(owner.inflight.values()))
                try:
                    response = original_opener.open(request, timeout=timeout)
                except Exception:
                    if nonce:
                        with owner.lock:
                            owner.inflight.pop(nonce)
                    raise
                return Response(response, nonce) if nonce else response
        t.opener = Opener()
        return t

    def cleanup(self, transport=None, recover=False):
        t = transport or self.transport
        # Reuse production bounded cleanup, including shared25RPS/3attempt/8worker policy.
        clean = runner.Runner(self.tokens, t, lambda: {}, recovery=120)
        clean.started = time.monotonic()
        clean.pending = dict(self.pending)
        if recover:
            # The production uncertain-enter recovery uses cleanup_request(...enter...).
            for index in range(len(self.tokens)):
                result = clean.cleanup_request('POST', '/api/queue/enter', self.tokens[index],
                                               dict(concertId=1, clientId=f'fixture-{index}'))
                need(result is not None and result[0] in (200, 201), 'fixture_recovery_enter')
                trace = dict(t.local.trace)
                need(trace['trace_sampled'] is False, 'fixture_cleanup_sampled')
                with self.lock:
                    self.clients[trace['request_id']] = dict(status=result[0], selected=False)
                clean.pending[index] = result[1]['uuid']
        for index in list(clean.pending):
            need(clean.cleanup(index), 'fixture_cleanup_failed')
        need(not clean.pending and not clean.uncertain, 'fixture_cleanup_residual')
        self.pending.clear()
        self.report['last_cleanup'] = dict(policy=clean.cleanup_policy, pending=0, uncertain=0,
                                           verified=clean.counts['cleanup_verified'])

    def settle(self, name, strict=True):
        observations, window = [], DrainWindow()
        # Observed drain only: no assertion that the unobservable SDK queue is empty.
        began = time.monotonic()
        for offset in range(0, 61, 10):
            delay = began+offset-time.monotonic()
            if delay > 0:
                time.sleep(delay)
            need(time.monotonic()-began < 60, 'fixture_drain_deadline')
            self.fence()
            row = self.milestone(name)
            _, files = self.files.inventory(4)
            key = (files, row['counters'])
            need(time.monotonic()-began <= 60, 'fixture_drain_deadline')
            metrics = self.incremental.last_metrics
            complete = (metrics.get('coverage_complete') is True
                and all(metrics.get(k) == 0 for k in ('remaining_bytes','partial_tail_bytes','duplicate_spans'))
                and row['counters']['accepted'] == row['counters']['sent'] == len(self.incremental.spans)
                and row['http_inflight'] == 0)
            if complete and strict:
                coverage = preservation.check_coverage(list(self.incremental.spans.values()), self.incremental.known)
                complete = coverage['coverage_complete'] and coverage['required_roles_present']
            stable = window.observe(key, time.monotonic(), complete)
            row['drain_state'] = 'STABLE' if stable else 'DRAINING'
            row['complete_evidence_observed'] = complete
            row['stable_observations'] = window.samples
            observations.append(row)
            if stable:
                break
        need(stable, 'fixture_drain_deadline')
        self.log.check(self.clients)
        if strict:
            _, values, _ = self.files.metrics()
            metrics = self.incremental.poll(final=True, counters=values)
            gate = object.__new__(gke.GkeObserver)
            gate.trace_sampling = dict(runner.BOUNDED_TRACE_POLICY)
            gate.sampling_sink = None
            coverage = preservation.check_coverage(list(self.incremental.spans.values()), self.incremental.known)
            need(coverage['coverage_complete'] and coverage['required_roles_present'], 'fixture_per_request_roles')
            counts, _, _ = self.files.metrics()
            need(counts['accepted'] == counts['sent'] == len(self.incremental.spans),
                 'fixture_cumulative_counter_mismatch')
            if self.calibration is not None:
                # Exclude the actually measured calibration prefix for a real delta.
                # Absent initial lazy counters are never filled with zero.
                known = self.incremental.known-set(self.calibration['ids'])
                spans = {k:v for k,v in self.incremental.spans.items() if k[0] in known}
                checked = stream.reader.report(list(spans.values()), sorted(known))
                gate.trace_stream = SimpleNamespace(known=known, spans=spans)
                current = dict(metrics, expected_requests=len(known), matched_spans=len(spans),
                               coverage_complete=checked['coverage_complete'],
                               collector_deltas={key:counts[name]-self.calibration['counters'][name]
                                    for name,key in (('accepted','otelcol_receiver_accepted_spans'),
                                                     ('sent','otelcol_exporter_sent_spans'))})
                gate.bounded_trace_integrity(current)
        need(time.monotonic()-began <= 60, 'fixture_drain_deadline')
        self.report['cases'][name] = dict(passed=True, observations=observations,
                                          sdk_queue_state='UNKNOWN')
        return observations[-1]

    def preserve(self, name, expect_failure=None):
        ids = sorted(self.incremental.known)
        identity = dict(pod_uid=self.files.uid, counter_epoch=str(uuid.uuid5(uuid.NAMESPACE_OID,
                        str(self.collector.pid))), source_revision=self.contract['profile']['image_source_revision'],
                        nonce_evidence_sha256=hashlib.sha256(preservation.retention.encode(ids)).hexdigest())
        self.files.identity = preservation.checked_identity(identity)
        destination = self.evidence/name
        destination.mkdir(mode=0o700)
        result = preservation.preserve(self.files, destination, ids, identity)
        self.report['cases'][name] = {k:result.get(k) for k in ('passed', 'state', 'code', 'phase',
            'bytes_read', 'validated_bytes', 'pinned_bytes', 'unpreserved_bytes', 'span_count',
            'expected_requests', 'durable_ack', 'rollout_ready', 'deletion_count', 'sdk_loss',
            'atomic_source_snapshot', 'manifest_sha256', 'payload_sha256')}
        if expect_failure:
            need(not result['passed'] and result['code'] == expect_failure, 'fixture_expected_preservation_failure')
            self.report['cases'][name]['expected_failure_verified'] = True
        else:
            need(result['passed'], 'fixture_preservation_failed')
            verified = preservation.verify_evidence(destination, identity, result['manifest_sha256'])
            need(verified['passed'], 'fixture_preservation_verify')
            self.report['cases'][name]['independent_verification_passed'] = True
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--workdir', type=Path, required=True)
    parser.add_argument('--collector-bin', type=Path, required=True)
    parser.add_argument('--retry-seed-state', choices=('natural','waiting','ready'), default='natural',
                        help='VM fixture only: waiting disables its scheduler; ready observes READY before arming')
    parser.add_argument('--through-case', choices=('all','retry'), default='all',
                        help='Explicit partial replay never proves the full storage/JWT fixture')
    args = parser.parse_args()
    need(args.execute and sys.platform == 'linux', 'fixture_explicit_linux_execution_required')
    os.umask(0o077)
    work = args.workdir.absolute()
    need(work.is_dir() and not work.is_symlink() and work.stat().st_uid == os.getuid()
         and work.stat().st_mode & 0o777 == 0o700 and not list(work.iterdir())
         and ROOT not in work.parents, 'fixture_owned_empty_workdir')
    runtime_module = module('capacity_vm_runtime', 'phase7-vm-fixture-runtime.py')
    proxy_module = module('capacity_vm_proxy', 'phase7-redis-fixture-proxy.py')
    runtime = runtime_module.Runtime(work, ROOT)
    fixture = Fixture(runtime, args.collector_bin, work, proxy_module, args.retry_seed_state, args.through_case)
    with interruption_guard(fixture):
        try:
            execute(fixture, runtime_module)
            fixture.report['passed'] = True
            fixture.report['completed_requested_scope'] = True
            fixture.report['full_fixture_completed'] = args.through_case == 'all'
        except Exception as error:
            fixture.failure(error)
        finally:
            finish(fixture)
        write_json(work/'summary.json', fixture.report)
    print(json.dumps(fixture.report, allow_nan=False))
    return 0 if fixture.report['passed'] else 1


@contextmanager
def interruption_guard(fixture):
    def interrupted(signum, frame):
        fixture.stop_event.set()
        if fixture.phase == 'finally_cleanup':
            fixture.failure(FixtureFailure('fixture_interrupted_during_cleanup'))
            return
        raise FixtureFailure('fixture_interrupted')
    previous = {sig:signal.signal(sig, interrupted) for sig in (signal.SIGTERM,signal.SIGINT)}
    try:
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig,handler)


def execute(f, runtime_module):
    """The adapter wiring is deliberately kept separate from pure readers above."""
    f.contract = runtime_module.load_contract(ROOT)
    f.report['artifacts'] = runtime_module.verify_cached_image(f.runtime, f.contract)
    verified = runtime_module.verify_collector(f.collector_binary, f.contract)
    f.report['collector_artifact'] = verified.summary
    f.phase = 'isolated_datastores'
    sqlport, redisport, appport, otlp, health = [f.runtime.freeport() for _ in range(5)]
    for port in (8888,):
        with socket.socket() as test:
            test.bind(('127.0.0.1', port))
    password = secrets.token_urlsafe(24)
    sqlenv = dict(os.environ, POSTGRES_PASSWORD=password, POSTGRES_USER='ticketing', POSTGRES_DB='ticketing')
    f.sql_id = f.runtime.start_container(f.runtime.prefix+'-sql',
        'sha256:42df6755a4110ea9e324bfaefd02eb2f6afc0f0b9bc063c55c9f73dc29d25770',
        args=['--network=host', '--env', 'POSTGRES_PASSWORD', '--env', 'POSTGRES_USER',
              '--env', 'POSTGRES_DB'], env=sqlenv,
        container_command=['postgres', '-c', 'listen_addresses=127.0.0.1', '-p', str(sqlport)])
    f.redis_id = f.runtime.start_container(f.runtime.prefix+'-redis',
        'sha256:29e8589c3f9ba699b5f7aa4b3c7733c58852a3626439e619aa0ee78de08c6ca0',
        args=['--network=host'], container_command=['redis-server', '--bind', '127.0.0.1',
                                                   '--port', str(redisport), '--save', '', '--appendonly', 'no'])
    deadline = time.monotonic()+40
    while True:
        try:
            value = f.runtime.command(['docker', 'exec', f.sql_id, 'psql', '-p', str(sqlport),
                '-U', 'ticketing', '-d', 'ticketing', '-Atc', 'SELECT 1'])
            if value.strip() == b'1':
                break
        except Exception:
            need(time.monotonic() < deadline, 'fixture_sql_startup')
        time.sleep(.3)
    need(f.runtime.command(['docker', 'exec', f.redis_id, 'redis-cli', '-p', str(redisport), 'PING']).strip()
         == b'PONG', 'fixture_redis_startup')
    queue_source = ROOT/'backend/src/main/java/com/ticketing/backend/domain/queue/service/QueueService.java'
    scripts = f.proxy_module.load_queue_scripts(queue_source,
        '81d13d082fb04025f42bd6d82214e101d043399fcac5efd313f0f73a35923458')
    f.proxy = f.proxy_module.RedisFixtureProxy(('127.0.0.1', redisport), scripts=scripts,
                                               allowed_user_ids=set(), allowed_concert_ids={1})
    f.proxy.__enter__()
    start_collector(f, verified.path, otlp, health, 'normal')
    env = dict(os.environ, DB_HOST='127.0.0.1', DB_PORT=str(sqlport), DB_USERNAME='ticketing',
               DB_PASSWORD=password, REDIS_HOST='127.0.0.1', REDIS_PORT=str(f.proxy.address[1]),
               REDIS_PASSWORD='', JWT_SECRET=secrets.token_urlsafe(48), SPRING_PROFILES_ACTIVE='dev',
               SERVER_PORT=str(appport), SERVER_ADDRESS='127.0.0.1',
               PHASE7_NUMERIC_ENABLED='true', PHASE7_NUMERIC_REPOSITORY='/var/lib/phase7-jfr/repository',
               JAVA_TOOL_OPTIONS='-javaagent:/opt/phase7/opentelemetry-javaagent.jar '
                   '-XX:FlightRecorderOptions=repository=/var/lib/phase7-jfr/repository,maxchunksize=1m',
               OTEL_JAVAAGENT_CONFIGURATION_FILE='/opt/phase7/config/agent.properties',
               OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=f'http://127.0.0.1:{otlp}/v1/traces',
               PHASE7_REQUEST_DIAGNOSTICS_ENABLED='true')
    names = ['DB_HOST','DB_PORT','DB_USERNAME','DB_PASSWORD','REDIS_HOST','REDIS_PORT','REDIS_PASSWORD',
             'JWT_SECRET','SPRING_PROFILES_ACTIVE','SERVER_PORT','SERVER_ADDRESS','PHASE7_NUMERIC_ENABLED',
             'PHASE7_NUMERIC_REPOSITORY','JAVA_TOOL_OPTIONS','OTEL_JAVAAGENT_CONFIGURATION_FILE',
             'OTEL_EXPORTER_OTLP_TRACES_ENDPOINT','PHASE7_REQUEST_DIAGNOSTICS_ENABLED']
    if f.retry_seed_state == 'waiting':
        env['QUEUE_SCHEDULER_ENABLED'] = 'false'
        names.append('QUEUE_SCHEDULER_ENABLED')
    args = ['--network=host', '--cpus=.75', '--memory=768m', '--volume', '/var/lib/phase7-jfr',
            '--mount', 'type=bind,source='+str(ROOT/'deploy/helm/virtual-room/files/phase7-agent.properties')
                +',target=/opt/phase7/config/agent.properties,readonly']
    for name in names:
        args += ['--env', name]
    f.phase = 'app_startup'
    f.app_id = f.runtime.start_container(f.runtime.prefix+'-app', f.contract['profile']['diagnostic_image'],
                                         args=args, env=env)
    f.log_process = f.runtime.follow_logs(f.app_id)
    thread = threading.Thread(target=f.log.follow, args=(f.log_process.stdout,), daemon=True)
    f.workers.append(thread)
    thread.start()
    f.base_url = f'http://127.0.0.1:{appport}'
    basic = runner.Transport(f.base_url, timeout=10)
    deadline = time.monotonic()+300
    while True:
        try:
            status, data, _ = basic.request('GET', '/actuator/health', '')
            # Transport unwraps API data; actuator does not have a data envelope.
            if status == 200:
                with f.log.lock:
                    f.log.numeric.ready(int(time.time()*1000))
                break
        except Exception:
            pass
        need(time.monotonic() < deadline and f.log.failure is None, 'fixture_app_startup')
        time.sleep(.5)
    f.phase = 'accounts'
    for i in range(8):
        credentials = dict(email=f'{f.runtime.prefix}-{i}@example.invalid', password=secrets.token_urlsafe(18))
        status, _, _ = basic.request('POST', '/api/auth/signup', '', dict(credentials, name='VM fixture'))
        need(status in (200,201), 'fixture_signup')
        status, result, _ = basic.request('POST', '/api/auth/login', '', credentials)
        need(status == 200 and isinstance(result.get('accessToken'), str), 'fixture_login')
        token = result['accessToken']
        body = token.split('.')[1]
        user = int(json.loads(base64.urlsafe_b64decode(body+'='*((-len(body))%4)))['sub'])
        need(user > 0 and user not in f.user_ids, 'fixture_account_identity')
        f.tokens.append(token)
        f.user_ids.append(user)
    f.proxy.register_users(set(f.user_ids))
    f.transport = f.quota_transport()
    f.phase = 'real_bucket_calibration'
    nonce, status = f.request(0)
    need(status == 201, 'fixture_calibration_http')
    _, status = f.request(1)
    need(status == 201 and f.transport.trace_sampling.summary()['sampled_enters'] == 1,
         'fixture_same_real_bucket_quota')
    # Wait for real export and a stable calibration prefix. No zero baseline inference.
    f.cleanup()
    f.settle('calibration', strict=True)
    counts, _, _ = f.files.metrics()
    f.calibration = dict(ids=[nonce], counters=counts)
    f.report['calibration'] = dict(sampled=1, actual_counters=counts, baseline_is_observed=True)
    nonce, status = f.request(1)
    need(status == 201, 'fixture_real_bucket_http')
    f.cleanup()
    need(f.transport.trace_sampling.summary()['sampled_enters'] == 2, 'fixture_real_bucket_quota')
    f.report['cases']['real_bucket'] = dict(passed=True, actual_policy=f.transport.trace_sampling.summary(),
                                           synthetic_clock=False)
    f.phase = 'cap_http_competition'
    wave(f, 72)
    f.settle('cap_http_competition')
    retry_cases(f)
    if f.through_case == 'retry':
        f.preserve('retry-replay-preservation')
        return
    f.phase = 'storage_boundary'
    stop = None
    gate = object.__new__(gke.GkeObserver)
    gate.trace_sampling = dict(runner.BOUNDED_TRACE_POLICY)
    gate.trace_stream = f.incremental
    gate.sampling_sink = None
    for wave_number in range(96):
        row = f.milestone('before_wave')
        if storage_checkpoint(f, gate, row):
            stop = f.report['cases']['storage_first_stop']['stop']
            break
        # Concurrent HTTP stays in flight while the real production gate is polled.
        if row['du_kib'] >= 4000:
            # Export the fast cohort while a second real HTTP cohort waits on a
            # verified owned SQL lock. Release that lock only after the stop.
            near_boundary_wave(f, gate, sqlport)
        else:
            wave(f, 8 if row['du_kib'] >= 3500 else 64, gate=gate)
        if f.stop_event.is_set():
            stop = next(r for r in f.report['milestones'] if r['phase'] == 'stop_requested')
            break
    need(stop is not None, 'fixture_storage_boundary_not_reached')
    f.milestone('all_http_joined')
    f.cleanup(recover=True)
    f.milestone('cleanup_completed')
    final = f.settle('normal_final_drain')
    need(final['logical_bytes'] < 8*1024*1024 and final['du_kib'] < 8*1024,
         'fixture_rotation_headroom_insufficient')
    inflight_verified = stop['http_inflight'] > 0 and stop['selected_http_inflight'] > 0
    f.report['cases']['storage_boundary'] = dict(passed=inflight_verified, original_stage_passed=False,
        expected_stop_verified=True, reason='collector_storage_rotation_risk', threshold_kib=4096,
        inflight_stop_verified=inflight_verified,
        stop=stop, final=final, stop_to_final_logical_bytes=final['logical_bytes']-stop['logical_bytes'],
        stop_to_final_du_kib=final['du_kib']-stop['du_kib'],
        observed_rotation_headroom_bytes=8*1024*1024-final['logical_bytes'],
        hard_byte_bound_proven=False, sdk_queue_state='UNKNOWN')
    f.preserve('normal-preservation')
    need(inflight_verified, 'fixture_storage_stop_without_inflight')
    f.phase = 'jwt_separate_epoch'
    # Keep the old files/evidence and stop its exact owned Collector before the new epoch.
    f.collector.terminate()
    f.collector.wait(timeout=10)
    start_collector(f, verified.path, otlp, health, 'jwt-failure')
    f.calibration = None
    f.transport = f.quota_transport(synthetic=True)
    jwt_case(f)
    f.report['proxy'] = f.proxy.summary()
    f.report['account_count'] = len(f.tokens)
    f.report['all_enter_count'] = len(f.clients)
    f.report['request_log'] = dict(continuous_reader=True, expected=len(f.clients),
        parsed=len(f.log.rows), numeric_records=f.log.numeric_records,
        baseline_sequence=f.log.numeric.baseline_sequence, final_sequence=f.log.numeric.sequence,
        discarded_raw_bytes=f.log.raw_bytes_discarded, raw_stored=False)


def start_collector(f, binary, otlp, health, name):
    directory = f.evidence/(name+'-traces')
    directory.mkdir(mode=0o700)
    f.collector = f.runtime.spawn([str(binary), '--config',
        str(ROOT/'deploy/helm/virtual-room/files/phase7-collector.yaml')], env=dict(os.environ,
            PHASE7_TRACE_OUTPUT=str(directory/'trace.jsonl'), PHASE7_OTLP_ENDPOINT=f'127.0.0.1:{otlp}',
            PHASE7_HEALTH_ENDPOINT=f'127.0.0.1:{health}'))
    f.files = LocalFiles(directory, f.collector, binary=binary,
                         config=ROOT/'deploy/helm/virtual-room/files/phase7-collector.yaml')
    deadline = time.monotonic()+15
    while True:
        try:
            f.files.metrics()
            break
        except Exception:
            need(f.collector.poll() is None and time.monotonic() < deadline, 'fixture_collector_startup')
            time.sleep(.1)
    f.incremental = stream.IncrementalTraces(f.files)
    f.incremental.initialize()  # Empty new epoch, no earlier file skipped.


def enter_response_valid(status, data):
    # QueueController: CREATED=201, REUSED=200. Accept only the matching DTO.
    if status not in (200, 201) or not isinstance(data, dict):
        return False
    if type(data.get('reused')) is not bool or data['reused'] != (status == 200):
        return False
    try:
        uuid.UUID(data['uuid'])
    except (KeyError, ValueError, TypeError, AttributeError):
        return False
    return True


def request_aggregate(clients, rows):
    """Fixed parsed fields only; never serialize nonce/session/JWT/body/message."""
    statuses = Counter(str(x['status']) for x in clients.values())
    server_statuses = Counter(str(x['status']) for x in rows.values() if 'status' in x)
    failures, event_counts = Counter(), Counter()
    for row in rows.values():
        item = row.get('failure')
        if item:
            failures[(item['source'], item['code'], item['status'])] += 1
        for event in row.get('events', []):
            event_counts[(event['event'], event.get('attempt'))] += 1
    return dict(client_status_counts=dict(sorted(statuses.items())),
        server_status_counts=dict(sorted(server_statuses.items())),
        fixed_server_failures=[dict(source=k[0], code=k[1], status=k[2], count=v)
                               for k,v in sorted(failures.items())],
        event_counts=[dict(event=k[0], attempt=k[1], count=v)
                      for k,v in sorted(event_counts.items(), key=lambda x:(x[0][0],x[0][1] or 0))],
        sampled=sum(x['selected'] for x in clients.values()),
        unsampled=sum(not x['selected'] for x in clients.values()), raw_stored=False)


def storage_checkpoint(f, gate, row, on_stop=None):
    if f.stop_event.is_set():
        return True
    try:
        gate.bounded_trace_budget(dict(trace_storage_kib=row['du_kib']))
    except ValueError as error:
        reason = getattr(error, 'safe_reason', None)
        if reason != 'collector_storage_rotation_risk':
            # Preserve the known alternate gate instead of mislabeling it as storage.
            if reason == 'trace_stream_capacity':
                raise FixtureFailure('trace_stream_capacity') from None
            raise
        f.stop_event.set()
        stop = f.milestone('stop_requested')
        f.report['cases']['storage_first_stop'] = dict(
            first_observed_threshold=row, stop=stop, polling_not_continuous=True,
            new_wave_after_observed_stop=False)
        if on_stop:
            on_stop()
        return True
    return False


def near_boundary_wave(f, gate, sqlport):
    # The fast cohort must have the same gate as every other HTTP wave.
    wave(f, 64, gate=gate, defer_cleanup=True)
    if f.stop_event.is_set():
        return
    f.sql_lock = SQLLock(f, sqlport)
    f.sql_lock.acquire()
    with f.secondary_cleanup(f.sql_lock.release):
        # wave() performs a fresh checkpoint AFTER SQL lock acquisition and BEFORE
        # issuing any new HTTP. A completed earlier crossing cannot earn in-flight PASS.
        wave(f, 8, gate=gate, on_stop=f.sql_lock.release)


def wave(f, count, gate=None, defer_cleanup=False, on_stop=None):
    need(not f.stop_event.is_set(), 'fixture_http_launch_after_stop')
    if gate and storage_checkpoint(f, gate, f.milestone('before_http_wave'), on_stop):
        return
    barrier = threading.Barrier(count)
    transport = f.quota_transport(synthetic=True, barrier=barrier)
    f.transport = transport
    failures, results = [], {}

    def worker(i):
        nonce = None
        try:
            nonce, status = f.request(i % len(f.tokens), transport)
            need(f.clients[nonce]['response_contract_valid'], 'fixture_wave_http_contract')
        except Exception as error:
            # Preserve each fixed child failure before raising the parent wave failure.
            item = dict(worker=i, failure=safe_failure(error, 'wave_worker'))
            if nonce is not None:
                with f.lock:
                    item.update(f.clients[nonce])
            with f.lock:
                failures.append(item)
        finally:
            if nonce is not None:
                with f.lock:
                    results[nonce] = dict(f.clients[nonce])
    try:
        with ThreadPoolExecutor(max_workers=count) as pool:
            futures = [pool.submit(worker, i) for i in range(count)]
            while any(not future.done() for future in futures):
                f.fence()
                if gate and not f.stop_event.is_set():
                    row = f.milestone('inflight_observation')
                    storage_checkpoint(f, gate, row, on_stop)
                time.sleep(.2)
    finally:
        quota = transport.trace_sampling.summary()
        with f.log.lock:
            aggregate = request_aggregate(results, {n:f.log.rows[n] for n in results if n in f.log.rows})
        f.report['cases'].setdefault('wave_observations', []).append(dict(count=count,
            completed_clients=len(results), shared_quota=quota, diagnostics=aggregate,
            peak_http_inflight=dict(vars(transport).get('fixture_peak_inflight', {})),
            worker_failures=sorted(failures, key=lambda x:x['worker'])))
    need(not failures, 'fixture_wave_worker')
    need(quota['sampled_enters'] == min(64,count) and quota['enter_requests'] == count
         and quota['unsampled_enters'] == max(0,count-64), 'fixture_cap_counts')
    f.report['cases'].setdefault('synthetic_waves', []).append(dict(
        count=count, shared_quota=quota, barrier_after_quota=True, actual_http=True,
        synthetic_quota_clock=True, real_http_elapsed_not_capacity=True))
    if not f.stop_event.is_set() and not defer_cleanup:
        f.cleanup(transport)


class SQLLock:
    """Hold only the disposable DB relation; COMMIT/close in every exit path."""
    def __init__(self, fixture, port):
        self.fixture, self.port = fixture, port
        self.child = None
        self.reaped = True

    def acquire(self):
        f = self.fixture
        self.child = subprocess.Popen(['docker','exec','-i','--env','PGAPPNAME='+f.runtime.prefix+'-lock',
            f.sql_id,'psql','-p',str(self.port),
            '-U','ticketing','-d','ticketing','-q','--no-psqlrc'], stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.reaped = False
        self.child.stdin.write(b"BEGIN; SET LOCAL idle_in_transaction_session_timeout='15s'; LOCK TABLE concerts IN ACCESS EXCLUSIVE MODE;\n")
        self.child.stdin.flush()
        deadline = time.monotonic()+5
        while True:
            count = f.runtime.command(['docker','exec',f.sql_id,'psql','-p',str(self.port),'-U','ticketing',
                '-d','ticketing','-Atc',"SELECT count(*) FROM pg_locks l JOIN pg_stat_activity a USING(pid) "
                    "WHERE relation='concerts'::regclass AND mode='AccessExclusiveLock' AND granted "
                    "AND a.application_name='"+f.runtime.prefix+"-lock'"])
            if count.strip() == b'1':
                return
            need(time.monotonic() < deadline and self.child.poll() is None, 'fixture_sql_lock')
            time.sleep(.02)

    def release(self):
        if self.child is None:
            return
        child = self.child

        def reap():
            try:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=3)
                need(child.poll() is not None, 'fixture_sql_lock_process_alive')
                self.reaped = True
            finally:
                if child.stdin and not child.stdin.closed:
                    child.stdin.close()
                if self.reaped:
                    self.child = None
        with self.fixture.secondary_cleanup(reap):
            if child.poll() is None:
                child.stdin.write(b'COMMIT;\n\\q\n')
                child.stdin.flush()
                child.stdin.close()
                child.wait(timeout=5)
            need(child.returncode == 0, 'fixture_sql_lock_release')


def observe_retry_seed(f, outcome):
    desired = f.retry_seed_state
    if desired == 'natural':
        return
    started = time.monotonic()
    observed, polls = None, 0
    item = dict(outcome=outcome, requested=desired.upper(), observed=None, polls=0,
                elapsed_seconds=0, actual_http_status=None, passed=False)
    f.report['cases'].setdefault('retry_seed_observations', []).append(item)
    while time.monotonic()-started < 15:
        f.fence()
        status, data, _ = f.transport.request('GET', '/api/queue/status/'+f.pending[0]+'/snapshot', f.tokens[0])
        polls += 1
        value = data.get('status')
        observed = value if value in ('WAITING','READY','EXPIRED') else 'OTHER'
        elapsed = time.monotonic()-started
        item.update(observed=observed, polls=polls, elapsed_seconds=round(elapsed,6), actual_http_status=status)
        need(elapsed <= 15, 'fixture_retry_seed_deadline')
        need(status == 200 and observed in ('WAITING','READY'), 'fixture_retry_seed_snapshot')
        if observed == desired.upper():
            item['passed'] = True
            return
        need(desired == 'ready', 'fixture_retry_seed_unexpected_ready')
        time.sleep(.1)
    raise FixtureFailure('fixture_retry_seed_deadline')


def retry_cases(f):
    f.phase = 'retry_worst_paths'
    for outcome, wanted_status, deletions in [('attempt3_success',200,2), ('attempt3_exhausted',503,3)]:
        f.transport = f.quota_transport(synthetic=True)
        _, status = f.request(0)
        need(status == 201, 'fixture_retry_seed')
        observe_retry_seed(f, outcome)
        f.proxy.arm_retry(f.user_ids[0], 1, outcome=outcome)
        with f.secondary_cleanup(f.proxy.disarm):
            nonce, status = f.request(0)
            scenario = f.proxy.summary()['scenario']
            f.report['cases'].setdefault('retry_attempt_observations', []).append(dict(
                outcome=outcome, actual_http_status=status, expected_http_status=wanted_status, injection=scenario))
            need(status == wanted_status and (status == 503 or f.clients[nonce]['response_contract_valid']),
                 'fixture_retry_http_status')
            need(scenario['completed'] and scenario['attempts'] == 3
                 and scenario['legal_deletions'] == deletions and scenario['legal_recreations'] == 2,
                 'fixture_retry_injection_unverified')
        # The last response UUID owns the success session; exhausted path removed all sessions.
        if wanted_status == 503:
            f.pending.pop(0, None)
        f.cleanup()
        deadline = time.monotonic()+3
        while nonce not in f.log.rows or 'completion' not in f.log.rows[nonce]:
            need(time.monotonic() < deadline, 'fixture_retry_server_events')
            time.sleep(.02)
        with f.log.lock:
            row = f.log.rows[nonce]
            observed = [v['attempt'] for v in row['events']]
            need(max(observed, default=0) == 3 and row['status'] == wanted_status,
                 'fixture_retry_attempt_not_observed')
            last = row['events'][-1]
            need(last == dict(event='REUSED' if wanted_status == 200 else 'RETRY_EXHAUSTED', attempt=3),
                 'fixture_retry_completion_event')
            public_events = list(row['events'])
        f.report['cases'][outcome] = dict(passed=True, actual_http_status=status,
            server_events=public_events, actual_max_attempt=3, injection=scenario,
            fixture_scheduling_not_production_frequency=True)
    f.settle('retry_paths_drain')


def jwt_case(f):
    token_hash = hashlib.sha256(f.tokens[0].encode()).hexdigest()
    f.proxy.arm_jwt_timeout(token_hash, delay_seconds=3.5)
    with f.secondary_cleanup(f.proxy.disarm):
        nonce, status = f.request(0)
        need(status == 503, 'fixture_jwt_timeout_status')
        deadline = time.monotonic()+3
        while not f.proxy.summary()['scenario']['completed']:
            need(time.monotonic() < deadline, 'fixture_jwt_delay_not_completed')
            time.sleep(.05)
        scenario = f.proxy.summary()['scenario']
        need(scenario['completed'], 'fixture_jwt_timeout_unverified')
    f.cleanup(recover=True)
    f.settle('jwt_failure_drain', strict=False)
    with f.log.lock:
        row = f.log.rows[nonce]
        need(row.get('failure') == dict(source='JWT_REVOCATION', code='REDIS_TIMEOUT', status=503),
             'fixture_jwt_fixed_failure')
    f.report['cases']['jwt503'] = dict(passed=True, actual_http_status=503,
        original_stage_passed=False, fixed_failure=row['failure'], injection=scenario,
        separate_collector_epoch=True, db_roles_expected_absent=True)
    f.preserve('jwt-failure-preservation', expect_failure='preservation_roles')


def finish(f):
    f.phase = 'finally_cleanup'
    if f.sql_lock:
        try:
            f.sql_lock.release()
        except Exception as error:
            f.failure(error)
        f.report['owned_sql_lock_process_reaped'] = f.sql_lock.reaped
    if f.transport and f.tokens and (f.pending or f.report['first_failure']):
        try:
            if f.proxy:
                f.proxy.disarm()
            f.cleanup(recover=True)
        except Exception as error:
            f.failure(error)
    if f.report['first_failure'] and f.incremental and f.incremental.known:
        try:
            # HTTP return precedes asynchronous export. Try bounded observed drain first;
            # its failure is secondary and never prevents a best-effort strict snapshot.
            f.settle('interrupted_drain', strict=False)
        except Exception as error:
            f.failure(error)
        try:
            f.preserve('interrupted-preservation')
        except Exception as error:
            f.failure(error)
    if f.log.failure:
        f.report['log_reader_failure'] = f.log.failure
    # No recovery request may race proxy shutdown. Stop the exact owned app first.
    if getattr(f, 'app_id', None):
        try:
            f.runtime.command(['docker', 'stop', '--time', '10', f.app_id], timeout=20)
        except Exception as error:
            f.failure(error)
    if f.proxy:
        try:
            f.proxy.close()
            f.report['proxy_after_cleanup'] = f.proxy.summary()
            need(f.report['proxy_after_cleanup']['first_failure'] is None,
                 'fixture_proxy_failed')
        except Exception as error:
            f.failure(error)
    try:
        cleanup = f.runtime.cleanup()
        f.report['runtime_cleanup'] = cleanup
        need(cleanup['passed'], 'fixture_runtime_cleanup')
    except Exception as error:
        f.failure(error)
    for worker in f.workers:
        worker.join(timeout=5)
        if worker.is_alive():
            f.failure(FixtureFailure('fixture_log_worker_alive'))
    f.report['account_count'] = len(f.tokens)
    f.report['all_enter_count'] = len(f.clients)
    f.report['pending_cleanup_count'] = len(f.pending)
    with f.log.lock:
        matches = all((row := f.log.rows.get(nonce, {})).get('completion') == 'RETURNED'
                      and 'start_epoch_ms' in row and row.get('status') == item['status']
                      for nonce,item in f.clients.items())
        unknown = len(set(f.log.rows)-set(f.clients))
        f.report['request_log_at_finally'] = dict(expected=len(f.clients),parsed=len(f.log.rows),
            arrivals=sum('start_epoch_ms' in f.log.rows.get(n,{}) for n in f.clients),
            completions=sum('completion' in f.log.rows.get(n,{}) for n in f.clients),
            all_statuses_match=matches,unknown_server_requests=unknown,
            numeric_records=f.log.numeric_records,baseline_sequence=f.log.numeric.baseline_sequence,
            final_sequence=f.log.numeric.sequence,discarded_raw_bytes=f.log.raw_bytes_discarded,
            continuous_reader=True,raw_stored=False,
            diagnostics=request_aggregate(f.clients, f.log.rows))
    if not matches or unknown:
        f.failure(FixtureFailure('fixture_final_request_coverage'))
    f.report['passed'] = bool(f.report['passed'] and f.report['first_failure'] is None)
    f.tokens.clear()


if __name__ == '__main__':
    raise SystemExit(main())
