"""VM-only regression: real child pipes with a credential-free fake kubectl."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from test_phase7_evidence_observer import e, g, r, client, logs, FakeRequestSource, NONCE

spec = importlib.util.spec_from_file_location('request_source_test', Path(__file__).parents[1] / 'phase7-request-source.py')
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

FIXTURE = r'''
import json,sys,time,pathlib
mode=pathlib.Path(sys.argv[1]).read_text();args=sys.argv[2:]
if args[0]=='get':
 print(json.dumps({'metadata':{'uid':('b' if mode=='identity' else 'a')*8+'-aaaa-aaaa-aaaa-'+'a'*12},
  'status':{'containerStatuses':[{'name':'backend','ready':True,'restartCount':int(mode=='restart'),
   'containerID':'containerd://same','imageID':'sha256:same','state':{'running':{'startedAt':'2026-10-15T00:00:00Z'}}}]}}))
elif '--follow' in args:
 if mode=='forbidden':
  sys.stderr.write('Forbid');sys.stderr.flush();time.sleep(.02);sys.stderr.write('den PRIVATE-CANARY\n');sys.exit(1)
 if mode=='silent':time.sleep(30);sys.exit(0)
 print('unrelated PRIVATE-CANARY',flush=True)
 if mode=='partial':sys.stdout.write('phase7_request event=BE');sys.stdout.flush();sys.exit(0)
 if mode=='eof':sys.exit(0)
 if mode=='line':print('x'*65537,flush=True)
 if mode=='overflow':
  for i in range(20):print('phase7_request event=BEGIN request_id='+format(i+1,'032x')+' epoch_ms=1792027721000',flush=True)
 if mode in ('rotation','overlap','conflict'):
  for i in range(1,11):
   nonce=format(i,'032x')
   print('PRIVATE-CANARY phase7_request event=BEGIN request_id='+nonce+' epoch_ms=1792027721000',flush=True)
   print('phase7_request event=END request_id='+nonce+' status=201 elapsed_us=20000 completion=RETURNED',flush=True)
 time.sleep(30)
else:
 if mode=='snapshot_cap':print('x'*200,flush=True)
 if mode in ('overlap','conflict'):
  print('phase7_request event=BEGIN request_id='+format(1,'032x')+' epoch_ms='+('1792027721001' if mode=='conflict' else '1792027721000'))
  print('phase7_request event=END request_id='+format(1,'032x')+' status=201 elapsed_us=20000 completion=RETURNED')
 # rotation: current snapshot no longer contains the ten older requests.
'''


@unittest.skipUnless(os.path.isdir('/proc'), 'Linux load VM required')
class RequestSourceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.script = self.root/'kubectl.py'; self.script.write_text(FIXTURE)
        self.mode = self.root/'mode'; self.mode.write_text('rotation')
        self.sources = []

    def tearDown(self):
        for source in self.sources:
            source.close()
            self.assertIsNotNone(source.process.poll() if source.process else 0)
            self.assertTrue(all(not thread.is_alive() for thread in source.threads))
        self.tmp.cleanup()

    def source(self, mode='rotation'):
        self.mode.write_text(mode)
        source = s.RequestLogSource('reviewed', 'backend')
        source.prefix = [sys.executable, str(self.script), str(self.mode)]
        self.sources.append(source)
        return source

    def wait_failure(self, source):
        deadline = time.monotonic()+3
        while not source.failure and time.monotonic()<deadline:time.sleep(.01)
        self.assertIsNotNone(source.failure)

    def test_rotation_snapshot_loses_ten_follow_preserves_all_late_client_nonces(self):
        source = self.source();source.initialize()
        emitted=[];observer=e.RequestEvents('reviewed','backend',emitted.append,source=source)
        observer()  # server events precede client registration
        for i in range(1,11):observer.note(client(nonce=format(i,'032x')))
        result=observer(final=True)
        self.assertEqual((result['arrivals'],result['completions'],result['pending_requests']),(10,10,0))
        self.assertEqual(len(emitted),10)
        self.assertNotIn('PRIVATE',json.dumps(emitted))
        self.assertEqual(source.overlap,{})
        self.assertIn('--request-timeout=0',s.RequestLogSource('reviewed','backend').follow_command('stamp'))

    def test_snapshot_overlap_exactly_once_and_conflict_fails(self):
        source=self.source('overlap');source.initialize()
        self.assertEqual(len(source.poll()),20)
        self.assertEqual(source.overlap,{})
        source=self.source('conflict');source.initialize()
        with self.assertRaisesRegex(s.RequestSourceFailure,'duplicate_conflict'):source.poll()

    def test_real_eof_partial_tail_forbidden_and_failure_diagnostics_survive_bridge(self):
        for mode, reason in [('eof','eof'),('partial','partial_tail'),('forbidden','eof')]:
            source=self.source(mode)
            try:source.initialize()
            except s.RequestSourceFailure:pass
            self.wait_failure(source)
            self.assertEqual(source.failure,'request_event_'+reason)
            observer=e.RequestEvents('reviewed','backend',source=source)
            with self.assertRaises(g.ObservationFailure) as error:g.observed_call('requests',observer)
            safe=r.safe_error(error.exception)
            detail=safe['diagnostic']['request_source']
            self.assertIn('failure_utc',detail)
            self.assertTrue(detail['failure_locations'])
            if mode=='forbidden':
                self.assertIn('forbidden',detail['stderr_classes'])
                self.assertEqual(detail['process_exit_code'],1)
            self.assertNotIn('PRIVATE',json.dumps(safe))
            source.close()

    def test_line_queue_raw_and_snapshot_bounds(self):
        for mode, patchname, limit, reason in [('line','MAX_LINE',65536,'line_limit'),
                ('overflow','MAX_EVENTS',2,'reader_overflow'),('rotation','MAX_RATE',32,'raw_limit'),
                ('snapshot_cap','MAX_SNAPSHOT',128,'truncation_risk')]:
            with patch.object(s,patchname,limit):
                source=self.source(mode)
                try:source.initialize()
                except s.RequestSourceFailure:pass
                self.wait_failure(source)
                self.assertEqual(source.failure,'request_event_'+reason)
                detail=source.diagnostics()
                self.assertGreater(detail['actual'],detail['limit'])
                if patchname=='MAX_EVENTS':self.assertLessEqual(len(source.pending),limit)
                source.close()

    def test_identity_restart_and_expected_fence_fail_closed(self):
        for mode in ('identity','restart'):
            source=self.source();source.initialize();source.poll()
            self.mode.write_text(mode)
            with self.assertRaises(s.RequestSourceFailure):source.poll()
            self.assertEqual(source.failure,'request_event_identity_changed' if mode=='identity' else 'request_event_source')
            source.close()
        source=self.source();source.expected={'pod_uid':'other','image_id':'sha256:same'}
        with self.assertRaisesRegex(s.RequestSourceFailure,'identity_changed'):source.initialize()
        self.assertIsNone(source.process)

    def test_silent_follow_and_thread_creation_failure_clean_owned_process(self):
        source=self.source('silent')
        with self.assertRaisesRegex(s.RequestSourceFailure,'not_ready'):source.initialize()
        self.assertIsNotNone(source.process.poll())
        source=self.source()
        original=s.threading.Thread.start
        calls=[]
        def start(thread):
            calls.append(1)
            if len(calls)==2:raise RuntimeError('PRIVATE-CANARY')
            return original(thread)
        with patch.object(s.threading.Thread,'start',start):
            with self.assertRaisesRegex(s.RequestSourceFailure,'source'):source.initialize()
        self.assertTrue(all(not t.is_alive() for t in source.threads))
        self.assertIsNotNone(source.process.poll())

    def test_unknown_schema_never_preserves_raw_line(self):
        source=self.source()
        with self.assertRaisesRegex(s.RequestSourceFailure,'schema'):source.parse(b'PRIVATE phase7_request event=SECRET token=PRIVATE')
        self.assertNotIn('PRIVATE',json.dumps(source.diagnostics()))

    def test_finite_command_timeout_is_bounded(self):
        source=self.source()
        source.prefix=[sys.executable,'-c','import time;time.sleep(30)']
        began=time.monotonic()
        with self.assertRaisesRegex(s.RequestSourceFailure,'timeout'):source.fence()
        self.assertLess(time.monotonic()-began,5)


class RequestCorrelationTests(unittest.TestCase):
    def observer(self):
        source=FakeRequestSource()
        return e.RequestEvents('context','backend',source=source),source

    def test_partial_end_and_real_missing_remain_failure(self):
        observer,source=self.observer();observer.note(client())
        source.feed(logs().splitlines(keepends=True)[-1])
        with self.assertRaisesRegex(e.EvidenceFailure,'coverage_incomplete'):observer(final=True)
        self.assertEqual(observer.metrics()['arrivals'],0)

    def test_bad_order_duplicate_unknown_expiry_and_bounded_growth(self):
        for raw in [logs()+logs(),logs().splitlines(keepends=True)[-1]+logs()]:
            observer,source=self.observer();observer.note(client());source.feed(raw)
            with self.assertRaisesRegex(e.EvidenceFailure,'schema'):observer()
        observer,source=self.observer();source.feed(logs());observer()
        with patch.object(e.time,'time',return_value=time.time()+41):
            with self.assertRaisesRegex(e.EvidenceFailure,'unregistered_expired'):observer()
        observer,source=self.observer();observer.MAX_PENDING=1
        source.feed(logs()+logs(nonce='b'*32))
        with self.assertRaisesRegex(e.EvidenceFailure,'pending_limit'):observer()
        self.assertEqual(len(observer.server),1)

    def test_grace_missing_completion_and_normal_duplicate_client_latch(self):
        observer,source=self.observer();observer.note(client());source.feed(logs(end=False));observer()
        with patch.object(e.time,'time',return_value=time.time()+41):
            with self.assertRaisesRegex(e.EvidenceFailure,'coverage_incomplete'):observer()
        observer,source=self.observer();observer.note(client());source.feed(logs());observer()
        observer.note(client())
        with self.assertRaisesRegex(e.EvidenceFailure,'duplicate_client'):observer()

    def test_gke_close_finally_closes_numeric_even_when_request_close_raises(self):
        observer=g.GkeObserver.__new__(g.GkeObserver)
        class Closing:
            closed=False
            def close(self):self.closed=True
        class Failing:
            def close(self):raise OSError('PRIVATE')
        observer.requests=Failing();observer.numeric=Closing()
        with self.assertRaises(OSError):observer.close()
        self.assertTrue(observer.numeric.closed)

    def test_same_failure_recovery_does_not_reconnect_or_erase_first_reason(self):
        observer,source=self.observer();source.failure='request_event_eof'
        for final in (False,False,True):
            with self.assertRaisesRegex(e.EvidenceFailure,'request_event_eof'):observer(final=final)
        self.assertEqual(source.failure,'request_event_eof')

    def test_recent_nonce_budget_expires_without_forgetting_pending_coverage(self):
        observer,source=self.observer();observer.MAX_RECENT=1
        observer.note(client());source.feed(logs());observer()
        now=time.time()
        with patch.object(e.time,'time',return_value=now+41):
            observer.note(client(nonce='b'*32,started=now+41))
            source.feed(logs(nonce='b'*32));result=observer()
        self.assertEqual(result['completions'],2)
        self.assertEqual(len(observer.recent),1)

    def test_safe_diagnostics_reject_arbitrary_fields_and_locations(self):
        value=g.env.runner.diagnostics.safe_diagnostic(dict(category='contract_error',request_source=dict(
            phase='PRIVATE',failure_utc='PRIVATE',argv='PRIVATE',stderr_classes=['forbidden','PRIVATE'],
            actual=float('nan'),limit=2,failure_locations=[dict(file='PRIVATE',function='PRIVATE',line=1)])))
        self.assertNotIn('PRIVATE',json.dumps(value))
        self.assertEqual(value['request_source']['limit'],2)
