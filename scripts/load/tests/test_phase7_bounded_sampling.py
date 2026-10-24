"""VM-only tests: bounded span sampling keeps all request-event coverage."""
import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_phase7_runner import MockQueue, observation
from test_phase7_evidence_observer import FakeRequestSource, client, logs


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parents[1] / filename)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


r = module('bounded_queue', 'run-phase7-queue.py')
g = module('bounded_gke', 'phase7-gke-observer.py')
session = module('bounded_session', 'run-phase7-session.py')
e = module('bounded_evidence', 'phase7-evidence-observer.py')
POLICY = dict(r.BOUNDED_TRACE_POLICY, samples_per_bucket=2)


class SamplingTests(unittest.TestCase):
    def test_default_bounded_policy_keeps_a_slot_in_every_ten_second_measurement_bucket(self):
        now = [0]
        quota = r.TraceSampling(dict(r.BOUNDED_TRACE_POLICY), clock=lambda: now[0])
        selected = []
        for bucket in range(36):
            now[0] = bucket * 10
            selected.append(quota.choose())
            self.assertFalse(quota.choose())
        self.assertTrue(all(selected))
        self.assertEqual(quota.summary()['sampled_enters'], 36)

    def test_full_default_includes_cleanup_and_does_not_consume_a_bounded_quota(self):
        quota = r.TraceSampling()
        for _ in range(100):
            self.assertTrue(quota.choose())
            self.assertTrue(quota.choose(cleanup=True))
        self.assertEqual(quota.summary()['mode'], 'full')
        self.assertEqual(quota.summary()['sampled_enters'], 200)

    def test_policy_rejects_unknown_fields_booleans_and_unbounded_values(self):
        for value in ({}, {**POLICY, 'private': 'PRIVATE-SENTINEL'},
                      {**POLICY, 'max_sampled_enters': True},
                      {**POLICY, 'max_sampled_enters': 65},
                      {**POLICY, 'samples_per_bucket': 9},
                      {**POLICY, 'bucket_seconds': 0},
                      {**POLICY, 'version': 'unknown'}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                r.TraceSampling(value)

    def test_shared_bucket_cap_is_atomic_across_concurrent_workers(self):
        quota = r.TraceSampling({**POLICY, 'max_sampled_enters': 5, 'samples_per_bucket': 5}, clock=lambda: 0)
        with ThreadPoolExecutor(max_workers=32) as pool:
            choices = list(pool.map(lambda _: quota.choose(), range(500)))
        self.assertEqual(sum(choices), 5)
        self.assertEqual(quota.summary()['enter_requests'], 500)
        self.assertEqual(quota.summary()['unsampled_enters'], 495)

    def test_time_buckets_never_refund_global_quota_or_reset_on_clock_regression(self):
        now = [0]
        quota = r.TraceSampling({**POLICY, 'max_sampled_enters': 3}, clock=lambda: now[0])
        self.assertEqual([quota.choose() for _ in range(4)], [True, True, False, False])
        now[0] = 10
        self.assertTrue(quota.choose())
        now[0] = 0
        self.assertFalse(quota.choose())
        now[0] = 1000
        self.assertFalse(quota.choose())
        self.assertFalse(quota.choose(cleanup=True))
        self.assertEqual(quota.summary()['sampled_enters'], 3)
        self.assertEqual(quota.summary()['cleanup_enters'], 1)

    def test_transport_marks_every_enter_with_nonce_and_explicit_sample_flag(self):
        with MockQueue() as mock:
            transport = r.Transport(f'http://127.0.0.1:{mock.server.server_port}', trace_sampling=POLICY)
            traces = []
            for _ in range(4):
                transport.request('POST', '/api/queue/enter', 'private-token', {})
                traces.append(dict(transport.local.trace))
            transport.local.cleanup = True
            transport.request('POST', '/api/queue/enter', 'private-token', {})
            traces.append(dict(transport.local.trace))
            transport.local.cleanup = False
            transport.request('POST', '/api/queue/exit', 'private-token', {})
        headers = [value for _, value in mock.transport_headers]
        self.assertEqual([value[-2:] for value in headers[:-1]], ['01', '01', '00', '00', '00'])
        self.assertIsNone(headers[-1])
        for (path, parent), trace in zip(mock.transport_headers, traces):
            nonce = r.urllib.parse.parse_qs(r.urllib.parse.urlsplit(path).query)['phase7Request'][0]
            self.assertEqual(parent.split('-')[1], nonce)
            self.assertEqual(trace['request_id'], nonce)
            self.assertIs(type(trace['trace_sampled']), bool)
        self.assertNotIn('private-token', json.dumps(traces))

    def test_unsuccessful_transport_does_not_refund_sample_slot(self):
        transport = r.Transport('http://127.0.0.1:1', timeout=.05,
            trace_sampling={**POLICY, 'max_sampled_enters': 1, 'samples_per_bucket': 1})
        error = r.urllib.error.URLError(ConnectionRefusedError('private-sentinel'))
        with patch.object(transport.opener, 'open', side_effect=error):
            for _ in range(2):
                status, _, _ = transport.request('POST', '/api/queue/enter', 'private-token', {})
                self.assertEqual(status, 0)
        self.assertEqual(transport.trace_sampling.summary()['sampled_enters'], 1)

    def test_lost_enter_keeps_first_stop_sample_and_recovery_enter_is_unsampled(self):
        with MockQueue(lost_enter=True) as mock:
            stage = r.Runner(['private-token'], r.Transport(
                f'http://127.0.0.1:{mock.server.server_port}', trace_sampling=POLICY), observation,
                warmup=.02, duration=.04, recovery=.5, poll=.01,
                monitor_interval=.01, observation_interval=.01, cleanup_rps=2000,
                cleanup_backoff=.001, cleanup_max_backoff=.004)
            summary = stage.run()
            self.assertFalse(mock.sessions)
        self.assertEqual(summary['stop_reason'], 'cleanup_failed')
        self.assertTrue(summary['recovery_passed'])
        self.assertTrue(summary['first_stop_trace_sampled'])
        self.assertEqual(summary['trace_sampling']['sampled_enters'], 1)
        self.assertEqual(summary['trace_sampling']['cleanup_enters'], 1)
        self.assertEqual([parent[-2:] for _, parent in mock.transport_headers if parent], ['01', '00'])
        self.assertNotIn('private-token', json.dumps(summary))


class ObserverRoutingTests(unittest.TestCase):
    def observer(self, bounded=True):
        obj = g.GkeObserver.__new__(g.GkeObserver)
        requests, traces = [], []
        obj.requests = type('Requests', (), {'note': lambda _, row: requests.append(row)})()
        obj.trace_stream = type('Traces', (), {'note': lambda _, row: traces.append(row), 'spans': {}})()
        obj.trace_sampling = POLICY if bounded else None
        obj.sampling_sink = lambda row: None
        return obj, requests, traces

    def record(self, selected):
        return dict(event='http_trace', operation='enter', transport_trace={
            'request_id': 'a' * 32, 'trace_sampled': selected})

    def test_all_requests_reach_diagnostics_but_only_selected_reach_trace_reader(self):
        obj, requests, traces = self.observer()
        for selected in (True, False, False):
            obj.note_event(self.record(selected))
        self.assertEqual(len(requests), 3)
        self.assertEqual(len(traces), 1)
        self.assertTrue(traces[0]['transport_trace']['trace_sampled'])

    def test_real_request_reader_covers_sampled_and_unsampled_nonces_separately_from_spans(self):
        obj, _, traces = self.observer()
        obj.requests = e.RequestEvents('context', 'pod', source=FakeRequestSource())
        for nonce, selected in (('a' * 32, True), ('b' * 32, False)):
            record = client(nonce=nonce)
            record['transport_trace']['trace_sampled'] = selected
            obj.note_event(record)
            obj.requests.source.feed(logs(nonce=nonce))
        self.assertEqual(obj.requests(final=True), dict(expected_requests=2, arrivals=2,
            completions=2, pending_requests=0))
        self.assertEqual(len(traces), 1)
        self.assertEqual(traces[0]['transport_trace']['request_id'], 'a' * 32)

    def test_unsampled_first_stop_still_links_fixed_server_failure(self):
        link = e.StopCauseLink()
        nonce = 'b' * 32
        self.assertIsNone(link.note(dict(event='stop_requested', trigger=dict(
            request_id=nonce, trace_sampled=False))))
        result = link.note(dict(event='request_server_evidence', request_id=nonce,
            failure=dict(source='JWT_REVOCATION', code='REDIS_TIMEOUT', status=503)))
        self.assertTrue(result['evidence_present'])
        self.assertEqual(result['server_cause']['code'], 'REDIS_TIMEOUT')

    def test_missing_or_nonboolean_sampling_flag_is_not_silently_excluded(self):
        for flag in (None, 0, 1, 'false'):
            obj, _, _ = self.observer()
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                obj.note_event(self.record(flag))
        obj, _, _ = self.observer(bounded=False)
        with self.assertRaises(ValueError):
            obj.note_event(self.record(False))

    def test_full_mode_keeps_legacy_nonce_events_without_sampling_field(self):
        obj, requests, traces = self.observer(bounded=False)
        row = self.record(True)
        del row['transport_trace']['trace_sampled']
        obj.note_event(row)
        self.assertEqual(requests, [row])
        self.assertEqual(traces, [row])

    def test_budget_stop_is_lower_than_preservation_and_retains_numeric_cause(self):
        obj, _, _ = self.observer()
        events = []
        obj.sampling_sink = events.append
        obj.bounded_trace_budget({'trace_storage_kib': 4095})
        with self.assertRaises(g.ObservationFailure) as caught:
            g.observed_call('tracing', lambda: obj.bounded_trace_budget({'trace_storage_kib': 4096}))
        self.assertEqual(str(caught.exception), 'observer_tracing_collector_storage_rotation_risk')
        self.assertEqual(events[-1]['actual'], 4096)
        self.assertEqual(events[-1]['limit'], 4096)
        obj.trace_stream.spans = dict.fromkeys(range(20000))
        with self.assertRaises(g.ObservationFailure) as caught:
            g.observed_call('tracing', lambda: obj.bounded_trace_budget({'trace_storage_kib': 1}))
        self.assertEqual(str(caught.exception), 'observer_tracing_trace_stream_capacity')
        obj.trace_sampling = None
        obj.bounded_trace_budget({'trace_storage_kib': 19000})  # Existing full mode is untouched.

    def test_opt_in_requires_new_published_profile_marker_and_all_numeric_observers(self):
        pod = dict(image='reviewed-image', approved_tracing_configuration=True,
                   request_diagnostics_enabled=True, numeric_enabled=True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'deploy/helm/virtual-room/files/phase7-request-profile.json'
            path.parent.mkdir(parents=True)
            profile = dict(diagnostic_image='reviewed-image')
            path.write_text(json.dumps(profile))
            with patch.object(g.env, 'ROOT', root):
                with self.assertRaises(ValueError):
                    g.require_bounded_trace_profile(pod)
                profile['request_diagnostics_trace_flags'] = ['00', '01']
                path.write_text(json.dumps(profile))
                g.require_bounded_trace_profile(pod)
                with self.assertRaises(ValueError):
                    g.require_bounded_trace_profile({**pod, 'image': 'old-image'})
        with self.assertRaisesRegex(ValueError, 'all diagnostic observers'):
            session.observer_configuration('loopback', {'pod': pod}, True, True, False, True, POLICY)


class BoundedFinalIntegrityTests(unittest.TestCase):
    def observer(self):
        events = []
        obj = g.GkeObserver.__new__(g.GkeObserver)
        obj.trace_sampling, obj.sampling_sink = POLICY, events.append
        spans = {('a'*32, f'{index:016x}'): {'request_id': 'a'*32, 'role': role}
            for index, role in enumerate(('http.request', 'db.acquire', 'db.query', 'redis.command'), 1)}
        obj.trace_stream = type('Stream', (), {'spans': spans, 'known': {'a'*32}})()
        metrics = dict(duplicate_spans=0, partial_tail_bytes=0, remaining_bytes=0,
            matched_spans=4, expected_requests=1, coverage_complete=True, required_roles_present=True,
            collector_deltas=dict(otelcol_receiver_accepted_spans=4, otelcol_exporter_sent_spans=4))
        return obj, metrics, events

    def test_correct_subset_and_real_collector_deltas_pass(self):
        obj, metrics, events = self.observer()
        obj.bounded_trace_integrity(metrics)
        obj.bounded_trace_baseline(dict(otelcol_receiver_accepted_spans=10, otelcol_exporter_sent_spans=10))
        self.assertFalse(events)

    def test_global_role_union_cannot_hide_a_sampled_request_missing_database_spans(self):
        obj, metrics, events = self.observer()
        nonce = 'c'*32
        obj.trace_stream.known.add(nonce)
        for index, role in enumerate(('http.request', 'redis.command'), 1):
            obj.trace_stream.spans[(nonce, f'{index:016x}')] = {'request_id': nonce, 'role': role}
        metrics.update(matched_spans=6, expected_requests=2)
        metrics['collector_deltas'] = dict(otelcol_receiver_accepted_spans=6, otelcol_exporter_sent_spans=6)
        # Both summary booleans and exact Collector counts pass the old global-union gate.
        self.assertTrue(metrics['coverage_complete'])
        self.assertTrue(metrics['required_roles_present'])
        with self.assertRaises(g.ObservationFailure) as caught:
            g.observed_call('tracing', lambda: obj.bounded_trace_integrity(metrics))
        self.assertEqual(str(caught.exception), 'observer_tracing_trace_stream_roles')
        self.assertEqual(events[-1]['reason'], 'sampled_required_roles_missing')
        self.assertEqual(events[-1]['missing_role_nonces'], 1)
        self.assertNotIn(nonce, json.dumps(events))
        self.assertNotIn('a'*32, json.dumps(events))
        for index, role in enumerate(('db.acquire', 'db.query'), 3):
            obj.trace_stream.spans[(nonce, f'{index:016x}')] = {'request_id': nonce, 'role': role}
        metrics.update(matched_spans=8)
        metrics['collector_deltas'] = dict(otelcol_receiver_accepted_spans=8, otelcol_exporter_sent_spans=8)
        events.clear()
        obj.bounded_trace_integrity(metrics)
        self.assertFalse(events)

    def test_unknown_trace_nonce_is_rejected_without_logging_identifier(self):
        obj, metrics, events = self.observer()
        obj.trace_stream.spans[('c'*32, 'd'*16)] = {'request_id': 'c'*32}
        with self.assertRaises(g.ObservationFailure) as caught:
            g.observed_call('tracing', lambda: obj.bounded_trace_integrity(metrics))
        self.assertEqual(str(caught.exception), 'observer_tracing_trace_stream_coverage')
        self.assertEqual(events[-1]['reason'], 'unknown_trace_nonce')
        self.assertEqual(events[-1]['unknown_trace_nonces'], 1)
        self.assertNotIn('c'*32, json.dumps(events))

    def test_missing_accepted_or_sent_is_unknown_and_never_inferred_zero(self):
        for field in ('otelcol_receiver_accepted_spans', 'otelcol_exporter_sent_spans'):
            obj, metrics, events = self.observer()
            del metrics['collector_deltas'][field]
            with self.assertRaises(ValueError):
                obj.bounded_trace_integrity(metrics)
            self.assertEqual(events[-1]['reason'], 'collector_delta_unknown')
            self.assertIsNone(events[-1]['accepted' if 'accepted' in field else 'sent'])

    def test_sent_mismatch_and_noninteger_or_nonfinite_deltas_fail(self):
        for actual in (0, 2, .5, True, float('nan'), 'PRIVATE-SENTINEL'):
            obj, metrics, events = self.observer()
            metrics['collector_deltas']['otelcol_exporter_sent_spans'] = actual
            with self.subTest(actual=actual), self.assertRaises(ValueError):
                obj.bounded_trace_integrity(metrics)
            self.assertNotIn('PRIVATE-SENTINEL', json.dumps(events, allow_nan=False))

    def test_duplicates_partial_tail_remaining_or_missing_count_fail(self):
        for field, actual in (('duplicate_spans', 1), ('partial_tail_bytes', 1),
                             ('remaining_bytes', 1), ('duplicate_spans', None),
                             ('matched_spans', 0), ('expected_requests', 2), ('coverage_complete', False)):
            obj, metrics, events = self.observer()
            metrics[field] = actual
            with self.subTest(field=field, actual=actual), self.assertRaises(ValueError):
                obj.bounded_trace_integrity(metrics)
            self.assertTrue(events)

    def test_lazy_baseline_requires_calibration_and_real_matching_counters(self):
        for baseline in ({}, {'otelcol_receiver_accepted_spans': 1},
                         dict(otelcol_receiver_accepted_spans=1, otelcol_exporter_sent_spans=0)):
            obj, _, events = self.observer()
            with self.assertRaises(ValueError):
                obj.bounded_trace_baseline(baseline)
            self.assertIn(events[-1]['reason'], ('baseline_counter_unknown', 'baseline_counter_mismatch'))
        obj, _, _ = self.observer()
        obj.trace_sampling = None
        obj.bounded_trace_baseline({})
        obj.bounded_trace_integrity({})  # Default full mode retains its previous contract.
