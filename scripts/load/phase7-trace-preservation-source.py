#!/usr/bin/env python3
"""Read-only GKE adapter/CLI for the preservation candidate. Never called by the live runner."""
import argparse
import datetime
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid


def module(name, filename):
    s=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


p=module('trace_preservation','preserve-phase7-traces.py')
t=module('preservation_tracing','phase7-tracing-observer.py')
CONTEXT='gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev'
PROFILE=Path(__file__).resolve().parents[2]/'deploy/helm/virtual-room/files/phase7-request-profile.json'
METRICS={'accepted':'otelcol_receiver_accepted_spans','sent':'otelcol_exporter_sent_spans',
         'refused':'otelcol_receiver_refused_spans','failed':'otelcol_exporter_send_failed_spans','receiver_failed':'otelcol_receiver_failed_spans',
         'filtered':'otelcol_processor_filter_spans_filtered'}
METRICS_COMMAND='set -o pipefail; wget -q -O - http://127.0.0.1:8888/metrics | head -c 1048577'


def read_json(path, limit):
    raw=p.retention.safe_bytes(Path(path))
    if len(raw)>limit:p.reject('input')
    return json.loads(raw,object_pairs_hook=p.reader.unique_object,parse_constant=p.reader.invalid_constant)


def checked_spec(spec, profile):
    if (not isinstance(spec,dict) or set(spec)!={'pod_uid','collector_container_id','collector_started_at','expected_ids','nonce_evidence_sha256'}
            or not isinstance(profile,dict)
            or not isinstance(profile.get('diagnostic_image'),str)
            or not re.fullmatch(r'[a-z0-9./:_-]+@sha256:[0-9a-f]{64}',profile['diagnostic_image'])
            or not isinstance(profile.get('image_source_revision'),str) or not re.fullmatch('[0-9a-f]{40}',profile['image_source_revision'])
            or not isinstance(spec['collector_container_id'],str) or not re.fullmatch(r'containerd://[0-9a-f]{64}',spec['collector_container_id'])
            or not isinstance(spec['collector_started_at'],str) or not re.fullmatch('[0-9T:.Z+-]{20,35}',spec['collector_started_at'])):
        p.reject('input')
    try:datetime.datetime.fromisoformat(spec['collector_started_at'].replace('Z','+00:00'))
    except ValueError:p.reject('input')
    epoch=str(uuid.uuid5(uuid.NAMESPACE_OID,p.retention.encode([spec['pod_uid'],spec['collector_container_id'],spec['collector_started_at']]).decode()))
    identity=p.checked_identity(dict(pod_uid=spec['pod_uid'],counter_epoch=epoch,source_revision=profile['image_source_revision'],nonce_evidence_sha256=spec['nonce_evidence_sha256']))
    p.checked_ids(spec['expected_ids'],identity)
    return identity


