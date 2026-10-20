#!/usr/bin/env python3
"""Build/smoke the standalone guard on Linux; no cloud authentication or publication."""
import argparse
import datetime
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
MODULES = ('phase7-rollout-guard.py', 'phase7-trace-preservation-source.py', 'preserve-phase7-traces.py',
           'phase7-trace-stream.py', 'phase7-trace-retention.py', 'collect-phase7-traces.py',
           'phase7-tracing-observer.py', 'phase7-diagnostics.py', 'phase7-collector-counters.py')
DOCKERFILE = 'scripts/load/rollout-guard-image/Dockerfile'
LOCK = 'scripts/load/rollout-guard-image/inputs.lock.json'
CANDIDATE = 'scripts/ci/phase7-guard-publication-candidate.json'
NATIVE_FIXTURE = 'scripts/load/guard-native-client-fixture.py'
SOURCES = (DOCKERFILE, LOCK, 'scripts/load/build-phase7-guard-image.py', NATIVE_FIXTURE) + tuple('scripts/load/'+n for n in MODULES)
EVIDENCE = 'docs/evidence/phase7-single-pod/guard-network-ipam-validation-20261020/image-summary.json'
spec = importlib.util.spec_from_file_location('image_guard', ROOT/'scripts/load/phase7-rollout-guard.py')
guard = importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)


def fail(code):
    raise ValueError('guard_image_'+code)


def sha(raw): return hashlib.sha256(raw).hexdigest()


def reviewed(path):
    return guard.adapter.read_json(path, 65536)


def candidate(root=ROOT):
    value = reviewed(root/CANDIDATE); lock = reviewed(root/LOCK)
    if (set(value) != {'schema', 'status', 'source_sha256', 'validation_evidence'} or type(value['schema']) is not int
            or value['schema'] != 1 or value['status'] != 'reviewed-inputs-pending-publication'
            or value['validation_evidence'] != EVIDENCE or set(value['source_sha256']) != set(SOURCES)):
        fail('candidate')
    actual = {n:sha(guard.p.retention.safe_bytes(root/n)) for n in SOURCES}
    if actual != value['source_sha256']: fail('source_mismatch')
    if (set(lock) != {'schema','platform','python_image','kubectl_image','kubectl_version','kubectl_binary_sha256'}
            or type(lock['schema']) is not int or lock['schema'] != 1 or lock['platform'] != 'linux/amd64'
            or not re.fullmatch(r'docker.io/library/python@sha256:[0-9a-f]{64}',lock['python_image'])
            or not re.fullmatch(r'registry.k8s.io/kubectl@sha256:[0-9a-f]{64}',lock['kubectl_image'])
            or not re.fullmatch(r'v1\.35\.[0-9]+',lock['kubectl_version'])
            or not re.fullmatch('[0-9a-f]{64}',lock['kubectl_binary_sha256'])): fail('inputs')
    return value, lock, sha(guard.p.retention.safe_bytes(root/CANDIDATE))


def command(args, *, timeout=60, env=None, stdin=None, check=True):
    response = subprocess.run(args,input=stdin,capture_output=True,timeout=timeout,env=env)
    if check and response.returncode:
        raise subprocess.CalledProcessError(response.returncode,args,output=response.stdout,stderr=response.stderr)
    return response


def docker(env, *args, **kw): return command(['docker',*args],env=env,**kw)


def inspect(env, reference):
    return json.loads(docker(env,'image','inspect',reference).stdout)[0]


PROBE = '''import os,json,hashlib,subprocess,sys,errno
from pathlib import Path
expected=json.loads(sys.argv[1]);lock=json.loads(sys.argv[2])
actual={n:hashlib.sha256((Path('/opt/guard')/n).read_bytes()).hexdigest() for n in expected}
client=json.loads(subprocess.run(['kubectl','version','--client','-o','json'],capture_output=True,check=True,timeout=5).stdout)['clientVersion']['gitVersion']
try:Path('/opt/guard/.write-probe').write_bytes(b'x');blocked=False;number=None
except OSError as e:blocked=True;number=e.errno
r=dict(uid=os.getuid(),gid=os.getgid(),python_version='.'.join(map(str,sys.version_info[:3])),module_sha256=actual,kubectl_version=client,kubectl_binary_sha256=hashlib.sha256(Path('/usr/local/bin/kubectl').read_bytes()).hexdigest(),root_write_blocked=blocked,write_errno=number,kubeconfig_empty=os.environ.get('KUBECONFIG')=='/dev/null')
r['passed']=r['uid']==65532 and r['gid']==65532 and sys.version_info[:2]==(3,12) and actual==expected and client==lock['kubectl_version'] and r['kubectl_binary_sha256']==lock['kubectl_binary_sha256'] and blocked and number==errno.EROFS and r['kubeconfig_empty']
print(json.dumps(r));raise SystemExit(0 if r['passed'] else 1)
'''


