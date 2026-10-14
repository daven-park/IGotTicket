#!/usr/bin/env python3
"""Numeric allowlist burst evidence; no metric labels, URLs, tokens or raw logs."""
import math
import importlib.util
import traceback
import os
import socket
from pathlib import Path
import threading
import time

spec = importlib.util.spec_from_file_location('burst_diagnostics', Path(__file__).with_name('phase7-diagnostics.py'))
diagnostics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostics)

SERVER_METRICS = frozenset({
    'jvm_gc_pause_seconds_count', 'jvm_gc_pause_seconds_sum', 'jvm_gc_pause_seconds_max',
    'jvm_gc_overhead', 'jvm_memory_used_bytes', 'jvm_memory_committed_bytes',
    'jvm_threads_live_threads', 'jvm_threads_peak_threads',
    'process_cpu_usage', 'process_files_open_files',
    'hikaricp_connections_active', 'hikaricp_connections_pending',
    'hikaricp_connections_timeout_total',
    'http_server_requests_active_seconds_count', 'http_server_requests_seconds_count',
    'http_server_requests_seconds_sum', 'http_server_requests_seconds_max',
    'lettuce_active_seconds_count', 'lettuce_seconds_count', 'lettuce_seconds_sum',
    'lettuce_seconds_max', 'tomcat_threads_busy_threads', 'tomcat_threads_current_threads',
})
REQUIRED = frozenset({'jvm_gc_pause_seconds_count', 'jvm_threads_live_threads',
                      'hikaricp_connections_pending', 'lettuce_seconds_count'})


def server_values(rows):
    values = {}
    for name, _labels, value in rows:
        if name not in SERVER_METRICS:
            continue
        if not math.isfinite(value) or value < 0:
            raise ValueError('Invalid burst metric')
        # Labels may include paths/keys: never retain them. Max gauges stay max.
        values[name] = max(values.get(name, 0), value) if name.endswith('_max') else values.get(name, 0) + value
    if not REQUIRED <= values.keys():
        raise ValueError('Required burst metrics unavailable')
    return values


class LinuxProcess:
    def __init__(self, root=Path('/proc'), pid=None):
        self.root = Path(root)
        self.pid = pid or os.getpid()
        self.previous = None

    def __call__(self):
        base = self.root / str(self.pid)
        fields = (base / 'stat').read_text().rsplit(')', 1)[1].split()
        ticks = int(fields[11]) + int(fields[12])
        status = (base / 'status').read_text().splitlines()
        selected = {}
        for line in status:
            key, _, value = line.partition(':')
            if key in ('Threads', 'VmRSS', 'voluntary_ctxt_switches', 'nonvoluntary_ctxt_switches'):
                selected[key] = int(value.split()[0])
        now = time.monotonic()
        elapsed = now - self.previous[0] if self.previous else 0
        cpu = (ticks - self.previous[1]) / os.sysconf('SC_CLK_TCK') / elapsed / (os.cpu_count() or 1) if elapsed else None
        self.previous = (now, ticks)
        snmp = (self.root / 'net/snmp').read_text().splitlines()
        tcp = {}
        for index in range(len(snmp) - 1):
            if snmp[index].startswith('Tcp:') and snmp[index + 1].startswith('Tcp:'):
                tcp = dict(zip(snmp[index].split()[1:], map(int, snmp[index + 1].split()[1:])))
                break
        target = socket.inet_aton('136.69.111.25')[::-1].hex().upper() + ':0050'
        states = {}
        for line in (self.root / 'net/tcp').read_text().splitlines()[1:]:
            columns = line.split()
            if columns[2] == target:
                state = columns[3]
                states[state] = states.get(state, 0) + 1
        return {'target_tcp_syn_sent': states.get('02', 0),
                'target_tcp_established': states.get('01', 0),
                'target_tcp_time_wait': states.get('06', 0),
                'cpu_interval_ratio': cpu, 'interval_seconds': elapsed,
                'rss_bytes': selected['VmRSS'] * 1024, 'threads': selected['Threads'],
                'open_fds': len(list((base / 'fd').iterdir())),
                'voluntary_context_switches': selected['voluntary_ctxt_switches'],
                'involuntary_context_switches': selected['nonvoluntary_ctxt_switches'],
                'host_tcp_retrans_segs': tcp.get('RetransSegs'),
                'host_tcp_current_established': tcp.get('CurrEstab')}


class Sampler:
    def __init__(self, collect, emit, abort, event, interval=1):
        self.collect, self.emit, self.abort = collect, emit, abort
        self.event, self.interval = event, interval
        self.done = threading.Event()
        self.thread = None

    def sample(self):
        began = time.monotonic()
        try:
            value = self.collect()
            self.emit(self.event, sample=value, collection_seconds=round(time.monotonic() - began, 4))
            return True
        except Exception as error:
            self.abort('observation_failed')
            locations = [dict(file=Path(frame.filename).name, function=frame.name, line=frame.lineno)
                for frame in traceback.extract_tb(error.__traceback__)
                if Path(frame.filename).resolve().parent == Path(__file__).resolve().parent
                and Path(frame.filename).name in {'phase7-burst-observer.py', 'run-phase7-session.py',
                    'prepare-phase7-environment.py', 'phase7-gke-observer.py'}]
            try:
                self.emit('burst_observation_failed', component=self.event,
                    diagnostic=diagnostics.safe_diagnostic(diagnostics.exception_diagnostic(error)),
                    exception_class=type(error).__name__ if type(error) in
                        (ValueError, KeyError, TypeError, AttributeError, RuntimeError, TimeoutError, OSError) else 'OTHER',
                    source_locations=locations)
            except Exception:
                self.abort('diagnostic_logging_failed')
            return False

    def start(self):
        # Initial probe must succeed before the load starts.
        if not self.sample():
            raise ValueError('Burst observation preparation failed')
        def loop():
            while not self.done.wait(self.interval):
                if not self.sample():
                    return
        self.thread = threading.Thread(target=loop, daemon=True)
        self.thread.start()

    def close(self):
        self.done.set()
        if self.thread:
            self.thread.join(timeout=12)
            if self.thread.is_alive():
                raise ValueError('Burst observation did not close')
