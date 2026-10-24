import copy
import contextlib
import datetime
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
import yaml
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from test_phase7_trace_preservation import Source
from test_phase7_trace_preservation_source import SPEC, PROFILE, COLLECTOR, pod

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('rollout_guard_test', ROOT/'scripts/load/phase7-rollout-guard.py')
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
NOW = 1792116000
TARGET = 'a'*64


def scenario_values(resources=None):
    """Use current diagnostic profile while explicitly selecting an unarmed tracked scenario."""
    value=yaml.safe_load((ROOT/'deploy/envs/dev/virtual-room-values.yaml').read_bytes())
    value['phase7RolloutGuard']=dict(enabled=False,bindingMode='tracked',image='',externalBindingConfigMap='',sourcePodName='',sourcePodUid='')
    if resources is not None:value['resources']=resources
    return yaml.safe_dump(value,sort_keys=False)


def legacy_repository(work):
    """Reopen immutable historical profile2 bytes without a Git checkout dependency."""
    chart=work/'deploy/helm/virtual-room';shutil.copytree(ROOT/'deploy/helm/virtual-room',chart)
    rollback=json.loads((ROOT/'deploy/candidates/phase7-profile3/rollback.json').read_bytes())
    policy=json.loads((ROOT/'scripts/ci/phase7-rollout-policy.json').read_bytes())
    for name,expected in policy['grandfathered_files'].items():
        item=rollback['files'][name];raw=item['contents'].encode()
        if g.sha(raw)!=item['sha256'] or item['sha256']!=expected:raise AssertionError('historical fixture checksum')
        path=work/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    path=work/'scripts/ci/phase7-rollout-policy.json';path.parent.mkdir(parents=True);path.write_bytes((ROOT/'scripts/ci/phase7-rollout-policy.json').read_bytes())
    return chart


@contextlib.contextmanager
def client_fixture(root):
    service=root/'serviceaccount';service.mkdir(mode=0o700)
    for name,value in [('token','PRIVATE-CLIENT-TOKEN-CANARY'),('ca.crt','synthetic-ca'),('namespace','virtual-room-dev')]:
        path=service/name;path.write_text(value);path.chmod(0o400)
    scratch=root/'scratch';scratch.mkdir(mode=0o700)
    with patch.object(g,'SERVICE_ACCOUNT_DIR',service),patch.object(g,'CLIENT_SCRATCH',scratch),patch.dict(os.environ,KUBERNETES_SERVICE_HOST='10.96.0.1',KUBERNETES_SERVICE_PORT='443'):
        yield service,scratch


class InClusterClientTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def source(self):return g.InClusterSource(g.adapter.CONTEXT,'reviewed-pod',SPEC,PROFILE,COLLECTOR)
    def test_config_contains_only_projected_references_and_private_reopened_bytes(self):
        with client_fixture(self.root) as (service,scratch):
            state={}
            with g.projected_client(state) as path:
                value=json.loads(path.read_text())
                self.assertEqual(value['users'][0]['user'],{'tokenFile':str(service/'token')})
                self.assertEqual(value['clusters'][0]['cluster'],{'server':'https://10.96.0.1:443','certificate-authority':str(service/'ca.crt')})
                self.assertEqual(path.stat().st_mode&0o777,0o600);self.assertEqual(path.parent.stat().st_mode&0o777,0o700)
                self.assertNotIn('PRIVATE-CLIENT-TOKEN-CANARY',path.read_text());self.assertTrue(state['config_verified'])
            self.assertTrue(state['config_removed']);self.assertEqual(list(scratch.iterdir()),[])
    def test_missing_environment_and_unsafe_endpoint_fail_before_subprocess(self):
        source=self.source()
        with client_fixture(self.root),patch.object(g.subprocess,'run') as run:
            for value in ('','127.0.0.1','::1','::ffff:127.0.0.1','0.0.0.0','224.0.0.1','169.254.169.254','https://10.0.0.1','api.invalid','10.0.0.1\n'):
                with patch.dict(os.environ,KUBERNETES_SERVICE_HOST=value),self.assertRaises(g.GuardFailure):source.command(['get','pod','reviewed-pod'],3)
            for value in ('','0','65536','443/private',' 443'):
                with patch.dict(os.environ,KUBERNETES_SERVICE_PORT=value),self.assertRaises(g.GuardFailure):source.command(['get','pod','reviewed-pod'],3)
            run.assert_not_called()
    def test_ipv6_endpoint_brackets_and_caller_kubeconfig_ignored(self):
        with client_fixture(self.root),patch.dict(os.environ,KUBERNETES_SERVICE_HOST='fd00::1',KUBECONFIG='PRIVATE-CANARY',KUBERNETES_MASTER='PRIVATE-CANARY'):
            with g.projected_client({}) as path:self.assertEqual(json.loads(path.read_text())['clusters'][0]['cluster']['server'],'https://[fd00::1]:443')
    def test_missing_unsafe_or_unreadable_projected_files_are_named_without_values(self):
        with client_fixture(self.root) as (service,scratch),patch.object(g.subprocess,'run') as run:
            for filename in ('token','ca.crt','namespace'):
                path=service/filename;original=path.read_bytes();path.unlink();state={}
                with self.assertRaises(g.GuardFailure):
                    with g.projected_client(state):pass
                self.assertEqual(state['reason'],'service_account_'+filename)
                self.assertEqual(state['file_error'],'missing')
                path.write_bytes(original);path.chmod(0o666);state={}
                with self.assertRaises(g.GuardFailure):
                    with g.projected_client(state):pass
                self.assertEqual(state['file_error'],'writable')
                path.chmod(0o400)
            self.assertEqual(list(scratch.iterdir()),[]);run.assert_not_called()
    def test_wrong_namespace_is_refused_before_client_file_creation(self):
        with client_fixture(self.root) as (service,scratch):
            path=service/'namespace';path.chmod(0o600);path.write_text('foreign');state={}
            with self.assertRaises(g.GuardFailure):
                with g.projected_client(state):pass
            self.assertEqual(state['reason'],'service_account_namespace');self.assertEqual(list(scratch.iterdir()),[])
    def test_projected_fifo_is_rejected_without_blocking(self):
        with client_fixture(self.root) as (service,scratch):
            path=service/'token';path.unlink();os.mkfifo(path,0o400);state={}
            with self.assertRaises(g.GuardFailure):
                with g.projected_client(state):pass
            self.assertEqual(state['file_error'],'not_regular');self.assertEqual(list(scratch.iterdir()),[])
    def test_fsync_failure_cleans_owned_scratch_and_exposes_only_fixed_reason(self):
        with client_fixture(self.root) as (_,scratch),patch.object(g.os,'fsync',side_effect=OSError('PRIVATE-CANARY')):
            state={}
            with self.assertRaises(g.GuardFailure):
                with g.projected_client(state):pass
            self.assertEqual(state['reason'],'config_write');self.assertTrue(state['config_removed']);self.assertEqual(list(scratch.iterdir()),[])
    def test_reopen_symlink_is_refused_and_target_preserved(self):
        foreign=self.root/'foreign';foreign.write_text('PRIVATE-CANARY');original=g.os.fsync
        def tamper(descriptor):
            original(descriptor)
            path=next(g.CLIENT_SCRATCH.glob('phase7-kubeclient-*/config.json'));path.unlink();path.symlink_to(foreign)
        with client_fixture(self.root) as (_,scratch),patch.object(g.os,'fsync',side_effect=tamper):
            state={}
            with self.assertRaises(g.GuardFailure):
                with g.projected_client(state):pass
            self.assertEqual(state['reason'],'config_verify');self.assertEqual(foreign.read_text(),'PRIVATE-CANARY');self.assertEqual(list(scratch.iterdir()),[])
    def test_process_timeout_is_bounded_and_config_removed_after_failure(self):
        source=self.source()
        with client_fixture(self.root) as (_,scratch),patch.object(g.subprocess,'run',side_effect=subprocess.TimeoutExpired(['PRIVATE'],1,stderr=b'PRIVATE-CANARY')) as run:
            with self.assertRaises(subprocess.TimeoutExpired):source.command(['get','pod','reviewed-pod'],30)
            self.assertLessEqual(run.call_args.kwargs['timeout'],10);self.assertTrue(source.client_diagnostic['config_removed']);self.assertEqual(list(scratch.iterdir()),[])
    def test_elapsed_setup_consumes_command_budget(self):
        source=self.source()
        with client_fixture(self.root),patch.object(g.time,'monotonic',side_effect=[0,10]),patch.object(g.subprocess,'run') as run:
            with self.assertRaisesRegex(g.GuardFailure,'budget'):source.command(['get','pod','reviewed-pod'],3)
            run.assert_not_called();self.assertTrue(source.client_diagnostic['config_removed'])
    def test_cleanup_failure_keeps_first_command_error_and_cleanup_indicator(self):
        source=self.source();error=subprocess.CalledProcessError(1,['PRIVATE'],stderr=b'Forbidden PRIVATE-CANARY')
        with client_fixture(self.root),patch.object(g.subprocess,'run',side_effect=error),patch.object(g.shutil,'rmtree',side_effect=OSError('PRIVATE-CANARY')):
            with self.assertRaises(subprocess.CalledProcessError) as caught:source.command(['get','pod','reviewed-pod'],3)
            self.assertIs(caught.exception,error);self.assertTrue(source.client_diagnostic['cleanup_failed'])
        for path in (self.root/'scratch').iterdir():shutil.rmtree(path)
    def test_safe_diagnostics_project_client_and_loopback_without_private_data(self):
        diagnostic=g.p.diagnostics.exception_diagnostic(subprocess.CalledProcessError(1,['PRIVATE-CANARY'],stderr=b'Get http://localhost:8080 connection refused PRIVATE-CANARY'))
        self.assertIn('api_loopback_fallback',g.p.diagnostics.safe_diagnostic(diagnostic)['stderr_indicators'])
        value=g.p.diagnostics.safe_guard_client(dict(token='PRIVATE-CANARY',endpoint_valid=True,reason='PRIVATE-CANARY'))
        self.assertEqual(value['reason'],'UNKNOWN');self.assertNotIn('PRIVATE-CANARY',json.dumps(value)+json.dumps(diagnostic))
        self.assertEqual(g.p.diagnostics.safe_guard_client(dict(reason={},file_error=[]))['file_error'],'UNKNOWN')


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='phase7-guard-')
        self.root = Path(self.temp.name); self.evidence = self.root/'evidence'; self.evidence.mkdir(mode=0o700)
        self.source = Source(); self.source.identity = g.adapter.checked_spec(SPEC, PROFILE)
        snapshot = self.source.snapshot
        def bound(timeout):
            change=self.source.change;self.source.change=None
            try:value=snapshot(timeout)
            finally:self.source.change=change
            value['identity']=dict(self.source.identity)
            if change:change(value,self.source.calls)
            return value
        self.source.snapshot = bound
        result = g.p.preserve(self.source, self.evidence, SPEC['expected_ids'], self.source.identity)
        self.assertTrue(result['passed'])
        self.receipt = self.root/'receipt.json'
        self.receipt.write_bytes(g.p.retention.encode(dict(cli_exit_code=0, cli_invocations=1, result=result,
            load_started=False, pod_or_runner_write=False, expected_identity=self.source.identity,
            started_at_utc=datetime.datetime.fromtimestamp(NOW, datetime.timezone.utc).isoformat())))
        self.binding = self.prepare()
    def tearDown(self): self.temp.cleanup()
    def prepare(self, **extra):
        return g.prepare(self.evidence, self.receipt, SPEC, PROFILE, COLLECTOR, 'reviewed-pod', TARGET, now=NOW+1, **extra)
    def run_guard(self, binding=None, **extra):
        return g.guard(self.binding if binding is None else binding, TARGET, source=self.source, wall=lambda:NOW+2, **extra)
    def test_prepared_receipt_and_full_source_pass_without_ack_or_mutation(self):
        before = self.source.raw; result = self.run_guard()
        self.assertTrue(result['passed']); self.assertEqual(result['bytes_read'], len(before))
        self.assertFalse(result['durable_ack']); self.assertFalse(result['rollout_ready']); self.assertFalse(result['atomic_source_snapshot'])
        self.assertEqual(result['deletion_count'], 0); self.assertEqual(before, self.source.raw)
    def test_historical_receipt_cannot_be_refreshed_and_future_or_expired_time_refuses(self):
        for now in (NOW-1, NOW+300, NOW+86400):
            with self.subTest(now=now), self.assertRaisesRegex(g.GuardFailure, 'expired'):
                g.prepare(self.evidence, self.receipt, SPEC, PROFILE, COLLECTOR, 'reviewed-pod', TARGET, now=now)
        for ttl in (0, -1, 901, True):
            with self.subTest(ttl=ttl), self.assertRaises(g.GuardFailure): self.prepare(ttl=ttl)
    def test_missing_unknown_fields_and_tampered_binding_fail_before_source_reads(self):
        for change in (lambda b:b.pop('manifest_sha256'), lambda b:b.update(private='PRIVATE-CANARY'),
                       lambda b:b.update(target_sha256='b'*64),lambda b:b['spec'].update(pod_uid='2'*36),
                       lambda b:b.update(span_count=5),lambda b:b['files'][0].update(size=0)):
            value=copy.deepcopy(self.binding); change(value); before=len(self.source.reads)
            result=self.run_guard(value); self.assertFalse(result['passed']); self.assertEqual(len(self.source.reads),before)
            self.assertNotIn('PRIVATE-CANARY',json.dumps(result))
    def test_receipt_missing_failed_forged_or_payload_corrupted_refuses(self):
        original=self.receipt.read_bytes(); value=json.loads(original)
        for mutate in (lambda r:r.update(cli_exit_code=2),lambda r:r['result'].update(passed=False),
                       lambda r:r['result'].update(manifest_sha256='b'*64),lambda r:r.update(load_started=True)):
            changed=copy.deepcopy(value); mutate(changed); self.receipt.write_bytes(g.p.retention.encode(changed))
            with self.assertRaises((ValueError,KeyError)): self.prepare()
        self.receipt.write_bytes(original)
        payload=self.evidence/'preserved-spans.json'; payload.write_bytes(payload.read_bytes()+b' ')
        with self.assertRaises(ValueError): self.prepare()
    def test_same_size_content_tamper_is_detected(self):
        self.source.raw=self.source.raw.replace(b'http.request',b'xxxx.request')
        result=self.run_guard(); self.assertFalse(result['passed']); self.assertEqual(result['code'],'rollout_guard_changed')
    def test_file_growth_rotation_counters_epoch_and_provenance_change_refuse(self):
        def counter(s):s['counters']['sent']+=1
        def inode(s):s['files'][0]['identity']='1:2'
        def growth(s):s['files'][0]['size']+=1
        def epoch(s):s['identity']=dict(s['identity'],counter_epoch='11111111-1111-1111-1111-111111111111')
        def unknown(s):s['counters']['failed']=None
        for mutate in (counter,inode,growth,epoch,unknown):
            self.source.change=lambda snapshot,calls:mutate(snapshot)
            with self.subTest(mutation=mutate.__name__):self.assertFalse(self.run_guard()['passed'])
        self.source.change=None
    def test_last_fence_detects_change_and_ttl_expiry(self):
        original=self.source.read
        def read(*args):
            data=original(*args); self.source.counter_count+=1; return data
        with patch.object(self.source,'read',side_effect=read):self.assertFalse(self.run_guard()['passed'])
        self.source.counter_count=4
        times=iter([NOW+2,NOW+2,NOW+301])
        result=g.guard(self.binding,TARGET,source=self.source,wall=lambda:next(times,NOW+301))
        self.assertFalse(result['passed']);self.assertEqual(result['code'],'rollout_guard_expired')
    def test_short_read_timeout_budget_and_private_exception_are_safe(self):
        for error in (TimeoutError('PRIVATE-CANARY'),subprocess.CalledProcessError(1,['PRIVATE-CANARY'],stderr=b'PRIVATE-CANARY')):
            with patch.object(self.source,'read',side_effect=error):result=self.run_guard()
            self.assertFalse(result['passed']);self.assertNotIn('PRIVATE-CANARY',json.dumps(result))
        with patch.object(self.source,'read',return_value=b''):self.assertFalse(self.run_guard()['passed'])
        times=iter([0,91,91]);result=self.run_guard(clock=lambda:next(times,91))
        self.assertEqual(result['code'],'rollout_guard_budget')
    def test_cli_missing_and_duplicate_binding_emit_safe_failure(self):
        for raw in (b'{"schema":1,"schema":1}',b'{"PRIVATE-CANARY":true}'):
            path=self.root/'binding.json';path.write_bytes(raw)
            result=subprocess.run([os.sys.executable,str(ROOT/'scripts/load/phase7-rollout-guard.py'),'check','--binding',str(path),'--target-sha256',TARGET],capture_output=True,timeout=10)
            self.assertEqual(result.returncode,2);self.assertNotIn(b'PRIVATE-CANARY',result.stdout);self.assertEqual(result.stderr,b'')
    def test_projected_configmap_symlink_reader_is_separate_from_private_receipt_reader(self):
        projected=self.root/'projected';projected.mkdir();data=projected/'..2026';data.mkdir()
        real=data/'binding.json';real.write_bytes(g.p.retention.encode(self.binding));real.chmod(0o444)
        (projected/'..data').symlink_to('..2026',target_is_directory=True)
        link=projected/'binding.json';link.symlink_to('..data/binding.json')
        self.assertEqual(g.read_binding(link),self.binding)
        with self.assertRaises(OSError):g.p.retention.safe_bytes(link)
        real.chmod(0o666)
        with self.assertRaises(g.GuardFailure):g.read_binding(link)
        real.chmod(0o444);real.unlink();real.write_bytes(b'x'*262145)
        with self.assertRaises(g.GuardFailure):g.read_binding(link)
    def test_incluster_adapter_uses_only_fixed_namespace_no_context_or_credentials(self):
        source=g.InClusterSource(g.adapter.CONTEXT,'reviewed-pod',SPEC,PROFILE,COLLECTOR)
        with client_fixture(self.root),patch.object(g.subprocess,'run',return_value=subprocess.CompletedProcess([],0,b'{}',b'')) as call:
            source.command(['get','pod','reviewed-pod','-o','json'],3)
        args=call.call_args.args[0];self.assertEqual(args[0:2],['kubectl','--kubeconfig']);self.assertEqual(args[3:6],['--request-timeout=3s','-n','virtual-room-dev'])
        self.assertNotIn('--context',args);self.assertTrue(call.call_args.kwargs['capture_output'])
        self.assertTrue(source.client_diagnostic['config_removed'])
    def test_mock_http_api_through_fake_kubectl_checks_real_adapter_and_final_hash(self):
        # This is a command/HTTP fixture, not a real Kubernetes authentication/SPDY test.
        raw=self.source.raw; calls=[]
        class Handler(BaseHTTPRequestHandler):
            def do_POST(handler):
                args=json.loads(handler.rfile.read(int(handler.headers['Content-Length'])))
                calls.append(args)
                if args[0]=='get':out=json.dumps(pod()).encode()
                elif args[-1]==g.adapter.METRICS_COMMAND:
                    out=('otelcol_process_uptime 60\n'+''.join(n+' '+str(4 if k in ('accepted','sent') else 0)+'\n' for k,n in g.adapter.METRICS.items())).encode()
                elif 'dd if=' in args[-1]:out=b'1:1 '+str(len(raw)).encode()+b'\n'+raw+b'\n1:1 '+str(len(raw)).encode()+b'\n'
                else:out=b'/var/lib/phase7-traces/trace.jsonl 1:1 '+str(len(raw)).encode()+b'\n'
                handler.send_response(200);handler.end_headers();handler.wfile.write(out)
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        executable=self.root/'kubectl'
        executable.write_text('#!'+os.sys.executable+'\nimport sys,json,urllib.request\na=sys.argv[1:]\nassert a[0]=="--kubeconfig"\nassert a[2:5]==["--request-timeout=3s","-n","virtual-room-dev"]\nr=urllib.request.Request("http://127.0.0.1:'+str(server.server_port)+'",data=json.dumps(a[5:]).encode())\nsys.stdout.buffer.write(urllib.request.urlopen(r,timeout=3).read())\n');executable.chmod(0o700)
        try:
            with client_fixture(self.root),patch.dict(os.environ,PATH=str(self.root)+os.pathsep+os.environ['PATH']):
                result=g.guard(self.binding,TARGET,wall=lambda:NOW+2)
            self.assertTrue(result['passed'],result);self.assertTrue(calls)
            self.assertTrue(all(c[0] in ('get','exec') for c in calls))
        finally:server.shutdown();server.server_close();thread.join(timeout=3)
    @unittest.skipUnless(shutil.which('helm'),'helm required')
    def test_ci_reopens_real_receipt_chain_and_rejects_forged_or_stale_binding(self):
        spec=importlib.util.spec_from_file_location('ci_guard_receipt_test',ROOT/'scripts/ci/check-phase7-rollout.py')
        ci=importlib.util.module_from_spec(spec);spec.loader.exec_module(ci)
        work=self.root/'repository';chart=work/'deploy/helm/virtual-room';shutil.copytree(ROOT/'deploy/helm/virtual-room',chart)
        values=work/'deploy/envs/dev/virtual-room-values.yaml';values.parent.mkdir(parents=True)
        values.write_text(scenario_values(resources=dict(backend=dict(requests=dict(cpu='250m',memory='512Mi'),limits=dict(cpu='800m',memory='768Mi')))))
        policy=work/'scripts/ci/phase7-rollout-policy.json';policy.parent.mkdir(parents=True);shutil.copyfile(ROOT/'scripts/ci/phase7-rollout-policy.json',policy)
        r=subprocess.run(['helm','template','virtual-room-dev',str(chart),'-n','virtual-room-dev','-f',str(values),'--set','phase7RolloutGuard.inspectTarget=true'],capture_output=True,text=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stderr);target=re.search(r'^# phase7-rollout-target: ([0-9a-f]{64})$',r.stdout,re.M)[1]
        binding=g.prepare(self.evidence,self.receipt,SPEC,PROFILE,COLLECTOR,'reviewed-pod',target,now=NOW+1)
        path=chart/'files/phase7-rollout-binding.json';path.write_bytes(g.p.retention.encode(binding))
        value=yaml.safe_load(values.read_bytes());value['phase7RolloutGuard'].update(enabled=True,bindingMode='tracked',image='example.test/guard@sha256:'+'c'*64);values.write_text(yaml.safe_dump(value,sort_keys=False))
        evidence=work/'docs/evidence/phase7-single-pod/proof';shutil.copytree(self.evidence,evidence);shutil.copyfile(self.receipt,evidence/'controller-receipt.json')
        self.assertEqual(ci.check(work,now=NOW+2)['mode'],'presync_candidate_verified')
        with self.assertRaises(ValueError):ci.check(work,now=NOW+301)
        forged=copy.deepcopy(binding);forged['files'][0]['read_content_sha256']='d'*64;path.write_bytes(g.p.retention.encode(forged))
        with self.assertRaises(ValueError):ci.check(work,now=NOW+2)
        path.write_bytes(g.p.retention.encode(binding));payload=evidence/'preserved-spans.json';payload.write_bytes(payload.read_bytes()+b' ')
        with self.assertRaises(ValueError):ci.check(work,now=NOW+2)


