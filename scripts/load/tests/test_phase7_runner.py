import base64
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SPEC = importlib.util.spec_from_file_location('phase7', Path(__file__).parents[1] / 'run-phase7-queue.py')
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


def observation():
    return dict(observed_at=time.time(), pod_uid='mock-pod', restarts=0, oom_events=0,
                residual_sessions=0, error_rate=0, ready=True, health_up=True,
                integrity_ok=True, metrics_recovered=True, **dict.fromkeys(p.METRICS, 0))


class MockQueue:
    def __init__(self, fail_status=False, lost_enter=False, fail_cleanup=False):
        self.sessions = {}
        self.entered = 0
        self.transport_headers = []
        self.fail_status = fail_status
        self.lost_enter = lost_enter
        self.fail_cleanup = fail_cleanup
        self.lock = threading.Lock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def reply(self, status, data=None):
                raw = json.dumps({'data': data or {}}).encode()
                self.send_response(status)
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                if status != 204:
                    self.wfile.write(raw)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                account = self.headers['Authorization']
                owner.transport_headers.append((self.path, self.headers.get('traceparent')))
                with owner.lock:
                    if p.urllib.parse.urlsplit(self.path).path == '/api/queue/enter':
                        session = owner.sessions.setdefault(account, str(p.uuid.uuid4()))
                        owner.entered += 1
                        if owner.lost_enter:
                            owner.lost_enter = False
                            self.reply(503)
                        else:
                            self.reply(201, {'uuid': session})
                    elif self.path == '/api/queue/exit':
                        if not owner.fail_cleanup:
                            owner.sessions.pop(account, None)
                        self.reply(204)
                    else:
                        self.reply(400)

            def do_GET(self):
                session = self.path.split('/')[-2]
                with owner.lock:
                    if session not in owner.sessions.values():
                        self.reply(404)
                    elif owner.fail_status:
                        self.reply(200, {'status': 'EXPIRED'})
                    else:
                        self.reply(200, {'status': 'READY'})

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def runner(self, observer=observation):
        return p.Runner([f'mock-{i}' for i in range(5)],
                        p.Transport(f'http://127.0.0.1:{self.server.server_port}', timeout=.1),
                        observer, warmup=.08, duration=.25, recovery=.15, poll=.01,
                        monitor_interval=.01, observation_interval=.02, max_wait=.1,
                        cleanup_rps=2000, cleanup_backoff=.001, cleanup_max_backoff=.004)


