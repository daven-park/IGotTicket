import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import threading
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
    def test_follow_timeout_separated_from_snapshot_and_fence(self):
        source=self.source()
        args=source.follow_command('fixture-time')
        self.assertIn('--request-timeout=0',args)
        self.assertNotIn('--request-timeout=3s',args)
        self.assertIn('--follow',args)
        self.assertIn('--request-timeout=3s',source.prefix)
        with patch.object(s.subprocess,'run') as run:
            run.return_value.stdout=b'fixture'
            source.command(['get','pod','fixture-pod'])
            self.assertEqual(run.call_args.kwargs['timeout'],3)
            self.assertIn('--request-timeout=3s',run.call_args.args[0])

    def test_mock_kubectl_three_second_eof_versus_unbounded_follow_cleanup(self):
        # Actual child lifetime reproduces the client deadline; no HTTP or cloud traffic.
        code="import sys,time;limit=float(sys.argv[1]);start=time.monotonic();seq=20\nwhile limit==0 or time.monotonic()-start<limit:\n print('Phase7NumericMonitor : phase7_numeric '+sys.argv[2].replace('SEQ',str(seq)),flush=True);seq+=1;time.sleep(.1)\nprint('context deadline exceeded PRIVATE-CANARY',file=sys.stderr,flush=True);sys.exit(1)"
        encoded=row(seq=20).replace('"seq": 20','"seq": SEQ')
        self.assertIn('SEQ',encoded)
        process=subprocess.Popen([sys.executable,'-u','-c',code,'3',encoded],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        started=time.monotonic()
        stdout,stderr=process.communicate(timeout=6)
        self.assertGreaterEqual(time.monotonic()-started,3)
        self.assertEqual(process.returncode,1)
        self.assertIn(b'context deadline exceeded',stderr)
        self.assertGreater(len(stdout.splitlines()),20)
        source=self.source();original=subprocess.Popen
        def mock_kubectl(args,**kwargs):
            limit=next(arg.split('=',1)[1].removesuffix('s') for arg in args if arg.startswith('--request-timeout='))
            return original([sys.executable,'-u','-c',code,limit,encoded],**kwargs)
        source.command=lambda args:('Phase7NumericMonitor : phase7_numeric '+row(seq=20)+'\n').encode()
        try:
            with patch.object(s.subprocess,'Popen',side_effect=mock_kubectl):source.initialize()
            started=time.monotonic();values=[]
            while time.monotonic()-started<3.5:
                values.extend(source.poll());time.sleep(.05)
            self.assertIsNone(source.process.poll())
            self.assertIsNone(source.failure)
            self.assertGreater(len(values),25)
        finally:source.close()
        self.assertTrue(source.diagnostics()['owned_termination'])
        self.assertIsNotNone(source.process.poll())
        self.assertTrue(all(not thread.is_alive() for thread in source.threads))

    def test_genuine_eof_permission_and_stderr_are_fixed_and_private(self):
        source=o.source_module.PodLogSource('fixture','virtual-room-dev','fixture-pod')
        source.fence=lambda:None;source.last_receipt=source.clock()
        source.process=subprocess.Popen([sys.executable,'-u','-c',
            "import sys;print('Forbidden PRIVATE-CANARY',file=sys.stderr,flush=True);sys.exit(7)"],
            stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for target in (source.drain_stdout,source.drain_stderr):
            thread=threading.Thread(target=target);thread.start();source.threads.append(thread)
        source.process.wait(timeout=3)
        for thread in source.threads:thread.join(timeout=1)
        events=[];observer=o.NumericObserver(source.poll,events.append,lambda code:None,source)
        try:
            self.assertFalse(observer.sample(2000))
            diagnostic=events[-1]['source_diagnostics']
            self.assertEqual(events[-1]['code'],'numeric_eof')
            self.assertEqual(diagnostic['process_exit_code'],7)
            self.assertEqual(diagnostic['stderr_classes'],['forbidden'])
            self.assertFalse(diagnostic['owned_termination'])
            self.assertTrue(diagnostic['failure_utc'].endswith('+00:00'))
            self.assertNotIn('PRIVATE-CANARY',json.dumps(events))
            source.fail('numeric_raw_limit')
            self.assertEqual(source.failure,'numeric_eof')
        finally:observer.close()
        self.assertEqual(source.stderr_tail,b'')

    def test_snapshot_timeout_and_bounded_split_stderr_classification(self):
        source=self.source()
        with patch.object(s.subprocess,'run',side_effect=subprocess.CalledProcessError(4,['private'],stderr=b'Unauthorized PRIVATE-CANARY')):
            with self.assertRaises(s.reader.NumericFailure):source.command(['logs','fixture-pod'])
        source.classify_stderr(b'context dead');source.classify_stderr(b'line exceeded Client.Timeout')
        diagnostic=source.diagnostics()
        self.assertEqual(diagnostic['phase'],'snapshot')
        self.assertEqual(diagnostic['process_exit_code'],4)
        self.assertIn('unauthorized',diagnostic['stderr_classes'])
        self.assertIn('context_deadline_exceeded',diagnostic['stderr_classes'])
        self.assertNotIn('PRIVATE-CANARY',json.dumps(diagnostic))
        source.classify_stderr(b'X'*(s.MAX_STDERR+1))
        self.assertLessEqual(len(source.stderr_tail),64)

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

class FailureBoundaryTests(unittest.TestCase):
    def scenario(self, gap=False):
        source=o.source_module.PodLogSource('fixture','virtual-room-dev','fixture-pod')
        source.fence=lambda:None;source.last_sequence=20;source.last_receipt=source.clock()
        baseline=row(seq=20);source.snapshot_seen={20:json.loads(baseline)}
        source.append(json.loads(row('event_loop_pending',seq=21,observed=1500,loop_number=1)))
        if gap:source.append(json.loads(row('event_loop_pending',seq=23,observed=1500,loop_number=1)))
        try:o.reader.read(row(seq=24 if gap else 22,observed=2000,heartbeat=2,failure='REPOSITORY',repository_bytes=16799855))
        except o.reader.NumericFailure as error:source.fail(error.code,error=error)
        events=[];stops=[];observer=o.NumericObserver(source.poll,events.append,stops.append,source)
        observer.evidence.bootstrap(baseline)
        return source,observer,events,stops

    def test_valid_pending_prefix_survives_first_producer_failure(self):
        source,observer,events,stops=self.scenario()
        try:
            self.assertFalse(observer.sample(2000))
            self.assertEqual(stops,['observation_failed'])
            failure=events[-1];self.assertEqual(failure['code'],'numeric_producer_repository')
            self.assertEqual(observer.evidence.sequence,21)
            self.assertEqual(failure['sequence_gap_before_failure'],0)
            self.assertEqual(failure['producer_failure']['repository_bytes'],16799855)
            self.assertTrue(failure['source_diagnostics']['failure_utc'])
            source.fail('numeric_eof');self.assertEqual(source.failure,'numeric_producer_repository')
            self.assertFalse(observer.sample(2000,final=True))
            self.assertEqual(len([e for e in events if e['event']=='numeric_observation_failed']),1)
        finally:observer.close()

    def test_prefix_gap_stays_unknown_and_does_not_mask_first_cause(self):
        source,observer,events,stops=self.scenario(gap=True)
        try:
            self.assertFalse(observer.sample(2000));self.assertEqual(observer.evidence.sequence,21)
            self.assertEqual(events[-1]['code'],'numeric_producer_repository')
            self.assertEqual(events[-1]['sequence_gap_before_failure'],2)
            self.assertEqual(events[-1]['pending_validation_failure'],'numeric_sequence_gap')
            self.assertNotIn('PRIVATE-CANARY',json.dumps(events))
        finally:observer.close()

    def test_actual_follow_failure_retains_prefix_and_strips_private_log_prefix(self):
        source=o.source_module.PodLogSource('fixture','virtual-room-dev','fixture-pod')
        source.fence=lambda:None;source.last_sequence=20;source.last_receipt=source.clock()
        baseline=row(seq=20);source.snapshot_seen={20:json.loads(baseline)}
        lines=[row('event_loop_pending',seq=21,observed=1500,loop_number=1),
               row(seq=22,observed=2000,heartbeat=2,failure='REPOSITORY',repository_bytes=16799855)]
        payload=''.join('PRIVATE-CANARY Phase7NumericMonitor : phase7_numeric '+line+'\n' for line in lines)
        source.process=subprocess.Popen([sys.executable,'-u','-c','import sys;sys.stdout.write(sys.argv[1]);sys.stdout.flush()',payload],
            stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        events=[];stops=[];observer=o.NumericObserver(source.poll,events.append,stops.append,source)
        try:
            observer.evidence.bootstrap(baseline);source.drain_stdout();source.process.wait(timeout=3)
            self.assertFalse(observer.sample(2000));self.assertEqual(stops,['observation_failed'])
            self.assertEqual(events[-1]['code'],'numeric_producer_repository')
            self.assertEqual(events[-1]['producer_failure']['repository_bytes'],16799855)
            self.assertEqual(events[-1]['last_preserved_sequence'],21)
            self.assertEqual(events[-1]['sequence_gap_before_failure'],0)
            self.assertNotIn('PRIVATE-CANARY',json.dumps(events))
        finally:observer.close()

    def test_later_identity_error_cannot_hide_first_producer_failure(self):
        source,observer,events,stops=self.scenario()
        def changed():raise o.reader.NumericFailure('numeric_identity_changed')
        source.fence=changed
        try:
            self.assertFalse(observer.sample(2000))
            self.assertEqual(events[-1]['code'],'numeric_producer_repository')
            self.assertEqual(events[-1]['pending_validation_failure'],'numeric_identity_changed')
            self.assertEqual(events[-1]['last_preserved_sequence'],20)
        finally:observer.close()

    def test_sink_failure_during_salvage_does_not_report_pass_or_mask_cause(self):
        source,observer,events,stops=self.scenario()
        observer.evidence.sink=lambda value:(_ for _ in ()).throw(OSError('PRIVATE-CANARY'))
        try:
            self.assertFalse(observer.sample(2000))
            self.assertEqual(events[-2]['code'],'numeric_logging')
            self.assertEqual(events[-1]['last_preserved_sequence'],20)
            self.assertEqual(events[-1]['sequence_gap_before_failure'],1)
            self.assertEqual(events[-1]['code'],'numeric_producer_repository')
            self.assertNotIn('PRIVATE-CANARY',json.dumps(events))
        finally:observer.close()

class RepositoryContractVersionTests(unittest.TestCase):
    def test_legacy_runtime_stays_exact_and_new_profile_requires_bounded_chunk(self):
        profile=dict(schema_version=2,enabled=True,repository=c.REPOSITORY,spring_profile='dev',entrypoint_sha256='a'*64)
        self.assertEqual(c.options(profile),c.LEGACY_OPTIONS)
        self.assertNotIn('maxchunksize',c.options(profile))
        profile['schema_version']=3
        self.assertEqual(c.options(profile),c.OPTIONS)
        self.assertTrue(c.options(profile).endswith(',maxchunksize=1m'))
        self.assertEqual(c.options(None),c.AGENT_OPTIONS)
        for bad in (True,1,4,'3'):
            profile['schema_version']=bad
            with self.assertRaises(ValueError):c.options(profile)