def run(env, image, owner, index, args, *, entrypoint=None, extra=(), network='none'):
    if network not in ('none','phase7-guard-native-'+owner):fail('network_ownership')
    name = 'phase7-guard-'+owner+'-'+str(index)
    flags = ['run','--rm','--name',name,'--label','phase7.guard.owner='+owner,
             '--network='+network,'--read-only','--cap-drop=ALL','--security-opt=no-new-privileges',
             '--pids-limit=64','--memory=192m','--cpus=0.5','--tmpfs','/tmp:rw,noexec,nosuid,size=8m,mode=1777']
    if entrypoint: flags += ['--entrypoint',entrypoint]
    try:
        return docker(env,*flags,*extra,image,*args,timeout=45,check=False)
    finally:
        found=docker(env,'container','inspect',name,check=False)
        if found.returncode==0:
            value=json.loads(found.stdout)[0]
            if value['Config'].get('Labels',{}).get('phase7.guard.owner')!=owner:fail('container_ownership')
            docker(env,'rm','-f',name)


def verify_image(env, image, profile, lock, checksum, owner, index=0):
    value=inspect(env,image)
    if (value['Os']!='linux' or value['Architecture']!='amd64'
            or value['Config'].get('User')!='65532:65532'
            or value['Config'].get('Entrypoint')!=['python3','/opt/guard/phase7-rollout-guard.py']
            or value['Config'].get('Labels',{}).get('io.virtual-room.guard.candidate')!=checksum):fail('image_contract')
    modules={n:profile['source_sha256']['scripts/load/'+n] for n in MODULES}
    response=run(env,image,owner,index,['-c',PROBE,json.dumps(modules),json.dumps(lock)],entrypoint='python3')
    if response.returncode or response.stderr:raise subprocess.CalledProcessError(response.returncode or 1,['fixed_probe'],output=response.stdout,stderr=response.stderr)
    result=json.loads(response.stdout)
    if result.get('passed') is not True:fail('runtime_probe')
    return result