class RunnerTests(unittest.TestCase):
    def test_tracing_failure_keeps_exact_code_and_only_numeric_evidence(self):
        error = ValueError('observer_tracing_collector_export_failed')
        error.tracing_metrics = {'otelcol_exporter_send_failed_spans': 3, 'unsafe': 'PRIVATE-SENTINEL'}
        def failed():
            raise error
        runner = p.Runner(['mock'], p.Transport('http://127.0.0.1:1'), failed)
        self.assertIsNone(runner.observe())
        event = next(row for row in runner.events if row['event'] == 'observation_failure')
        self.assertEqual(event['code'], 'observer_tracing_collector_export_failed')
        self.assertEqual(event['tracing_metrics'], {'otelcol_exporter_send_failed_spans': 3})
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(runner.events))

    def test_enter_traceparent_matches_nonce_and_exit_has_none(self):
        with MockQueue() as mock:
            transport = p.Transport(f'http://127.0.0.1:{mock.server.server_port}')
            transport.request('POST', '/api/queue/enter', 'mock', {})
            transport.request('POST', '/api/queue/exit', 'mock', {})
            enter_path, traceparent = mock.transport_headers[0]
            nonce = p.urllib.parse.parse_qs(p.urllib.parse.urlsplit(enter_path).query)['phase7Request'][0]
            self.assertEqual(traceparent.split('-')[1], nonce)
            self.assertEqual(traceparent.split('-')[3], '01')
            self.assertIsNone(mock.transport_headers[1][1])

    def test_connect_timeout_trace_has_no_credentials(self):
        transport = p.Transport('http://127.0.0.1:1', timeout=.02)
        with patch.object(p.http.client.socket, 'create_connection', side_effect=TimeoutError()):
            status, _, _ = transport.request('POST', '/api/queue/enter', 'sensitive-token', {})
        self.assertEqual(status, 0)
        self.assertEqual(transport.local.trace['phase'], 'connect')
        self.assertIn('connect_ms', transport.local.trace)
        self.assertNotIn('sensitive-token', json.dumps(transport.local.trace))

    def test_response_header_timeout_distinguished_from_connect(self):
        class Slow(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_GET(self):
                time.sleep(.06)
                self.close_connection = True
        server = ThreadingHTTPServer(('127.0.0.1', 0), Slow)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            transport = p.Transport(f'http://127.0.0.1:{server.server_port}', timeout=.02)
            status, _, _ = transport.request('GET', '/safe', 'sensitive-token')
            self.assertEqual(status, 0)
            self.assertEqual(transport.local.trace['phase'], 'response_headers')
            self.assertIn('connect_ms', transport.local.trace)
            self.assertIn('response_headers_ms', transport.local.trace)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_generator_thread_start_failure_preserves_summary_and_recovery(self):
        def pool_factory(*args, **kwargs):
            pool = ThreadPoolExecutor(*args, **kwargs)
            original = pool.submit
            submitted = [0]
            def submit(*a, **k):
                submitted[0] += 1
                if submitted[0] == 2:
                    raise RuntimeError("can't start new thread")
                return original(*a, **k)
            pool.submit = submit
            return pool
        with patch.object(p, 'ThreadPoolExecutor', side_effect=pool_factory):
            summary = p.Runner(['private'], None, observation, warmup=.01,
                duration=.02, recovery=.1, observation_interval=.01).run()
        self.assertFalse(summary['stage_passed'])
        self.assertEqual(summary['stop_reason'], 'worker_failed')
        self.assertTrue(summary['recovery_passed'])
        failure = next(e for e in summary['diagnostic_events'] if e['event'] == 'generator_worker_start_failed')
        self.assertEqual(failure['diagnostic']['errno_name'], 'EAGAIN')
        self.assertNotIn('private', json.dumps(summary))

    def test_five_vus_repeat_lifecycle_and_remove_every_session(self):
        with MockQueue() as mock:
            summary = mock.runner().run()
            self.assertTrue(summary['stage_passed'])
            self.assertGreater(summary['counts']['measurement_completed'], 5)
            self.assertEqual(summary['counts']['entered'], summary['counts']['cleanup_verified'])
            self.assertEqual(mock.sessions, {})
            encoded = json.dumps(summary)
            self.assertNotIn('mock-0', encoded)
            self.assertNotIn('mock-pod', encoded)
            self.assertNotIn('setup_data', encoded)

    def test_failure_still_runs_finally_cleanup(self):
        with MockQueue(fail_status=True) as mock:
            summary = mock.runner().run()
            self.assertFalse(summary['stage_passed'])
            self.assertEqual(summary['stop_reason'], 'integrity')
            self.assertTrue(summary['recovery_passed'])
            self.assertFalse(mock.sessions)

    def test_lost_enter_response_resolved_in_recovery(self):
        with MockQueue(lost_enter=True) as mock:
            summary = mock.runner().run()
            self.assertEqual(summary['stop_reason'], 'cleanup_failed')
            self.assertTrue(summary['recovery_passed'])
            self.assertFalse(mock.sessions)

    def test_cleanup_failure_blocks_next_stage(self):
        with MockQueue(fail_cleanup=True) as mock:
            summary = mock.runner().run()
            self.assertEqual(summary['stop_reason'], 'cleanup_failed')
            self.assertFalse(summary['recovery_passed'])
            self.assertFalse(summary['stage_passed'])

    def test_interruption_cleanup(self):
        with MockQueue() as mock:
            runner = mock.runner()
            timer = threading.Timer(.1, lambda: runner.abort('interrupted'))
            timer.start()
            try:
                summary = runner.run()
            finally:
                timer.cancel()
            self.assertEqual(summary['stop_reason'], 'interrupted')
            self.assertTrue(summary['recovery_passed'])
            self.assertFalse(mock.sessions)

    def test_rolling_window_exact_boundary_and_pruning(self):
        runner = p.Runner(['mock'], None, observation)
        runner.started = 0
        runner.recent.extend([(0, 3000, False), (1, 3000, False)])
        runner.check_window(59)
        self.assertIsNone(runner.reason)
        runner.check_window(60)
        self.assertEqual(runner.reason, 'window_latency')
        runner = p.Runner(['mock'], None, observation)
        runner.started = 0
        runner.recent.extend([(0, 3000, True), (61, 20, False)])
        runner.check_window(61)
        self.assertIsNone(runner.reason)
        self.assertEqual(len(runner.recent), 1)

    def test_error_rate_strictly_above_one_percent(self):
        for failures, expected in ((1, None), (2, 'window_error')):
            runner = p.Runner(['mock'], None, observation)
            runner.started = 0
            runner.recent.extend([(60, 2000, i < failures) for i in range(100)])
            runner.check_window(60)
            self.assertEqual(runner.reason, expected)

    def test_expected_429_not_counted_as_unexpected_failure(self):
        class Transport:
            def request(self, *_):
                return 429, {}, 10
        runner = p.Runner(['mock'], Transport(), observation)
        runner.started = time.monotonic() - 60
        runner.request('POST', '/api/queue/enter', 'mock')
        runner.check_window(time.monotonic())
        self.assertIsNone(runner.reason)
        self.assertEqual(runner.counts['http_429'], 1)

    def test_observation_gates(self):
        for patch, expected in (({'pod_uid': 'changed'}, 'pod_changed'),
                                ({'restarts': 1}, 'pod_restart'),
                                ({'oom_events': 1}, 'oom'),
                                ({'integrity_ok': False}, 'integrity'),
                                ({'observed_at': time.time() - 30}, 'observation_failed'),
                                ({'generator_saturated': 1}, 'generator_saturated'),
                                ({'hikari_active': float('nan')}, 'observation_failed')):
            sample = observation()
            sample.update(patch)
            runner = p.Runner(['mock'], None, lambda: sample)
            runner.observe(observation())
            self.assertEqual(runner.reason, expected)
        runner = p.Runner(['mock'], None, lambda: {})
        runner.observe()
        self.assertEqual(runner.reason, 'observation_failed')

    def test_recovery_requires_every_gate(self):
        for patch in ({'health_up': False}, {'ready': False}, {'residual_sessions': 1},
                      {'metrics_recovered': False}, {'error_rate': .02}, {'pod_uid': 'new'}):
            sample = observation()
            sample.update(patch)
            runner = p.Runner(['mock'], None, lambda: sample, recovery=.005,
                              observation_interval=.001)
            self.assertFalse(runner.recover(observation()))

    def test_manifest_blocks_incomplete_cloud_conditions_and_remote_mock(self):
        manifest = dict(base_url='http://127.0.0.1:8080', vus=5, concert_id=1, run_id='mock')
        p.validate_manifest(manifest, True)
        with self.assertRaises(ValueError):
            p.validate_manifest(manifest, False)
        manifest['base_url'] = 'http://example.com'
        with self.assertRaises(ValueError):
            p.validate_manifest(manifest, True)
        manifest['base_url'] = 'http://secret@127.0.0.1'
        with self.assertRaises(ValueError):
            p.validate_manifest(manifest, True)

    def test_baseline_failure_sends_no_queue_requests(self):
        with MockQueue() as mock:
            sample = observation()
            sample['ready'] = False
            summary = mock.runner(lambda: sample).run()
            self.assertFalse(summary['stage_passed'])
            self.assertEqual(mock.entered, 0)

    def test_waiting_timeout_and_transport_error_are_gated(self):
        class Transport:
            def request(self, method, path, token, body=None):
                if path.endswith('/enter'):
                    return 201, {'uuid': '00000000-0000-0000-0000-000000000001'}, 10
                if path.endswith('/exit'):
                    return 204, {}, 10
                if runner.stop.is_set():
                    return 404, {}, 10
                return 200, {'status': 'WAITING'}, 10
        runner = p.Runner(['mock'], Transport(), observation, warmup=0, duration=.05,
                          recovery=.05, poll=.001, max_wait=.005,
                          monitor_interval=.001, observation_interval=.005)
        self.assertEqual(runner.run()['stop_reason'], 'lifecycle_timeout')
        class ErrorTransport:
            def request(self, *_):
                return 0, {}, 5000
        runner = p.Runner(['mock'], ErrorTransport(), observation)
        runner.started = time.monotonic() - 60
        runner.request('GET', '/api/queue/status/id/snapshot', 'mock')
        runner.check_window(time.monotonic())
        self.assertEqual(runner.reason, 'window_error')

    def test_observer_extra_fields_do_not_enter_summary(self):
        with MockQueue() as mock:
            sample = observation()
            sample.update(setup_data={'tokens': ['PRIVATE-SENTINEL']}, response='PRIVATE-SENTINEL')
            summary = mock.runner(lambda: dict(sample, observed_at=time.time())).run()
            self.assertNotIn('PRIVATE-SENTINEL', json.dumps(summary))
            self.assertTrue(summary['stage_passed'])

    def test_cloud_gate_checks_exact_previous_passing_stage(self):
        manifest = dict(base_url='https://example.com', vus=200, concert_id=1, run_id='probe',
                        environment='gke-dev', backend_replicas=1, hpa_enabled=False,
                        cost_ceiling=1, cost_currency='USD', max_runtime_seconds=660)
        for key in ('approval_reference', 'revision', 'image', 'pod_resources', 'db_spec',
                    'redis_spec', 'admission_policy', 'generator_location', 'account_run_id'):
            manifest[key] = 'mock-reviewed-condition'
        with tempfile.TemporaryDirectory() as directory:
            previous = Path(directory) / 'previous.json'
            manifest['previous_recovery_evidence'] = str(previous)
            for vus, passed, recovery in ((5, True, True), (100, False, True), (100, True, False)):
                previous.write_text(json.dumps(dict(vus=vus, stage_passed=passed, recovery_passed=recovery)))
                with self.assertRaises(ValueError):
                    p.validate_manifest(manifest, False)
            previous.write_text(json.dumps(dict(vus=100, stage_passed=True, recovery_passed=True)))
            p.validate_manifest(manifest, False)

    def test_split_cloud_freshness_and_extended_vu_stages(self):
        sample = observation()
        sample['db_observed_at'] = time.time() - 180
        p.validate_observation(sample)
        sample['db_observed_at'] = time.time() - 241
        with self.assertRaises(ValueError):
            p.validate_observation(sample)
        sample = observation()
        sample['observed_at'] = time.time() - 16
        sample['db_observed_at'] = time.time() - 180
        with self.assertRaises(ValueError):
            p.validate_observation(sample)
        for vus in (750, 1000, 1250, 1500):
            p.validate_manifest(dict(base_url='http://127.0.0.1:8080', vus=vus,
                                     concert_id=1, run_id='mock'), True)
        self.assertEqual(p.STAGES[-4:], (750, 1000, 1250, 1500))

    def test_expiry_distinct_tokens_permissions_and_repo_boundary(self):
        def token(exp, identity):
            payload = base64.urlsafe_b64encode(json.dumps({'exp': exp, 'sub': identity}).encode()).decode().rstrip('=')
            return 'mock.' + payload + '.signature'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'tokens.csv'
            path.write_text('accessToken\n' + token(time.time() + 1000, '1') + '\n')
            path.chmod(0o600)
            self.assertEqual(len(p.load_tokens(path, 1, 720)), 1)
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                p.load_tokens(path, 1, 720)
            path.chmod(0o600)
            path.write_text('accessToken\n' + token(time.time() + 10, '1') + '\n')
            with self.assertRaises(ValueError):
                p.load_tokens(path, 1, 720)
        with self.assertRaises(ValueError):
            p.load_tokens(p.ROOT / 'tokens.csv', 1, 720)


if __name__ == '__main__':
    unittest.main()
