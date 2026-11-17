import importlib.util
import json
from pathlib import Path
import subprocess
import time
import unittest

s = importlib.util.spec_from_file_location('runner', Path(__file__).parents[1] / 'run-phase7-queue.py')
p = importlib.util.module_from_spec(s)
s.loader.exec_module(p)


class DiagnosticsTests(unittest.TestCase):
    def test_kubectl_timeout_and_stream_messages_have_fixed_indicators(self):
        for message, code in [('Client.Timeout exceeded while awaiting headers PRIVATE-SENTINEL', 'timeout'),
                              ('Unable to connect to the server: EOF', 'connection_failed'),
                              ('unable to upgrade connection: PRIVATE-SENTINEL', 'stream_protocol_failed')]:
            result = p.diagnostics.exception_diagnostic(subprocess.CalledProcessError(1, ['private'], stderr=message))
            self.assertIn(code, result['stderr_indicators'])
            self.assertGreater(result['stderr_bytes'], 0)
            self.assertNotIn('PRIVATE-SENTINEL', json.dumps(result))

    def test_expected_cleanup_404_and_post_exit_operation_are_not_mislabeled(self):
        class Transport:
            def request(self, *_):
                return 404, {}, 1
        runner = p.Runner(['private'], Transport(), None)
        runner.started = time.monotonic()
        runner.request('GET', '/api/queue/status/private/snapshot', 'private', expected=(404,))
        self.assertEqual(runner.events[-1]['event'], 'http_expected')
        runner.request('POST', '/api/queue/exit', 'private')
        self.assertEqual(runner.events[-1]['operation'], 'exit')

    def test_recovery_logs_actual_limit_and_filters_unknown_fields(self):
        sample = dict(observed_at=time.time(), pod_uid='PRIVATE-SENTINEL', restarts=0, oom_events=0,
                      residual_sessions=0, error_rate=0, ready=True, health_up=True,
                      integrity_ok=True, metrics_recovered=False, **dict.fromkeys(p.METRICS, 0))
        sample['recovery_checks'] = {'db_connections': {'actual': 12, 'limit': 11, 'passed': False},
                                     'unknown': 'PRIVATE-SENTINEL',
                                     'memory_bytes': {'actual': 'PRIVATE-SENTINEL', 'limit': 0, 'passed': False}}
        runner = p.Runner([], None, lambda: sample)
        runner.recovery_deadline = time.monotonic() + 5
        runner.observe()
        self.assertEqual(runner.events[-1]['checks'], {'db_connections': {'actual': 12, 'limit': 11, 'passed': False}})
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(runner.events))

    def test_command_failure_keeps_exit_code_and_classifies_without_raw_stderr(self):
        error = subprocess.CalledProcessError(1, ['PRIVATE-SENTINEL'], stderr=b'Forbidden: PRIVATE-SENTINEL x509: certificate')
        result = p.diagnostics.exception_diagnostic(error)
        self.assertEqual(result['returncode'], 1)
        self.assertEqual(result['stderr_indicators'], ['permission_denied', 'tls_failed'])
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(result))
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(p.diagnostics.exception_diagnostic(ValueError('PRIVATE-SENTINEL'))))

    def test_os_errno_and_timeout_are_preserved_without_payloads(self):
        self.assertEqual(p.diagnostics.exception_diagnostic(OSError(24, 'PRIVATE-SENTINEL'))['errno_name'], 'EMFILE')
        result = p.diagnostics.exception_diagnostic(subprocess.TimeoutExpired(['PRIVATE-SENTINEL'], 4, stderr='PRIVATE-SENTINEL'))
        self.assertEqual(result['timeout_seconds'], 4)
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(result))

    def test_event_stream_is_complete_while_summary_is_bounded_and_stop_retained(self):
        stream = []
        runner = p.Runner(['PRIVATE-SENTINEL'], None, None, event_sink=stream.append)
        runner.started = time.monotonic()
        for _ in range(1002):
            runner.event('http_failure', http_status=500)
        runner.abort('window_error')
        self.assertEqual(len(stream), 1003)
        self.assertEqual(runner.events[-1]['event'], 'stop_requested')
        self.assertEqual(len(runner.events), 1000)
        self.assertEqual(runner.events_dropped, 3)
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(stream))

    def test_logging_failure_stops_load_and_preserves_in_memory_evidence(self):
        def unavailable(_):
            raise OSError('PRIVATE-SENTINEL')
        runner = p.Runner([], None, None, event_sink=unavailable)
        runner.event('http_failure', http_status=500)
        self.assertTrue(runner.stop.is_set())
        self.assertEqual(runner.reason, 'diagnostic_logging_failed')
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(runner.events))


class RuntimeMarkerTests(unittest.TestCase):
    def test_fixed_runtime_markers_do_not_echo_messages(self):
        raw = (b'2026-10-12T14:00:00 ERROR o.s.s.s.TaskUtils$LoggingErrorHandler : PRIVATE-SENTINEL\n'
               b'io.lettuce.core.RedisCommandTimeoutException: PRIVATE-SENTINEL\n'
               b'org.springframework.dao.QueryTimeoutException: PRIVATE-SENTINEL\n')
        module = __import__('importlib.util').util
        spec = module.spec_from_file_location('runtime_markers', Path(__file__).resolve().parents[1] / 'phase7-diagnostics.py')
        markers = module.module_from_spec(spec)
        spec.loader.exec_module(markers)
        result = markers.safe_runtime_log_markers(raw)
        self.assertEqual(result['scheduler_error_headers'], 1)
        self.assertTrue(result['redis_timeout_type_present'])
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertEqual(markers.safe_runtime_log_markers(b'[otel.javaagent] ERROR PRIVATE')['agent_error_headers'], 1)
        self.assertEqual(markers.safe_runtime_log_markers(b'2026-10-12T14:00:00 ERROR other.logger PRIVATE')['unknown_error_headers'], 1)
        self.assertEqual(markers.safe_runtime_log_markers(b'x' * 65537), {'observed': False})
