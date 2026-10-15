"""Owned request log follow. Only fixed parsed fields survive bounded RAM reads."""
import collections
import datetime
import importlib.util
import os
from pathlib import Path
import selectors
import subprocess
import threading
import time
import traceback


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


base = module('request_source_base', 'phase7-numeric-source.py')
reader = module('request_source_reader', 'collect-phase7-request-diagnostics.py')
MAX_LINE = 64 * 1024
MAX_EVENTS = 32768
MAX_RATE = 4 * 1024 * 1024
MAX_SNAPSHOT = reader.MAX_BYTES


class RequestSourceFailure(ValueError):
    def __init__(self, reason):
        super().__init__(reason)
        self.safe_reason = reason


class RequestLogSource(base.PodLogSource):
    """Reuse the numeric tap's identity/owned-close contract, never its sequence."""
    def __init__(self, context, pod, expected=None):
        super().__init__(context, 'virtual-room-dev', pod, expected=expected)
        self.ready = threading.Event()
        self.first_receipt = self.last_receipt_epoch = None
        self.stdout_bytes = self.parsed_events = self.queue_peak = 0
        self.actual = self.limit = None
        self.overlap = {}
        self.overlap_matched = set()
        self.overlap_started = None
        self.failure_locations = []

    def fail(self, code, phase='follow', actual=None, limit=None):
        locations = [dict(file=Path(f.filename).name, function=f.name, line=f.lineno)
            for f in traceback.extract_stack(limit=12)
            if (Path(f.filename).name == 'phase7-request-source.py' and f.name in
                {'reject', 'command', 'fence', 'parse', 'drain_stdout', 'drain_stderr', 'initialize', 'poll', 'check'})
            or (Path(f.filename).name == 'phase7-evidence-observer.py' and f.name in {'failed', '__call__', 'note'})]
        with self.lock:
            if self.failure is None:
                self.failure, self.failure_phase = code, phase
                self.failure_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
                self.failure_locations = locations
                self.actual, self.limit = actual, limit

    def reject(self, code, phase='follow', actual=None, limit=None):
        self.fail(code, phase, actual, limit)
        raise RequestSourceFailure(self.failure)

    def command(self, args):
        """Finite API calls also cap captured bytes; stderr never becomes text evidence."""
        phase = 'fence' if args[:1] == ['get'] else 'snapshot'
        cap = base.MAX_RAW if phase == 'fence' else MAX_SNAPSHOT
        proc = None
        try:
            proc = subprocess.Popen(self.prefix + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            data = bytearray()
            deadline = time.monotonic() + 3
            with selectors.DefaultSelector() as selected:
                selected.register(proc.stdout, selectors.EVENT_READ, 'stdout')
                selected.register(proc.stderr, selectors.EVENT_READ, 'stderr')
                while selected.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        self.reject('request_event_timeout', phase)
                    for key, _ in selected.select(min(.1, remaining)):
                        chunk = os.read(key.fileobj.fileno(), 4096)
                        if not chunk:
                            selected.unregister(key.fileobj)
                        elif key.data == 'stderr':
                            self.classify_stderr(chunk)
                            if self.stderr_bytes > base.MAX_STDERR:
                                self.reject('request_event_stderr_limit', phase, self.stderr_bytes, base.MAX_STDERR)
                        elif len(data) + len(chunk) > cap:
                            self.reject('request_event_truncation_risk', phase, len(data) + len(chunk), cap)
                        else:
                            data.extend(chunk)
            self.command_exit = proc.wait(timeout=max(.001, deadline - time.monotonic()))
            if self.command_exit:
                self.reject('request_event_command_failed', phase)
            return bytes(data)
        except RequestSourceFailure:
            raise
        except subprocess.TimeoutExpired:
            self.reject('request_event_timeout', phase)
        except OSError:
            self.reject('request_event_source', phase)
        finally:
            if proc:
                if proc.poll() is None:
                    self.owned_termination = True
                    proc.kill()
                proc.wait(timeout=3)
                if self.failure:
                    self.command_exit = proc.returncode
                proc.stdout.close()
                proc.stderr.close()

    def fence(self):
        try:
            return super().fence()
        except base.reader.NumericFailure as error:
            self.reject('request_event_identity_changed' if error.code == 'numeric_identity_changed'
                        else 'request_event_source', 'fence')

    def parse(self, raw):
        if len(raw) > MAX_LINE:
            self.reject('request_event_line_limit', actual=len(raw), limit=MAX_LINE)
        try:
            return reader.parse_line(raw.decode('utf-8'))
        except (ValueError, UnicodeError):
            self.reject('request_event_schema')

    def drain_stdout(self):
        tail = b''
        window, amount = time.monotonic(), 0
        try:
            while not self.closed:
                chunk = self.process.stdout.read1(4096)
                if not chunk:
                    if not self.closed:
                        self.reject('request_event_partial_tail' if tail else 'request_event_eof')
                    return
                now = time.time()
                with self.lock:
                    self.stdout_bytes += len(chunk)
                    self.first_receipt = self.first_receipt or now
                    self.last_receipt_epoch = now
                self.ready.set()
                if time.monotonic() - window >= 1:
                    window, amount = time.monotonic(), 0
                amount += len(chunk)
                if amount > MAX_RATE:
                    self.reject('request_event_raw_limit', actual=amount, limit=MAX_RATE)
                tail += chunk
                while b'\n' in tail:
                    line, tail = tail.split(b'\n', 1)
                    event = self.parse(line)
                    if event is not None:
                        with self.lock:
                            size = len(self.pending)
                            if size < MAX_EVENTS:
                                self.pending.append(event)
                                self.parsed_events += 1
                                self.queue_peak = max(self.queue_peak, len(self.pending))
                        if size >= MAX_EVENTS:
                            self.reject('request_event_reader_overflow', actual=size + 1, limit=MAX_EVENTS)
                if len(tail) > MAX_LINE:
                    self.reject('request_event_line_limit', actual=len(tail), limit=MAX_LINE)
        except RequestSourceFailure:
            pass
        except Exception:
            if not self.closed:
                self.fail('request_event_source')

    def drain_stderr(self):
        try:
            while True:
                chunk = self.process.stderr.read1(4096)
                if not chunk:
                    return
                self.classify_stderr(chunk)
                if self.stderr_bytes > base.MAX_STDERR:
                    self.reject('request_event_stderr_limit', actual=self.stderr_bytes, limit=base.MAX_STDERR)
        except RequestSourceFailure:
            pass
        except Exception:
            if not self.closed:
                self.fail('request_event_source')

    def initialize(self):
        began = time.monotonic()
        try:
            self.fence()
            since = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            self.process = subprocess.Popen(self.follow_command(since), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            for target in (self.drain_stdout, self.drain_stderr):
                thread = threading.Thread(target=target, daemon=True)
                thread.start()
                self.threads.append(thread)
            # Receipt proves a connected stream, not completeness before this connection.
            while not self.ready.wait(.02):
                self.check()
                if time.monotonic() - began > 4:
                    self.reject('request_event_not_ready', 'initialize')
            raw = self.command(['logs', self.pod, '-c', 'backend', '--since-time=' + since,
                                '--limit-bytes=' + str(MAX_SNAPSHOT + 1)])
            count = 0
            snapshot_rows = {}
            for line in raw.splitlines():
                event = self.parse(line)
                if event:
                    count += 1
                    if count > MAX_EVENTS:
                        self.reject('request_event_reader_overflow', 'snapshot', count, MAX_EVENTS)
                    row = snapshot_rows.setdefault(event[0], dict(request_id=event[0], events=[]))
                    try:
                        reader.apply_event(row, event)
                    except (ValueError, TypeError):
                        self.reject('request_event_schema', 'snapshot')
                    self.overlap.setdefault(event[0], collections.deque()).append(event)
            self.overlap_started = time.monotonic()
            self.fence()
            self.check()
            if time.monotonic() - began > 10:
                self.reject('request_event_collection_budget', 'initialize')
        except Exception as error:
            self.fail(error.safe_reason if isinstance(error, RequestSourceFailure) else 'request_event_source', 'initialize')
            self.close()
            raise RequestSourceFailure(self.failure) from None

    def check(self):
        if self.failure:
            raise RequestSourceFailure(self.failure)
        if self.closed:
            self.reject('request_event_source', 'poll')

    def poll(self):
        self.check()
        self.fence()
        with self.lock:
            events = list(self.pending)
            self.pending.clear()
        # Snapshot provides corroboration only. Follow alone supplies coverage; no replay/fallback.
        for event in events:
            expected = self.overlap.get(event[0])
            if expected:
                if event == expected[0]:
                    self.overlap_matched.add(event[0])
                    expected.popleft()
                    if not expected:
                        del self.overlap[event[0]]
                        self.overlap_matched.discard(event[0])
                elif event[0] in self.overlap_matched or event[1] == expected[0][1]:
                    self.reject('request_event_duplicate_conflict', 'poll')
        if self.overlap and time.monotonic() - self.overlap_started >= 40:
            self.reject('request_event_overlap_incomplete', 'poll', sum(map(len, self.overlap.values())), 0)
        self.fence()
        self.check()
        return events

    def diagnostics(self):
        with self.lock:
            return dict(component='request_source', phase=self.failure_phase or 'poll',
                failure_utc=self.failure_utc, exception_class=('EvidenceFailure' if self.failure_phase == 'coverage' else 'RequestSourceFailure'), failure_locations=list(self.failure_locations), process_exit_code=self.command_exit if self.command_exit not in (None, 0)
                    else (self.process.poll() if self.process else None),
                owned_termination=self.owned_termination, stderr_bytes=self.stderr_bytes,
                stderr_classes=sorted(self.stderr_classes) or (['unclassified'] if self.stderr_bytes else []),
                first_log_epoch_seconds=self.first_receipt, last_log_epoch_seconds=self.last_receipt_epoch,
                stdout_bytes=self.stdout_bytes, parsed_events=self.parsed_events,
                queued_events=len(self.pending), queue_peak=self.queue_peak,
                actual=self.actual, limit=self.limit,
                line_limit_bytes=MAX_LINE, rate_limit_bytes_per_second=MAX_RATE,
                queue_limit_events=MAX_EVENTS, snapshot_limit_bytes=MAX_SNAPSHOT,
                stderr_limit_bytes=base.MAX_STDERR, follow_request_timeout_seconds=0,
                finite_request_timeout_seconds=3, initialize_budget_seconds=10)

    def close(self):
        super().close()
        with self.lock:
            self.pending.clear()
            self.overlap.clear()
            self.overlap_matched.clear()