def fixture(directory):
    """Synthetic four-span source only. Never read real GKE traces or credentials."""
    nonce='a'*32;uid='12345678-1234-1234-1234-123456789abc'
    raw=b''
    for index,role in enumerate(('http.request','db.acquire','db.query','redis.command')):
        span=dict(traceId=nonce,spanId=('%016x'%(index+1)),name=role,startTimeUnixNano='1000000',endTimeUnixNano='3000000',status={})
        if index:span['parentSpanId']='0000000000000001'
        raw+=(json.dumps({'resourceSpans':[{'resource':{},'scopeSpans':[{'scope':{'name':'diagnostic'},'spans':[span]}]}]})+'\n').encode()
    spec=dict(pod_uid=uid,collector_container_id='containerd://'+'3'*64,collector_started_at='2026-10-15T00:00:00Z',
              expected_ids=[nonce],nonce_evidence_sha256=sha(guard.p.retention.encode([nonce])))
    profile=dict(diagnostic_image='example.invalid/backend@sha256:'+'4'*64,image_source_revision='5'*40)
    collector=guard.p.counter_contract.IMAGE;identity=guard.adapter.checked_spec(spec,profile)
    snapshot=dict(identity=identity,files=[dict(name='trace.jsonl',identity='1:1',size=len(raw))],
                  counters=dict(accepted=4,sent=4,refused=0,failed=0,receiver_failed=0,filtered=0))
    class Source:
        def snapshot(self,timeout):return snapshot
        def read(self,file,offset,count,timeout):return raw[offset:offset+count]
    evidence=directory/'evidence';evidence.mkdir(mode=0o700)
    result=guard.p.preserve(Source(),evidence,[nonce],identity)
    if result['passed'] is not True:fail('fixture')
    start=datetime.datetime.now(datetime.timezone.utc).isoformat();receipt=directory/'receipt.json'
    receipt.write_bytes(guard.p.retention.encode(dict(cli_exit_code=0,cli_invocations=1,result=result,load_started=False,pod_or_runner_write=False,expected_identity=identity,started_at_utc=start)))
    binding=guard.prepare(evidence,receipt,spec,profile,collector,'reviewed-pod','a'*64,ttl=900)
    files=directory/'files';files.mkdir();data=files/'..2026';data.mkdir()
    sa=files/'serviceaccount';sa.mkdir()
    (sa/'token').write_text('synthetic-native-fixture-one')
    (sa/'namespace').write_text('virtual-room-dev')
    (sa/'ca.crt').write_text('synthetic-ca-for-fake-kubectl-only')
    (data/'binding.json').write_bytes(guard.p.retention.encode(binding))
    (files/'..data').symlink_to('..2026',target_is_directory=True);(files/'binding.json').symlink_to('..data/binding.json')
    stale=dict(binding,observed_at='2026-01-01T00:00:00Z',expires_at='2026-01-01T00:05:00Z')
    (files/'stale.json').write_bytes(guard.p.retention.encode(stale))
    pod=dict(metadata=dict(uid=uid),spec=dict(containers=[dict(name='backend',image=profile['diagnostic_image']),dict(name='phase7-collector',image=collector)]),
        status=dict(containerStatuses=[dict(name=n,ready=True,restartCount=0,lastState={},containerID=spec['collector_container_id'] if n=='phase7-collector' else 'containerd://'+'6'*64,state=dict(running=dict(startedAt=spec['collector_started_at']))) for n in ('backend','phase7-collector')]))
    (files/'source.json').write_text(json.dumps(dict(pod=pod,raw=raw.decode(),metrics_command=guard.adapter.METRICS_COMMAND,
        metrics='otelcol_process_uptime 60\n'+''.join(n+' '+str(snapshot['counters'][k])+'\n' for k,n in guard.adapter.METRICS.items()))))
    (files/'kubectl').write_text('''#!/usr/local/bin/python3
import json,sys,os,re
from pathlib import Path
d=json.loads(Path('/fixture/source.json').read_text());args=sys.argv[1:];mode=os.environ.get('GUARD_FIXTURE_MODE','normal')
assert args[0]=='--kubeconfig';config=json.loads(Path(args[1]).read_text())
assert config['users'][0]['user']=={'tokenFile':'/var/run/secrets/kubernetes.io/serviceaccount/token'}
assert args[2:5]==['--request-timeout=3s','-n','virtual-room-dev'];a=args[5:];raw=d['raw'].encode()
if mode=='denied':sys.stderr.write('Forbidden PRIVATE-CANARY');sys.exit(1)
if a[0]=='get':
 if mode=='uid':d['pod']['metadata']['uid']='11111111-1111-1111-1111-111111111111'
 out=json.dumps(d['pod']).encode()
elif a[-1]==d['metrics_command']:out=d['metrics'].encode()
elif 'dd if=' in a[-1]:
 skip=int(re.search(r'skip=([0-9]+)',a[-1])[1]);count=int(re.search(r'count=([0-9]+)',a[-1])[1])
 if mode=='content':raw=raw.replace(b'http.request',b'xxxx.request')
 meta=b'1:1 '+str(len(raw)).encode();out=meta+b'\\n'+raw[skip*4096:(skip+count)*4096]+b'\\n'+meta+b'\\n'
else:out=b'/var/lib/phase7-traces/trace.jsonl 1:1 '+str(len(raw)+(1 if mode=='growth' else 0)).encode()+b'\\n'
sys.stdout.buffer.write(out)
''');(files/'kubectl').chmod(0o555)
    for path in files.rglob('*'):
        if path.is_dir() and not path.is_symlink():path.chmod(0o755)
        if path.is_file() and not path.is_symlink() and path.name!='kubectl':path.chmod(0o444)
    files.chmod(0o755)
    return files


