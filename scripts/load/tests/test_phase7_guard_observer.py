import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('guard_observer_test', ROOT/'scripts/load/phase7-guard-observer.py')
o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)
START = '2026-10-16T12:00:00Z'
REVISION = 'a'*40
UID = '11111111-1111-1111-1111-111111111111'
JID = '22222222-2222-2222-2222-222222222222'
PID = '33333333-3333-3333-3333-333333333333'
IMAGE = json.loads(o.PUBLICATION.read_text())['guard_image']
TARGET = 'd'*64
CANARY = 'PRIVATE-OBSERVATION-CANARY'


def backend():
    return dict(metadata=dict(name='backend', uid=UID), spec=dict(containers=[dict(name=n, image=IMAGE, env=[dict(name='PRIVATE', value=CANARY)]) for n in ('backend', 'phase7-collector')]),
        status=dict(containerStatuses=[dict(name=n, ready=True, restartCount=0, containerID='containerd://'+'b'*64,
            state=dict(running=dict(startedAt=START))) for n in ('backend', 'phase7-collector')]))


def app(phase='Failed'):
    return dict(metadata=dict(name=o.APP, uid=UID), spec=dict(source=dict(targetRevision='develop'), syncPolicy={}),
        status=dict(sync=dict(status='Synced', revision=REVISION), health=dict(status='Healthy'), operationState=dict(
            startedAt=START, phase=phase, message=CANARY, syncResult=dict(revision=REVISION, resources=[dict(kind='Job',
                name=o.JOB, namespace=o.NAMESPACE, hookType='PreSync', hookPhase='Succeeded' if phase=='Succeeded' else 'Failed')]))))


def job():
    return dict(metadata=dict(name=o.JOB, uid=JID, creationTimestamp=START, annotations={'argocd.argoproj.io/hook':'PreSync'}),
        spec=dict(backoffLimit=0, activeDeadlineSeconds=120, template=dict(spec=dict(serviceAccountName=o.JOB, restartPolicy='Never', containers=[dict(name='guard', image=IMAGE, command=['python3','/opt/guard/phase7-rollout-guard.py'],args=['check','--binding','/etc/guard/binding.json','--target-sha256',TARGET])]))), status={})


def pod(exit_code=2):
    return dict(metadata=dict(name='guard-pod', uid=PID, creationTimestamp=START, ownerReferences=[dict(kind='Job', uid=JID, controller=True)]),
        spec=dict(containers=[dict(name='guard',image=IMAGE)]),
        status=dict(phase='Failed' if exit_code else 'Succeeded', containerStatuses=[dict(name='guard', restartCount=0, imageID=IMAGE,
            state=dict(terminated=dict(exitCode=exit_code, reason='Error' if exit_code else 'Completed', startedAt=START, finishedAt='2026-10-16T12:00:01Z')))]))


def guard_log(passed=False):
    return json.dumps(dict(passed=passed, code=None if passed else 'rollout_guard_expired', phase='complete' if passed else 'binding',
        rollout_ready=False, durable_ack=False, deletion_count=0, target_sha256=TARGET, bytes_read=123, private=CANARY)).encode()


class Kube:
    def __init__(self):
        self.app=app(); self.job=job(); self.pods=[pod()]; self.backend=backend(); self.log_raw=guard_log(); self.events=[]
        self.calls=[]; self.final_backend=None; self.final_job=None; self.final_app=None; self.backend_reads=0; self.job_reads=0; self.app_reads=0
    def get(self, namespace, resource, *args, optional=False):
        self.calls.append((namespace, resource, args))
        if resource=='pods' and o.SELECTOR in args:
            self.backend_reads+=1
            value=dict(items=[self.final_backend if self.final_backend and self.backend_reads>1 else self.backend])
        elif resource=='application':
            self.app_reads+=1; value=self.final_app if self.final_app and self.app_reads>1 else self.app
        elif resource=='job':
            self.job_reads+=1; value=self.final_job if self.final_job and self.job_reads>1 else self.job
        elif resource=='pods': value=dict(items=self.pods)
        elif resource=='pod': value=self.pods[0]
        elif resource=='events': value=dict(items=self.events)
        elif resource=='applications':
            echo=app();echo['metadata']['name']='echo-dev';value=dict(items=[self.app,echo])
        elif resource=='appproject': value=dict(spec=dict(namespaceResourceWhitelist=[]))
        elif resource=='deployment' and namespace=='argocd': value=dict(spec=dict(template=dict(spec=dict(containers=[dict(name='server', image='quay.io/argoproj/argocd:v3.5.3')]))))
        elif resource=='deployment': value=dict(metadata=dict(name='backend',uid=UID),spec=dict(replicas=1,template=self.backend['spec'],selector=dict(matchLabels=dict(part.split('=') for part in o.SELECTOR.split(',')))))
        elif resource=='networkpolicies': value=dict(items=[dict(metadata=dict(name='dev-policy'),spec=dict(private=CANARY))])
        else: raise AssertionError('Unexpected read')
        return copy.deepcopy(value)
    def log(self, name): return self.log_raw


