import importlib.util
import json
from pathlib import Path
import subprocess
import time
import unittest
from unittest.mock import patch


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parents[1] / filename)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


e = module('evidence', 'phase7-evidence-observer.py')
g = module('observed_evidence', 'phase7-gke-observer.py')
s = module('session_evidence', 'run-phase7-session.py')
d = module('diagnostics_evidence', 'phase7-diagnostics.py')
r = module('remote_evidence', 'phase7-remote-generator.py')
NONCE = 'a' * 32


def client(nonce=NONCE, started=None, status=201):
    return dict(event='http_trace', operation='enter', http_status=status,
                transport_trace=dict(request_id=nonce, request_started_at=started or time.time()))


def logs(nonce=NONCE, end=True):
    raw = f'private logger phase7_request event=BEGIN request_id={nonce} epoch_ms=1700000000000\n'
    raw += f'phase7_request event=CREATED request_id={nonce} attempt=1\n'
    if end:
        raw += f'phase7_request event=END request_id={nonce} status=201 elapsed_us=1200 completion=RETURNED\n'
    return raw.encode()


class FakeRequestSource:
    def __init__(self):
        self.events, self.failure = [], None
    def feed(self, raw):
        self.events.extend(event for line in raw.decode().splitlines()
                           if (event := e.module('fixture_reader', 'collect-phase7-request-diagnostics.py').parse_line(line)))
    def poll(self):
        if self.failure:
            raise e.EvidenceFailure(self.failure)
        events, self.events = self.events, []
        return events
    def fail(self, reason, phase='follow'):
        self.failure = self.failure or reason
    def diagnostics(self):
        return dict(component='request_source', phase='follow', stderr_bytes=0)
    def close(self):
        pass