NATIVE_CASES = ('legacy_timeout_localhost_fallback','legacy_without_override_incluster','explicit_native_tls_get',
    'projected_symlink_native_get','projected_token_rotation_native_get','native_forbidden_redacted',
    'native_error_body_redacted','native_wrong_ca','native_request_timeout','native_process_timeout',
    'loopback_endpoint_rejected','missing_projected_token','unreadable_ca','wrong_namespace_rejected','client_scratch_removed')


def native_files(files,address,root):
    native=files/'native';native.mkdir(mode=0o755);native.chmod(0o755)
    for stem in ('server','wrong'):
        command(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=guard-native-fixture',
            '-addext','subjectAltName=IP:'+address,'-keyout',str(native/(stem+'.key')),'-out',str(native/(stem+'.crt'))],timeout=15)
    ca=files/'serviceaccount/ca.crt';ca.chmod(0o600);ca.write_bytes((native/'server.crt').read_bytes());ca.chmod(0o444)
    shutil.copyfile(root/NATIVE_FIXTURE,files/'native-driver.py')
    for path in (*native.iterdir(),files/'native-driver.py'):path.chmod(0o444)


def native_verified(value):
    return (isinstance(value,dict) and value.get('passed') is True and value.get('real_credentials') is False
        and value.get('cloud_load') is False and value.get('raw_output_stored') is False
        and value.get('fixture_directory_removed') is True and value.get('server_closed') is True
        and value.get('thread_stopped') is True and value.get('stage')=='complete'
        and value.get('error_class') is None and value.get('cleanup_error_class') is None
        and [(x.get('case'),x.get('passed')) for x in value.get('cases',[])]==[(x,True) for x in NATIVE_CASES])


def native_output_evidence(response):
    """Classify captured bytes in memory; never retain excerpts, argv or messages."""
    stderr=response.stderr or b'';stdout=response.stdout or b''
    diagnostic=guard.p.diagnostics.safe_diagnostic(guard.p.diagnostics.exception_diagnostic(
        subprocess.CalledProcessError(response.returncode if response.returncode is not None else -1,
            ['native-fixture'], stderr=stderr)))
    classes=('ValueError','OSError','PermissionError','FileNotFoundError','TimeoutExpired',
             'CalledProcessError','AssertionError','KeyError','AttributeError','RuntimeError','gaierror','SSLError')
    matched=re.findall(rb'(?:^|\n)([A-Za-z_][A-Za-z0-9_]*)(?::|\n|$)',stderr)
    error_class=next((c.decode() for c in reversed(matched) if c.decode() in classes),None)
    lowered=stderr.lower()
    docker_patterns={
        'static_ip_requires_configured_subnet':(b'user specified ip address is supported only when connecting to networks with user configured subnets',),
        'invalid_endpoint_settings':(b'invalid endpoint settings',),
        'address_outside_subnet':(b'no configured subnet or ip-range contain',),
        'address_already_in_use':(b'address already in use',b'address already allocated'),
        'network_setup_failed':(b'failed to set up container networking',b'failed to create endpoint'),
        'runtime_create_failed':(b'oci runtime create failed',b'failed to create task',b'failed to create shim task'),
        'daemon_unreachable':(b'cannot connect to the docker daemon',),
        'image_unavailable':(b'no such image',b'pull access denied'),
        'invalid_run_option':(b'unknown flag:',b'unknown shorthand flag:'),
        'cgroup_error':(b'cgroup',),
    }
    return dict(returncode=response.returncode,stdout_bytes=len(stdout),stderr_bytes=len(stderr),
        stderr_nonempty=bool(stderr),stdout_oversize=len(stdout)>65536,
        stdout_canary=b'PRIVATE-NATIVE-CANARY' in stdout,stdout_json_valid=False,
        python_traceback=b'Traceback (most recent call last):' in stderr,
        python_error_class=error_class,fixture_endpoint_error=b'fixture_endpoint' in stderr,
        stderr_indicators=diagnostic.get('stderr_indicators',[]),
        docker_run_failed=response.returncode==125,
        docker_indicators=[code for code,patterns in docker_patterns.items() if any(p in lowered for p in patterns)],
        docker_warning=b'WARNING:' in stderr,raw_output_stored=False)