@unittest.skipUnless(shutil.which('helm'),'helm required')
class HelmGuardTests(unittest.TestCase):
    def render(self,chart,*extra):
        with tempfile.TemporaryDirectory() as directory:
            values=Path(directory)/'scenario-values.yaml';values.write_text(scenario_values())
            return subprocess.run(['helm','template','virtual-room-dev',str(chart),'-n','virtual-room-dev','-f',str(values),*extra],capture_output=True,text=True,timeout=20)
    def test_default_off_and_legacy_ci_policy_pass(self):
        result=self.render(ROOT/'deploy/helm/virtual-room');self.assertEqual(result.returncode,0)
        self.assertNotIn('kind: Job',result.stdout);self.assertNotIn('kind: Role',result.stdout)
        spec=importlib.util.spec_from_file_location('ci_legacy_fixture',ROOT/'scripts/ci/check-phase7-rollout.py');ci=importlib.util.module_from_spec(spec);spec.loader.exec_module(ci)
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,GITHUB_EVENT_NAME='fixture',PHASE7_ROLLOUT_BASE_REVISION=''):
            work=Path(directory);legacy_repository(work);self.assertEqual(ci.check(work)['mode'],'unchanged_legacy_target')
    def test_active_dev_declaration_matches_its_ci_binding_contract(self):
        spec=importlib.util.spec_from_file_location('ci_active_declaration',ROOT/'scripts/ci/check-phase7-rollout.py');ci=importlib.util.module_from_spec(spec);spec.loader.exec_module(ci)
        with patch.dict(os.environ,GITHUB_EVENT_NAME='fixture',PHASE7_ROLLOUT_BASE_REVISION=''):
            result=ci.check()
        self.assertIn(result['mode'],('unchanged_legacy_target','external_binding_intent_verified'))
        if result['mode']=='external_binding_intent_verified':
            self.assertEqual(result['runtime_binding'],'NOT_VERIFIED');self.assertEqual(result['binding_provenance'],'operator_receipt_required');self.assertFalse(result['enforced_live']);self.assertFalse(result['rollout_ready'])
    def test_candidate_unarmed_and_mutable_image_or_target_mismatch_fail_render(self):
        with tempfile.TemporaryDirectory() as directory:
            chart=Path(directory)/'chart';shutil.copytree(ROOT/'deploy/helm/virtual-room',chart)
            self.assertNotEqual(self.render(chart,'--set','phase7RolloutGuard.enabled=true').returncode,0)
            flags=['--set','phase7RolloutGuard.enabled=true','--set','phase7RolloutGuard.image=example.test/guard@sha256:'+'c'*64]
            self.assertNotEqual(self.render(chart,*flags).returncode,0)
            (chart/'files/phase7-rollout-binding.json').write_text(json.dumps(dict(schema=1,pod='reviewed-pod',target_sha256='0'*64)))
            self.assertNotEqual(self.render(chart,*flags).returncode,0)
    def test_hook_order_exact_pod_rbac_deadline_and_target_change_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            chart=Path(directory)/'chart';shutil.copytree(ROOT/'deploy/helm/virtual-room',chart)
            result=self.render(chart,'--set','phase7RolloutGuard.inspectTarget=true')
            target=re.search(r'^# phase7-rollout-target: ([0-9a-f]{64})$',result.stdout,re.M)[1]
            (chart/'files/phase7-rollout-binding.json').write_text(json.dumps(dict(schema=1,pod='reviewed-pod',target_sha256=target)))
            flags=['--set','phase7RolloutGuard.enabled=true','--set','phase7RolloutGuard.image=example.test/guard@sha256:'+'c'*64]
            result=self.render(chart,*flags);self.assertEqual(result.returncode,0,result.stderr)
            for value in ('kind: Job','kind: ServiceAccount','kind: RoleBinding','resources: [pods/exec]','resourceNames: ["reviewed-pod"]','backoffLimit: 0','activeDeadlineSeconds: 120','sync-wave: "-20"','sync-wave: "-10"','readOnlyRootFilesystem: true'):
                self.assertIn(value,result.stdout)
            for value in ('secrets','verbs: [list','cluster-admin','kind: ClusterRole'):self.assertNotIn(value,result.stdout)
            self.assertNotEqual(self.render(chart,*flags,'--set','resources.backend.limits.cpu=800m').returncode,0)
    def test_ci_grandfathering_rejects_missing_or_nonlegacy_pr_base(self):
        spec=importlib.util.spec_from_file_location('ci_guard_test',ROOT/'scripts/ci/check-phase7-rollout.py')
        ci=importlib.util.module_from_spec(spec);spec.loader.exec_module(ci)
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory);legacy_repository(work)
            with patch.dict(os.environ,{'GITHUB_EVENT_NAME':'pull_request','PHASE7_ROLLOUT_BASE_REVISION':''}):
                with self.assertRaises(ValueError):ci.check(work)
            original=ci.subprocess.run
            def command(args,**kw):
                if args[0]=='git':return subprocess.CompletedProcess(args,0,b'nonlegacy-base',b'')
                return original(args,**kw)
            with patch.dict(os.environ,{'GITHUB_EVENT_NAME':'pull_request','PHASE7_ROLLOUT_BASE_REVISION':'f'*40}),patch.object(ci.subprocess,'run',side_effect=command):
                with self.assertRaises(ValueError):ci.check(work)
    def external_fixture(self, directory):
        work=Path(directory)/'repository';chart=work/'deploy/helm/virtual-room'
        shutil.copytree(ROOT/'deploy/helm/virtual-room',chart)
        values=work/'deploy/envs/dev/virtual-room-values.yaml';values.parent.mkdir(parents=True)
        values.write_text(scenario_values(resources=dict(backend=dict(limits=dict(cpu='800m',memory='768Mi')))))
        policy=work/'scripts/ci/phase7-rollout-policy.json';policy.parent.mkdir(parents=True)
        shutil.copyfile(ROOT/'scripts/ci/phase7-rollout-policy.json',policy)
        result=self.render(chart,'-f',str(values),'--set','phase7RolloutGuard.inspectTarget=true')
        self.assertEqual(result.returncode,0,result.stderr)
        target=re.search(r'^# phase7-rollout-target: ([0-9a-f]{64})$',result.stdout,re.M)[1]
        uid='11111111-2222-3333-4444-555555555555';pod='virtual-room-dev-backend-abcd-efgh'
        name='phase7-preservation-approved-'+target[:12]+'-'+uid.replace('-','')[:12]
        contract=json.loads((ROOT/'deploy/candidates/phase7-guard-check/contract.json').read_bytes())
        approved=contract['guard_image']
        candidate=json.loads((ROOT/'scripts/ci/phase7-guard-publication-candidate.json').read_bytes())
        paths=set(candidate['source_sha256'])|{'scripts/ci/phase7-guard-publication-candidate.json',candidate['validation_evidence'],
            'scripts/load/phase7-guard-observer.py','deploy/candidates/phase7-guard-check/contract.json',contract['publication_evidence']}
        parent=Path(contract['publication_evidence']).parent
        paths.update(str(parent/name) for name in ('ci-preparation-summary.json','ci-cleanup-summary.json','ci-workflow-summary.json','source-review-summary.json'))
        for path in paths:
            destination=work/path;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/path,destination)
        value=yaml.safe_load(values.read_bytes());value['phase7RolloutGuard']=dict(enabled=True,bindingMode='externalConfigMap',image=approved,externalBindingConfigMap=name,sourcePodName=pod,sourcePodUid=uid);values.write_text(yaml.safe_dump(value,sort_keys=False))
        spec=importlib.util.spec_from_file_location('external_ci_guard_test',ROOT/'scripts/ci/check-phase7-rollout.py')
        ci=importlib.util.module_from_spec(spec);spec.loader.exec_module(ci)
        return work,chart,values,ci,target,uid,pod,name
    def test_external_intent_ci_never_claims_runtime_receipt_and_has_no_expiry_dependency(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            before=ci.check(work,now=NOW);after=ci.check(work,now=NOW+365*86400)
            self.assertEqual(before,after);self.assertEqual(before['mode'],'external_binding_intent_verified')
            self.assertEqual(before['runtime_binding'],'NOT_VERIFIED');self.assertFalse(before['enforced_live'])
            self.assertFalse(before['rollout_ready']);self.assertEqual(before['binding_provenance'],'operator_receipt_required')
            self.assertFalse(list((work/'docs/evidence').glob('**/controller-receipt.json')));self.assertEqual(before['target_sha256'],target)
    def test_external_binding_is_nonoptional_mount_with_same_command_budget_and_named_rbac(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            result=self.render(chart,'-f',str(values));self.assertEqual(result.returncode,0,result.stderr)
            documents=ci.rendered_documents(result.stdout.encode())
            hooks={value['kind']:value for value in documents if value.get('metadata',{}).get('annotations',{}).get('argocd.argoproj.io/hook')=='PreSync'}
            self.assertEqual(set(hooks),{'ServiceAccount','Role','RoleBinding','Job'})
            job=hooks['Job'];ps=job['spec']['template']['spec'];container=ps['containers'][0]
            self.assertEqual(job['spec']['activeDeadlineSeconds'],120);self.assertEqual(job['spec']['backoffLimit'],0)
            self.assertEqual(container['command'],['python3','/opt/guard/phase7-rollout-guard.py'])
            self.assertEqual(container['args'],['check','--binding','/etc/guard/binding.json','--target-sha256',target])
            self.assertEqual([v for v in ps['volumes'] if v['name']=='binding'],[dict(name='binding',configMap=dict(name=name))])
            self.assertEqual([v for v in container['volumeMounts'] if v['name']=='binding'],[dict(name='binding',mountPath='/etc/guard',readOnly=True)])
            self.assertEqual(hooks['Role']['rules'],[
                dict(apiGroups=[''],resources=['pods'],resourceNames=[pod],verbs=['get']),
                dict(apiGroups=[''],resources=['pods/exec'],resourceNames=[pod],verbs=['get','create'])])
            self.assertFalse(any(v['kind'] in ('ClusterRole','ClusterRoleBinding') for v in documents))
            self.assertFalse(any(v['kind']=='ConfigMap' and v.get('metadata',{}).get('name')==name for v in documents))
    def test_external_wrong_target_uid_or_source_declarations_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            for flag in ('phase7RolloutGuard.externalBindingConfigMap=phase7-preservation-approved-'+'0'*12+'-'+uid.replace('-','')[:12],
                         'phase7RolloutGuard.sourcePodUid=aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
                         'phase7RolloutGuard.sourcePodUid=invalid',
                         'phase7RolloutGuard.sourcePodName=echo-dev',
                         'phase7RolloutGuard.sourcePodName=',
                         'phase7RolloutGuard.image=example.test/guard:mutable',
                         'phase7RolloutGuard.bindingMode=unknown',
                         'resources.backend.limits.cpu=900m'):
                with self.subTest(flag=flag):self.assertNotEqual(self.render(chart,'-f',str(values),'--set-string',flag).returncode,0)
    def test_external_and_tracked_receipts_cannot_be_mixed(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            self.assertNotEqual(self.render(chart,'-f',str(values),'--set','phase7RolloutGuard.bindingMode=tracked').returncode,0)
            (chart/'files/phase7-rollout-binding.json').write_text(json.dumps(dict(schema=1,pod=pod,target_sha256=target)))
            self.assertNotEqual(self.render(chart,'-f',str(values)).returncode,0)
            with self.assertRaises(ValueError):ci.check(work,now=NOW)
    def test_external_ci_rejects_forged_render_without_mount_or_pod_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            rendered=self.render(chart,'-f',str(values)).stdout.encode()
            for altered in (rendered.replace(('configMap: {name: '+name+'}').encode(),b'configMap: {name: foreign}'),
                            rendered.replace(('resourceNames: ["'+pod+'"]').encode(),b'resourceNames: ["foreign"]',1),
                            rendered.replace(('phase7.virtual-room/source-pod-uid: "'+uid+'"').encode(),b'phase7.virtual-room/source-pod-uid: "invalid"'),
                            rendered.replace(b'activeDeadlineSeconds: 120',b'activeDeadlineSeconds: 600'),
                            rendered+b'\nkind: Job\n'):
                with self.assertRaises(ValueError):ci.external_intent(altered,target,chart,root=work)
    def test_external_ci_rejects_unapproved_image_or_changed_published_source(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            approved=json.loads((work/'deploy/candidates/phase7-guard-check/contract.json').read_bytes())['guard_image']
            original=values.read_text();values.write_text(original.replace(approved,'example.test/bypass@sha256:'+'f'*64))
            with self.assertRaises(ValueError):ci.check(work,now=NOW)
            values.write_text(original)
            source=work/'scripts/load/phase7-rollout-guard.py';source.write_bytes(source.read_bytes()+b'\n')
            with self.assertRaises(ValueError):ci.check(work,now=NOW)
    def test_external_ci_requires_successful_publication_and_current_native_proof(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            contract=json.loads((work/'deploy/candidates/phase7-guard-check/contract.json').read_bytes())
            path=work/contract['publication_evidence'];publication=json.loads(path.read_bytes())
            for key in ('passed','pushed','manifest_hash_verified','pulled_artifact_verified','temporary_registry_config_removed'):
                changed=dict(publication);changed[key]=False;path.write_text(json.dumps(changed))
                with self.subTest(key=key),self.assertRaises(ValueError):ci.check(work,now=NOW)
            path.write_text(json.dumps(publication))
            proof_path=path.parent/'ci-preparation-summary.json';proof=json.loads(proof_path.read_bytes())
            proof['runtime_probe']['module_sha256']['phase7-rollout-guard.py']='0'*64;proof_path.write_text(json.dumps(proof))
            with self.assertRaises(ValueError):ci.check(work,now=NOW)
    def test_external_structural_parser_accepts_quoted_scalars_and_rejects_comment_spoof(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            rendered=self.render(chart,'-f',str(values)).stdout.encode()
            self.assertEqual(ci.external_intent(rendered,target,chart,root=work)['mode'],'external_binding_intent_verified')
            docs=ci.rendered_documents(rendered);job=next(v for v in docs if v['kind']=='Job')
            original=job['spec']['template']['spec']['containers'][0]
            # Feed structures serialized by an independent YAML emitter. Helm quote style has no semantic effect.
            import yaml
            quoted=yaml.safe_dump_all(docs,sort_keys=False,default_style='"').encode()
            self.assertTrue(ci.external_intent(quoted,target,chart,root=work)['passed'])
            attacks=[]
            for key,value,comment in (
                    ('args',['--help'],'args: [check, --binding, /etc/guard/binding.json, --target-sha256, '+target+']'),
                    ('image','example.test/bypass@sha256:'+'f'*64,'image: '+original['image']),
                    ('command',['python3','-c','pass'],'command: [python3, /opt/guard/phase7-rollout-guard.py]'),
                    ('volumeMounts',[dict(name='binding',mountPath='/tmp/bypass',readOnly=True)],'mountPath: /etc/guard, readOnly: true')):
                altered=copy.deepcopy(docs);container=next(v for v in altered if v['kind']=='Job')['spec']['template']['spec']['containers'][0]
                container[key]=value;attacks.append(yaml.safe_dump_all(altered,sort_keys=False).encode()+('\n# '+comment+'\n').encode())
            for attack in attacks:
                with self.assertRaises(ValueError):ci.external_intent(attack,target,chart,root=work)
    def test_external_structural_parser_rejects_extra_container_role_or_optional_mount(self):
        with tempfile.TemporaryDirectory() as directory:
            work,chart,values,ci,target,uid,pod,name=self.external_fixture(directory)
            rendered=self.render(chart,'-f',str(values)).stdout.encode();docs=ci.rendered_documents(rendered)
            import yaml
            for change in ('container','role','optional','items','environment','sidecar'):
                altered=copy.deepcopy(docs);job=next(v for v in altered if v['kind']=='Job');ps=job['spec']['template']['spec']
                if change=='container':ps['containers'].append(copy.deepcopy(ps['containers'][0]))
                elif change=='role':next(v for v in altered if v['kind']=='Role')['rules'].append(dict(apiGroups=[''],resources=['secrets'],verbs=['get']))
                elif change=='optional':ps['volumes'][0]['configMap']['optional']=True
                elif change=='items':ps['volumes'][0]['configMap']['items']=[dict(key='foreign',path='binding.json')]
                elif change=='environment':ps['containers'][0]['env'].append(dict(name='KUBERNETES_MASTER',value='http://localhost:8080'))
                else:ps['initContainers']=[dict(name='sidecar',image='example.test/other')]
                with self.subTest(change=change),self.assertRaises(ValueError):ci.external_intent(yaml.safe_dump_all(altered,sort_keys=False).encode(),target,chart,root=work)
    def test_rendered_yaml_rejects_duplicate_keys_aliases_and_composition_budgets(self):
        spec=importlib.util.spec_from_file_location('strict_ci_guard_test',ROOT/'scripts/ci/check-phase7-rollout.py')
        ci=importlib.util.module_from_spec(spec);spec.loader.exec_module(ci)
        fixtures=(b'kind: Job\nkind: ServiceAccount\n',b'kind: Job\na: &x [1]\nb: *x\n',
            b'kind: Job\na: '+b'['*65+b'0'+b']'*65+b'\n', b'kind: Job\na: ['+b'0,'*100001+b'0]\n',
            b'kind: Job\n'+b' '*(4*1024*1024),b'---\nkind: Job\n'*65)
        for fixture in fixtures:
            with self.assertRaises(ValueError):ci.rendered_documents(fixture)
    def test_profile3_publication_and_historical_rollback_bytes_remain_verified(self):
        candidate=ROOT/'deploy/candidates/phase7-profile3';profile=json.loads((candidate/'request-profile.json').read_bytes())
        publication=json.loads((ROOT/'docs/evidence/phase7-single-pod/ci-publication-38704132391/publication-summary.json').read_bytes())
        for key in ('diagnostic_image','numeric','backend_app_jar_sha256','backend_source_revision','java_agent_sha256'):self.assertEqual(profile[key],publication[key])
        rollback=json.loads((candidate/'rollback.json').read_bytes())
        policy=json.loads((ROOT/'scripts/ci/phase7-rollout-policy.json').read_bytes())
        for name,item in rollback['files'].items():
            self.assertEqual(g.sha(item['contents'].encode()),item['sha256']);self.assertEqual(item['sha256'],policy['grandfathered_files'][name])
        with tempfile.TemporaryDirectory() as directory:
            chart=Path(directory)/'chart';shutil.copytree(ROOT/'deploy/helm/virtual-room',chart)
            shutil.copyfile(candidate/'request-profile.json',chart/'files/phase7-request-profile.json')
            result=self.render(chart,'-f',str(candidate/'values.yaml'));self.assertNotEqual(result.returncode,0)
            result=self.render(chart,'-f',str(candidate/'values.yaml'),'--set','phase7RolloutGuard.enabled=false')
            self.assertEqual(result.returncode,0,result.stderr);self.assertIn(',maxchunksize=1m',result.stdout)
            # Disabled guard in the above sandbox is a render comparison, never an apply candidate.


if __name__=='__main__':unittest.main()