def base(kube):
    deployment=kube.get(o.NAMESPACE,'deployment',o.APP+'-backend')
    return dict(passed=True,mode='baseline',backend=o.backend(kube),guard_image=IMAGE,target_sha256=TARGET,
        deployment=dict(uid=deployment['metadata']['uid'],pod_template_sha256=o.sha(deployment['spec']['template'])))


class ObserverTests(unittest.TestCase):
    def run_capture(self, kube=None):
        kube=kube or Kube(); baseline=base(kube);kube.backend_reads=0
        return o.collect(kube,baseline,REVISION,START)
    def test_baseline_retains_only_hashes_not_environment_or_policy_bodies(self):
        result=o.baseline(Kube());self.assertTrue(result['passed']);self.assertNotIn(CANARY,json.dumps(result))
        self.assertEqual(result['guard_image'],json.loads(o.PUBLICATION.read_text())['guard_image'])
        self.assertFalse(result['rollout_ready']);self.assertEqual(len(result['applications']),2)
    def test_baseline_refuses_restart_not_ready_oom_or_changed_uid(self):
        for change in (lambda p:p['status']['containerStatuses'][0].update(restartCount=1),
                       lambda p:p['status']['containerStatuses'][0].update(restartCount=False),
                       lambda p:p['status']['containerStatuses'][0].update(ready=False),
                       lambda p:p['status']['containerStatuses'][0].update(lastState=dict(terminated=dict(reason='OOMKilled')))):
            k=Kube();change(k.backend)
            with self.assertRaises(o.Failure):o.baseline(k)
        k=Kube();k.final_backend=backend();k.final_backend['metadata']['uid']=PID
        with self.assertRaisesRegex(o.Failure,'backend_changed'):o.baseline(k)
    def test_guard_failure_is_distinct_from_successful_observation(self):
        result=self.run_capture();self.assertTrue(result['passed']);self.assertEqual(result['observed_outcome'],'blocked')
        self.assertEqual(result['first_failure'],'rollout_guard_expired');self.assertTrue(result['final_fence_verified'])
        self.assertNotIn(CANARY,json.dumps(result));self.assertFalse(result['rollout_ready'])
        self.assertEqual(result['pods'][0]['finished_at'],'2026-10-16T12:00:01Z')
    def test_only_matching_successful_hook_and_exit_zero_allow_observed_success(self):
        k=Kube();k.app=app('Succeeded');k.pods=[pod(0)];k.log_raw=guard_log(True)
        result=self.run_capture(k);self.assertEqual(result['observed_outcome'],'guard_and_sync_succeeded');self.assertFalse(result['rollout_ready'])
    def test_success_without_job_or_hook_result_is_refused(self):
        k=Kube();k.app=app('Succeeded');k.job=None
        with self.assertRaisesRegex(o.Failure,'success_without_guard'):self.run_capture(k)
        k=Kube();k.app=app('Succeeded');k.pods=[pod(0)];k.log_raw=guard_log(True);k.app['status']['operationState']['syncResult']['resources'][0]['hookPhase']='Failed'
        with self.assertRaisesRegex(o.Failure,'success_without_guard'):self.run_capture(k)
    def test_old_revision_or_operation_is_refused_and_render_condition_classified_without_text(self):
        k=Kube();k.app['status']['operationState']['syncResult']['revision']='b'*40
        k.app['status']['conditions']=[dict(type='ComparisonError',message='failed to generate manifest '+CANARY)]
        with self.assertRaises(o.Failure) as caught:self.run_capture(k)
        self.assertEqual(caught.exception.code,'guard_observer_operation_identity')
        self.assertEqual(caught.exception.safe_partial['argo_condition_indicators'],['render']);self.assertNotIn(CANARY,json.dumps(caught.exception.safe_partial))
    def test_wrong_job_owner_image_creation_time_or_argo_resource_refused(self):
        changes=(lambda k:k.pods[0]['metadata']['ownerReferences'][0].update(uid=UID),lambda k:k.job['spec']['template']['spec']['containers'][0].update(image='example.test/guard:latest'),lambda k:k.job['metadata'].update(creationTimestamp='2026-10-15T12:00:00Z'),lambda k:k.app['status']['operationState']['syncResult'].update(resources=[]))
        for change in changes:
            k=Kube();change(k)
            with self.assertRaises(o.Failure):self.run_capture(k)
    def test_replaced_job_or_changed_operation_or_backend_refused(self):
        for field in ('final_job','final_app','final_backend'):
            k=Kube()
            if field=='final_job':k.final_job=job();k.final_job['metadata']['uid']=PID
            if field=='final_app':k.final_app=app();k.final_app['status']['operationState']['startedAt']='2026-10-16T12:01:00Z'
            if field=='final_backend':k.final_backend=backend();k.final_backend['metadata']['uid']=PID
            with self.assertRaises(o.Failure) as caught:self.run_capture(k)
            self.assertFalse(caught.exception.safe_partial['final_fence_verified'])
    def test_startup_failures_are_recorded_without_fetching_guard_logs(self):
        for reason in ('ErrImagePull','ImagePullBackOff','CreateContainerConfigError','CrashLoopBackOff',CANARY):
            k=Kube();k.pods[0]['status']['containerStatuses'][0]['state']={'waiting':{'reason':reason,'message':CANARY}};k.log=lambda _:self.fail('No logs before Python starts')
            result=self.run_capture(k);self.assertEqual(result['observed_outcome'],'blocked');self.assertIsNone(result['guard']);self.assertNotIn(CANARY,json.dumps(result))
    def test_unschedulable_deadline_and_rbac_before_python_are_separate(self):
        k=Kube();k.pods[0]['status']['containerStatuses']=[];k.pods[0]['status']['conditions']=[dict(type='PodScheduled',status='False',reason='Unschedulable',message=CANARY)]
        self.assertEqual(self.run_capture(k)['first_failure'],'pod_scheduling')
        k=Kube();k.pods=[];k.job['status']['conditions']=[dict(type='Failed',status='True',reason='DeadlineExceeded',message=CANARY)]
        self.assertEqual(self.run_capture(k)['first_failure'],'job_DeadlineExceeded')
        k=Kube();k.pods=[];k.events=[dict(involvedObject=dict(uid=JID),reason='FailedCreate',message='forbidden '+CANARY)]
        result=self.run_capture(k);self.assertEqual(result['first_failure'],'job_permission_denied');self.assertNotIn(CANARY,json.dumps(result))
    def test_project_denial_and_render_failure_without_job_are_classified(self):
        for text,expected in (('resource not permitted in project '+CANARY,'argo_project_denied'),('helm template '+CANARY,'argo_render')):
            k=Kube();k.job=None;k.app['status']['operationState']['message']=text
            result=self.run_capture(k);self.assertEqual(result['first_failure'],expected);self.assertNotIn(CANARY,json.dumps(result))
    def test_exit_oom_without_log_is_retained(self):
        k=Kube();k.pods[0]['status']['containerStatuses'][0]['state']['terminated'].update(exitCode=137,reason='OOMKilled')
        result=self.run_capture(k);self.assertEqual(result['first_failure'],'pod_OOMKilled');self.assertEqual(result['pods'][0]['exit_code'],137)
    def test_log_exit_or_target_conflict_refuses(self):
        k=Kube();k.log_raw=guard_log(True)
        with self.assertRaisesRegex(o.Failure,'log_exit_mismatch'):self.run_capture(k)
        k=Kube();k.app=app('Succeeded');k.pods=[pod(0)];data=json.loads(guard_log(True));data['target_sha256']='e'*64;k.log_raw=json.dumps(data).encode()
        with self.assertRaisesRegex(o.Failure,'log_target'):self.run_capture(k)
    def test_invalid_duplicate_nonfinite_or_nonjson_log_is_not_stored(self):
        for raw in (CANARY.encode(),b'{"passed":false,"passed":true}',b'{"passed":NaN}',b'x'*4097):
            k=Kube();k.log_raw=raw
            with self.assertRaises(Exception) as caught:self.run_capture(k)
            self.assertNotIn(CANARY,json.dumps(caught.exception.safe_partial))
    def test_declared_pod_image_and_actual_digest_must_match_reviewed_job(self):
        for change in (lambda k:k.pods[0]['spec']['containers'][0].update(image='example.test/guard:latest'),
                       lambda k:k.pods[0]['status']['containerStatuses'][0].update(imageID='containerd://sha256:'+'e'*64),
                       lambda k:k.pods[0]['status']['containerStatuses'][0].update(imageID=''),
                       lambda k:k.job['spec'].update(backoffLimit=1),
                       lambda k:k.job['spec']['template']['spec']['containers'][0].update(args=['private'])):
            k=Kube();change(k)
            with self.assertRaises(o.Failure):self.run_capture(k)
    def test_deployment_change_during_observation_is_not_hidden_by_same_pod_uid(self):
        k=Kube();b=base(k);original=k.get;calls=0
        def read(namespace,resource,*args,**kw):
            nonlocal calls
            result=original(namespace,resource,*args,**kw)
            if namespace==o.NAMESPACE and resource=='deployment':
                calls+=1
                if calls>1:result['spec']['template']['changed']=True
            return result
        k.get=read
        with self.assertRaisesRegex(o.Failure,'deployment_changed'):o.collect(k,b,REVISION,START)
    def test_first_specific_failure_is_not_replaced_by_later_argo_summary(self):
        k=Kube();k.events=[dict(involvedObject=dict(uid=JID),reason='FailedCreate',message='forbidden '+CANARY)]
        result=self.run_capture(k)
        self.assertEqual(result['first_failure'],'rollout_guard_expired')
        self.assertIn('job_permission_denied',result['failures']);self.assertIn('argo_unknown',result['failures'])
    def test_guard_failure_codes_cover_the_published_preservation_contract(self):
        import test_phase7_rollout_guard as fixture
        self.assertTrue({'preservation_'+c for c in fixture.g.p.CODES} <= o.GUARD_CODES)
        self.assertTrue({'rollout_guard_'+c for c in fixture.g.CODES} <= o.GUARD_CODES)
    def test_client_preflight_failure_is_preserved_without_endpoint_or_token_values(self):
        k=Kube();value=json.loads(guard_log());value.update(code='rollout_guard_client_config',phase='source',client=dict(
            mode='PRIVATE-CANARY',endpoint_valid=False,token_readable=False,reason='invalid_service_endpoint',host=CANARY,token=CANARY))
        k.log_raw=json.dumps(value).encode();result=self.run_capture(k)
        self.assertEqual(result['first_failure'],'rollout_guard_client_config')
        self.assertEqual(result['guard']['client']['reason'],'invalid_service_endpoint')
        self.assertEqual(result['guard']['client']['mode'],'explicit_projected_refs');self.assertNotIn(CANARY,json.dumps(result))
    def test_cli_failure_preserves_partial_classification_without_success_flag_or_messages(self):
        k=Kube();b=base(k);k.log_raw=CANARY.encode()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'base';path.write_text(json.dumps(b));out=Path(directory)/'out'
            import io,contextlib
            buffer=io.StringIO()
            with patch.object(o,'Kubectl',return_value=k),contextlib.redirect_stdout(buffer):
                code=o.main(['observe','--baseline',str(path),'--expected-revision',REVISION,'--operation-started-at',START,'--output',str(out)])
            self.assertEqual(code,2);result=json.loads(out.read_text());self.assertFalse(result['passed'])
            self.assertNotIn('passed',result['partial']);self.assertNotIn(CANARY,buffer.getvalue())
            o.stamp(result['observed_at'])
            self.assertFalse(result['partial']['final_fence_verified'])
    def test_fixed_context_and_read_commands_and_timeout_capture_no_raw(self):
        k=o.Kubectl()
        with patch.object(o.subprocess,'run',return_value=subprocess.CompletedProcess([],0,b'{"items":[]}',b'')) as run:
            k.get(o.NAMESPACE,'pods','-l',o.SELECTOR,'--chunk-size=2')
        args=run.call_args.args[0];self.assertEqual(args[:6],['kubectl','--context',o.CONTEXT,'--request-timeout=8s','-n',o.NAMESPACE]);self.assertNotIn('--limit=2',args)
        self.assertTrue(run.call_args.kwargs['capture_output'])
        with patch.object(o.subprocess,'run',side_effect=subprocess.TimeoutExpired(['private'],1,stderr=CANARY.encode())):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:k.get(o.NAMESPACE,'pods')
        self.assertNotIn(CANARY,json.dumps(o.diagnostics.exception_diagnostic(caught.exception)))
    def test_output_never_overwrites_existing_or_symlink_and_rejects_pagination(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'out';o.write(path,{'passed':True});original=path.read_bytes()
            with self.assertRaises(OSError):o.write(path,{'passed':False})
            self.assertEqual(path.read_bytes(),original)
            link=Path(directory)/'link';link.symlink_to(path)
            with self.assertRaises(OSError):o.write(link,{'passed':False})
        with self.assertRaisesRegex(o.Failure,'pagination'):o.items(dict(items=[],metadata=dict(continue_='ignored',**{'continue':'next'})))


@unittest.skipUnless(shutil.which('helm'),'helm required')
class CandidateTests(unittest.TestCase):
    def test_application_is_unarmed_pinned_validation_only_and_project_scope_unchanged(self):
        candidate=ROOT/'deploy/candidates/phase7-guard-check'
        app=json.loads((candidate/'application.json').read_bytes())
        self.assertEqual(app['spec']['source']['targetRevision'],'REQUIRED_REVIEWED_VALIDATION_SHA')
        self.assertEqual(app['spec']['syncPolicy']['retry']['limit'],0)
        self.assertFalse(app['spec']['syncPolicy']['automated']['prune'])
        self.assertEqual(app['spec']['destination']['namespace'],o.NAMESPACE)
        self.assertEqual(app['spec']['source']['helm']['valueFiles'],['../../envs/dev/virtual-room-values.yaml','../../candidates/phase7-guard-check/values.yaml'])
        self.assertEqual((candidate/'project-dev.yaml').read_bytes(),(ROOT/'deploy/candidates/phase7-profile3/project-dev.yaml').read_bytes())
        contract=json.loads((candidate/'contract.json').read_bytes());self.assertFalse(contract['live_gate_ready']);self.assertIsNone(contract['validation_revision'])
    def test_historical_profile2_target_with_guard_only_and_unarmed_default(self):
        import test_phase7_rollout_guard as fixture
        candidate=ROOT/'deploy/candidates/phase7-guard-check'
        contract=json.loads((candidate/'contract.json').read_bytes());pub=json.loads(o.PUBLICATION.read_bytes())
        self.assertEqual(contract['guard_image'],pub['guard_image']);self.assertFalse(contract['fresh_binding_present'])
        f=fixture.GuardTests();f.setUp()
        try:
            # This immutable validation candidate targets profile2 even after
            # active dev advances to a different image and external binding.
            work=f.root/'legacy-repository';chart=fixture.legacy_repository(work)
            for path,digest in contract['baseline_files'].items():self.assertEqual(__import__('hashlib').sha256((work/path).read_bytes()).hexdigest(),digest)
            flags=['helm','template','virtual-room-dev',str(chart),'-n',o.NAMESPACE,'-f',str(work/'deploy/envs/dev/virtual-room-values.yaml')]
            before=subprocess.run(flags,capture_output=True,text=True,timeout=20);self.assertEqual(before.returncode,0)
            failed=subprocess.run(flags+['-f',str(candidate/'values.yaml')],capture_output=True,timeout=20);self.assertNotEqual(failed.returncode,0)
            binding=fixture.g.prepare(f.evidence,f.receipt,fixture.SPEC,fixture.PROFILE,fixture.COLLECTOR,'reviewed-pod',contract['target_sha256'],now=fixture.NOW+1)
            (chart/'files/phase7-rollout-binding.json').write_bytes(fixture.g.p.retention.encode(binding))
            after=subprocess.run(flags+['-f',str(candidate/'values.yaml')],capture_output=True,text=True,timeout=20);self.assertEqual(after.returncode,0,after.stderr)
            ordinary=[part for part in after.stdout.split('---\n') if 'templates/phase7-rollout-guard.yaml' not in part]
            self.assertEqual('---\n'.join(ordinary),before.stdout)
            expected=json.loads((ROOT/'deploy/candidates/phase7-profile3/rollback.json').read_bytes())['files']['deploy/helm/virtual-room/files/phase7-request-profile.json']['contents'].encode()
            self.assertEqual((chart/'files/phase7-request-profile.json').read_bytes(),expected)
            with self.assertRaises(fixture.g.GuardFailure):fixture.g.checked(binding,contract['target_sha256'],fixture.NOW+301)
            for required in ('BeforeHookCreation','activeDeadlineSeconds: 120','backoffLimit: 0','resourceNames: ["reviewed-pod"]',contract['guard_image']):self.assertIn(required,after.stdout)
        finally:f.tearDown()


if __name__=='__main__':unittest.main()