def native_output_verified(value):
    return (isinstance(value,dict) and type(value.get('returncode')) is int and value['returncode']==0
        and type(value.get('stdout_bytes')) is int and 0<value['stdout_bytes']<=65536
        and type(value.get('stderr_bytes')) is int and value['stderr_bytes']==0
        and all(value.get(k) is False for k in ('stderr_nonempty','stdout_oversize','stdout_canary','raw_output_stored'))
        and value.get('stdout_json_valid') is True)


def native_network_verified(value):
    return (isinstance(value,dict) and value.get('driver')=='bridge'
        and all(value.get(k) is True for k in ('internal','owner_matched','static_ip_requested',
            'subnet_explicitly_requested','address_in_subnet','allocator_selected_subnet_reused')))


def native_report(value):
    if not isinstance(value,dict) or type(value.get('schema')) is not int or value['schema']!=1:fail('native_schema')
    result={key:value.get(key) if type(value.get(key)) is bool else None for key in
        ('passed','real_credentials','cloud_load','raw_output_stored','fixture_directory_removed','server_closed','thread_stopped')}
    cases=value.get('cases')
    if not isinstance(cases,list) or len(cases)>len(NATIVE_CASES):fail('native_schema')
    result.update(schema=1,cases=[])
    for index,case in enumerate(cases):
        if not isinstance(case,dict) or case.get('case')!=NATIVE_CASES[index] or type(case.get('passed')) is not bool:fail('native_schema')
        result['cases'].append(dict(case=case['case'],passed=case['passed']))
    result['error_class']=value.get('error_class') if value.get('error_class') in (
        'ValueError','OSError','PermissionError','FileNotFoundError','TimeoutExpired','CalledProcessError',
        'AssertionError','KeyError','AttributeError','RuntimeError','gaierror','SSLError') else None
    # Any reported error, including an unknown class, must prevent publication.
    if value.get('error_class') is not None and result['error_class'] is None:result['error_class']='UNKNOWN'
    result['cleanup_error_class']=value.get('cleanup_error_class') if value.get('cleanup_error_class') in (
        'OSError','PermissionError','FileNotFoundError','RuntimeError') else 'UNKNOWN' if value.get('cleanup_error_class') is not None else None
    stages={'imports','binding','endpoint','server_bind','tls_setup','server_thread','cases','cleanup','complete'}
    result['stage']=value.get('stage') if value.get('stage') in stages else 'UNKNOWN'
    result['active_case']=value.get('active_case') if value.get('active_case') in NATIVE_CASES else None
    if isinstance(value.get('diagnostic'),dict):result['diagnostic']=guard.p.diagnostics.safe_diagnostic(value['diagnostic'])
    if isinstance(value.get('client'),dict):result['client']=guard.p.diagnostics.safe_guard_client(value['client'])
    command=value.get('case_command')
    if isinstance(command,dict):result['case_command']={key:command[key] for key in
        ('returncode','stdout_bytes','stderr_bytes') if type(command.get(key)) is int}
    return result


def verify_native(env,reference,owner,network,address,report=None):
    try:
        response=run(env,reference,owner,99,['/fixture/native-driver.py'],entrypoint='python3',network=network,
            extra=('--ip',address,'--env','KUBERNETES_SERVICE_HOST='+address,'--env','KUBERNETES_SERVICE_PORT=9443'))
    except subprocess.TimeoutExpired as error:
        if report is not None:
            report['native_output']=native_output_evidence(subprocess.CompletedProcess([],None,error.stdout,error.stderr))
            report['native_output']['diagnostic']=guard.p.diagnostics.safe_diagnostic(guard.p.diagnostics.exception_diagnostic(error))
        raise
    output=native_output_evidence(response)
    if report is not None:report['native_output']=output
    value=None
    if not output['stdout_oversize'] and not output['stdout_canary']:
        try:
            def pairs(items):
                result={}
                for key,item in items:
                    if key in result:fail('native_schema')
                    result[key]=item
                return result
            def constant(_):fail('native_schema')
            value=native_report(json.loads(response.stdout,object_pairs_hook=pairs,parse_constant=constant))
            output['stdout_json_valid']=True
        except (ValueError,TypeError,UnicodeError):pass
    # A safe partial report remains useful when stderr makes the outer contract fail.
    if report is not None and value is not None:report['native_client']=value
    if output['stderr_nonempty'] or output['stdout_oversize'] or output['stdout_canary']:fail('native_output')
    if value is None:fail('native_schema')
    if report is not None:report['native_client']=value
    if response.returncode or not native_verified(value):fail('native_client')
    return value


