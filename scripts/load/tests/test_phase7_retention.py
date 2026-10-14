import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
s = importlib.util.spec_from_file_location('retention', Path(__file__).parents[1] / 'phase7-trace-retention.py')
r = importlib.util.module_from_spec(s); s.loader.exec_module(r)
from test_phase7_trace_stream import roles, line, ID, UID
SOURCE = dict(pod_uid=UID, counter_epoch=UID, source_revision='1'*40, nonce_evidence_sha256=r.digest(r.encode([ID])))
NAME = 'trace-2026-10-14T03-00-00.000-size.jsonl'


class RetentionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='phase7-retention-')
        self.root = Path(self.temp.name); self.evidence = self.root/'evidence'; self.evidence.mkdir(mode=0o700)
        (self.root/NAME).write_bytes(roles())
    def tearDown(self): self.temp.cleanup()
    def ack(self, names=None): return r.checkpoint(self.root,self.evidence,names or [NAME],{ID},SOURCE)
    def test_durable_full_reread_baseline_and_dry_run_no_deletion(self):
        self.assertEqual(str(r.RetentionFailure("PRIVATE-CANARY")), "retention_schema")
        ack = self.ack()
        self.assertEqual(ack['span_count'],4)
        self.assertTrue(ack['files'][0]['validated_entire_file'])
        candidate = r.dry_run(self.root,self.evidence,SOURCE)
        self.assertEqual(candidate['deletion_count'],0)
        self.assertFalse(candidate['closed_writer_verified'])
        self.assertEqual(candidate['eligible_files'],0)
        self.assertTrue((self.root/NAME).exists())
        self.assertNotIn('traceId',(self.evidence/'retention-spans.json').read_text())
        self.assertEqual(r.verify_checkpoint(self.evidence,SOURCE),ack)
    def test_active_unknown_nonce_partial_orphan_and_symlink_refuse(self):
        for raw, code in ((roles()[:-1],'partial_tail'),(line(nonce='f'*32),'unknown_nonce'),
                          (line('c'*16,'db.query','d'*16),'coverage')):
            (self.root/NAME).write_bytes(raw)
            with self.assertRaisesRegex(r.RetentionFailure,code): self.ack()
            self.assertTrue((self.root/NAME).exists())
        with self.assertRaisesRegex(r.RetentionFailure,'active_or_name'): self.ack(['trace.jsonl'])
        (self.root/NAME).unlink(); (self.root/NAME).symlink_to(self.evidence/'absent')
        with self.assertRaises((OSError,r.RetentionFailure)): self.ack()
    def test_cross_backup_parent_complete_bundle_and_duplicate_conflict(self):
        second='trace-2026-10-14T03:00:01.000.jsonl'
        (self.root/NAME).write_bytes(line('c'*16,'db.query','b'*16))
        (self.root/second).write_bytes(line()+line('1'*16,'db.acquire','b'*16)+line('2'*16,'redis.command','b'*16))
        self.assertEqual(self.ack([NAME,second])['span_count'],4)
        (self.root/second).write_bytes(roles()+line(end=4))
        with self.assertRaisesRegex(r.RetentionFailure,'duplicate_conflict'):self.ack([NAME,second])
    def test_fsync_reopen_rename_disk_full_failure_never_ack_or_unlink(self):
        for target in ('fsync','replace'):
            with patch.object(r.os,target,side_effect=OSError(28,'PRIVATE-CANARY')):
                with self.assertRaises(OSError):self.ack()
            self.assertTrue((self.root/NAME).exists())
            self.assertFalse((self.evidence/'retention-checkpoint.json').exists())
        with patch.object(r.Path,'read_bytes',return_value=b'wrong'):
            with self.assertRaisesRegex(r.RetentionFailure,'reopen'):self.ack()
        self.assertTrue((self.root/NAME).exists())
    def test_uid_epoch_revision_inode_size_and_checksum_changes_reject(self):
        self.ack()
        for field in SOURCE:
            other={**SOURCE,field:('2'*40 if field=='source_revision' else '2'*64 if field=='nonce_evidence_sha256' else '2'*36)}
            with self.assertRaises(r.RetentionFailure): r.dry_run(self.root,self.evidence,other)
        path=self.root/NAME; raw=path.read_bytes(); path.unlink(); path.write_bytes(raw)
        with self.assertRaisesRegex(r.RetentionFailure,'identity_changed'):r.dry_run(self.root,self.evidence,SOURCE)
    def test_live_writer_refuse_quiescent_rehearsal_idempotence_preserves_active(self):
        self.ack();active=self.root/'trace.jsonl';active.write_bytes(b'active')
        writer=subprocess.Popen(['sleep','30'])
        try:
            with self.assertRaisesRegex(r.RetentionFailure,'writer_not_quiescent'):
                r.rehearse_quiescent_fixture(self.root,self.evidence,SOURCE,writer)
        finally:writer.terminate();writer.wait()
        result=r.rehearse_quiescent_fixture(self.root,self.evidence,SOURCE,writer)
        self.assertEqual(result['deletion_count'],1);self.assertFalse((self.root/NAME).exists())
        self.assertEqual(active.read_bytes(),b'active')
        self.assertEqual(r.rehearse_quiescent_fixture(self.root,self.evidence,SOURCE,writer),result)
    def test_incomplete_rehearsal_crash_requires_inspection_without_more_deletion(self):
        ack=self.ack();r.atomic_verified(self.evidence/'retention-rehearsal.json',
            dict(state='RECHECKED',evidence_sha256=ack['evidence_sha256'],deletion_count=0))
        writer=subprocess.Popen(['true']);writer.wait()
        with self.assertRaisesRegex(r.RetentionFailure,'recovery_required'):
            r.rehearse_quiescent_fixture(self.root,self.evidence,SOURCE,writer)
        self.assertTrue((self.root/NAME).exists())
    def test_event_fsync_is_explicit_and_requires_real_file(self):
        with (self.evidence/'event.jsonl').open('x') as stream:
            r.sync_event(stream,dict(event='durable_boundary',count=1))
        self.assertEqual(json.loads((self.evidence/'event.jsonl').read_text())['count'],1)

    def test_rehashed_payload_with_unknown_metadata_or_boolean_schema_is_rejected(self):
        self.ack()
        original=json.loads((self.evidence/'retention-spans.json').read_text())
        for field,value in (('private','PRIVATE-CANARY'),('schema',True)):
            payload=json.loads(json.dumps(original))
            if field=='private':payload['spans'][0]['private']=value
            else:payload['schema']=value
            sha=r.atomic_verified(self.evidence/'retention-spans.json',payload)
            ack=json.loads((self.evidence/'retention-checkpoint.json').read_text());ack['evidence_sha256']=sha
            r.atomic_verified(self.evidence/'retention-checkpoint.json',ack)
            with self.assertRaises(r.RetentionFailure):r.verify_checkpoint(self.evidence,SOURCE)
            self.assertTrue((self.root/NAME).exists())
