import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_phase7_trace_preservation import ID, UID, IDENTITY

s=importlib.util.spec_from_file_location('preservation_source',Path(__file__).parents[1]/'phase7-trace-preservation-source.py')
a=importlib.util.module_from_spec(s);s.loader.exec_module(a)
IMAGE='example.test/backend:fixed@sha256:'+'1'*64
COLLECTOR='example.test/collector:fixed@sha256:'+'2'*64
SPEC=dict(pod_uid=UID,collector_container_id='containerd://'+'3'*64,collector_started_at='2026-10-15T00:00:00Z',expected_ids=[ID],nonce_evidence_sha256=IDENTITY['nonce_evidence_sha256'])
PROFILE=dict(diagnostic_image=IMAGE,image_source_revision='4'*40)


def pod():
    return dict(metadata=dict(uid=UID),spec=dict(containers=[dict(name='backend',image=IMAGE),dict(name='phase7-collector',image=COLLECTOR)]),
                status=dict(containerStatuses=[dict(name=n,ready=True,restartCount=0,lastState={},containerID=SPEC['collector_container_id'] if n=='phase7-collector' else 'containerd://'+'5'*64,state=dict(running=dict(startedAt=SPEC['collector_started_at']))) for n in ('backend','phase7-collector')]))


class AdapterTests(unittest.TestCase):
    def source(self):return a.PodSource(a.CONTEXT,'reviewed-pod',copy.deepcopy(SPEC),PROFILE,COLLECTOR)
    def test_metadata_epoch_and_counter_binding_with_fixed_readonly_commands(self):
        source=self.source();commands=[]
        def command(args,timeout):
            commands.append(args)
            if args[0]=='get':return json.dumps(pod()).encode()
            if args[-1].startswith('wget'):
                return ('otelcol_process_uptime 60\n'+''.join(name+' '+str(4 if key in ('accepted','sent') else 0)+'\n' for key,name in a.METRICS.items())).encode()
            return b'/var/lib/phase7-traces/trace.jsonl 1:1 10\n'
        with patch.object(source,'command',side_effect=command):snapshot=source.snapshot(10)
        self.assertEqual(snapshot['counters'],dict(accepted=4,sent=4,refused=0,failed=0,receiver_failed=0,filtered=0))
        self.assertEqual(snapshot['identity']['source_revision'],PROFILE['image_source_revision'])
        self.assertNotEqual(snapshot['identity']['counter_epoch'],UID)
        self.assertTrue(all(cmd[0] in ('get','exec') for cmd in commands))
        self.assertTrue(all(not any(word in arg for word in ('Secret','truncate','unlink','rm ')) for cmd in commands for arg in cmd))
    def test_absent_lazy_counter_never_fabricates_zero(self):
        source=self.source()
        def command(args,timeout):
            if args[0]=='get':return json.dumps(pod()).encode()
            if args[-1].startswith('wget'):return b'otelcol_process_uptime 60\notelcol_receiver_accepted_spans 4\notelcol_exporter_sent_spans 4\n'
            return b'/var/lib/phase7-traces/trace.jsonl 1:1 10\n'
        with patch.object(source,'command',side_effect=command):result=source.snapshot(10)
        self.assertIsNone(result['counters']['failed']);self.assertEqual(result['counters']['sent'],4)
    def test_runtime_image_restart_and_collector_epoch_changes_refuse(self):
        for mutate in (lambda r:r['spec']['containers'][0].update(image=COLLECTOR),
                       lambda r:r['status']['containerStatuses'][1].update(restartCount=1),
                       lambda r:r['status']['containerStatuses'][1].update(containerID='containerd://'+'6'*64),
                       lambda r:r['metadata'].update(uid='2'*8+'-2222-2222-2222-'+'2'*12)):
            source=self.source();value=pod();mutate(value)
            with patch.object(source,'command',return_value=json.dumps(value).encode()),self.assertRaisesRegex(a.p.PreservationFailure,'identity_changed'):source.fence(3)
    def test_invalid_context_or_private_spec_is_rejected_before_any_command(self):
        for spec in (dict(SPEC,unexpected='PRIVATE-CANARY'),dict(SPEC,nonce_evidence_sha256='0'*64)):
            with self.assertRaises(a.p.PreservationFailure):a.PodSource(a.CONTEXT,'reviewed-pod',spec,PROFILE,COLLECTOR)
        with self.assertRaises(a.p.PreservationFailure):a.PodSource('another-cluster','reviewed-pod',SPEC,PROFILE,COLLECTOR)
    def test_cli_invalid_spec_reports_fixed_diagnostic_without_raw_input(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'spec.json';path.write_text('{"PRIVATE-CANARY":true}')
            with patch('builtins.print') as output,patch.object(a.p.stream.PodFiles,'command') as command:
                exit_code=a.main(['--context',a.CONTEXT,'--pod','reviewed-pod','--spec',str(path),'--evidence-dir',d])
            self.assertEqual(exit_code,2);self.assertFalse(command.called)
            self.assertNotIn('PRIVATE-CANARY',str(output.call_args))
    def test_fractional_and_missing_uptime_metrics_refuse(self):
        for metrics in (b'otelcol_receiver_accepted_spans 4\n',b'otelcol_process_uptime 60\notelcol_exporter_sent_spans 1.5\n'):
            source=self.source()
            def command(args,timeout):
                if args[0]=='get':return json.dumps(pod()).encode()
                if args[-1].startswith('wget'):return metrics
                return b'/var/lib/phase7-traces/trace.jsonl 1:1 10\n'
            with patch.object(source,'command',side_effect=command),self.assertRaises(ValueError):source.snapshot(10)


if __name__=='__main__':unittest.main()