def runtime_context(root,context):
    context.mkdir(mode=0o700)
    for n in (DOCKERFILE,)+tuple('scripts/load/'+n for n in MODULES):
        path=context/n;path.parent.mkdir(mode=0o755,parents=True,exist_ok=True);shutil.copyfile(root/n,path);path.chmod(0o444)


def prepare_native_network(env,owner,report):
    """Let Docker select a free subnet, then explicitly configure our owned network."""
    network='phase7-guard-native-'+owner
    def checked():
        value=json.loads(docker(env,'network','inspect',network).stdout)[0]
        if (value.get('Internal') is not True or value.get('Driver')!='bridge'
                or value.get('Labels',{}).get('phase7.guard.owner')!=owner or value.get('Containers')):fail('network_ownership')
        configs=value.get('IPAM',{}).get('Config',[])
        if len(configs)!=1:fail('network_contract')
        subnet=ipaddress.ip_network(configs[0]['Subnet'])
        if subnet.version!=4 or subnet.num_addresses<4:fail('network_contract')
        address=subnet.network_address+2
        if str(address)==configs[0].get('Gateway'):fail('network_contract')
        return subnet,str(address)
    docker(env,'network','create','--internal','--label','phase7.guard.owner='+owner,network)
    subnet,address=checked()
    report['native_network']=dict(internal=True,owner_matched=True,driver='bridge',static_ip_requested=True,
        subnet_explicitly_requested=False,address_in_subnet=True,allocator_selected_subnet_reused=False)
    # This empty network is owned by this invocation. A concurrent allocation conflict
    # causes a normal failure; do not pick another subnet or retry a native fixture.
    docker(env,'network','rm',network)
    docker(env,'network','create','--internal','--subnet',str(subnet),'--label','phase7.guard.owner='+owner,network)
    actual,actual_address=checked()
    if actual!=subnet or actual_address!=address:fail('network_contract')
    report['native_network'].update(subnet_explicitly_requested=True,allocator_selected_subnet_reused=True)
    return network,address


