#!/usr/bin/env python3
"""SSH stdin/stdout bridge: credentials in memory, GKE observation stays local.

Only the dedicated existing load VM is supported. No IAM or cluster changes.
The remote process owns lifecycle/cleanup and measures its own resource usage.
"""
# Acquire/validate the bootstrap's inherited lease before importing the source set.
# Direct CLI workers cannot bypass the locked hello/hash gate.
if __name__ == '__main__':
    import os
    import sys
    import fcntl
    from pathlib import Path
    try:
        if sys.argv[1:] != ['--worker']:
            raise ValueError('worker_mode')
        _lease_fd = int(os.environ.pop('PHASE7_RUNNER_LOCK_FD'))
        _base = Path(__file__).absolute().parent
        _lock = _base.parent / ('.' + _base.name + '.deploy.lock')
        _actual, _expected = os.fstat(_lease_fd), _lock.lstat()
        if ((_actual.st_dev, _actual.st_ino) != (_expected.st_dev, _expected.st_ino)
                or _actual.st_uid != os.getuid() or _actual.st_mode & 0o077):
            raise ValueError('worker_lock')
        fcntl.flock(_lease_fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        os.set_inheritable(_lease_fd, False)
    except Exception:
        raise SystemExit(2)

import collections
import importlib.util
import json
from pathlib import Path
import re
import signal
import shlex
import subprocess
import sys
import threading
import time


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


r = module('remote_queue', 'run-phase7-queue.py')
g = module('remote_observation', 'phase7-gke-observer.py')
REMOTE_DIRECTORY = 'phase7-capacity-runner'
SOURCES = ('phase7-remote-generator.py', 'run-phase7-queue.py', 'phase7-gke-observer.py',
           'prepare-phase7-environment.py', 'phase7-diagnostics.py', 'phase7-burst-observer.py',
           'phase7-evidence-observer.py', 'phase7-request-source.py', 'collect-phase7-request-diagnostics.py', 'collect-phase7-redis-stats.py', 'phase7-tracing-observer.py', 'phase7-trace-stream.py', 'collect-phase7-traces.py', 'collect-phase7-numeric.py',
           'phase7-numeric-observer.py', 'phase7-numeric-source.py', 'phase7-numeric-contract.py', 'phase7-trace-retention.py')


def source_hashes():
    import hashlib
    return {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in SOURCES}


def bootstrap_code(directory=REMOTE_DIRECTORY):
    # This lease lives outside the swapped directory and survives exec. A blocked
    # deployment/start exits before hello, and therefore before any JWT stdin.
    return f"""import pathlib,hashlib,json,os,fcntl,stat,datetime
try:
    base=pathlib.Path({str(directory)!r}).absolute()
    names={SOURCES!r}
    lock=base.parent/('.'+base.name+'.deploy.lock')
    fd=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    s=os.fstat(fd)
    if not (stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_nlink==1 and not s.st_mode&0o077):
        raise ValueError('runner_lock_ownership')
    fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
    os.set_inheritable(fd,True)
    os.environ['PHASE7_RUNNER_LOCK_FD']=str(fd)
    print(json.dumps({{'kind':'hello','sha256':{{n:hashlib.sha256((base/n).read_bytes()).hexdigest() for n in names}}}}),flush=True)
    os.execvp('python3',['python3',str(base/'phase7-remote-generator.py'),'--worker'])
except Exception as error:
    code='runner_busy' if isinstance(error,BlockingIOError) else 'runner_lock_ownership' if type(error) is ValueError and str(error)=='runner_lock_ownership' else 'runner_bootstrap_failed'
    print(json.dumps({{'kind':'bootstrap_failed','code':code,'class':type(error).__name__,'errno':getattr(error,'errno',None),'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat()}}),flush=True)
    raise SystemExit(2)
"""



def safe_error(error):
    code = str(error)
    code = r.diagnostics.safe_observer_code(code) or 'observer_generator_contract_failed'
    return {'code': code, 'tracing_metrics': r.diagnostics.safe_tracing_metrics(getattr(error, 'tracing_metrics', None)), 'diagnostic': r.diagnostics.safe_diagnostic(
        getattr(error, 'diagnostic', r.diagnostics.exception_diagnostic(error))),
        'request_evidence': r.diagnostics.safe_request_metrics(getattr(error, 'evidence_metrics', None))}


class RemoteRunner:
    """Session-compatible proxy; raw SSH output and stderr are never published."""
    def __init__(self, tokens, transport, observer, concert_id, max_wait, event_sink):
        self.tokens, self.transport, self.observer = tokens, transport, observer
        self.concert_id, self.max_wait, self.event_sink = concert_id, max_wait, event_sink
        self.lock = threading.Lock()
        self.counts = collections.Counter()
        self.window_samples = []
        self.reason = None
        self.started = time.monotonic()

    def abort(self, reason):
        self.reason = self.reason or reason

    def run(self):
        bootstrap = bootstrap_code()
        args = ['gcloud', '--project', 'virtual-room-504602', 'compute', 'ssh',
                'ticketing-k6-load', '--zone=asia-northeast3-a', '--tunnel-through-iap',
                '--ssh-flag=-o ConnectTimeout=15', '--command',
                'python3 -c ' + shlex.quote(bootstrap)]
        process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, errors='replace')
        stderr_tail = bytearray()
        stderr_bytes = [0]
        def drain_stderr():
            for chunk in iter(lambda: process.stderr.read(1024), ''):
                raw = chunk.encode()
                stderr_bytes[0] += len(raw)
                stderr_tail.extend(raw)
                del stderr_tail[:-65536]
        stderr_thread = threading.Thread(target=drain_stderr, daemon=True)
        stderr_thread.start()
        summary = None
        def decode(line):
            try:
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError('Invalid envelope')
                return value
            except (ValueError, TypeError):
                self.event_sink(dict(epoch_seconds=time.time(), phase='execution',
                    event='remote_protocol_failed', code='invalid_json_or_envelope'))
                raise ValueError('Remote protocol failed') from None
        def failed_transport(status):
            stderr_thread.join(timeout=2)
            error = (subprocess.CalledProcessError(status, 'remote-generator', stderr=bytes(stderr_tail))
                     if status else ValueError('Remote summary missing'))
            self.event_sink(dict(epoch_seconds=time.time(), phase='execution',
                event='remote_transport_failed', diagnostic=r.diagnostics.exception_diagnostic(error),
                stderr_total_bytes=stderr_bytes[0], stderr_capture_truncated=stderr_bytes[0] > len(stderr_tail)))
            return error
        try:
            hello = process.stdout.readline()
            if not hello:
                raise failed_transport(process.wait(timeout=15))
            hello = decode(hello)
            if hello.get('kind') == 'bootstrap_failed':
                code = hello.get('code')
                if code not in ('runner_busy', 'runner_lock_ownership', 'runner_bootstrap_failed'):
                    code = 'runner_bootstrap_failed'
                self.event_sink(dict(epoch_seconds=time.time(), phase='preparation',
                    event='remote_source_gate_failed', code=code))
                raise ValueError('Remote bootstrap gate failed')
            expected = source_hashes()
            if hello.get('kind') != 'hello' or hello.get('sha256') != expected:
                self.event_sink(dict(epoch_seconds=time.time(), phase='preparation',
                    event='remote_source_gate_failed', code='source_hash_mismatch'))
                raise ValueError('Remote source gate failed')
            self.event_sink(dict(epoch_seconds=time.time(), phase='preparation',
                event='remote_source_verified', sha256=expected))
            # Never put tokens in command arguments, environment, files, or logs.
            process.stdin.write(json.dumps(dict(tokens=self.tokens, base_url=self.transport.base_url,
                concert_id=self.concert_id, max_wait=self.max_wait,
                trace_sampling=self.transport.trace_sampling.policy)) + '\n')
            process.stdin.flush()
            for line in process.stdout:
                message = decode(line)
                kind = message['kind']
                if kind == 'observe':
                    self.observer.recovery_started = message['recovery_started']
                    try:
                        sample = self.observer()
                        sample.update(message['generator'])
                        reply = {'sample': sample, 'abort': self.reason}
                    except Exception as error:
                        reply = {'error': safe_error(error), 'timings': self.observer.timings,
                                 'abort': self.reason}
                    process.stdin.write(json.dumps(reply) + '\n')
                    process.stdin.flush()
                elif kind == 'event':
                    record = message['record']
                    if hasattr(self.observer, 'note_event'):
                        self.observer.note_event(record)
                    self.event_sink(record)
                    if record['event'] == 'stop_requested':
                        self.reason = record['reason']
                elif kind == 'progress':
                    with self.lock:
                        self.counts = collections.Counter(message['counts'])
                        self.window_samples = message['windows']
                elif kind == 'summary':
                    summary = message['value']
                else:
                    raise ValueError('Invalid remote protocol')
            status = process.wait(timeout=15)
            if status or summary is None:
                raise failed_transport(status)
            return summary
        finally:
            process.stdin.close()
            process.stdout.close()
            if process.poll() is None:
                process.wait(timeout=675)  # Remote EOF triggers cleanup, not abrupt kill.
            stderr_thread.join(timeout=2)
            process.stderr.close()
            stderr_tail.clear()


