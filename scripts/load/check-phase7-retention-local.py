#!/usr/bin/env python3
"""Pinned Collector rotation + stopped-writer ACK rehearsal on an owned VM temp directory only."""
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[2]


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value); return value


def port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0)); return sock.getsockname()[1]


def batch(first, count=32):
    spans = []
    for i in range(first, first + count):
        nonce = '%032x' % (i+1)
        for j, role in enumerate(('http.request', 'db.acquire', 'db.query', 'redis.command')):
            attrs = [{'key':'private.fixture', 'value':{'stringValue':'SYNTHETIC-PRIVATE-CANARY'}}]
            if role.startswith('db.'): attrs.append({'key':'db.system','value':{'stringValue':'postgresql'}})
            if role == 'redis.command': attrs.append({'key':'db.system','value':{'stringValue':'redis'}})
            row = dict(traceId=nonce, spanId='%016x' % (j+1), name=('Fixture.getConnection' if role=='db.acquire' else 'fixture'),
                kind=2 if j==0 else 3, startTimeUnixNano='1000000000', endTimeUnixNano='1001000000',
                attributes=attrs, status={})
            if j: row['parentSpanId']='0000000000000001'
            spans.append(row)
    return dict(resourceSpans=[dict(resource={},scopeSpans=[dict(scope=dict(name='fixture'),spans=spans)])])


def check(binary):
    retention = module('fixture_retention','phase7-trace-retention.py')
    stream = module('fixture_stream','phase7-trace-stream.py')
    submitted = set();events=[]
    with tempfile.TemporaryDirectory(prefix='phase7-retention-') as tmp:
        root=Path(tmp);evidence=root/'evidence';evidence.mkdir(mode=0o700)
        otlp,health=port(),port()
        env=dict(os.environ,PHASE7_TRACE_OUTPUT=str(root/'trace.jsonl'),
            PHASE7_OTLP_ENDPOINT='127.0.0.1:'+str(otlp),PHASE7_HEALTH_ENDPOINT='127.0.0.1:'+str(health))
        writer=subprocess.Popen([str(binary),'--config',str(ROOT/'deploy/helm/virtual-room/files/phase7-collector.yaml')],
            env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        uid=str(uuid.uuid4());source=dict(pod_uid=uid,counter_epoch=str(uuid.uuid4()),source_revision='1'*40)
        class LocalFiles:
            def inventory(self, timeout):
                return uid,[dict(name=p.name,identity=str(p.stat().st_dev)+':'+str(p.stat().st_ino),size=p.stat().st_size)
                    for p in root.glob('trace*.jsonl')]
            def read(self, file, offset, count, timeout):
                with (root/file['name']).open('rb') as inp:inp.seek(offset);return inp.read(count)
        observer=stream.IncrementalTraces(LocalFiles(),events.append);observer.initialize()
        try:
            deadline=time.monotonic()+10
            while True:
                try:
                    with urllib.request.urlopen('http://127.0.0.1:'+str(health),timeout=1) as reply:
                        if reply.status==200:break
                except OSError:
                    if time.monotonic()>deadline:raise ValueError('retention_fixture_readiness') from None
                    time.sleep(.1)
            started=time.monotonic();requests=0;delay_verified=False
            for first in range(0,32000,32):
                data=batch(first);submitted.update('%032x'%(i+1) for i in range(first,first+32))
                req=urllib.request.Request('http://127.0.0.1:'+str(otlp)+'/v1/traces',data=json.dumps(data).encode(),
                    headers={'Content-Type':'application/json'},method='POST')
                with urllib.request.urlopen(req,timeout=5) as reply:
                    response=json.loads(reply.read(4096))
                    if response.get('partialSuccess',{}).get('rejectedSpans',0):raise ValueError('retention_fixture_refused')
                requests+=1
                if requests==1:
                    time.sleep(1.3);observer.poll()
                    delay_verified=bool(observer.spans) and not any(e['event']=='trace_span_evidence' for e in events)
                    for nonce in submitted:observer.note(dict(event='http_trace',operation='enter',transport_trace={'request_id':nonce}))
                    observer.poll()
                if len(list(root.glob('trace-*.jsonl')))>=2:break
                if time.monotonic()-started>60:raise ValueError('retention_fixture_rotation_deadline')
            else:raise ValueError('retention_fixture_rotation_missing')
            # Finish pending batches then stop/await the owned writer. No concurrent unlink candidate is offered.
            time.sleep(1.3);writer.terminate();writer.wait(timeout=10)
            files=sorted(p.name for p in root.glob('trace-*.jsonl'))
            if any(not stream.TRACE_NAME.fullmatch(name) for name in files):raise ValueError('retention_fixture_inventory')
            if len(files)!=2:raise ValueError('retention_fixture_backup_count')
            actual=[]
            for p in root.glob('trace*.jsonl'):actual.extend(retention.reader.read_spans([p]))
            actual_ids={row['request_id'] for row in actual}
            if not actual_ids <= submitted:raise ValueError('retention_fixture_nonce')
            for nonce in actual_ids:observer.note(dict(event='http_trace',operation='enter',transport_trace={'request_id':nonce}))
            for _ in range(40):
                result=observer.poll()
                if not result['remaining_bytes']:break
            result=observer.poll(final=True)
            closed_ids=set()
            for name in files:closed_ids.update(row['request_id'] for row in retention.reader.read_spans([root/name]))
            source['nonce_evidence_sha256']=retention.digest(retention.encode(sorted(closed_ids)))
            ack=retention.checkpoint(root,evidence,files,closed_ids,source)
            dry=retention.dry_run(root,evidence,source,writer)
            active_before=(root/'trace.jsonl').read_bytes()
            reclaimed=retention.rehearse_quiescent_fixture(root,evidence,source,writer)
            replay=retention.rehearse_quiescent_fixture(root,evidence,source,writer)
            safe=(evidence/'retention-spans.json').read_bytes()
            summary=dict(passed=True,collector_exit=writer.returncode,submitted_requests=requests,
                backup_count=len(files),pinned_size_suffix_verified=all(name.endswith('-size.jsonl') for name in files),owned_closed_bytes=sum(f['byte_end'] for f in ack['files']),
                durable_spans=ack['span_count'],dry_run_deleted=dry['deletion_count'],rehearsal_deleted=reclaimed['deletion_count'],
                replay_idempotent=replay==reclaimed,active_preserved=(root/'trace.jsonl').read_bytes()==active_before,
                delayed_nonce_verified=delay_verified,stream_spans=result['matched_spans'],stream_coverage=result['coverage_complete'],
                partial_tail_bytes=result['partial_tail_bytes'],canary_in_safe_evidence=b'SYNTHETIC-PRIVATE-CANARY' in safe,
                concurrent_reclaim_ready=False,raw_output_stored=False)
            if not(summary['delayed_nonce_verified'] and summary['active_preserved'] and summary['stream_coverage']
                    and summary['replay_idempotent'] and not summary['canary_in_safe_evidence']):raise ValueError('retention_fixture_assertion')
            return summary
        finally:
            if writer.poll() is None:writer.terminate();writer.wait(timeout=10)


if __name__=='__main__':
    print(json.dumps(check(Path(os.environ['PHASE7_COLLECTOR_BIN']))))