class EvidenceTests(unittest.TestCase):
    def test_overlap_partial_poll_dedup_and_safe_nonce_correlation(self):
        emitted = []
        observer = e.RequestEvents('reviewed-context', 'backend', emitted.append, source=FakeRequestSource())
        observer.note(client())
        observer.source.feed(logs(end=False))
        first = observer()
        self.assertEqual(first['arrivals'], 1)
        self.assertEqual(first['completions'], 0)
        observer.source.feed(logs().splitlines(keepends=True)[-1])
        final = observer()
        self.assertEqual(final['arrivals'], 1)
        self.assertEqual(final['completions'], 1)
        self.assertEqual(observer()['pending_requests'], 0)
        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0]['request_id'], NONCE)
        self.assertNotIn('private', json.dumps(emitted))

    def test_final_missing_and_rotation_risk_are_specific_not_missing_arrival_proof(self):
        emitted = []
        observer = e.RequestEvents('context', 'backend', emitted.append, source=FakeRequestSource())
        observer.note(client())
        observer.source.feed(logs(end=False))
        with self.assertRaises(e.EvidenceFailure) as error:
            observer(final=True)
        self.assertEqual(error.exception.safe_reason, 'request_event_coverage_incomplete')
        self.assertTrue(emitted[0]['arrival_present'])
        self.assertFalse(emitted[0]['completion_present'])

    def test_limit_bad_nonce_clock_and_duplicate_latch_without_unbounded_growth(self):
        for change, reason in ((dict(transport_trace={}), 'client_contract'),
                               (dict(transport_trace='PRIVATE-SENTINEL'), 'client_contract'),
                               (dict(transport_trace=dict(request_id=NONCE, request_started_at=time.time()+30)), 'clock_or_delay')):
            observer = e.RequestEvents('context', 'backend', source=FakeRequestSource())
            observer.note(dict(client(), **change))
            with self.assertRaisesRegex(e.EvidenceFailure, reason): observer()
        observer = e.RequestEvents('context', 'backend', source=FakeRequestSource())
        observer.MAX_PENDING = 1
        observer.note(client())
        observer.note(client(nonce='b' * 32))
        self.assertEqual(len(observer.pending), 1)
        with self.assertRaisesRegex(e.EvidenceFailure, 'pending_limit'): observer()
        observer = e.RequestEvents('context', 'backend', source=FakeRequestSource())
        observer.note(client())
        observer.note(client())
        with self.assertRaisesRegex(e.EvidenceFailure, 'duplicate_client'): observer()

    def test_logging_timeout_keeps_pending_counts_and_numeric_contract_fails_closed(self):
        from test_phase7_runner import observation
        observer = e.RequestEvents('context', 'backend', source=FakeRequestSource())
        observer.note(client())
        observer.source.failure = 'request_event_timeout'
        with self.assertRaises(g.ObservationFailure) as error:
            g.observed_call('requests', observer)
        safe = r.safe_error(error.exception)
        self.assertEqual(safe['code'], 'observer_requests_request_event_timeout')
        self.assertEqual(safe['request_evidence']['pending_requests'], 1)
        self.assertNotIn('PRIVATE', json.dumps(safe))
        for field, value, code in (('request_evidence', {}, 'observer_requests_contract_failed'),
                                   ('redis_stats', 'PRIVATE-SENTINEL', 'observer_redis_stats_contract_failed')):
            sample = dict(observation(), **{field: value})
            runner = g.env.runner.Runner(['synthetic'], None, lambda: sample)
            self.assertIsNone(runner.observe())
            self.assertEqual(runner.reason, 'observation_failed')
            self.assertEqual(runner.events[0]['code'], code)

    def test_timeout_and_fixed_failure_survive_remote_bridge(self):
        def fail():
            raise e.EvidenceFailure('request_event_coverage_incomplete', dict(expected_requests=1, arrivals=1, completions=0, pending_requests=1))
        with self.assertRaises(g.ObservationFailure) as error:
            g.observed_call('requests', fail, {})
        value = r.safe_error(error.exception)
        self.assertEqual(value['code'], 'observer_requests_request_event_coverage_incomplete')
        self.assertEqual(value['request_evidence']['pending_requests'], 1)
        with self.assertRaises(g.ObservationFailure) as error:
            g.observed_call('redis_stats', lambda: (_ for _ in ()).throw(subprocess.TimeoutExpired('PRIVATE-SENTINEL', 5)), {})
        self.assertEqual(r.safe_error(error.exception)['code'], 'observer_redis_stats_timeout')
        self.assertNotIn('PRIVATE', json.dumps(r.safe_error(error.exception)))

    def test_final_collection_does_not_raise_or_lose_specific_code_when_sink_fails(self):
        class Observer:
            def finish_evidence(self):
                raise g.ObservationFailure('observer_requests_timeout')
        def sink(record):
            raise OSError('PRIVATE-SENTINEL')
        result = s.finalize_evidence(Observer(), sink)
        self.assertFalse(result['passed'])
        self.assertEqual(result['code'], 'observer_requests_timeout')
        self.assertTrue(result['diagnostic_logging_failed'])
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_numeric_final_failure_preserves_independent_request_trace_counts(self):
        class Observer:
            def finish_evidence(self):
                error=g.ObservationFailure('observer_numeric_contract_failed')
                error.final_evidence=dict(expected_requests=639,arrivals=639,completions=639,pending_requests=0,
                    private='PRIVATE-CANARY',trace_evidence=dict(expected_requests=639,coverage_complete=True,private='PRIVATE-CANARY'),
                    numeric_evidence=dict(sequence=104641,failure='numeric_producer_repository',exclusive_cause='UNKNOWN',private='PRIVATE-CANARY'))
                raise error
        events=[];result=s.finalize_evidence(Observer(),events.append)
        self.assertFalse(result['passed'])
        self.assertEqual(result['request_evidence']['expected_requests'],639)
        self.assertEqual(result['trace_evidence']['expected_requests'],639)
        self.assertEqual(result['numeric_evidence']['failure'],'numeric_producer_repository')
        self.assertNotIn('PRIVATE-CANARY',json.dumps(events))
        self.assertEqual(d.safe_numeric_metrics(dict(sequence=1,failure='PRIVATE-CANARY',exclusive_cause='UNKNOWN')), {})

    def test_request_flag_must_match_runtime_and_collector(self):
        baseline = {'pod': {'approved_tracing_configuration': True, 'request_diagnostics_enabled': True}}
        self.assertTrue(s.observer_configuration('origin', baseline, True, True, True)['redis_stats_enabled'])
        with self.assertRaises(ValueError): s.observer_configuration('origin', baseline, True, False)
        with self.assertRaises(ValueError): s.observer_configuration('origin', {'pod': {'approved_tracing_configuration': True}}, True, True)

    def test_redis_numeric_allowlist_and_reset_vs_normal_gauge_decrease(self):
        stats = e.RedisStats('context', 'backend')
        server = dict(uptime_in_seconds=100, connected_clients=4, blocked_clients=0,
                      total_commands_processed=50, used_cpu_sys=2., used_cpu_user=3.,
                      commands={'get': dict(calls=10, usec=200)}, latency_percentiles_usec={})
        first = dict(observed_at=100, collection_seconds=.2, server=server)
        second = dict(observed_at=101, collection_seconds=.2, server=dict(server, connected_clients=2))
        with patch.object(stats.reader, 'collect', side_effect=[first, second]):
            self.assertIsNone(stats()['interval'])
            result = stats()
        result['PRIVATE-SENTINEL'] = 'secret'
        result['server']['PRIVATE-SENTINEL'] = 'secret'
        safe = d.safe_redis_stats(result)
        self.assertIsNone(safe['interval']['commands']['get']['mean_cpu_usec_per_call'])
        self.assertNotIn('PRIVATE', json.dumps(safe))
        with patch.object(stats.reader, 'collect', return_value=dict(second, observed_at=102, server=dict(server, uptime_in_seconds=1))):
            with self.assertRaisesRegex(e.EvidenceFailure, 'redis_stats_reset'): stats()
        with patch.object(stats.reader, 'collect', side_effect=ValueError('Redis numeric observation incomplete')):
            with self.assertRaisesRegex(e.EvidenceFailure, 'redis_stats_sample_missing'): stats()
