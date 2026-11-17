import importlib.util
import json
from pathlib import Path
import unittest
s = importlib.util.spec_from_file_location('numeric', Path(__file__).parents[1] / 'collect-phase7-numeric.py')
n = importlib.util.module_from_spec(s); s.loader.exec_module(n)


def row(kind='heartbeat', seq=1, observed=1000, **fields):
    values = dict(schema_version=2, kind=kind, seq=seq, observed_epoch_ms=observed)
    if kind == 'heartbeat': values.update(heartbeat=1, failure='NONE', jfr_flush_epoch_ms=observed,
        repository_bytes=1024, loop_count=1, queued_records=0, jvm_start_epoch_ms=500,
        clock_epoch_ms=observed, clock_before_ns=observed*1000000, clock_after_ns=observed*1000000+1000000)
    values.update(fields)
    return json.dumps(values)


class NumericTests(unittest.TestCase):
    def test_strict_fields_duplicate_nonfinite_and_numeric_types(self):
        self.assertEqual(str(n.NumericFailure("PRIVATE-CANARY")), "numeric_schema")
        for value in (row(private='canary'), row(failure=[]), row(seq=True), row(queued_records=-1),
                      row().replace('"heartbeat": 1', '"heartbeat": NaN'), row().replace('"seq": 1', '"seq": 1,"seq": 1')):
            with self.assertRaises(n.NumericFailure): n.read(value)

    def test_sequence_clock_heartbeat_gaps_and_staleness(self):
        for value in (row(seq=3, observed=1100, heartbeat=2), row(seq=2, observed=999, heartbeat=2),
                      row(seq=2, observed=1100, heartbeat=3)):
            e = n.NumericEvidence(); e.feed([row()])
            with self.assertRaises(n.NumericFailure): e.feed([value])
        for value in (row(loop_count=0), row(jfr_flush_epoch_ms=0), row()):
            e = n.NumericEvidence(); e.feed([value])
            with self.assertRaises(n.NumericFailure): e.ready(7000, 1)
        with self.assertRaises(n.NumericFailure): n.NumericEvidence().ready(1000, None)

    def test_failure_loss_and_repository_are_stops(self):
        for value in (row(failure='OVERFLOW'), row(repository_bytes=16777217),
                      row('jfr_data_loss', amount_bytes=1, total_bytes=1)):
            with self.assertRaises(n.NumericFailure): n.read(value)

    def test_gc_pause_union_excludes_cycle_and_unknown_coverage(self):
        e = n.NumericEvidence(); e.feed([row()])
        for seq, kind, start, end in ((2, 'gc_pause', 1010, 1030), (3, 'gc_pause', 1020, 1040),
                                     (4, 'gc_cycle', 1000, 1100)):
            e.feed([row(kind, seq, 1200, gc_id=3, start_epoch_ns=start*1000000,
                        end_epoch_ns=end*1000000, duration_ns=(end-start)*1000000)])
        e.feed([row(seq=5, observed=1300, heartbeat=2)])
        result = e.overlap(1000*1000000, 1100*1000000, 1300)
        self.assertEqual(result['observed_gc_pause_overlap_ns'], 30*1000000)
        self.assertEqual(result['exclusive_cause'], 'UNKNOWN')
        self.assertEqual(e.overlap(900*1000000, 1100*1000000, 1300)['coverage'], 'UNKNOWN')

    def test_absent_pause_and_flush_observation_do_not_prove_zero(self):
        e = n.NumericEvidence(); e.feed([row(), row(seq=2, observed=2000, heartbeat=2)])
        self.assertIsNone(e.overlap(1000000000, 1500000000, 2000)['observed_gc_pause_overlap_ns'])

    def test_latency_window_buckets_and_units(self):
        fields = dict(command='GET', start_epoch_ms=900, end_epoch_ms=1000, count=2,
            first_response_sum_ns=10, completion_sum_ns=20, first_response_max_ns=6, completion_max_ns=12)
        fields.update({f'{p}_bucket_{i}': 2 if i == 0 else 0 for p in ('first', 'completion') for i in range(5)})
        self.assertEqual(n.read(row('redis_client_window', **fields))['count'], 2)
        for change in ({'command': 'PRIVATE-CANARY'}, {'completion_sum_ns': 1}, {'first_bucket_0': 1}):
            with self.assertRaises(n.NumericFailure): n.read(row('redis_client_window', **(fields | change)))


class NumericObserverTests(unittest.TestCase):
    def test_fetch_failure_and_missing_observation_stop_without_raw_text(self):
        spec = importlib.util.spec_from_file_location('numeric_observer', Path(__file__).parents[1] / 'phase7-numeric-observer.py')
        observer = importlib.util.module_from_spec(spec); spec.loader.exec_module(observer)
        def fail(): raise OSError(13, 'PRIVATE-CANARY')
        for fetch in (fail, lambda: []):
            events, stops = [], []
            obj = observer.NumericObserver(fetch, events.append, stops.append)
            self.assertFalse(obj.sample(1000, 1))
            self.assertEqual(stops, ['observation_failed'])
            self.assertNotIn('PRIVATE-CANARY', json.dumps(events))


class NumericRetentionWindowTests(unittest.TestCase):
    def test_sixty_second_window_preserves_sequence_and_durable_sink_prefix(self):
        emitted=[];e=n.NumericEvidence(emitted.append)
        for seq in range(1,122):
            e.feed([row('event_loop_lag',seq,seq*1000,loop_number=1,scheduled_epoch_ms=seq*1000,lag_ns=10)])
        self.assertEqual(e.sequence,121)
        self.assertEqual(len(emitted),121)
        self.assertEqual(len(e.rows),61)
        self.assertEqual(e.rows[0]['observed_epoch_ms'],61000)
        with self.assertRaises(n.NumericFailure):e.feed([row(seq=123,observed=122000)])
        self.assertEqual(len(emitted),121)
    def test_burst_overflow_and_sink_failure_are_stops(self):
        e=n.NumericEvidence()
        for seq in range(1,8193):
            e.feed([row('event_loop_pending',seq,1000,loop_number=1)])
        with self.assertRaisesRegex(n.NumericFailure,'overflow'):
            e.feed([row('event_loop_pending',8193,1000,loop_number=1)])
        e=n.NumericEvidence(lambda value: (_ for _ in ()).throw(OSError(28,'PRIVATE-CANARY')))
        with self.assertRaisesRegex(n.NumericFailure,'logging'):e.feed([row()])

class ProducerFailureEvidenceTests(unittest.TestCase):
    def test_failed_heartbeat_is_strict_and_never_normal_evidence(self):
        emitted=[];e=n.NumericEvidence(emitted.append);e.bootstrap(row())
        with self.assertRaises(n.NumericFailure) as caught:
            e.feed([row(seq=2,observed=2000,heartbeat=2,failure='REPOSITORY',repository_bytes=16799855)])
        self.assertEqual(caught.exception.code,'numeric_producer_repository')
        self.assertEqual(caught.exception.producer_failure['repository_bytes'],16799855)
        self.assertEqual(caught.exception.producer_failure['repository_limit_bytes'],16777216)
        self.assertEqual(e.sequence,1);self.assertEqual(len(emitted),1)
        for changed in ({'private':'PRIVATE-CANARY'},{'repository_bytes':True},{'failure':'PRIVATE-CANARY'},
                        {'clock_after_ns':0},{'queued_records':8193}):
            with self.assertRaises(n.NumericFailure) as invalid:n.read(row(failure='REPOSITORY',**changed) if 'failure' not in changed else row(**changed))
            self.assertIsNone(invalid.exception.producer_failure)
