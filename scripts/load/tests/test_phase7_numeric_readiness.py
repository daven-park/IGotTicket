"""VM-only numeric diagnostic checks; no network, accounts or load."""
import importlib.util
import json
from pathlib import Path
import unittest


def module(name, filename):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).parents[1]/filename)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


o=module('readiness_observer','phase7-numeric-observer.py')
n=o.reader
s=o.source_module


def row(seq=1,observed=10000,**changes):
    value=dict(schema_version=2,kind='heartbeat',seq=seq,observed_epoch_ms=observed,
        heartbeat=seq,failure='NONE',jfr_flush_epoch_ms=observed-500,repository_bytes=1024,
        loop_count=2,queued_records=0,jvm_start_epoch_ms=500,clock_epoch_ms=observed,
        clock_before_ns=observed*1000000,clock_after_ns=observed*1000000+100)
    value.update(changes);return json.dumps(value)


def evidence(**changes):
    value=n.NumericEvidence();value.feed([row(),row(2,11000,**changes)]);return value


class ReadinessDiagnosticTests(unittest.TestCase):
    def failure(self,upper,**changes):
        value=evidence(**changes)
        with self.assertRaises(n.NumericFailure) as caught:value.ready(upper)
        self.assertEqual(caught.exception.code,'numeric_not_ready')
        result=caught.exception.readiness_diagnostic
        self.assertEqual(result['heartbeat_sequence'],2)
        self.assertEqual(result['server_upper_epoch_ms'],upper)
        self.assertEqual(result['heartbeat_limit_ms'],5000)
        return result

    def test_normal_and_exact_five_second_boundary_keep_existing_behavior(self):
        value=evidence(jfr_flush_epoch_ms=11000)
        self.assertTrue(value.ready(16000))
        self.assertTrue(evidence().ready(12000))
        with self.assertRaises(n.NumericFailure) as caught:value.ready(16001)
        self.assertTrue(caught.exception.readiness_diagnostic['observed_stale'])

    def test_observed_stale_has_actual_ages_and_fixed_flags(self):
        result=self.failure(17000)
        self.assertEqual(result['observed_age_ms'],6000)
        self.assertEqual(result['flush_age_ms'],6500)
        self.assertTrue(result['observed_stale']);self.assertTrue(result['flush_stale'])
        self.assertFalse(result['observed_future']);self.assertEqual(result['heartbeat_failure'],'NONE')

    def test_flush_only_stale_is_distinct_from_observation_age(self):
        result=self.failure(11500,jfr_flush_epoch_ms=6000)
        self.assertEqual(result['observed_age_ms'],500);self.assertEqual(result['flush_age_ms'],5500)
        self.assertFalse(result['observed_stale']);self.assertTrue(result['flush_stale'])

    def test_future_observation_retains_negative_age(self):
        result=self.failure(10999)
        self.assertEqual(result['observed_age_ms'],-1);self.assertTrue(result['observed_future'])
        self.assertFalse(result['flush_future']);self.assertFalse(result['observed_stale'])

    def test_zero_loop_and_missing_flush_are_distinct_fixed_flags(self):
        result=self.failure(11500,loop_count=0)
        self.assertTrue(result['loop_count_zero']);self.assertFalse(result['jfr_flush_missing'])
        result=self.failure(11500,jfr_flush_epoch_ms=0)
        self.assertTrue(result['jfr_flush_missing']);self.assertFalse(result['loop_count_zero'])

    def test_missing_heartbeat_is_explicit_with_no_fabricated_timestamps(self):
        value=n.NumericEvidence();value.clock_error_ms=1
        with self.assertRaises(n.NumericFailure) as caught:value.ready(1000)
        result=caught.exception.readiness_diagnostic
        self.assertTrue(result['heartbeat_missing']);self.assertNotIn('heartbeat_sequence',result)
        self.assertNotIn('observed_age_ms',result)

    def test_allowlist_discards_strings_unknown_nested_values_and_nonfinite(self):
        result=n.safe_readiness_diagnostic(dict(server_upper_epoch_ms='PRIVATE_CANARY',
            heartbeat_sequence=True,observed_age_ms=-3,heartbeat_failure='PRIVATE_CANARY',
            flush_stale='PRIVATE_CANARY',roundtrip_ms=float('nan'),unknown={'secret':'PRIVATE_CANARY'}))
        self.assertEqual(result,{'observed_age_ms':-3})
        self.assertIsNone(n.safe_readiness_diagnostic('PRIVATE_CANARY'))

    def test_original_seconds_clock_formula_is_recorded_without_new_latency_logic(self):
        values=iter([1.0,1.125]);source=s.PodLogSource('fixture','virtual-room-dev','fixture-pod',clock=lambda:next(values))
        source.command=lambda args:b'1700000000\n'
        self.assertEqual(source.server_upper_epoch_ms(),1700000001125)
        self.assertEqual(source.last_clock_diagnostic,dict(raw_date_seconds=1700000000,
            roundtrip_ms=125.0,clock_derived_upper_epoch_ms=1700000001125))

    def test_failed_sink_combines_only_matching_probe_and_rejects_raw_payload(self):
        events=[];value=o.NumericObserver(lambda:[],events.append,lambda code:None)
        value.evidence=evidence(jfr_flush_epoch_ms=6000)
        source=type('Source',(),{})();value.source=source
        source.last_clock_diagnostic=dict(raw_date_seconds=10,roundtrip_ms=500.5,
            clock_derived_upper_epoch_ms=11500,secret='PRIVATE_CANARY',flush_stale=False)
        self.assertFalse(value.sample(11500))
        event=events[-1];self.assertEqual(event['code'],'numeric_not_ready')
        diagnostic=event['readiness_diagnostic'];self.assertTrue(diagnostic['flush_stale'])
        self.assertEqual(diagnostic['raw_date_seconds'],10);self.assertEqual(diagnostic['roundtrip_ms'],500.5)
        self.assertNotIn('PRIVATE_CANARY',json.dumps(events))

    def test_stale_probe_cannot_be_misattributed_to_current_failure(self):
        events=[];value=o.NumericObserver(lambda:[],events.append,lambda code:None)
        value.evidence=evidence(jfr_flush_epoch_ms=6000)
        source=type('Source',(),{})();value.source=source
        source.last_clock_diagnostic=dict(raw_date_seconds=9,roundtrip_ms=500,
            clock_derived_upper_epoch_ms=10500)
        self.assertFalse(value.sample(11500))
        self.assertNotIn('raw_date_seconds',events[-1]['readiness_diagnostic'])

    def test_dynamic_exception_diagnostic_cannot_expose_canary(self):
        events=[];value=o.NumericObserver(lambda:[],events.append,lambda code:None)
        error=n.NumericFailure('numeric_not_ready');error.readiness_diagnostic=dict(
            heartbeat_failure='PRIVATE_CANARY',server_upper_epoch_ms={'token':'PRIVATE_CANARY'},
            observed_stale='PRIVATE_CANARY',roundtrip_ms=float('inf'))
        value.failed(error)
        self.assertIsNone(events[-1]['readiness_diagnostic'])
        self.assertNotIn('PRIVATE_CANARY',json.dumps(events))
