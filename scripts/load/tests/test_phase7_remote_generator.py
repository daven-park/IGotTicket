import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from test_phase7_runner import MockQueue, observation

SOURCE = Path(__file__).parents[1] / 'phase7-remote-generator.py'
SPEC = importlib.util.spec_from_file_location('remote', SOURCE)
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


class RemoteTests(unittest.TestCase):
    def test_real_bridge_preserves_bounded_policy_and_all_request_nonces(self):
        launch = subprocess.Popen
        code = (f"import importlib.util,json; s=importlib.util.spec_from_file_location('w',{str(SOURCE)!r}); "
                "w=importlib.util.module_from_spec(s); s.loader.exec_module(w); "
                "print(json.dumps(dict(kind='hello',sha256=w.source_hashes())),flush=True); "
                "R=w.r.Runner; w.r.Runner=lambda *a,**k:R(*a,**k,warmup=.05,duration=.2,recovery=.5,poll=.01,monitor_interval=.01,observation_interval=.02,cleanup_rps=2000,cleanup_backoff=.001,cleanup_max_backoff=.004); "
                "w.g.generator=lambda:dict(generator_cpu_ratio=0,generator_memory_bytes=100,generator_saturated=0); "
                "M=w.module; B=M('b','phase7-burst-observer.py'); B.LinuxProcess=lambda:lambda:dict(threads=5,open_fds=8); "
                "w.module=lambda name,file:B if file=='phase7-burst-observer.py' else M(name,file); w.worker()")
        class Observer:
            recovery_started = None
            timings = {}
            def __init__(self):
                self.enters = []
            def note_event(self, record):
                if record.get('operation') == 'enter':
                    self.enters.append(record['transport_trace'])
            def __call__(self):
                return observation()
        observer, events = Observer(), []
        with MockQueue() as mock, patch.object(p.subprocess, 'Popen',
                side_effect=lambda args, **kwargs: launch([sys.executable, '-c', code], **kwargs)):
            transport = p.r.Transport(f'http://127.0.0.1:{mock.server.server_port}',
                                      trace_sampling=dict(p.r.BOUNDED_TRACE_POLICY))
            summary = p.RemoteRunner(['private-token'], transport, observer, 1, 120, events.append).run()
            self.assertFalse(mock.sessions)
        self.assertTrue(summary['stage_passed'], summary['stop_reason'])
        self.assertEqual(summary['trace_sampling']['mode'], 'bounded')
        self.assertEqual(summary['trace_sampling']['sampled_enters'], 1)
        self.assertGreater(len(observer.enters), 1)
        self.assertEqual(sum(row['trace_sampled'] for row in observer.enters), 1)
        self.assertEqual(len({row['request_id'] for row in observer.enters}), len(observer.enters))
        self.assertNotIn('private-token', json.dumps([summary, events]))

    def test_real_bridge_preserves_new_numeric_evidence_and_specific_stop_code(self):
        launch = subprocess.Popen
        code = (f"import importlib.util,json; s=importlib.util.spec_from_file_location('w',{str(SOURCE)!r}); "
                "w=importlib.util.module_from_spec(s); s.loader.exec_module(w); "
                "print(json.dumps(dict(kind='hello',sha256=w.source_hashes())),flush=True); "
                "R=w.r.Runner; w.r.Runner=lambda *a,**k:R(*a,**k,warmup=.05,duration=.2,recovery=.3,poll=.01,monitor_interval=.01,observation_interval=.02,cleanup_rps=2000,cleanup_backoff=.001,cleanup_max_backoff=.004); "
                "w.g.generator=lambda:dict(generator_cpu_ratio=0,generator_memory_bytes=100,generator_saturated=0); "
                "M=w.module; B=M('b','phase7-burst-observer.py'); B.LinuxProcess=lambda:lambda:dict(threads=5,open_fds=8); "
                "w.module=lambda name,file:B if file=='phase7-burst-observer.py' else M(name,file); w.worker()")
        for fail in (False, True):
            class Observer:
                recovery_started = None
                timings = {'requests': .001, 'redis_stats': .002}
                failed = False
                seen = []
                def note_event(self, record):
                    if record.get('operation') == 'enter':
                        self.seen.append(record['transport_trace']['request_id'])
                def __call__(self):
                    counts = dict(expected_requests=len(self.seen), arrivals=len(self.seen), completions=len(self.seen), pending_requests=0)
                    if fail and self.seen and not self.failed:
                        self.failed = True
                        error = p.g.ObservationFailure('observer_redis_stats_redis_stats_reset')
                        error.evidence_metrics = dict(counts, unsafe='PRIVATE-SENTINEL')
                        raise error
                    server = dict(uptime_in_seconds=100, connected_clients=2, blocked_clients=0,
                                  total_commands_processed=50, used_cpu_sys=.1, used_cpu_user=.2,
                                  commands={'get': dict(calls=10, usec=20)}, latency_percentiles_usec={}, unsafe='PRIVATE-SENTINEL')
                    return dict(observation(), request_evidence=counts,
                                redis_stats=dict(observed_at=time.time(), collection_seconds=.001, server=server, interval=None))
            observer, events = Observer(), []
            with self.subTest(fail=fail), MockQueue() as mock, patch.object(p.subprocess, 'Popen',
                    side_effect=lambda args, **kwargs: launch([sys.executable, '-c', code], **kwargs)):
                runner = p.RemoteRunner(['private-token'], p.r.Transport(f'http://127.0.0.1:{mock.server.server_port}'), observer, 1, 120, events.append)
                summary = runner.run()
                self.assertFalse(mock.sessions)
                self.assertTrue(summary['recovery_passed'])
                self.assertTrue(observer.seen)
                self.assertIn('redis_stats', summary['observations'][0])
                self.assertIn('request_evidence', summary['observations'][0])
                self.assertEqual(summary['stage_passed'], not fail)
                if fail:
                    self.assertEqual(summary['stop_reason'], 'observation_failed')
                    self.assertIn('observer_redis_stats_redis_stats_reset', summary['observation_failure_counts'])
                self.assertNotIn('PRIVATE-SENTINEL', json.dumps([summary, events]))
                self.assertNotIn('private-token', json.dumps([summary, events]))

    def test_tracing_failure_keeps_exact_reason_and_numeric_evidence(self):
        error = ValueError('observer_tracing_collector_export_failed')
        error.tracing_metrics = {'otelcol_exporter_send_failed_spans': 2, 'unsafe': 'PRIVATE-SENTINEL'}
        result = p.safe_error(error)
        self.assertEqual(result['code'], 'observer_tracing_collector_export_failed')
        self.assertEqual(result['tracing_metrics'], {'otelcol_exporter_send_failed_spans': 2})
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(result))

    def test_real_process_bridge_lifecycle_cleanup_and_remote_metrics(self):
        launch = subprocess.Popen
        code = (f"import importlib.util; s=importlib.util.spec_from_file_location('w',{str(SOURCE)!r}); "
                "w=importlib.util.module_from_spec(s); s.loader.exec_module(w); import json; "
                "print(json.dumps(dict(kind='hello',sha256=w.source_hashes())),flush=True); "
                "R=w.r.Runner; w.r.Runner=lambda *a,**k:R(*a,**k,warmup=.08,duration=.25,recovery=.3,poll=.01,monitor_interval=.01,observation_interval=.02,cleanup_rps=2000,cleanup_backoff=.001,cleanup_max_backoff=.004); "
                "w.g.generator=lambda:dict(generator_cpu_ratio=.123,generator_memory_bytes=456,generator_saturated=0); "
                "M=w.module; w.module=lambda name,file:M(name,file); "
                "B=M('b','phase7-burst-observer.py'); B.LinuxProcess=lambda:lambda:dict(threads=5,open_fds=8); "
                "w.module=lambda name,file:B if file=='phase7-burst-observer.py' else M(name,file); w.worker()")
        class Observer:
            recovery_started = None
            timings = {}
            def __call__(self):
                return observation()
        events = []
        with MockQueue() as mock, patch.object(p.subprocess, 'Popen',
                side_effect=lambda args, **kwargs: launch([sys.executable, '-c', code], **kwargs)):
            runner = p.RemoteRunner([f'private-token-{i}' for i in range(5)],
                p.r.Transport(f'http://127.0.0.1:{mock.server.server_port}'), Observer(), 1, 120, events.append)
            summary = runner.run()
            self.assertTrue(summary['stage_passed'], summary['stop_reason'])
            self.assertFalse(mock.sessions)
            self.assertGreater(summary['counts']['measurement_completed'], 5)
            self.assertEqual(summary['observations'][0]['generator_cpu_ratio'], .123)
            budget = next(e for e in events if e['event'] == 'generator_fd_budget')
            self.assertGreaterEqual(budget['effective_soft'], 1024)
            self.assertNotIn('private-token', json.dumps([summary, events]))

    def test_observation_error_is_allowlisted(self):
        value = p.safe_error(ValueError('sensitive raw error'))
        self.assertEqual(value['code'], 'observer_generator_contract_failed')
        self.assertNotIn('sensitive', json.dumps(value))

    def test_ssh_failure_records_exit_and_fixed_category_without_raw_stderr(self):
        launch = subprocess.Popen
        code = "import sys; sys.stderr.write('Permission denied; sensitive-context'); sys.exit(254)"
        events = []
        with patch.object(p.subprocess, 'Popen',
                side_effect=lambda args, **kwargs: launch([sys.executable, '-c', code], **kwargs)):
            runner = p.RemoteRunner(['private-token'], p.r.Transport('http://127.0.0.1'),
                None, 1, 120, events.append)
            with self.assertRaises(subprocess.CalledProcessError):
                runner.run()
        self.assertEqual(events[0]['diagnostic']['returncode'], 254)
        self.assertIn('permission_denied', events[0]['diagnostic']['stderr_indicators'])
        self.assertNotIn('sensitive-context', json.dumps(events))
        self.assertNotIn('private-token', json.dumps(events))

    def test_source_mismatch_rejects_before_transmitting_credentials(self):
        launch = subprocess.Popen
        code = "import sys,json; print(json.dumps(dict(kind='hello',sha256={})),flush=True); data=sys.stdin.read(); sys.exit(1 if data else 0)"
        events = []
        processes = []
        def child(args, **kwargs):
            value = launch([sys.executable, '-c', code], **kwargs)
            processes.append(value)
            return value
        with patch.object(p.subprocess, 'Popen',
                side_effect=child):
            runner = p.RemoteRunner(['private-token'], p.r.Transport('http://127.0.0.1'),
                None, 1, 120, events.append)
            with self.assertRaises(ValueError):
                runner.run()
        self.assertEqual(events[0]['event'], 'remote_source_gate_failed')
        self.assertEqual(processes[0].returncode, 0)
        self.assertNotIn('private-token', json.dumps(events))

    def test_insufficient_fd_hard_limit_stops_before_queue_load(self):
        launch = subprocess.Popen
        code = (f"import importlib.util,json,resource; s=importlib.util.spec_from_file_location('w',{str(SOURCE)!r}); "
                "w=importlib.util.module_from_spec(s); s.loader.exec_module(w); "
                "print(json.dumps(dict(kind='hello',sha256=w.source_hashes())),flush=True); "
                "resource.getrlimit=lambda _: (512,512); "
                "\ntry: w.worker()\nexcept Exception: raise SystemExit(2)")
        events = []
        with patch.object(p.subprocess, 'Popen',
                side_effect=lambda args, **kwargs: launch([sys.executable, '-c', code], **kwargs)):
            runner = p.RemoteRunner(['private-token'], p.r.Transport('http://127.0.0.1'),
                None, 1, 120, events.append)
            with self.assertRaises(subprocess.CalledProcessError):
                runner.run()
        failure = next(e for e in events if e['event'] == 'generator_fd_gate_failed')
        self.assertEqual(failure['hard'], 512)
        self.assertGreater(failure['required'], failure['hard'])
        self.assertNotIn('private-token', json.dumps(events))
