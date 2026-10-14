"""Bounded incremental sanitized JSONL collection. Raw chunks/tails are memory-only."""
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import subprocess
import threading
import time
import traceback

spec = importlib.util.spec_from_file_location('stream_trace_reader', Path(__file__).with_name('collect-phase7-traces.py'))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
CHUNK_BYTES = 512 * 1024
LINE_BYTES = 512 * 1024
POLL_BYTES = 1024 * 1024
FINAL_BYTES = 8 * 1024 * 1024
MAX_SPANS = 300000
MAX_REQUESTS = 100000
TRACE_NAME = re.compile(r'trace(?:-[0-9TZ.:-]+(?:-size)?)?\.jsonl(?:\.[12])?')
REASONS = frozenset({'trace_stream_inventory', 'trace_stream_identity_changed', 'trace_stream_truncated',
    'trace_stream_evicted_unread', 'trace_stream_chunk_limit', 'trace_stream_line_limit',
    'trace_stream_schema', 'trace_stream_duplicate_conflict', 'trace_stream_capacity',
    'trace_stream_budget', 'trace_stream_partial_tail', 'trace_stream_coverage',
    'trace_stream_roles', 'trace_stream_counter_reset', 'trace_stream_logging', 'trace_stream_read'})


class TraceStreamFailure(ValueError):
    def __init__(self, reason):
        self.safe_reason = reason if reason in REASONS else 'trace_stream_schema'
        super().__init__(self.safe_reason)


class PodFiles:
    """Metadata is validated before paths are interpolated; no raw commands/outputs are logged."""
    def __init__(self, context, namespace, pod):
        self.context, self.namespace, self.pod = context, namespace, pod

    def command(self, args, timeout):
        response = subprocess.run(['kubectl', '--context', self.context, '--request-timeout=3s',
            '-n', self.namespace, *args], capture_output=True, check=True, timeout=timeout)
        return response.stdout

    def inventory(self, timeout):
        deadline = time.monotonic() + timeout
        data = json.loads(self.command(['get', 'pod', self.pod, '-o', 'json'], timeout))
        uid = data.get('metadata', {}).get('uid')
        if not isinstance(uid, str) or not re.fullmatch(r'[0-9a-f-]{36}', uid):
            raise TraceStreamFailure('trace_stream_inventory')
        raw = self.command(['exec', self.pod, '-c', 'backend', '--', '/bin/sh', '-c',
            'for f in /var/lib/phase7-traces/trace*.jsonl*; do '
            '[ -f "$f" ] || continue; stat -c "%n %d:%i %s" "$f" || exit 1; done'],
            max(.01, deadline - time.monotonic()))
        if len(raw) > 4096:
            raise TraceStreamFailure('trace_stream_inventory')
        files = []
        for line in raw.decode('ascii').splitlines():
            match = re.fullmatch(r'/var/lib/phase7-traces/(trace(?:-[0-9TZ.:-]+(?:-size)?)?\.jsonl(?:\.[12])?) ([0-9]+:[0-9]+) ([0-9]+)', line)
            if not match:
                raise TraceStreamFailure('trace_stream_inventory')
            files.append(dict(name=match[1], identity=match[2], size=int(match[3])))
        if len(files) > 3 or len({f['identity'] for f in files}) != len(files):
            raise TraceStreamFailure('trace_stream_inventory')
        return uid, files

    def read(self, file, offset, count, timeout):
        # Aligned dd avoids per-byte IO and bounds stdout to count + one block.
        if (not TRACE_NAME.fullmatch(file['name'])
                or not 0 <= count <= CHUNK_BYTES or offset < 0):
            raise TraceStreamFailure('trace_stream_inventory')
        path = '/var/lib/phase7-traces/' + file['name']
        skip, trim = divmod(offset, 4096)
        blocks = math.ceil((trim + count) / 4096)
        script = (f'stat -c "%d:%i %s" "{path}" && '
                  f'dd if="{path}" bs=4096 skip={skip} count={blocks} 2>/dev/null && '
                  f'printf "\\n" && stat -c "%d:%i %s" "{path}"')
        raw = self.command(['exec', self.pod, '-c', 'backend', '--', '/bin/sh', '-c', script], timeout)
        if len(raw) > CHUNK_BYTES + 8192:
            raise TraceStreamFailure('trace_stream_chunk_limit')
        first, sep, rest = raw.partition(b'\n')
        if not sep or not rest.endswith(b'\n'):
            raise TraceStreamFailure('trace_stream_read')
        # The final stat includes a newline; peel it before separating payload.
        rest = rest.removesuffix(b'\n')
        data, sep2, last = rest.rpartition(b'\n')
        for meta in (first, last):
            match = re.fullmatch(rb'([0-9]+:[0-9]+) ([0-9]+)', meta)
            if not match or match[1].decode() != file['identity']:
                raise TraceStreamFailure('trace_stream_identity_changed')
            if int(match[2]) < offset + count:
                raise TraceStreamFailure('trace_stream_truncated')
        result = data[trim:trim + count]
        if len(result) != count:
            raise TraceStreamFailure('trace_stream_read')
        return result