class PodSource(p.stream.PodFiles):
    def __init__(self, context, pod, spec, profile, collector_image):
        if context!=CONTEXT or not re.fullmatch('[a-z0-9][a-z0-9.-]{0,252}',pod):p.reject('input')
        self.identity=checked_spec(spec,profile);self.spec=spec;self.profile=profile
        if not isinstance(collector_image,str) or not re.fullmatch(r'[a-z0-9./:_-]+@sha256:[0-9a-f]{64}',collector_image):p.reject('input')
        self.collector_image=collector_image
        super().__init__(context,'virtual-room-dev',pod)
    def command(self,args,timeout):
        raw=super().command(args,timeout)
        if len(raw)>4*1024*1024:p.reject('size')
        return raw
    def fence(self,timeout):
        pod=json.loads(self.command(['get','pod',self.pod,'-o','json'],timeout))
        if pod['metadata']['uid']!=self.identity['pod_uid']:p.reject('identity_changed')
        statuses={s['name']:s for s in pod['status']['containerStatuses']}
        containers={s['name']:s for s in pod['spec']['containers']}
        for name,image in (('backend',self.profile['diagnostic_image']),('phase7-collector',self.collector_image)):
            status=statuses[name]
            if (containers[name]['image']!=image or status['ready'] is not True or type(status['restartCount']) is not int or status['restartCount']!=0
                    or status.get('lastState',{}).get('terminated',{}).get('reason')=='OOMKilled'
                    or not status.get('state',{}).get('running')):p.reject('identity_changed')
        collector=statuses['phase7-collector']
        if (collector['containerID']!=self.spec['collector_container_id']
                or collector['state']['running']['startedAt']!=self.spec['collector_started_at']):p.reject('identity_changed')
        return dict(backend_container_id=statuses['backend']['containerID'],backend_started_at=statuses['backend']['state']['running']['startedAt'],
                    counter_runtime_supported=p.counter_contract.runtime_supported(pod))
    def mounted_config_hash(self,timeout):
        raw=self.command(['exec',self.pod,'-c','backend','--','sha256sum','/opt/phase7/config/collector.yaml'],timeout)
        match=re.fullmatch(rb'([0-9a-f]{64})  /opt/phase7/config/collector.yaml\n',raw)
        if not match:p.reject('metrics_invalid')
        return match[1].decode()
    def snapshot(self,timeout):
        deadline=time.monotonic()+timeout
        def left():
            remaining=deadline-time.monotonic()
            if remaining<=0:p.reject('budget')
            return remaining
        before=self.fence(left())
        uid,files=self.inventory(left())
        if uid!=self.identity['pod_uid']:p.reject('identity_changed')
        supported=before['counter_runtime_supported']
        config_before=self.mounted_config_hash(left()) if supported else None
        raw=self.command(['exec',self.pod,'-c','backend','--','/bin/sh','-c',METRICS_COMMAND],left())
        if len(raw)>1024*1024:p.reject('size')
        if raw and not raw.endswith(b'\n'):p.reject('metrics_invalid')
        try:values=t.metrics(raw.decode())
        except t.TracingFailure as error:
            p.reject('metrics_missing' if error.safe_reason=='collector_metrics_missing' else 'metrics_invalid')
        config_after=self.mounted_config_hash(left()) if supported else None
        if before!=self.fence(left()):p.reject('identity_changed')
        if config_before!=config_after:p.reject('identity_changed')
        counters={}
        for key,name in METRICS.items():
            value=values.get(name)
            if value is not None and (not math.isfinite(value) or not 0<=value<=2**53 or not value.is_integer()):p.reject('snapshot')
            counters[key]=int(value) if value is not None else None
        result=dict(identity=dict(self.identity),files=files,counters=counters)
        if supported and config_before==p.counter_contract.CONFIG_SHA and counters['failed'] is None:
            try:provenance=p.counter_contract.provenance(raw.decode(),counters)
            except (ValueError,UnicodeError):p.reject('metrics_invalid')
            if provenance is not None:result['counter_provenance']=provenance
        return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context',required=True);parser.add_argument('--pod',required=True)
    parser.add_argument('--spec',required=True,type=Path);parser.add_argument('--evidence-dir',required=True,type=Path)
    parser.add_argument('--budget',type=float,default=60)
    args=parser.parse_args(argv)
    try:
        spec=read_json(args.spec,4*1024*1024)
        # Fixed tracked contracts, not arbitrary caller-selected images or credentials.
        profile=json.loads(PROFILE.read_bytes(),object_pairs_hook=p.reader.unique_object,parse_constant=p.reader.invalid_constant)
        lock=json.loads((PROFILE.parent/'phase7-tools.lock.json').read_bytes(),object_pairs_hook=p.reader.unique_object,parse_constant=p.reader.invalid_constant)
        source=PodSource(args.context,args.pod,spec,profile,lock['collector']['image'])
        result=p.preserve(source,args.evidence_dir,spec['expected_ids'],source.identity,budget=args.budget)
    except Exception as error:
        result=dict(passed=False,code=error.code if isinstance(error,p.PreservationFailure) else 'preservation_input',
                    diagnostic=p.diagnostics.safe_diagnostic(p.diagnostics.exception_diagnostic(error)),durable_ack=False,rollout_ready=False,deletion_count=0)
    print(json.dumps(result,allow_nan=False))
    return 0 if result['passed'] else 2


if __name__=='__main__':sys.exit(main())
