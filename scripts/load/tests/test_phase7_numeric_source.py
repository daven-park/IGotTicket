import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from test_phase7_numeric import row


def module(name, filename):
    spec=importlib.util.spec_from_file_location(name, Path(__file__).parents[1]/filename)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value

s=module('numeric_source_test','phase7-numeric-source.py')
o=module('numeric_observer_test','phase7-numeric-observer.py')
c=module('numeric_contract_test','phase7-numeric-contract.py')


class SourceTests(unittest.TestCase):
    def source(self):
        source=s.PodLogSource('fixture','virtual-room-dev','fixture-pod')
        source.fence=lambda:None
        source.last_sequence=20;source.last_receipt=source.clock()
        source.snapshot_seen={20:json.loads(row(seq=20))}
        return source

    def test_current_jvm_baseline_overlap_replay_and_later_gap(self):
        source=self.source();baseline=row(seq=20, heartbeat=90)
        evidence=s.reader.NumericEvidence();info=evidence.bootstrap(baseline)
        self.assertEqual(info['skipped_before_baseline'],19)
        source.snapshot_seen={20:json.loads(baseline)}
        source.append(json.loads(baseline));source.append(json.loads(row(seq=21, observed=2000, heartbeat=91)))
        evidence.feed(source.poll());evidence.ready(2000)
        self.assertEqual(evidence.sequence,21)
        source.append(json.loads(row(seq=23)))
        with self.assertRaisesRegex(s.reader.NumericFailure,'sequence_gap'):source.poll()

    def test_duplicate_conflict_eof_and_overflow_are_specific(self):
        source=self.source();source.append(json.loads(row(seq=20,loop_count=2)))
        with self.assertRaisesRegex(s.reader.NumericFailure,'duplicate_conflict'):source.poll()
        for failure in ('numeric_eof','numeric_raw_limit','numeric_reader_overflow'):
            source=self.source();source.failure=failure
            with self.assertRaisesRegex(s.reader.NumericFailure,failure):source.poll()
        source=self.source();source.pending.extend([{}]*s.MAX_PENDING);source.append({})
        self.assertEqual(source.failure,'numeric_reader_overflow')

    def test_identity_fence_restart_and_replacement(self):
        source=s.PodLogSource('fixture','virtual-room-dev','fixture-pod')
        status=dict(name='backend', ready=True,restartCount=0,containerID='fixture-container',imageID='fixture-image',state={'running':{'startedAt':'fixture-start'}})
        data=dict(metadata={'uid':'a'*8+'-'+'a'*4+'-'+'a'*4+'-'+'a'*4+'-'+'a'*12},status={'containerStatuses':[status]})
        source.command=lambda args:json.dumps(data).encode()
        source.fence();source.expected={'pod_uid':'replaced','image_id':'fixture-image'}
        with self.assertRaisesRegex(s.reader.NumericFailure,'identity_changed'):source.fence()
        source.expected=None;status['containerID']='replaced'
        with self.assertRaisesRegex(s.reader.NumericFailure,'identity_changed'):source.fence()
        status['restartCount']=1
        with self.assertRaisesRegex(s.reader.NumericFailure,'numeric_source'):source.fence()

    def test_parse_discards_private_prefix_and_rejects_selected_bad_row(self):
        self.assertIsNone(s.row(b'PRIVATE ordinary application log'))
        parsed=s.row(('PRIVATE Phase7NumericMonitor : phase7_numeric '+row()).encode())
        self.assertNotIn('PRIVATE',json.dumps(parsed))
        with self.assertRaises(s.reader.NumericFailure):s.row(b'Phase7NumericMonitor : phase7_numeric {"private":1}')

    def test_clock_step_jvm_change_and_missing_pairs_stop(self):
        for changed in (dict(clock_epoch_ms=1200),dict(jvm_start_epoch_ms=600),dict(clock_after_ns=2101000000)):
            evidence=s.reader.NumericEvidence();evidence.bootstrap(row(seq=80,heartbeat=50))
            with self.assertRaises(s.reader.NumericFailure):evidence.feed([row(seq=81,observed=2000,heartbeat=51,**changed)])
        with self.assertRaisesRegex(s.reader.NumericFailure,'clock_unknown'):
            evidence=s.reader.NumericEvidence();evidence.feed([row()]);evidence.ready(1000,1)

    def test_server_freshness_uses_bounded_server_time_and_no_exception_text(self):
        source=self.source();source.command=lambda args:b'1700000000\n'
        self.assertGreaterEqual(source.server_upper_epoch_ms(),1700000001000)
        source.command=lambda args:b'PRIVATE-CANARY'
        with self.assertRaisesRegex(s.reader.NumericFailure,'clock_unknown'):source.server_upper_epoch_ms()

    def test_failure_correlation_is_observed_union_and_unknown(self):
        events=[];observer=o.NumericObserver(lambda:[],events.append,lambda code:None)
        observer.evidence.feed([row(),row(seq=2,observed=2000,heartbeat=2)])
        observer.note(dict(event='request_server_evidence',request_id='a'*32,status=503,start_epoch_ms=1100,elapsed_us=100000))
        observer.correlate(2000,final=True)
        self.assertEqual(events[-1]['coverage'],'UNKNOWN')
        self.assertIsNone(events[-1]['observed_gc_pause_overlap_ns'])
        self.assertEqual(events[-1]['exclusive_cause'],'UNKNOWN')

    def test_adapter_preserves_fixed_source_failure_code(self):
        events=[];stops=[]
        def fail():raise o.source_module.reader.NumericFailure('numeric_eof')
        observer=o.NumericObserver(fail,events.append,stops.append)
        self.assertFalse(observer.sample(2000))
        self.assertEqual(observer.failure,'numeric_eof')
        self.assertEqual(events[-1]['code'],'numeric_eof')
        self.assertIn('epoch_seconds',events[-1])
        self.assertEqual(events[-1]['exception_class'],'NumericFailure')
        self.assertEqual(stops,['observation_failed'])

    def test_follow_before_empty_snapshot_retry_replay_and_owned_process_close(self):
        source=s.PodLogSource('fixture','virtual-room-dev','fixture-pod')
        source.fence=lambda:None
        first=row(seq=20,heartbeat=90);second=row(seq=21,observed=2000,heartbeat=91)
        message='Phase7NumericMonitor : phase7_numeric '
        code="import sys,time;print("+repr(message+first)+",flush=True);time.sleep(.2);print("+repr(message+second)+",flush=True);time.sleep(30)"
        source.follow_command=lambda since:[sys.executable,'-u','-c',code]
        calls=[]
        def snapshot(args):
            self.assertIsNotNone(source.process)
            calls.append(args)
            return b'' if len(calls)==1 else (message+first+'\n').encode()
        source.command=snapshot
        try:
            baseline=source.initialize();self.assertEqual(json.loads(baseline)['seq'],20)
            deadline=time.monotonic()+3;values=[]
            while time.monotonic()<deadline:
                values+=source.poll()
                if values:break
                time.sleep(.01)
            self.assertEqual([json.loads(v)['seq'] for v in values],[21])
        finally:source.close()
        self.assertIsNotNone(source.process.poll())
        self.assertTrue(all(not thread.is_alive() for thread in source.threads))
        self.assertGreaterEqual(len(calls),2)

    def test_numeric_runtime_contract_off_default_and_alias_rejection(self):
        self.assertIsNone(c.profile(None))
        entries=[dict(name='PHASE7_NUMERIC_ENABLED',value='true'),dict(name='PHASE7_NUMERIC_REPOSITORY',value=c.REPOSITORY),dict(name='SPRING_PROFILES_ACTIVE',value='dev')]
        self.assertTrue(c.environment(entries,True))
        for extra in (dict(name='phase7.numeric.enabled',value='true'),dict(name='PHASE7_NUMERIC_ENABLED',value='true'),dict(name='PHASE7_NUMERIC_UNKNOWN',value='true')):
            self.assertFalse(c.environment(entries+[extra],True))
        self.assertFalse(c.environment(entries,False))
        self.assertTrue(c.environment([],False))
