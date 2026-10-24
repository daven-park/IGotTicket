import copy
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import urllib.error

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('guard_image_publication_test',ROOT/'scripts/ci/publish-phase7-guard-image.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
ENV=dict(GITHUB_ACTIONS='true',GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_REPOSITORY='daven-park/virtual_room_test',
    GITHUB_REF='refs/heads/develop',GITHUB_SHA='a'*40,EXPECTED_REVISION='a'*40,GITHUB_RUN_ID='123',GITHUB_RUN_ATTEMPT='1',PHASE7_GUARD_APPROVED='true',GCP_PROJECT_ID='virtual-room-504602')


class GuardImageTests(unittest.TestCase):
    def test_native_network_explicitly_reuses_allocator_subnet_before_static_address(self):
        owner='a'*16;calls=[]
        net=dict(Internal=True,Driver='bridge',Labels={'phase7.guard.owner':owner},Containers={},IPAM={'Config':[{'Subnet':'10.246.0.0/24','Gateway':'10.246.0.1'}]})
        def docker(env,*args,**kwargs):
            calls.append(args);return subprocess.CompletedProcess([],0,json.dumps([net]).encode() if args[:2]==('network','inspect') else b'',b'')
        report={}
        with patch.object(p.image,'docker',side_effect=docker):network,address=p.image.prepare_native_network(None,owner,report)
        creates=[c for c in calls if c[:2]==('network','create')]
        self.assertEqual(address,'10.246.0.2');self.assertNotIn('--subnet',creates[0]);self.assertIn('--subnet',creates[1])
        self.assertEqual(creates[1][creates[1].index('--subnet')+1],'10.246.0.0/24')
        self.assertTrue(all('--internal' in c and 'phase7.guard.owner='+owner in c for c in creates))
        self.assertEqual(sum(c[:2]==('network','rm') for c in calls),1);self.assertTrue(report['native_network']['subnet_explicitly_requested'])
        self.assertNotIn('10.246.',json.dumps(report))
    def test_native_network_does_not_delete_foreign_or_nonempty_network_or_retry_conflict(self):
        owner='a'*16;normal=dict(Internal=True,Driver='bridge',Labels={'phase7.guard.owner':owner},Containers={},IPAM={'Config':[{'Subnet':'10.246.0.0/24'}]})
        for change in ({'Labels':{'phase7.guard.owner':'foreign'}},{'Containers':{'unreviewed':{}}}):
            calls=[];net=normal|change
            def docker(env,*args,**kw):calls.append(args);return subprocess.CompletedProcess([],0,json.dumps([net]).encode(),b'')
            with patch.object(p.image,'docker',side_effect=docker),self.assertRaisesRegex(ValueError,'network_ownership'):p.image.prepare_native_network(None,owner,{})
            self.assertFalse(any(c[:2]==('network','rm') for c in calls))
        calls=[]
        def conflict(env,*args,**kw):
            calls.append(args)
            if '--subnet' in args:raise subprocess.CalledProcessError(1,['fixed'],stderr=b'PRIVATE-CANARY')
            return subprocess.CompletedProcess([],0,json.dumps([normal]).encode(),b'')
        with patch.object(p.image,'docker',side_effect=conflict),self.assertRaises(subprocess.CalledProcessError):p.image.prepare_native_network(None,owner,{})
        self.assertEqual(sum('--subnet' in c for c in calls),1)
    def test_native_docker_start_error_patterns_are_fixed_and_do_not_retain_addresses_or_messages(self):
        errors={
            'static_ip_requires_configured_subnet':b'user specified IP address is supported only when connecting to networks with user configured subnets',
            'invalid_endpoint_settings':b'invalid endpoint settings',
            'address_outside_subnet':b'no configured subnet or ip-range contain the IP address',
            'address_already_in_use':b'Address already allocated',
            'network_setup_failed':b'failed to set up container networking',
            'runtime_create_failed':b'OCI runtime create failed',
            'daemon_unreachable':b'Cannot connect to the Docker daemon',
            'image_unavailable':b'No such image',
            'invalid_run_option':b'unknown flag:',
            'cgroup_error':b'cgroup configuration',
        }
        for code,message in errors.items():
            with self.subTest(code=code):
                raw=message+b' PRIVATE-CANARY 10.0.0.99'
                value=p.image.native_output_evidence(subprocess.CompletedProcess([],125,b'',raw))
                self.assertEqual(value['docker_indicators'],[code]);self.assertTrue(value['docker_run_failed'])
                self.assertEqual(value['stderr_bytes'],len(raw));self.assertNotIn('PRIVATE-CANARY',json.dumps(value));self.assertNotIn('10.0.0.99',json.dumps(value))
    def native_result(self):
        return dict(schema=1,passed=True,real_credentials=False,cloud_load=False,raw_output_stored=False,
            fixture_directory_removed=True,server_closed=True,thread_stopped=True,stage='complete',active_case=p.image.NATIVE_CASES[-1],
            cases=[dict(case=n,passed=True) for n in p.image.NATIVE_CASES])
    def native_response(self,response):
        report={}
        with patch.object(p.image,'run',return_value=response):
            try:p.image.verify_native(None,'fixture','a'*16,'network','10.0.0.2',report)
            except ValueError as error:return report,str(error)
        return report,None
    def test_native_output_preserves_partial_case_and_stderr_failure_without_raw_fields(self):
        value=self.native_result();value.update(passed=False,stage='cases',active_case=p.image.NATIVE_CASES[1],
            error_class='CalledProcessError',diagnostic=dict(category='command_failed',returncode=1,stderr_indicators=['permission_denied'],message='PRIVATE-CANARY'))
        value['cases']=value['cases'][:2];value['cases'][-1]['passed']=False;value['unreviewed']='PRIVATE-CANARY'
        stderr=b'Traceback (most recent call last):\nPermissionError: PRIVATE-CANARY permission denied\n'
        report,code=self.native_response(subprocess.CompletedProcess([],2,json.dumps(value).encode(),stderr))
        self.assertEqual(code,'guard_image_native_output');self.assertEqual(len(report['native_client']['cases']),2)
        self.assertEqual(report['native_client']['active_case'],p.image.NATIVE_CASES[1]);self.assertEqual(report['native_output']['returncode'],2)
        self.assertEqual(report['native_output']['stderr_bytes'],len(stderr));self.assertTrue(report['native_output']['stdout_json_valid'])
        self.assertEqual(report['native_output']['python_error_class'],'PermissionError');self.assertIn('permission_denied',report['native_output']['stderr_indicators'])
        self.assertNotIn('PRIVATE-CANARY',json.dumps(report));self.assertNotIn('unreviewed',report['native_client'])
    def test_native_output_conditions_do_not_relax_rejection_or_store_unsafe_stdout(self):
        for raw,stderr,field in ((b'x'*65537,b'','stdout_oversize'),(b'PRIVATE-NATIVE-CANARY',b'','stdout_canary'),
                                 (b'{}',b'WARNING: PRIVATE-CANARY','stderr_nonempty')):
            with self.subTest(field=field):
                report,code=self.native_response(subprocess.CompletedProcess([],0,raw,stderr))
                self.assertEqual(code,'guard_image_native_output');self.assertTrue(report['native_output'][field])
                self.assertNotIn('native_client',report);self.assertNotIn('PRIVATE-CANARY',json.dumps(report))
    def test_native_output_rejects_malformed_schema_order_duplicate_keys_and_case_types(self):
        values=[b'not-json',b'[]',b'{"schema":1,"schema":1}',b'{"schema":NaN}']
        for mutate in (lambda v:v.update(schema=True),lambda v:v['cases'].reverse(),lambda v:v['cases'][0].update(passed=1),lambda v:v.update(cases={})):
            v=self.native_result();mutate(v);values.append(json.dumps(v).encode())
        for raw in values:
            with self.subTest(size=len(raw)):
                report,code=self.native_response(subprocess.CompletedProcess([],2,raw,b''))
                self.assertEqual(code,'guard_image_native_schema');self.assertFalse(report['native_output']['stdout_json_valid'])
    def test_native_output_timeout_retains_partial_counts_and_fixed_classification(self):
        report={}
        with patch.object(p.image,'run',side_effect=subprocess.TimeoutExpired(['PRIVATE-CANARY'],45,output=b'partial',stderr=b'PRIVATE-CANARY')):
            with self.assertRaises(subprocess.TimeoutExpired):p.image.verify_native(None,'fixture','a'*16,'network','10.0.0.2',report)
        self.assertEqual(report['native_output']['returncode'],None);self.assertEqual(report['native_output']['stdout_bytes'],7)
        self.assertEqual(report['native_output']['diagnostic']['category'],'command_timeout');self.assertNotIn('PRIVATE-CANARY',json.dumps(report))
    def test_native_success_requires_safe_output_and_complete_resource_cleanup(self):
        report,code=self.native_response(subprocess.CompletedProcess([],0,json.dumps(self.native_result()).encode(),b''))
        self.assertIsNone(code);self.assertTrue(p.image.native_output_verified(report['native_output']))
        for key,value in (('server_closed',False),('thread_stopped',False),('stage','endpoint'),('error_class','UnreviewedPrivateError'),('cleanup_error_class','UnreviewedPrivateError')):
            native=self.native_result();native[key]=value
            _,code=self.native_response(subprocess.CompletedProcess([],0,json.dumps(native).encode(),b''));self.assertEqual(code,'guard_image_native_client')
        for key in ('returncode','stdout_json_valid','stderr_bytes'):
            value=copy.deepcopy(report['native_output']);value.pop(key);self.assertFalse(p.image.native_output_verified(value))
    def native_fixture(self):
        spec=importlib.util.spec_from_file_location('native_fixture_test',ROOT/p.image.NATIVE_FIXTURE)
        value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value
    def test_fixture_import_startup_failure_still_emits_safe_json(self):
        f=self.native_fixture();memory=io.StringIO()
        spec=SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module:(_ for _ in ()).throw(OSError('PRIVATE-CANARY'))))
        with patch.object(f.importlib.util,'spec_from_file_location',return_value=spec),patch.object(f.importlib.util,'module_from_spec',return_value=SimpleNamespace()),contextlib.redirect_stdout(memory):
            self.assertEqual(f.main(),2)
        report=p.image.native_report(json.loads(memory.getvalue()));self.assertEqual(report['stage'],'imports')
        self.assertEqual(report['error_class'],'OSError');self.assertTrue(report['server_closed']);self.assertTrue(report['thread_stopped'])
        self.assertNotIn('PRIVATE-CANARY',memory.getvalue())
    def test_fixture_endpoint_failure_is_structured_and_does_not_start_server(self):
        f=self.native_fixture();memory=io.StringIO();source=SimpleNamespace()
        module=SimpleNamespace(p=p.image.guard.p,InClusterSource=lambda *a:source,adapter=SimpleNamespace(CONTEXT='unused'))
        spec=SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module:None))
        binding=dict(pod='p',spec={},source_profile={},collector_image='unused')
        with patch.object(f.importlib.util,'spec_from_file_location',return_value=spec),patch.object(f.importlib.util,'module_from_spec',return_value=module),patch.object(f.Path,'read_text',return_value=json.dumps(binding)),patch.object(f.socket,'gethostbyname',return_value='10.0.0.2'),patch.dict(os.environ,{'KUBERNETES_SERVICE_HOST':'10.0.0.3'}),patch.object(f,'ThreadingHTTPServer') as server,contextlib.redirect_stdout(memory):
            self.assertEqual(f.main(),2);server.assert_not_called()
        report=p.image.native_report(json.loads(memory.getvalue()));self.assertEqual(report['stage'],'endpoint')
        self.assertEqual(report['error_class'],'ValueError');self.assertEqual(report['cases'],[]);self.assertTrue(report['fixture_directory_removed'])
    def test_fixture_tls_setup_failure_closes_listener_and_preserves_safe_errno(self):
        f=self.native_fixture();memory=io.StringIO();closed=[]
        class Listener:
            def __init__(self,*args):self.socket=object()
            def server_close(self):closed.append(True)
        module=SimpleNamespace(p=p.image.guard.p,InClusterSource=lambda *a:SimpleNamespace(),adapter=SimpleNamespace(CONTEXT='unused'))
        spec=SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module:None))
        binding=dict(pod='p',spec={},source_profile={},collector_image='unused')
        context=SimpleNamespace(load_cert_chain=lambda *a:(_ for _ in ()).throw(PermissionError(13,'PRIVATE-CANARY')))
        with patch.object(f.importlib.util,'spec_from_file_location',return_value=spec),patch.object(f.importlib.util,'module_from_spec',return_value=module),patch.object(f.Path,'read_text',return_value=json.dumps(binding)),patch.object(f.socket,'gethostbyname',return_value='10.0.0.2'),patch.dict(os.environ,{'KUBERNETES_SERVICE_HOST':'10.0.0.2'}),patch.object(f,'ThreadingHTTPServer',Listener),patch.object(f.ssl,'SSLContext',return_value=context),contextlib.redirect_stdout(memory):
            self.assertEqual(f.main(),2)
        report=p.image.native_report(json.loads(memory.getvalue()));self.assertEqual(report['stage'],'tls_setup')
        self.assertEqual(report['diagnostic']['errno'],13);self.assertTrue(report['server_closed']);self.assertEqual(closed,[True])
        self.assertTrue(report['thread_stopped']);self.assertNotIn('PRIVATE-CANARY',memory.getvalue())
    def test_private_umask_does_not_make_image_modules_unreadable(self):
        with tempfile.TemporaryDirectory() as directory:
            context=Path(directory)/'context';old=os.umask(0o077)
            try:p.image.runtime_context(ROOT,context)
            finally:os.umask(old)
            self.assertEqual(context.stat().st_mode&0o777,0o700)
            for name in (p.image.DOCKERFILE,)+tuple('scripts/load/'+n for n in p.image.MODULES):
                self.assertEqual((context/name).stat().st_mode&0o777,0o444)
                self.assertEqual((context/name).read_bytes(),(ROOT/name).read_bytes())
    def test_immutable_input_and_source_manifest_match_actual_candidate(self):
        candidate,lock,checksum=p.image.candidate()
        self.assertEqual(set(candidate['source_sha256']),set(p.image.SOURCES));self.assertEqual(lock['platform'],'linux/amd64')
        self.assertEqual(len(checksum),64);self.assertIn('@sha256:',lock['python_image']);self.assertIn('@sha256:',lock['kubectl_image'])
    def test_changed_source_and_mutable_inputs_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for n in (*p.image.SOURCES,p.image.CANDIDATE):
                dest=root/n;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/n,dest)
            path=root/p.image.DOCKERFILE;original=path.read_bytes();path.write_bytes(original+b'\n')
            with self.assertRaisesRegex(ValueError,'source_mismatch'):p.image.candidate(root)
            path.write_bytes(original);lock=root/p.image.LOCK;value=json.loads(lock.read_bytes());value['python_image']='python:latest';lock.write_text(json.dumps(value))
            candidate=root/p.image.CANDIDATE;value=json.loads(candidate.read_bytes());value['source_sha256'][p.image.LOCK]=p.image.sha(lock.read_bytes());candidate.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError,'inputs'):p.image.candidate(root)
    def test_context_denies_main_automatic_foreign_or_unreviewed_revision_before_commands(self):
        for key,value in (('GITHUB_REF','refs/heads/main'),('GITHUB_EVENT_NAME','push'),('GITHUB_EVENT_NAME','pull_request'),
                          ('GITHUB_REPOSITORY','other/repo'),('EXPECTED_REVISION','b'*40),('GITHUB_RUN_ATTEMPT','0'),
                          ('PHASE7_GUARD_APPROVED','false'),('GCP_PROJECT_ID','other-project')):
            with self.subTest(key=key),patch.object(p.registry,'command') as command:
                with self.assertRaises(ValueError):p.context(dict(ENV,**{key:value}),publishing=True)
                command.assert_not_called()
    def test_context_reopens_reviewed_vm_smoke_and_rejects_missing_case_or_failure(self):
        profile,lock,checksum=p.image.candidate();proof=p.image.reviewed(ROOT/p.image.EVIDENCE)
        with patch.object(p.registry,'command',return_value='a'*40):self.assertEqual(p.context(ENV)[2],checksum)
        for mutate in (lambda v:v.update(passed=False),lambda v:v['smoke'].pop(),lambda v:v.update(candidate_sha256='0'*64),lambda v:v.update(local_image_retained=True),lambda v:v['runtime_probe'].update(uid=0),lambda v:v['smoke'][1].update(code=None),lambda v:v['native_client']['cases'].pop(),lambda v:v.update(native_network_removed=False),lambda v:v.pop('native_output'),lambda v:v['native_output'].update(stderr_bytes=1),lambda v:v.pop('native_network'),lambda v:v['native_network'].update(subnet_explicitly_requested=False)):
            value=copy.deepcopy(proof);mutate(value)
            with patch.object(p.registry,'command',return_value='a'*40),patch.object(p.image,'candidate',return_value=(profile,lock,checksum)),patch.object(p.image,'reviewed',return_value=value):
                with self.assertRaisesRegex(ValueError,'vm_evidence'):p.context(ENV)
    def test_docker_run_has_bounded_isolated_security_flags_and_owned_timeout_cleanup(self):
        calls=[]
        def docker(env,*args,**kw):
            calls.append(args)
            if args[0]=='run':raise subprocess.TimeoutExpired(['fixed'],1,stderr=b'PRIVATE-CANARY')
            if args[:2]==('container','inspect'):return subprocess.CompletedProcess([],0,json.dumps([{'Config':{'Labels':{'phase7.guard.owner':'a'*16}}}]).encode(),b'')
            return subprocess.CompletedProcess([],0,b'',b'')
        with patch.object(p.image,'docker',side_effect=docker),self.assertRaises(subprocess.TimeoutExpired):p.image.run({},'image','a'*16,0,['fixed'])
        for flag in ('--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=64'):self.assertIn(flag,calls[0])
        self.assertTrue(any(args[:2]==('rm','-f') for args in calls))
    def test_cleanup_rejects_arbitrary_reference_before_docker(self):
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory);(work/'preparation-summary.json').write_text(json.dumps(dict(local_tag='unowned',candidate_sha256='0'*64)))
            with patch.object(p.image,'docker') as docker,self.assertRaisesRegex(ValueError,'cleanup_reference'):p.cleanup(work)
            docker.assert_not_called()
    def publication(self,work,*,mismatch=False):
        profile,lock,checksum=p.image.candidate();local='phase7-guard-local:'+'a'*16;image_id='sha256:'+'b'*64;digest='sha256:'+'c'*64
        prepared=dict(passed=True,source_revision=ENV['GITHUB_SHA'],candidate_sha256=checksum,source_sha256=profile['source_sha256'],inputs=lock,local_image_retained=True,local_tag=local,local_image_id=image_id,
            native_client=p.image.reviewed(ROOT/p.image.EVIDENCE)['native_client'],native_output=p.image.reviewed(ROOT/p.image.EVIDENCE)['native_output'],native_network=p.image.reviewed(ROOT/p.image.EVIDENCE)['native_network'],native_network_removed=True)
        (work/'preparation-summary.json').write_text(json.dumps(prepared))
        immutable=p.registry.HOST+'/'+p.registry.REPO+'@'+digest;data=dict(config=dict(digest='sha256:'+'d'*64 if mismatch else image_id))
        report=dict(passed=False,pushed=False,push_attempted=False);commands=[]
        def command(stage,args,**kw):commands.append((stage,args,kw));return 'PRIVATE-CANARY' if stage=='authenticate' else ''
        with patch.object(p,'context',return_value=(profile,lock,checksum)),patch.object(p.registry,'command',side_effect=command),patch.object(p.registry,'manifest',side_effect=[urllib.error.HTTPError('fixed',404,'fixed',{},None),(digest,data),(digest,data)]),patch.object(p.image,'inspect',return_value={'Id':image_id,'RepoDigests':[immutable]}),patch.object(p.image,'verify_image',return_value={'passed':True}),patch.object(p.image,'docker',return_value=subprocess.CompletedProcess([],1,b'',b'')):
            if mismatch:
                with self.assertRaisesRegex(ValueError,'registry_config'):p.publish(work,ENV,report)
            else:p.publish(work,ENV,report)
        return report,commands
    def test_publication_verifies_manifest_and_pull_without_token_in_argv_or_summary(self):
        with tempfile.TemporaryDirectory() as directory:report,commands=self.publication(Path(directory))
        self.assertTrue(report['passed']);self.assertTrue(report['pushed']);self.assertTrue(report['pulled_artifact_verified']);self.assertTrue(report['temporary_registry_config_removed'])
        self.assertNotIn('PRIVATE-CANARY',json.dumps(report));self.assertTrue(all('PRIVATE-CANARY' not in ' '.join(args) for _,args,_ in commands))
        self.assertEqual(next(kw['stdin'] for stage,_,kw in commands if stage=='login'),'PRIVATE-CANARY\n')
    def test_failure_after_push_retains_push_state_and_private_auth_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:report,_=self.publication(Path(directory),mismatch=True)
        self.assertFalse(report['passed']);self.assertTrue(report['pushed']);self.assertTrue(report['push_attempted']);self.assertTrue(report['temporary_registry_config_removed'])
        self.assertEqual(report['stage'],'registry_manifest')


if __name__=='__main__':unittest.main()