def build(work, *, keep=False, root=ROOT):
    if platform.system()!='Linux' or platform.machine()!='x86_64':fail('platform')
    profile,lock,checksum=candidate(root);owner=uuid.uuid4().hex[:16]
    tag='phase7-guard-local:'+owner;test_tag='phase7-guard-fixture:'+owner
    report=dict(schema=1,passed=False,candidate_sha256=checksum,source_sha256=profile['source_sha256'],
                inputs=lock,cloud_load=False,raw_output_stored=False,stage='build')
    with tempfile.TemporaryDirectory(prefix='phase7-guard-build-',dir=work) as tmp:
        private=Path(tmp);config=private/'docker';config.mkdir(mode=0o700);env=dict(os.environ,DOCKER_CONFIG=str(config))
        built=False;fixture_built=False;native_attempted=False;network='phase7-guard-native-'+owner
        try:
            report['stage']='engine_info'
            engine=docker(env,'version','--format','{{.Server.Version}}').stdout.decode().strip()
            if len(engine)>64 or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z._-]+)?',engine):fail('engine_version')
            report['docker_engine_version']=engine
            report['stage']='build'
            context=private/'context';runtime_context(root,context)
            docker(env,'build','--platform=linux/amd64','--network=none','--pull','--label','io.virtual-room.guard.candidate='+checksum,
                '--build-arg','KUBECTL_IMAGE='+lock['kubectl_image'],'--build-arg','PYTHON_IMAGE='+lock['python_image'],
                '-t',tag,'-f',str(context/DOCKERFILE),str(context),timeout=360)
            built=True;report.update(stage='runtime_probe',local_image_id=inspect(env,tag)['Id'])
            report['runtime_probe']=verify_image(env,tag,profile,lock,checksum,owner)
            report['stage']='fixture_smoke';fixture_context=private/'fixture';fixture_context.mkdir()
            files=fixture(fixture_context)
            report['stage']='native_prepare'
            native_attempted=True
            network,address=prepare_native_network(env,owner,report)
            native_files(files,address,root)
            (fixture_context/'Dockerfile').write_text('FROM '+tag+'\nCOPY files/ /fixture/\nCOPY files/serviceaccount/ /var/run/secrets/kubernetes.io/serviceaccount/\n')
            docker(env,'build','--network=none','--label','io.virtual-room.guard.candidate='+checksum,'-t',test_tag,str(fixture_context),timeout=120)
            fixture_built=True;smokes=[]
            report['smoke']=smokes
            report['stage']='native_client'
            report['native_client']=verify_native(env,test_tag,owner,network,address,report)
            report['stage']='fixture_smoke'
            cases=(('normal',None,0),('stale','rollout_guard_expired',2),('uid','preservation_identity_changed',2),
                   ('growth','rollout_guard_changed',2),('content','rollout_guard_changed',2),('denied','rollout_guard_source',2),('missing','rollout_guard_input',2))
            for index,(mode,code,exit_code) in enumerate(cases,1):
                report['active_case']=mode
                name='stale.json' if mode=='stale' else 'absent.json' if mode=='missing' else 'binding.json'
                result=run(env,test_tag,owner,index,['check','--binding','/fixture/'+name,'--target-sha256','a'*64],
                    extra=('--env','PATH=/fixture:/usr/local/bin:/usr/bin:/bin','--env','GUARD_FIXTURE_MODE='+mode,
                           '--env','KUBERNETES_SERVICE_HOST=10.96.0.1','--env','KUBERNETES_SERVICE_PORT=443'))
                if result.stderr or b'PRIVATE-CANARY' in result.stdout or len(result.stdout)>65536:fail('unsafe_output')
                value=json.loads(result.stdout)
                passed=result.returncode==exit_code and value.get('passed') is (exit_code==0) and value.get('code')==code
                safe_codes={None}|{'rollout_guard_'+c for c in guard.CODES}|{'preservation_'+c for c in guard.p.CODES}
                smokes.append(dict(case=mode,passed=passed,exit=result.returncode,code=value.get('code') if value.get('code') in safe_codes else 'invalid_code',diagnostic=guard.p.diagnostics.safe_diagnostic(value.get('diagnostic')) if value.get('diagnostic') else None))
                if not passed:fail('smoke')
            report.update(passed=True,stage='complete',smoke=smokes,local_tag=tag)
        except Exception as error:
            report.update(failure_code=str(error) if isinstance(error,ValueError) and re.fullmatch('guard_image_[a-z_]+',str(error)) else 'guard_image_command',
                diagnostic=guard.p.diagnostics.safe_diagnostic(guard.p.diagnostics.exception_diagnostic(error)))
        finally:
            if native_attempted:
                try:
                    found=docker(env,'network','inspect',network,check=False)
                    if found.returncode:
                        if not any(p in found.stderr.lower() for p in (b'not found',b'no such network')):fail('network_cleanup')
                    else:
                        net=json.loads(found.stdout)[0]
                        if net.get('Labels',{}).get('phase7.guard.owner')!=owner or net.get('Containers'):fail('network_ownership')
                        docker(env,'network','rm',network)
                    report['native_network_removed']=True
                except Exception:report.update(passed=False,cleanup_failed=True)
            # Remove only this invocation's image tags. Base/cache images are shared and retained.
            for reference,exists in ((test_tag,fixture_built),(tag,built and (not keep or not report['passed']))):
                if exists:
                    try:
                        if inspect(env,reference)['Config'].get('Labels',{}).get('io.virtual-room.guard.candidate')!=checksum:fail('image_ownership')
                        docker(env,'image','rm',reference)
                    except Exception:
                        report.update(passed=False,cleanup_failed=True)
            report['local_image_retained']=keep and report['passed']
    report['private_build_directory_removed']=not private.exists()
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work-dir',type=Path,required=True);args=parser.parse_args()
    args.work_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
    try:report=build(args.work_dir)
    except Exception as error:report=dict(passed=False,failure_code='guard_image_input',diagnostic=guard.p.diagnostics.safe_diagnostic(guard.p.diagnostics.exception_diagnostic(error)))
    print(json.dumps(report));return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
