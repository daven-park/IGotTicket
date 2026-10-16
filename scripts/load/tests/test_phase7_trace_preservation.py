import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

s = importlib.util.spec_from_file_location('preservation', Path(__file__).parents[1]/'preserve-phase7-traces.py')
p = importlib.util.module_from_spec(s); s.loader.exec_module(p)
from test_phase7_trace_stream import roles, line, ID, UID
IDENTITY = dict(pod_uid=UID, counter_epoch=UID, source_revision='1'*40,
                nonce_evidence_sha256=p.retention.digest(p.retention.encode([ID])))


class Source:
    def __init__(self, raw=None):
        self.raw = roles() if raw is None else raw
        self.time = 0
        self.calls = 0
        self.reads = []
        self.change = None
        self.counter_count = 4
    def snapshot(self, timeout):
        self.calls += 1
        result = dict(identity=dict(IDENTITY), files=[dict(name='trace.jsonl',identity='1:1',size=len(self.raw))],
                      counters=dict(accepted=self.counter_count,sent=self.counter_count,refused=0,failed=0,receiver_failed=0,filtered=0))
        if self.change: self.change(result, self.calls)
        return result
    def read(self, file, offset, count, timeout):
        self.reads.append((offset,count,timeout))
        return self.raw[offset:offset+count]


class PreservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='phase7-preservation-')
        self.root = Path(self.temp.name)
        self.evidence = self.root/'evidence'; self.evidence.mkdir(mode=0o700)
        self.source = Source()
    def tearDown(self):self.temp.cleanup()
    def run_preserve(self, **kw):
        return p.preserve(self.source,self.evidence,[ID],dict(IDENTITY),clock=lambda:self.source.time,**kw)
    def verify(self, result):
        return p.verify_evidence(self.evidence,IDENTITY,result['manifest_sha256'])
    def assert_failure(self,result,code):
        self.assertFalse(result['passed']);self.assertFalse(result['durable_snapshot'])
        self.assertEqual(result['code'],'preservation_'+code)
        self.assertFalse(result['durable_ack']);self.assertFalse(result['rollout_ready'])
    def test_full_reread_fsync_reopen_and_independent_receipt_no_mutation(self):
        raw=self.source.raw
        with patch.object(p.retention.os,'fsync',wraps=os.fsync) as sync:
            result=self.run_preserve()
        self.assertTrue(result['passed']);self.assertTrue(result['durable_snapshot'])
        self.assertEqual(self.verify(result)['payload_sha256'],result['payload_sha256'])
        self.assertGreaterEqual(sync.call_count,4)
        self.assertEqual(self.source.reads[0][0],0)
        self.assertEqual(result['unpreserved_bytes'],0)
        self.assertTrue(result['files'][0]['validated_entire_file'])
        self.assertEqual(self.source.raw,raw)
        self.assertFalse(result['durable_ack']);self.assertFalse(result['rollout_ready'])
        self.assertEqual(result['deletion_count'],0)
        text=''.join(f.read_text() for f in self.evidence.iterdir())
        self.assertNotIn('traceId',text);self.assertNotIn('resourceSpans',text)
        self.assertEqual(str(p.PreservationFailure('PRIVATE-CANARY')),'preservation_input')
    def test_bounded_chunks_cross_lines(self):
        with patch.object(p.stream,'CHUNK_BYTES',79):result=self.run_preserve()
        self.assertTrue(result['passed']);self.assertGreater(len(self.source.reads),4)
        self.assertTrue(all(count<=79 for _,count,_ in self.source.reads))
    def test_actual_filesystem_source_is_preserved_and_closed(self):
        path=self.root/'trace.jsonl';path.write_bytes(roles());before=path.stat()
        source=Source();original=source.snapshot
        def snapshot(timeout):
            result=original(timeout);meta=path.stat()
            result['files'][0].update(identity=f'{meta.st_dev}:{meta.st_ino}',size=meta.st_size)
            return result
        def read(file,offset,count,timeout):
            with path.open('rb') as handle:
                handle.seek(offset);return handle.read(count)
        source.snapshot=snapshot;source.read=read
        result=p.preserve(source,self.evidence,[ID],IDENTITY)
        self.assertTrue(result['passed']);self.assertEqual(path.read_bytes(),roles())
        self.assertEqual(path.stat().st_ino,before.st_ino);self.assertEqual(path.stat().st_mtime_ns,before.st_mtime_ns)
        self.verify(result)
    def test_cross_file_parents_and_empty_active_file_have_full_hashes(self):
        raw={'trace-2026-size.jsonl':line('1'*16,'db.acquire','b'*16)+line('2'*16,'db.query','b'*16),
             'trace-2027-size.jsonl':line()+line('3'*16,'redis.command','b'*16),'trace.jsonl':b''}
        source=Source()
        def snapshot(timeout):
            return dict(identity=dict(IDENTITY),files=[dict(name=n,identity=f'1:{i}',size=len(v)) for i,(n,v) in enumerate(raw.items())],
                        counters=dict(accepted=4,sent=4,refused=0,failed=0,receiver_failed=0,filtered=0))
        source.snapshot=snapshot;source.read=lambda f,o,c,t:raw[f['name']][o:o+c]
        result=p.preserve(source,self.evidence,[ID],IDENTITY)
        self.assertTrue(result['passed']);self.assertTrue(all(f['validated_entire_file'] for f in result['files']))
        self.assertEqual(result['files'][-1]['read_content_sha256'],p.retention.digest(b''));self.verify(result)
    def test_deadline_after_manifest_sync_is_not_pass(self):
        original=p.retention.atomic_verified
        def write(path,value):
            digest=original(path,value)
            if path.name=='preservation-manifest.json':self.source.time=61
            return digest
        with patch.object(p.retention,'atomic_verified',side_effect=write):result=self.run_preserve()
        self.assert_failure(result,'budget');self.assertEqual(self.verify(result)['code'],result['code'])
    def test_changed_identity_inventory_growth_rotation_and_counter(self):
        cases=[('identity_changed',lambda r:r['identity'].update(counter_epoch='2'*8+'-2222-2222-2222-'+'2'*12)),
               ('inventory_changed',lambda r:r['files'][0].update(identity='1:2')),
               ('inventory_changed',lambda r:r['files'][0].update(size=r['files'][0]['size']+1)),
               ('inventory_changed',lambda r:r['files'][0].update(name='trace-2026-size.jsonl')),
               ('counters_changed',lambda r:r['counters'].update(sent=5))]
        for code,change in cases:
            with self.subTest(code=code),tempfile.TemporaryDirectory(dir=self.root) as d:
                os.chmod(d,0o700)
                source=Source();source.change=lambda r,n:change(r) if n>=3 else None
                result=p.preserve(source,d,[ID],IDENTITY)
                self.assert_failure(result,code);self.assertTrue(result['prefix_durable'])
                self.assertEqual(p.verify_evidence(d,IDENTITY,result['manifest_sha256'])['code'],result['code'])
    def test_late_source_change_during_payload_sync_is_caught(self):
        original=p.retention.atomic_verified
        def write(path,value):
            digest=original(path,value)
            if path.name=='preserved-spans.json':
                self.source.change=lambda r,n:r['counters'].update(accepted=5)
            return digest
        with patch.object(p.retention,'atomic_verified',side_effect=write):result=self.run_preserve()
        self.assert_failure(result,'counters_changed');self.assertEqual(self.verify(result)['code'],result['code'])
    def test_partial_tail_retains_prefix_and_unread_byte_range(self):
        self.source.raw=roles()+line()[:30]
        result=self.run_preserve();self.assert_failure(result,'partial_tail')
        self.assertEqual(result['span_count'],4);self.assertEqual(result['unpreserved_bytes'],30)
        self.assertEqual(result['validated_bytes'],len(roles()));self.verify(result)
    def test_sensitive_line_never_reaches_disk_and_prefix_survives(self):
        bad=json.loads(line());bad['resourceSpans'][0]['scopeSpans'][0]['spans'][0]['attributes']=[{'key':'PRIVATE-CANARY'}]
        self.source.raw=roles()+json.dumps(bad).encode()+b'\n'
        result=self.run_preserve();self.assert_failure(result,'schema');self.assertEqual(result['span_count'],4)
        self.assertNotIn('PRIVATE-CANARY',''.join(f.read_text() for f in self.evidence.iterdir()))
        self.verify(result)
    def test_unknown_nonce_and_duplicate_conflict_are_not_persisted(self):
        for raw,code in ((line(nonce='f'*32),'unknown_nonce'),(line(end=5),'duplicate_conflict'),(line(),'duplicate')):
            with self.subTest(code=code),tempfile.TemporaryDirectory(dir=self.root) as d:
                source=Source(roles()+raw);result=p.preserve(source,d,[ID],IDENTITY)
                self.assert_failure(result,code);self.assertEqual(result['span_count'],4)
    def test_rejects_duplicate_keys_nonfinite_private_metadata_and_shape(self):
        for raw in (b'{"resourceSpans":[],"resourceSpans":[]}\n',b'{"resourceSpans":NaN}\n',b'{"resourceSpans":null}\n'):
            with self.subTest(raw=raw),tempfile.TemporaryDirectory(dir=self.root) as d:
                result=p.preserve(Source(raw),d,[ID],IDENTITY);self.assert_failure(result,'schema')
    def test_roles_required_for_each_nonce(self):
        other='c'*32;ids=[ID,other];identity=dict(IDENTITY,nonce_evidence_sha256=p.retention.digest(p.retention.encode(sorted(ids))))
        source=Source(roles()+line(nonce=other));source.counter_count=5
        original=source.snapshot
        def snapshot(timeout):
            r=original(timeout);r['identity']=identity;return r
        source.snapshot=snapshot
        result=p.preserve(source,self.evidence,ids,identity)
        self.assert_failure(result,'roles');self.assertEqual(result['coverage']['missing_role_nonces'],[other])
    def test_orphan_missing_nonce_and_counter_mismatch(self):
        for raw,code in ((line('c'*16,'db.query','d'*16),'coverage'),(b'{"resourceSpans":[]}\n','coverage'),(roles(),'counter_mismatch')):
            with self.subTest(code=code),tempfile.TemporaryDirectory(dir=self.root) as d:
                source=Source(raw);source.counter_count=9
                result=p.preserve(source,d,[ID],IDENTITY);self.assert_failure(result,code)
    def test_counter_failure_and_reset_detected(self):
        self.source.change=lambda r,n:r['counters'].update(failed=1)
        self.assert_failure(self.run_preserve(),'counter_mismatch')
    def test_lazy_missing_counter_is_unknown_and_safe_contents_survive(self):
        self.source.change=lambda r,n:r['counters'].update(failed=None)
        result=self.run_preserve();self.assert_failure(result,'counter_unknown')
        self.assertEqual(result['span_count'],4);self.assertEqual(result['unpreserved_bytes'],0)
        self.assertTrue(result['prefix_durable']);self.verify(result)
    def test_pinned_semantics_and_full_conservation_allow_qualified_snapshot(self):
        def change(r,n):
            r['counters']['failed']=None;r['counter_provenance']=dict(p.counter_contract.PROVENANCE)
        self.source.change=change
        result=self.run_preserve();self.assertTrue(result['passed']);self.verify(result)
        self.assertEqual(result['counter_assessment'],p.counter_contract.ASSESSMENT)
        payload=json.loads((self.evidence/'preserved-spans.json').read_text())
        self.assertIsNone(payload['snapshot']['counters']['failed'])
        self.assertFalse(result['durable_ack']);self.assertFalse(result['rollout_ready'])
    def test_proof_never_overrides_other_missing_failure_or_count_mismatch(self):
        for updates,code in (({'refused':None},'counter_unknown'),({'filtered':1},'counter_mismatch'),({'sent':3},'counter_mismatch')):
            with self.subTest(updates=updates),tempfile.TemporaryDirectory(dir=self.root) as d:
                source=Source()
                def change(r,n):
                    r['counters'].update(failed=None,**updates);r['counter_provenance']=dict(p.counter_contract.PROVENANCE)
                source.change=change;result=p.preserve(source,d,[ID],IDENTITY)
                self.assert_failure(result,code)
    def test_proof_tampering_or_disappearance_cannot_pass_reopen(self):
        def change(r,n):
            r['counters']['failed']=None;r['counter_provenance']=dict(p.counter_contract.PROVENANCE)
        self.source.change=change;result=self.run_preserve()
        payload=json.loads((self.evidence/'preserved-spans.json').read_text())
        payload['snapshot']['counter_provenance']['collector_config_sha256']='0'*64
        p.retention.atomic_verified(self.evidence/'preserved-spans.json',payload)
        with self.assertRaises(p.PreservationFailure):self.verify(result)
    def test_late_provenance_change_preserves_original_failure(self):
        def change(r,n):
            r['counters']['failed']=None
            if n < 3:r['counter_provenance']=dict(p.counter_contract.PROVENANCE)
        self.source.change=change
        self.assert_failure(self.run_preserve(),'counters_changed')
    def test_unreviewed_or_inconsistent_provenance_rejected_before_read(self):
        for patch in ({'collector_config_sha256':'0'*64},{'contract':'unreviewed'},{'unexpected':True}):
            with self.subTest(patch=patch),tempfile.TemporaryDirectory(dir=self.root) as d:
                source=Source()
                def change(r,n):
                    r['counters']['failed']=None;r['counter_provenance']=dict(p.counter_contract.PROVENANCE,**patch)
                source.change=change;result=p.preserve(source,d,[ID],IDENTITY)
                self.assert_failure(result,'snapshot');self.assertEqual(source.reads,[])
    def test_size_capacity_line_and_budget_limits(self):
        with patch.object(p,'MAX_BYTES',10):self.assert_failure(self.run_preserve(),'snapshot')
        # Failed preflight writes a failure snapshot, so each retry uses a fresh destination.
        self.evidence=self.root/'e2';self.evidence.mkdir(mode=0o700)
        with patch.object(p,'MAX_SPANS',2):self.assert_failure(self.run_preserve(),'capacity')
        self.evidence=self.root/'e3';self.evidence.mkdir(mode=0o700)
        with patch.object(p.stream,'LINE_BYTES',20):self.assert_failure(self.run_preserve(),'line')
        self.evidence=self.root/'e4';self.evidence.mkdir(mode=0o700)
        original=self.source.read
        def slow(*args):self.source.time+=61;return original(*args)
        self.source.read=slow;self.assert_failure(self.run_preserve(),'budget')
    def test_first_failure_survives_sink_failure(self):
        self.source.raw=roles()+b'bad\n'
        with patch.object(p.retention,'atomic_verified',side_effect=OSError(28,'PRIVATE-CANARY')):result=self.run_preserve()
        self.assert_failure(result,'schema');self.assertTrue(result['evidence_write_failure'])
        self.assertEqual(result['evidence_diagnostic']['errno'],28)
        self.assertNotIn('PRIVATE-CANARY',json.dumps(result));self.assertEqual(list(self.evidence.iterdir()),[])
    def test_sink_failure_never_yields_receipt_even_if_manifest_renamed(self):
        original=p.retention.atomic_verified
        def write(path,value):
            digest=original(path,value)
            if path.name=='preservation-manifest.json':raise OSError(5,'PRIVATE-CANARY')
            return digest
        with patch.object(p.retention,'atomic_verified',side_effect=write):result=self.run_preserve()
        self.assert_failure(result,'evidence_write');self.assertNotIn('manifest_sha256',result)
        with self.assertRaises(p.PreservationFailure):p.verify_evidence(self.evidence,IDENTITY,'0'*64)
    def test_reopen_failure_and_temp_cleanup(self):
        original=p.retention.safe_bytes
        def read(path):
            if path.name=='preserved-spans.json':raise OSError(5,'PRIVATE-CANARY')
            return original(path)
        with patch.object(p.retention,'safe_bytes',side_effect=read):result=self.run_preserve()
        self.assert_failure(result,'evidence_write');self.assertNotIn('manifest_sha256',result)
        self.assertFalse(list(self.evidence.glob('.phase7-writing-*')))
    def test_evidence_tamper_and_unreviewed_receipt_refused(self):
        result=self.run_preserve()
        with self.assertRaises(p.PreservationFailure):p.verify_evidence(self.evidence,IDENTITY,'0'*64)
        path=self.evidence/'preserved-spans.json';path.write_bytes(path.read_bytes()+b' ')
        with self.assertRaises(p.PreservationFailure):self.verify(result)
    def test_forged_manifest_fields_are_rejected_with_matching_hash(self):
        result=self.run_preserve();path=self.evidence/'preservation-manifest.json';value=json.loads(path.read_text());value['PRIVATE-CANARY']='PRIVATE-CANARY'
        path.write_bytes(p.retention.encode(value))
        with self.assertRaises(p.PreservationFailure):p.verify_evidence(self.evidence,IDENTITY,p.retention.digest(path.read_bytes()))
    def test_refuses_nonempty_destination_symlink_and_bad_provenance(self):
        (self.evidence/'existing').write_text('KEEP')
        self.assert_failure(self.run_preserve(),'destination');self.assertEqual((self.evidence/'existing').read_text(),'KEEP')
        link=self.root/'link';link.symlink_to(self.evidence)
        self.assert_failure(p.preserve(self.source,link,[ID],IDENTITY),'destination')
        self.assert_failure(p.preserve(self.source,self.root,[ID],dict(IDENTITY,nonce_evidence_sha256='0'*64)),'input')
    def test_source_command_diagnostic_omits_stderr_and_command(self):
        def fail(timeout):raise subprocess.CalledProcessError(1,['PRIVATE-CANARY'],stderr=b'Forbidden PRIVATE-CANARY')
        self.source.snapshot=fail
        result=self.run_preserve();self.assert_failure(result,'read')
        self.assertEqual(result['diagnostic']['stderr_indicators'],['permission_denied'])
        self.assertNotIn('PRIVATE-CANARY',json.dumps(result));self.verify(result)


if __name__=='__main__':unittest.main()
