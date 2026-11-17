#!/usr/bin/env python3
"""Test-image only: native kubectl against an internal Docker TLS fixture. No cloud identity."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CASE_NAMES=('legacy_timeout_localhost_fallback','legacy_without_override_incluster','explicit_native_tls_get',
    'projected_symlink_native_get','projected_token_rotation_native_get','native_forbidden_redacted',
    'native_error_body_redacted','native_wrong_ca','native_request_timeout','native_process_timeout',
    'loopback_endpoint_rejected','missing_projected_token','unreadable_ca','wrong_namespace_rejected','client_scratch_removed')


def main():
    report=dict(schema=1,passed=False,cases=[],real_credentials=False,cloud_load=False,raw_output_stored=False,
        stage='imports',active_case=None)
    server=thread=directory=source=g=None
    try:
        spec=importlib.util.spec_from_file_location('native_guard', '/opt/guard/phase7-rollout-guard.py')
        g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
        report['stage']='binding'
        binding=json.loads(Path('/fixture/binding.json').read_text())
        source=g.InClusterSource(g.adapter.CONTEXT,binding['pod'],binding['spec'],binding['source_profile'],binding['collector_image'])
        report['stage']='endpoint'
        address=socket.gethostbyname(socket.gethostname())
        if address!=os.environ.get('KUBERNETES_SERVICE_HOST'):raise ValueError('fixture_endpoint')
        state=dict(token='synthetic-native-fixture-one',deny=False,delay=0,canary=False,authenticated=0)
        cases=report['cases']
        class Server(ThreadingHTTPServer):
            daemon_threads=True
            def handle_error(self,*args):pass
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                authenticated=self.headers.get('Authorization')=='Bearer '+state['token']
                if authenticated:state['authenticated']+=1
                code=200
                if not authenticated:code=401
                elif state['deny']:code=403
                path=self.path.split('?',1)[0]
                if state['delay']:time.sleep(state['delay'])
                if code!=200 or state['canary']:
                    code=code if code!=200 else 404
                    value=dict(apiVersion='v1',kind='Status',status='Failure',reason='Forbidden' if code==403 else 'Unauthorized' if code==401 else 'NotFound',code=code,message='PRIVATE-NATIVE-CANARY')
                elif path=='/api':value=dict(kind='APIVersions',apiVersion='v1',versions=['v1'],serverAddressByClientCIDRs=[])
                elif path=='/apis':value=dict(kind='APIGroupList',apiVersion='v1',groups=[])
                elif path=='/api/v1':value=dict(kind='APIResourceList',apiVersion='v1',groupVersion='v1',resources=[dict(name='pods',singularName='pod',namespaced=True,kind='Pod',verbs=['get'])])
                else:value=dict(apiVersion='v1',kind='Pod',metadata=dict(name='reviewed-pod',namespace='virtual-room-dev'))
                raw=json.dumps(value).encode()
                try:
                    self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
                except OSError:pass
            def log_message(self,*args):pass
        report['stage']='server_bind'
        server=Server((address,9443),Handler)
        report['stage']='tls_setup'
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain('/fixture/native/server.crt','/fixture/native/server.key')
        server.socket=context.wrap_socket(server.socket,server_side=True)
        report['stage']='server_thread'
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def record(name,passed):
            report['active_case']=name
            cases.append(dict(case=name,passed=bool(passed)))
            if not passed:raise ValueError('native_case')
        def legacy_record(name,response,passed):
            if not passed:
                report['case_command']=dict(returncode=response.returncode,stdout_bytes=len(response.stdout),stderr_bytes=len(response.stderr))
                report['diagnostic']=g.p.diagnostics.safe_diagnostic(g.p.diagnostics.exception_diagnostic(
                    subprocess.CalledProcessError(response.returncode,['legacy-client'],stderr=response.stderr)))
            record(name,passed)
        def call(args=None,timeout=8):
            report['active_case']=CASE_NAMES[len(cases)]
            return source.command(args or ['get','pod','reviewed-pod','-o','json'],timeout)
        def failure(name,operation,indicator=None,reason=None,category=None):
            report['active_case']=name
            try:operation()
            except Exception as error:
                diagnostic=g.p.diagnostics.safe_diagnostic(g.p.diagnostics.exception_diagnostic(error))
                safe=g.p.diagnostics.safe_guard_client(source.client_diagnostic)
                passed=(not indicator or indicator in diagnostic.get('stderr_indicators',[])) and (not reason or safe.get('reason')==reason) and (not category or diagnostic.get('category')==category)
                passed=passed and 'PRIVATE-NATIVE-CANARY' not in json.dumps(diagnostic)+json.dumps(safe)
                if not passed:report.update(diagnostic=diagnostic,client=safe)
                record(name,passed)
            else:record(name,False)
        report['stage']='cases'
        report['active_case']='legacy_timeout_localhost_fallback'
        legacy=subprocess.run(['kubectl','--request-timeout=3s','-n','virtual-room-dev','get','pod','reviewed-pod','-o','json'],capture_output=True,timeout=8)
        legacy_record('legacy_timeout_localhost_fallback',legacy,legacy.returncode!=0 and b'localhost:8080' in legacy.stderr)
        report['active_case']='legacy_without_override_incluster'
        legacy=subprocess.run(['kubectl','-n','virtual-room-dev','get','pod','reviewed-pod','-o','json'],capture_output=True,timeout=8)
        legacy_record('legacy_without_override_incluster',legacy,legacy.returncode==0)
        raw=call();record('explicit_native_tls_get',json.loads(raw)['metadata']['name']=='reviewed-pod' and state['authenticated']>0 and source.client_diagnostic['config_removed'])
        directory=Path(tempfile.mkdtemp(prefix='native-client-fixture-',dir='/tmp'))
        service=directory/'serviceaccount';service.mkdir(mode=0o700)
        (service/'ca.crt').write_bytes(Path('/fixture/native/server.crt').read_bytes());(service/'ca.crt').chmod(0o400)
        (service/'namespace').write_text('virtual-room-dev');(service/'namespace').chmod(0o400)
        for index,token in enumerate(('synthetic-native-fixture-one','synthetic-native-fixture-two')):
            version=service/('..v'+str(index));version.mkdir(mode=0o700);(version/'token').write_text(token);(version/'token').chmod(0o400)
        (service/'..data').symlink_to('..v0');(service/'token').symlink_to('..data/token')
        g.SERVICE_ACCOUNT_DIR=service
        record('projected_symlink_native_get',json.loads(call())['metadata']['namespace']=='virtual-room-dev')
        (service/'..new').symlink_to('..v1');(service/'..new').replace(service/'..data');state['token']='synthetic-native-fixture-two'
        record('projected_token_rotation_native_get',json.loads(call())['metadata']['name']=='reviewed-pod')
        state['deny']=True;failure('native_forbidden_redacted',call,indicator='permission_denied');state['deny']=False
        state['canary']=True;failure('native_error_body_redacted',call,category='command_failed');state['canary']=False
        (service/'ca.crt').chmod(0o600);(service/'ca.crt').write_bytes(Path('/fixture/native/wrong.crt').read_bytes())
        failure('native_wrong_ca',call,indicator='tls_failed');(service/'ca.crt').write_bytes(Path('/fixture/native/server.crt').read_bytes());(service/'ca.crt').chmod(0o400)
        state['delay']=4
        failure('native_request_timeout',lambda:call(['get','--raw','/api/v1/namespaces/virtual-room-dev/pods/reviewed-pod']),indicator='timeout')
        state['delay']=1
        failure('native_process_timeout',lambda:call(['get','--raw','/api/v1/namespaces/virtual-room-dev/pods/reviewed-pod'],timeout=0.2),category='command_timeout')
        state['delay']=0
        host=os.environ['KUBERNETES_SERVICE_HOST'];os.environ['KUBERNETES_SERVICE_HOST']='127.0.0.1'
        failure('loopback_endpoint_rejected',call,reason='invalid_service_endpoint');os.environ['KUBERNETES_SERVICE_HOST']=host
        (service/'token').unlink();failure('missing_projected_token',call,reason='service_account_token')
        (service/'token').symlink_to('..data/token');(service/'ca.crt').chmod(0)
        failure('unreadable_ca',call,reason='service_account_ca.crt');(service/'ca.crt').chmod(0o400)
        (service/'namespace').chmod(0o600);(service/'namespace').write_text('foreign-namespace')
        failure('wrong_namespace_rejected',call,reason='service_account_namespace')
        record('client_scratch_removed',not list(g.CLIENT_SCRATCH.glob('phase7-kubeclient-*')))
        report['passed']=True
    except Exception as error:
        report['error_class']=type(error).__name__
        if g is not None and hasattr(g,'p'):
            report.setdefault('diagnostic',g.p.diagnostics.safe_diagnostic(g.p.diagnostics.exception_diagnostic(error)))
            if source is not None:report.setdefault('client',g.p.diagnostics.safe_guard_client(getattr(source,'client_diagnostic',{})))
    finally:
        # Setup errors are also inside the cleanup/report boundary.
        def clean(operation):
            try:operation()
            except Exception as error:
                report['passed']=False
                report.setdefault('cleanup_error_class',type(error).__name__)
        if thread is not None and thread.is_alive():
            clean(server.shutdown);clean(lambda:thread.join(timeout=3))
        report['thread_stopped']=thread is None or not thread.is_alive()
        report['server_closed']=server is None
        if server is not None:
            def close():
                server.server_close();report['server_closed']=True
            clean(close)
        if directory is not None:clean(lambda:shutil.rmtree(directory))
        report['fixture_directory_removed']=directory is None or not directory.exists()
        report['passed']=report['passed'] and report['fixture_directory_removed'] and report['thread_stopped'] and report['server_closed']
        if report['passed']:report['stage']='complete'
    print(json.dumps(report))
    return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
