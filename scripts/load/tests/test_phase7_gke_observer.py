import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('phase7_gke', Path(__file__).parents[1] / 'phase7-gke-observer.py')
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


class ObserverTests(unittest.TestCase):
    def test_tracing_safe_reason_survives_observer_boundary(self):
        error = ValueError('PRIVATE-SENTINEL')
        error.safe_reason = 'collector_receiver_refused'
        error.tracing_metrics = {'otelcol_receiver_refused_spans': 2, 'unsafe': 'PRIVATE-SENTINEL'}
        def failed():
            raise error
        with self.assertRaises(p.ObservationFailure) as caught:
            p.observed_call('tracing', failed)
        self.assertEqual(str(caught.exception), 'observer_tracing_collector_receiver_refused')
        self.assertEqual(caught.exception.tracing_metrics, {'otelcol_receiver_refused_spans': 2})

    def test_pool_recovery_accepts_normal_idle_retention_but_rejects_excess(self):
        base = {'app': {'hikari_max': 10, 'hikari_total': 6},
                'db_connections': {'by_database': {'ticketing': {'value': 6}, 'cloudsqladmin': {'value': 2}}}}
        app = {'hikari_total': 10, 'hikari_idle': 9}
        connections = {'by_database': {'ticketing': {'value': 10}, 'cloudsqladmin': {'value': 2}}}
        self.assertTrue(all(x['passed'] for x in p.pool_recovery_checks(base, app, connections).values()))
        connections['by_database']['ticketing']['value'] = 11
        self.assertFalse(p.pool_recovery_checks(base, app, connections)['db_application_connections']['passed'])
        app['hikari_total'] = 11
        self.assertFalse(p.pool_recovery_checks(base, app, connections)['hikari_total']['passed'])
        connections['by_database']['cloudsqladmin']['value'] = 5
        self.assertFalse(p.pool_recovery_checks(base, app, connections)['db_management_connections']['passed'])

    def test_component_timing_is_preserved_on_failure_without_payload(self):
        timings = {}
        def failed():
            raise TimeoutError('PRIVATE-SENTINEL')
        with self.assertRaises(p.ObservationFailure):
            p.observed_call('app', failed, timings)
        self.assertGreaterEqual(timings['app'], 0)

    def test_observer_diagnostics_never_publish_exception_payload(self):
        cases = [(TimeoutError('PRIVATE-SENTINEL'), 'timeout'),
                 (p.subprocess.CalledProcessError(1, ['secret'], stderr='PRIVATE-SENTINEL'), 'command_failed'),
                 (p.urllib.error.URLError('PRIVATE-SENTINEL'), 'network_failed'),
                 (ValueError('PRIVATE-SENTINEL'), 'contract_failed')]
        for error, category in cases:
            def operation():
                raise error
            with self.assertRaises(p.ObservationFailure) as caught:
                p.observed_call('app', operation)
            self.assertEqual(str(caught.exception), 'observer_app_' + category)

    def test_resp_framing_utf8_and_no_auth_in_local_payload(self):
        raw = p.resp(['EVAL_RO', 'return {0,0}', 0, 1, 123])
        self.assertTrue(raw.startswith(b'*5\r\n$7\r\nEVAL_RO\r\n'))
        self.assertNotIn(b'AUTH', raw)
        self.assertEqual(p.resp(['한']), b'*1\r\n$3\r\n\xed\x95\x9c\r\n')

    def test_redis_only_accepts_exact_numeric_response(self):
        self.assertEqual(p.parse_redis_counts(b'+OK\r\n*2\r\n:5\r\n:0\r\n+OK\r\n'), (5, 0))
        for raw in (b'-NOAUTH\r\n', b'+OK\r\n*2\r\n:5\r\n:-1\r\n+OK\r\n', b'PRIVATE-SENTINEL'):
            with self.assertRaises(ValueError):
                p.parse_redis_counts(raw)

    def test_read_only_lua_and_run_scoped_subjects(self):
        for mutation in ('SET', 'HSET', 'DEL', 'FLUSHDB', 'SCAN', 'KEYS'):
            self.assertNotIn("redis.call('" + mutation + "'", p.REDIS_READ)
        class Result:
            stdout = b'+OK\r\n*2\r\n:1\r\n:0\r\n+OK\r\n'
        with patch.object(p.subprocess, 'run', return_value=Result()) as run:
            self.assertEqual(p.redis_state('backend', 1, ['123']), (1, True))
            arguments = run.call_args.kwargs
            self.assertIn(b'EVAL_RO', arguments['input'])
            self.assertNotIn(b'Bearer', arguments['input'])
            self.assertTrue(arguments['capture_output'])
        with self.assertRaises(ValueError):
            p.redis_state('backend', 1, ['invalid-subject'])

    def test_missing_accounts_cannot_be_an_integrity_gate(self):
        config = dict(internal_origin='http://127.0.0.1:18080', baseline={
            'pod': {}, 'container_counters': {}, 'container': {}})
        with self.assertRaises(ValueError):
            p.GkeObserver(config, [], 1)

    def test_gke_error_rate_comes_from_runner_window(self):
        runner = p.env.runner.Runner(['mock'], None, lambda: {})
        runner.started = 0
        sample = dict(observed_at=0)
        class Observer:
            uses_runner_error_window = True
            def __call__(self):
                return sample
        runner.observer = Observer()
        with patch.object(p.env.runner.time, 'monotonic', return_value=60), \
             patch.object(p.env.runner, 'validate_observation', side_effect=ValueError('test boundary')) as validate:
            runner.recent.extend([(59, 1, False), (60, 1, True)])
            runner.observe()
            self.assertEqual(validate.call_args.args[0]['error_rate'], .5)
