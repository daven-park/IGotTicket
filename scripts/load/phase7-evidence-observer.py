"""Bounded, opt-in request event and Redis numeric collection. Raw input is memory-only."""
import collections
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
    MAX_RECENT = 131072

    def __init__(self, context, pod, sink=None, expected=None, source=None):
        self.context, self.pod, self.sink = context, pod, sink
        self.reader = module('request_event_reader', 'collect-phase7-request-diagnostics.py')
        self.lock = threading.RLock()
        self.pending, self.server, self.recent = {}, {}, collections.OrderedDict()
        self.expected = self.arrivals = self.completions = 0
        self.failure = None
        self.source = source or module('request_log_source', 'phase7-request-source.py').RequestLogSource(context, pod, expected)
        if source is None:
            try:
                self.source.initialize()
            except Exception as error:
                self.failed(getattr(error, 'safe_reason', 'request_event_source'))

    def metrics(self):
        with self.lock:
            return dict(expected_requests=self.expected, arrivals=self.arrivals,
                        completions=self.completions, pending_requests=len(self.pending))

    def failed(self, reason):
        with self.lock:
            self.failure = self.failure or reason
            error = EvidenceFailure(self.failure, self.metrics())
            self.source.fail(self.failure, 'coverage')
            source = self.source.diagnostics()
            source.update(buffered_requests=len(self.server), request_limit=self.MAX_PENDING,
                          grace_seconds=self.GRACE_SECONDS,
                          earliest_pending_age_seconds=max((max(0, time.time()-r['started'])
                              for r in self.pending.values()), default=0))
            error.diagnostic = dict(category='contract_error', request_source=source)
        raise error from None

    def trim_recent(self, now):
        while self.recent and now-next(iter(self.recent.values())) >= self.GRACE_SECONDS:
            self.recent.popitem(last=False)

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
            self.trim_recent(now)
            if reason:
                self.failure = self.failure or reason
            elif nonce in self.pending or nonce in self.recent:
                self.failure = self.failure or 'request_event_duplicate_client'
            elif len(self.pending) >= self.MAX_PENDING:
                self.failure = self.failure or 'request_event_pending_limit'
            else:
                self.pending[nonce] = dict(started=started, client_status=status)
                self.expected += 1

    def __call__(self, final=False):
        if self.failure and not final:
            self.failed(self.failure)
        try:
            events = self.source.poll()
        except Exception as error:
            self.failed(getattr(error, 'safe_reason', 'request_event_source'))
        emitted, missing = [], False
        now = time.time()
        with self.lock:
            self.trim_recent(now)
            for event in events:
                nonce = event[0]
                if nonce in self.recent:
                    self.failure = self.failure or 'request_event_duplicate_conflict'
                    break
                if nonce not in self.server:
                    if len(self.server) >= self.MAX_PENDING:
                        self.failure = self.failure or 'request_event_pending_limit'
                        break
                    self.server[nonce] = dict(row=dict(request_id=nonce, events=[]), received=now)
                try:
                    self.reader.apply_event(self.server[nonce]['row'], event)
                except (ValueError, TypeError):
                    self.failure = self.failure or 'request_event_schema'
                    break
            for nonce, state in list(self.pending.items()):
                row = dict(self.server.get(nonce, {}).get('row', dict(request_id=nonce, events=[])))
                row.update(arrival_present='start_epoch_ms' in row, completion_present='completion' in row)
                for field, counter in (('arrival_present', 'arrivals'), ('completion_present', 'completions')):
                    if row[field] and not state.get(field):
                        setattr(self, counter, getattr(self, counter)+1)
                        state[field] = True
                complete = row['arrival_present'] and row['completion_present']
                if complete or final or now-state['started'] >= self.GRACE_SECONDS:
                    emitted.append(dict(event='request_server_evidence', epoch_seconds=now,
                        client_http_status=state['client_status'], client_request_started_at=state['started'], **row))
                    if complete:
                        if len(self.recent) >= self.MAX_RECENT:
                            self.failure = self.failure or 'request_event_pending_limit'
                        else:
                            self.recent[nonce] = now
                            self.pending.pop(nonce)
                            self.server.pop(nonce, None)
                    else:
                        missing = True
            if any(now-state['received'] >= self.GRACE_SECONDS and nonce not in self.pending
                   for nonce, state in self.server.items()):
                self.failure = self.failure or 'request_event_unregistered_expired'
        if self.sink:
            for row in emitted:
                self.sink(row)
        if missing or self.failure:
            self.failed(self.failure or 'request_event_coverage_incomplete')
        return self.metrics()

    def close(self):
        self.source.close()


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