def worker():
    configuration = json.loads(sys.stdin.readline())
    output_lock = threading.Lock()
    def send(value):
        with output_lock:
            print(json.dumps(value, allow_nan=False), flush=True)
    # Process-local descriptor budget: no host/VM sizing or persistent OS change.
    import resource
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    required = max(1024, 2 * len(configuration['tokens']) + 64)
    if hard != resource.RLIM_INFINITY and hard < required:
        send(dict(kind='event', record=dict(epoch_seconds=time.time(), phase='preparation',
            event='generator_fd_gate_failed', required=required, soft=soft, hard=hard)))
        raise ValueError('Generator descriptor hard limit insufficient')
    if soft < required:
        resource.setrlimit(resource.RLIMIT_NOFILE, (required, hard))
    send(dict(kind='event', record=dict(epoch_seconds=time.time(), phase='preparation',
        event='generator_fd_budget', previous_soft=soft, effective_soft=max(soft, required), hard=hard)))
    class Observer:
        recovery_started = None
        recovery_policy_version = g.GkeObserver.recovery_policy_version
        uses_runner_error_window = True
        timings = {}
        def __call__(self):
            send(dict(kind='observe', recovery_started=self.recovery_started, generator=g.generator()))
            line = sys.stdin.readline()
            if not line:
                stage.abort('interrupted')
                raise ValueError('Remote observation channel closed')
            value = json.loads(line)
            if value.get('abort'):
                stage.abort(value['abort'])
            if 'error' in value:
                self.timings = value['timings']
                error = g.ObservationFailure(value['error']['code'])
                error.diagnostic = value['error']['diagnostic']
                error.tracing_metrics = r.diagnostics.safe_tracing_metrics(value['error'].get('tracing_metrics'))
                error.evidence_metrics = r.diagnostics.safe_request_metrics(value['error'].get('request_evidence'))
                raise error
            return value['sample']
    stage = r.Runner(configuration['tokens'], r.Transport(configuration['base_url'],
        trace_sampling=configuration.get('trace_sampling')), Observer(),
        concert_id=configuration['concert_id'], max_wait=configuration['max_wait'],
        event_sink=lambda record: send(dict(kind='event', record=record)))
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stage.abort('interrupted'))
    done = threading.Event()
    def progress():
        while not done.wait(5):
            with stage.lock:
                send(dict(kind='progress', counts=dict(stage.counts), windows=stage.window_samples[-1:]))
    thread = threading.Thread(target=progress, daemon=True)
    thread.start()
    burst = module('remote_burst', 'phase7-burst-observer.py')
    sampler = burst.Sampler(burst.LinuxProcess(), stage.event, stage.abort, 'generator_burst_sample')
    try:
        sampler.start()
        send(dict(kind='summary', value=stage.run()))
    finally:
        sampler.close()
        done.set()
        thread.join(timeout=1)
        configuration['tokens'].clear()


if __name__ == '__main__':
    try:
        if sys.argv[1:] != ['--worker']:
            raise ValueError('Worker mode required')
        worker()
    except Exception:
        # Parent detects nonzero exit; never emit traceback or token-bearing input.
        raise SystemExit(2)
