"""Bounded, opt-in request event and Redis numeric collection. Raw input is memory-only."""
import datetime
import importlib.util
import math
from pathlib import Path
import re
import subprocess
import threading
import time


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


class EvidenceFailure(ValueError):
    def __init__(self, reason, metrics=None):
        super().__init__(reason)
        self.safe_reason = reason
        self.evidence_metrics = metrics or {}


class RequestEvents:
    MAX_PENDING = 8192
    GRACE_SECONDS = 40
    OVERLAP_SECONDS = 2

    def __init__(self, context, pod, sink=None):
        self.context, self.pod, self.sink = context, pod, sink
        self.reader = module('request_event_reader', 'collect-phase7-request-diagnostics.py')
        self.lock = threading.Lock()
        self.pending = {}
        self.expected = self.arrivals = self.completions = 0
        self.failure = None

    def metrics(self):
        with self.lock:
            return dict(expected_requests=self.expected, arrivals=self.arrivals,
                        completions=self.completions, pending_requests=len(self.pending))

    def note(self, record):
        if record.get('event') not in ('http_trace', 'http_failure', 'http_expected') or record.get('operation') != 'enter':
            return
        trace = record.get('transport_trace')
        if not isinstance(trace, dict):
            trace = {}
        nonce, started = trace.get('request_id'), trace.get('request_started_at')
        status = record.get('http_status')
        now = time.time()
        reason = None
        if (not isinstance(nonce, str) or not re.fullmatch(r'[0-9a-f]{32}', nonce) or nonce == '0' * 32
                or type(started) not in (int, float) or not math.isfinite(started) or started <= 0
                or type(status) is not int or (status != 0 and not 100 <= status <= 599)):
            reason = 'request_event_client_contract'
        elif started > now + 5 or now - started > self.GRACE_SECONDS:
            reason = 'request_event_clock_or_delay'
        with self.lock:
            if reason:
                self.failure = self.failure or reason
            elif nonce in self.pending:
                self.failure = self.failure or 'request_event_duplicate_client'
            elif len(self.pending) >= self.MAX_PENDING:
                self.failure = self.failure or 'request_event_pending_limit'
            else:
                self.pending[nonce] = dict(started=started, client_status=status)
                self.expected += 1

    def __call__(self, final=False):
        with self.lock:
            pending = dict(self.pending)
            reason = self.failure
        if reason and not final:
            raise EvidenceFailure(reason, self.metrics())
        if not pending:
            if reason:
                raise EvidenceFailure(reason, self.metrics())
            return self.metrics()
        since = datetime.datetime.fromtimestamp(min(row['started'] for row in pending.values()) - self.OVERLAP_SECONDS,
                                                datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        try:
            result = subprocess.run(['kubectl', '--context', self.context, '--request-timeout=4s',
                                 '-n', 'virtual-room-dev', 'logs', self.pod, '-c', 'backend',
                                 '--since-time=' + since, '--limit-bytes=' + str(self.reader.MAX_BYTES + 1)],
                                capture_output=True, check=True, timeout=5)
        except (OSError, subprocess.SubprocessError) as error:
            error.evidence_metrics = self.metrics()
            raise
        if len(result.stdout) >= self.reader.MAX_BYTES:
            raise EvidenceFailure('request_event_truncation_risk', self.metrics())
        try:
            report = self.reader.report(result.stdout, list(pending))
        except (ValueError, TypeError, UnicodeError):
            raise EvidenceFailure('request_event_schema', self.metrics()) from None
        emitted = []
        missing = False
        now = time.time()
        with self.lock:
            for row in report['requests']:
                state = self.pending[row['request_id']]
                for field, counter in (('arrival_present', 'arrivals'), ('completion_present', 'completions')):
                    if row[field] and not state.get(field):
                        setattr(self, counter, getattr(self, counter) + 1)
                        state[field] = True
                complete = row['arrival_present'] and row['completion_present']
                if complete or final or now - pending[row['request_id']]['started'] >= self.GRACE_SECONDS:
                    emitted.append(dict(event='request_server_evidence', epoch_seconds=now,
                                        client_http_status=pending[row['request_id']]['client_status'],
                                        client_request_started_at=pending[row['request_id']]['started'], **row))
                    if complete:
                        self.pending.pop(row['request_id'], None)
                    else:
                        missing = True
        if self.sink:
            for row in emitted:
                self.sink(row)
        if missing or reason:
            raise EvidenceFailure(reason or 'request_event_coverage_incomplete', self.metrics())
        return self.metrics()


class RedisStats:
    def __init__(self, context, pod):
        self.reader = module('redis_numeric_reader', 'collect-phase7-redis-stats.py')
        self.context, self.pod = context, pod
        self.previous = None

    def __call__(self):
        try:
            current = self.reader.collect(self.context, self.pod)
        except ValueError as error:
            code = ('redis_stats_errorstats_disabled' if str(error) == 'Redis errorstats disabled' else
                    'redis_stats_sample_missing' if 'incomplete' in str(error) else 'redis_stats_schema')
            raise EvidenceFailure(code) from None
        interval = None
        if self.previous:
            try:
                interval = self.reader.interval_stats(self.previous['server'], current['server'])
            except ValueError as error:
                code = 'redis_stats_reset' if 'reset' in str(error) else 'redis_stats_counters_missing'
                raise EvidenceFailure(code) from None
            if current['observed_at'] <= self.previous['observed_at']:
                raise EvidenceFailure('redis_stats_timestamp_invalid')
        self.previous = current
        return dict(current, interval=interval)


class StopCauseLink:
    """Immutable first stop; late fixed server evidence is a separate corroboration."""
    def __init__(self):
        self.lock = threading.Lock()
        self.first = None
        self.seen_stop = False
        self.failures = {}
        self.emitted = False

    def note(self, record, final=False):
        with self.lock:
            if record.get('event') == 'stop_requested' and not self.seen_stop:
                self.seen_stop = True
                trigger = record.get('trigger')
                self.first = trigger.get('request_id') if isinstance(trigger, dict) else None
            if record.get('event') == 'request_server_evidence':
                nonce, failure = record.get('request_id'), record.get('failure')
                if (isinstance(nonce, str) and re.fullmatch(r'[0-9a-f]{32}', nonce)
                        and isinstance(failure, dict) and set(failure) == {'source', 'code', 'status'}
                        and failure.get('status') == 503
                        and failure.get('code') in self_codes(failure.get('source'))):
                    if len(self.failures) < RequestEvents.MAX_PENDING:
                        self.failures[nonce] = dict(failure)
            failure = self.failures.get(self.first)
            if self.seen_stop and not self.emitted and (failure or final):
                self.emitted = True
                return dict(event='stop_cause_corroboration', epoch_seconds=time.time(),
                    request_id=self.first if isinstance(self.first, str) and re.fullmatch(r'[0-9a-f]{32}', self.first) else None,
                    server_cause=failure or 'UNKNOWN', evidence_present=bool(failure))
        return None


def self_codes(source):
    return {'JWT_REVOCATION': {'REDIS_TIMEOUT', 'REDIS_UNAVAILABLE', 'UNKNOWN'},
            'CONTROLLER': {'REDIS_TIMEOUT', 'DB_TIMEOUT', 'DATASTORE_TIMEOUT', 'UNKNOWN'}}.get(source, set())