class IncrementalTraces:
    def __init__(self, source, sink=None, clock=time.monotonic):
        self.source, self.sink, self.clock = source, sink, clock
        self.lock = threading.Lock()
        self.known = set()
        self.spans = {}
        self.emitted = set()
        self.cursors = {}
        self.uid = None
        self.bytes_read = self.duplicates = self.rotations = 0
        self.failure = None
        self.baseline_counters = self.previous_counters = None
        self.last_metrics = {}

    def emit(self, event, **fields):
        if self.sink:
            try:
                self.sink(dict(event=event, epoch_seconds=time.time(), **fields))
            except Exception:
                raise TraceStreamFailure('trace_stream_logging') from None

    def note(self, record):
        if record.get('event') not in ('http_trace', 'http_failure', 'http_expected') or record.get('operation') != 'enter':
            return
        trace = record.get('transport_trace')
        nonce = trace.get('request_id') if isinstance(trace, dict) else None
        if not isinstance(nonce, str) or not re.fullmatch(r'[0-9a-f]{32}', nonce) or nonce == '0' * 32:
            self.failure = self.failure or 'trace_stream_schema'
            return
        with self.lock:
            if len(self.known) >= MAX_REQUESTS and nonce not in self.known:
                self.failure = self.failure or 'trace_stream_capacity'
            else:
                self.known.add(nonce)

    def counters(self, values):
        names = ('otelcol_receiver_accepted_spans', 'otelcol_exporter_sent_spans')
        current = {n: values[n] for n in names if n in values}
        if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in current.values()):
            raise TraceStreamFailure('trace_stream_schema')
        if self.previous_counters and any(v < self.previous_counters.get(n, v) for n, v in current.items()):
            raise TraceStreamFailure('trace_stream_counter_reset')
        if self.baseline_counters is None:
            self.baseline_counters = dict(current)
        self.previous_counters = current

    def initialize(self, counters=None):
        began = self.clock()
        uid, files = self.source.inventory(4)
        self.uid = uid
        for file in files:
            size = file['size']
            tail = self.source.read(file, size - 1, 1, 4) if size else b'\n'
            self.cursors[file['identity']] = dict(offset=size, tail=b'', discard=tail != b'\n', baseline_skipped_bytes=size)
        if counters is not None:
            self.counters(counters)
        if self.clock() - began > 15:
            raise TraceStreamFailure('trace_stream_budget')

    def retention_readiness(self):
        """Reader cursors are not a durable ACK; baseline-skipped ranges need a complete reread."""
        return dict(durable_ack=False, deletion_count=0,
            baseline_skipped_bytes=sum(state.get('baseline_skipped_bytes', 0) for state in self.cursors.values()),
            pending_unknown_spans=sum(key[0] not in self.known for key in self.spans),
            partial_tail_bytes=sum(len(state['tail']) for state in self.cursors.values()))

    def feed(self, identity, chunk):
        if not isinstance(chunk, bytes) or len(chunk) > CHUNK_BYTES:
            raise TraceStreamFailure('trace_stream_chunk_limit')
        state = self.cursors[identity]
        raw = state['tail'] + chunk
        discard = state['discard']
        if discard:
            _, sep, raw = raw.partition(b'\n')
            if not sep:
                if len(raw) > LINE_BYTES: raise TraceStreamFailure('trace_stream_line_limit')
                state.update(offset=state['offset'] + len(chunk), tail=raw)
                return
            discard = False
        parts = raw.split(b'\n')
        tail = parts.pop()
        if len(tail) > LINE_BYTES or any(len(line) > LINE_BYTES for line in parts):
            raise TraceStreamFailure('trace_stream_line_limit')
        rows = []
        try:
            for line in parts:
                rows.extend(reader.read_spans([io.StringIO(line.decode('utf-8'))]))
        except (ValueError, KeyError, TypeError, UnicodeError, OverflowError):
            raise TraceStreamFailure('trace_stream_schema') from None
        staged = {}
        duplicates = 0
        for span in rows:
            key = (span['request_id'], span['span_id'])
            previous = staged.get(key, self.spans.get(key))
            if previous is not None:
                if previous != span: raise TraceStreamFailure('trace_stream_duplicate_conflict')
                duplicates += 1
            else:
                staged[key] = span
        if len(self.spans) + len(staged) > MAX_SPANS:
            raise TraceStreamFailure('trace_stream_capacity')
        self.spans.update(staged)
        self.duplicates += duplicates
        state.update(offset=state['offset'] + len(chunk), tail=tail, discard=discard)
        self.bytes_read += len(chunk)

    def flush(self):
        with self.lock:
            known = set(self.known)
        for key, span in self.spans.items():
            if key[0] in known and key not in self.emitted:
                self.emit('trace_span_evidence', **span)
                self.emitted.add(key)

    def poll(self, final=False, counters=None):
        began = self.clock()
        budget, byte_budget = (15, FINAL_BYTES) if final else (4, POLL_BYTES)
        phase = 'final' if final else 'incremental'
        read = 0
        try:
            if self.failure: raise TraceStreamFailure(self.failure)
            if self.uid is None: raise TraceStreamFailure('trace_stream_inventory')
            if counters is not None: self.counters(counters)
            uid, files = self.source.inventory(max(.05, budget - (self.clock() - began)))
            if uid != self.uid: raise TraceStreamFailure('trace_stream_identity_changed')
            active = {f['identity'] for f in files}
            for identity in list(self.cursors):
                if identity not in active:
                    state = self.cursors.pop(identity)
                    if state.get('unread', 0) or state['tail'] or state['discard']:
                        raise TraceStreamFailure('trace_stream_evicted_unread')
                    self.rotations += 1
                    self.emit('trace_stream_rotation', phase=phase, rotations=self.rotations)
            remaining = 0
            for file in files:
                state = self.cursors.setdefault(file['identity'], dict(offset=0, tail=b'', discard=False))
                if file['size'] < state['offset']: raise TraceStreamFailure('trace_stream_truncated')
                while state['offset'] < file['size'] and read < byte_budget:
                    left = budget - (self.clock() - began)
                    if left <= 0: raise TraceStreamFailure('trace_stream_budget')
                    count = min(CHUNK_BYTES, file['size'] - state['offset'], byte_budget - read)
                    chunk = self.source.read(file, state['offset'], count, left)
                    if len(chunk) != count: raise TraceStreamFailure('trace_stream_read')
                    self.feed(file['identity'], chunk)
                    read += count
                    # Flush each checked chunk, before any later chunk can fail.
                    self.flush()
                state['unread'] = file['size'] - state['offset']
                remaining += state['unread']
            self.flush()
            elapsed = self.clock() - began
            if elapsed > budget: raise TraceStreamFailure('trace_stream_budget')
            with self.lock: known = sorted(self.known)
            result = reader.report(list(self.spans.values()), known)
            known_set = set(known)
            roles = {s['role'] for s in self.spans.values() if s['request_id'] in known_set}
            role_complete = {'http.request', 'db.acquire', 'db.query', 'redis.command'} <= roles
            elapsed = self.clock() - began
            if elapsed > budget: raise TraceStreamFailure('trace_stream_budget')
            metrics = dict(bytes_read=self.bytes_read, poll_bytes=read, remaining_bytes=remaining,
                partial_tail_bytes=sum(len(s['tail']) for s in self.cursors.values()),
                spans=len(self.spans), matched_spans=len(self.emitted), duplicate_spans=self.duplicates,
                expected_requests=len(known), server_traces=result['server_traces'],
                orphan_spans=sum(r['orphan_spans'] for r in result['requests']),
                coverage_complete=result['coverage_complete'], required_roles_present=role_complete,
                elapsed_seconds=round(elapsed, 4), sdk_loss='UNKNOWN', collector_deltas={
                    n: v - self.baseline_counters[n] for n, v in (self.previous_counters or {}).items()
                    if n in (self.baseline_counters or {})})
            self.last_metrics = metrics
            self.emit('trace_stream_sample', phase=phase, **metrics)
            if self.clock() - began > budget: raise TraceStreamFailure('trace_stream_budget')
            if final:
                if remaining: raise TraceStreamFailure('trace_stream_budget')
                if any(s['tail'] or s['discard'] for s in self.cursors.values()):
                    raise TraceStreamFailure('trace_stream_partial_tail')
                if not result['coverage_complete']: raise TraceStreamFailure('trace_stream_coverage')
                if not role_complete: raise TraceStreamFailure('trace_stream_roles')
            return metrics
        except Exception as error:
            code = error.safe_reason if isinstance(error, TraceStreamFailure) else 'trace_stream_read'
            self.failure = self.failure or code
            locations = [dict(source_file='phase7-trace-stream.py', source_function=f.name, source_line=f.lineno)
                for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).name == 'phase7-trace-stream.py']
            self.flush()
            self.emit('trace_stream_failure', phase=phase, code=code, read_bytes=read,
                elapsed_seconds=round(self.clock() - began, 4),
                exception_class=type(error).__name__ if type(error).__name__ in
                    {'TraceStreamFailure', 'TimeoutExpired', 'CalledProcessError', 'ValueError', 'OSError'} else 'UNKNOWN',
                source_locations=locations)
            raise TraceStreamFailure(code) from None
