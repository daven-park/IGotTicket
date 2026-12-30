"""Operator-only dev session. All native output stays private. No credentials are created."""
import argparse
import ctypes
from datetime import datetime, timedelta, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time

import cicd
import select_release

NS = 'vr-dev'
HOST = 'igott-dev.duckdns.org'
POOL = 'dev-pool'
REGION = 'asia-northeast3'
QUEUE = 'vr-dev-stop'
SESSION = 'dev-session'
CONTEXT = f'gke_{cicd.PROJECT}_{cicd.ZONE}_{cicd.CLUSTER}'
WINDOWS = os.name == 'nt'


def gcloud_command():
    """Bypass gcloud.cmd on Windows: cmd.exe can rewrite the quotes in the stop task body."""
    if WINDOWS:
        found = shutil.which('gcloud')
        roots = [Path(found).parents[1]] if found else []
        roots.append(Path(os.environ.get('LOCALAPPDATA', '')) / 'Google/Cloud SDK/google-cloud-sdk')
        for root in roots:
            native = [root / 'platform/bundledpython/python.exe', root / 'lib/gcloud.py']
            if all(path.is_file() for path in native):
                return [str(path) for path in native]
    return ['gcloud']


GCLOUD = gcloud_command() + ['--quiet', '--project=' + cicd.PROJECT]
TASKS = ['--queue=' + QUEUE, '--location=' + REGION]


STOP_PATH = (f'/v1/projects/{cicd.PROJECT}/locations/{cicd.ZONE}/'
             f'clusters/{cicd.CLUSTER}/nodePools/{POOL}:setSize')


def safe_queue(queue):
    target = queue.get('httpTarget', {})
    uri = target.get('uriOverride', {})
    return (queue.get('state') == 'RUNNING' and target.get('httpMethod') == 'POST'
            and uri.get('scheme') == 'HTTPS' and uri.get('host') == 'container.googleapis.com'
            and str(uri.get('port')) == '443' and uri.get('uriOverrideEnforceMode') == 'ALWAYS'
            and uri.get('pathOverride', {}).get('path') == STOP_PATH
            and target.get('oauthToken', {}).get('serviceAccountEmail') ==
            f'vr-dev-stop@{cicd.PROJECT}.iam.gserviceaccount.com')


def command(argv, data=None, timeout=120):
    result = subprocess.run(argv, input=None if data is None else json.dumps(data).encode(),
                            capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL if data is None else None)
    if result.returncode:
        raise RuntimeError('operator_command_failed')
    return result.stdout


def kube(*args, data=None, namespace=NS, timeout=120):
    return command(['kubectl', '--context=' + CONTEXT, '--namespace=' + namespace, *args],
                   data=data, timeout=timeout)


def user_store_has(thumbprint):
    """Check CurrentUser\\MY for the certificate and a usable key. ssl.enum_certificates also reads machine stores."""
    class Blob(ctypes.Structure):
        _fields_ = [('size', ctypes.c_uint32), ('data', ctypes.c_char_p)]

    crypt = ctypes.WinDLL('crypt32')
    for name in ('CertOpenStore', 'CertFindCertificateInStore'):
        getattr(crypt, name).restype = ctypes.c_void_p
    crypt.CertOpenStore.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p]
    crypt.CertFindCertificateInStore.argtypes = [ctypes.c_void_p, *[ctypes.c_uint32] * 3, ctypes.c_void_p, ctypes.c_void_p]
    crypt.CryptAcquireCertificatePrivateKey.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, *[ctypes.c_void_p] * 4]
    crypt.CertFreeCertificateContext.argtypes = [ctypes.c_void_p]
    crypt.CertCloseStore.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    # CERT_STORE_PROV_SYSTEM_W, CERT_SYSTEM_STORE_CURRENT_USER | CERT_STORE_READONLY_FLAG
    store = crypt.CertOpenStore(10, 0, None, 0x10000 | 0x8000, 'MY')
    if not store:
        return False
    try:
        digest = bytes.fromhex(thumbprint)
        # X509_ASN_ENCODING | PKCS_7_ASN_ENCODING, CERT_FIND_SHA1_HASH
        found = crypt.CertFindCertificateInStore(store, 0x10001, 0, 0x10000, ctypes.byref(Blob(len(digest), digest)), None)
        if not found:
            return False
        # Open the key without exporting it: ALLOW_NCRYPT | SILENT | COMPARE_KEY | CACHE.
        # CACHE ties the handle to the certificate context, which is freed below.
        handle, spec, owned = ctypes.c_void_p(), ctypes.c_uint32(), ctypes.c_int()
        usable = crypt.CryptAcquireCertificatePrivateKey(
            found, 0x10045, None, ctypes.byref(handle), ctypes.byref(spec), ctypes.byref(owned))
        crypt.CertFreeCertificateContext(found)
        return bool(usable)
    finally:
        crypt.CertCloseStore(store, 0)


def store_certificate(path):
    """Find the device certificate in the Windows user store. Its private key never leaves the store."""
    raw = Path(path).read_bytes()
    der = ssl.PEM_cert_to_DER_cert(raw.decode()) if raw.startswith(b'-----BEGIN') else raw
    thumbprint = hashlib.sha1(der).hexdigest()  # Schannel selects certificates by SHA-1 thumbprint.
    if not user_store_has(thumbprint):
        raise RuntimeError('device_certificate_not_in_store')
    return thumbprint


def read_answer(seconds):
    """Read one line, or return an empty answer at the deadline."""
    if not WINDOWS:
        ready = select.select([sys.stdin], [], [], seconds)[0]
        return sys.stdin.readline().strip() if ready else ''
    import msvcrt  # select() does not accept a Windows console.
    deadline = time.monotonic() + seconds
    answer = ''
    while time.monotonic() < deadline:
        if not msvcrt.kbhit():
            time.sleep(0.1)
            continue
        key = msvcrt.getwch()
        if key == '\x03':
            raise KeyboardInterrupt
        if key in '\r\n':
            return answer.strip()
        answer = answer[:-1] if key == '\b' else answer + key
    return ''


def approve(build, verified, sha, run_id):
    cicd.validate_manifest(build)
    if verified != build or (sha, run_id) != (build['source_sha'], build['run_id']):
        raise ValueError('exact_verified_build_required')
    return build


def probe(fetch):
    try:
        fetch('/', False)
    except ssl.SSLError as error:
        # Only this alert proves that the server asked for a device certificate.
        if getattr(error, 'reason', None) != 'TLSV13_ALERT_CERTIFICATE_REQUIRED':
            raise
    else:
        raise RuntimeError('device_auth_required')
    for path, status in [('/', 200), ('/api/concerts', 200),
                         ('/api/practice/ranking?mode=challenge&siteId=basic', 200),
                         ('/actuator/health', 404), ('/internal/practice/identity', 404)]:
        if fetch(path, True) != status:
            raise RuntimeError('dev_smoke_failed')


# Every fixed RuntimeError that can be raised between node start and rollout verification.
FAILURE_CODES = {'operator_command_failed', 'device_auth_required', 'device_request_failed',
                 'dev_smoke_failed', 'dev_rollout_changed'}


def failure_code(error):
    """Keep only the codes listed above. Other messages can carry addresses or command output."""
    text = str(error)
    return text if isinstance(error, RuntimeError) and text in FAILURE_CODES else type(error).__name__


def run(ops, build, now, *, automatic=False):
    cicd.validate_manifest(build)
    if automatic:
        ops.lock(protect=build)
    else:
        ops.lock()
    # An ambiguous enqueue failure must not let a second session inherit the timer.
    ops.arm(now)
    verified = False
    # Written by finish() after cleanup. It never counts as promotion approval.
    check = ops.check = {'result': 'FAILED', 'mode': 'auto' if automatic else 'test',
                         'source_sha': build['source_sha'], 'run_id': build['run_id'],
                         'os': sys.platform, 'started_at': now.isoformat()}
    try:
        check['stage'] = 'resize'
        ops.resize(1)
        check['stage'] = 'start'
        ops.start(build)
        check['stage'] = 'probe'
        ops.probe()
        check['stage'] = 'confirm'
        if automatic or ops.confirm():
            check['stage'] = 'verify_rollout'
            ops.verify_rollout(build)
            verified = not automatic
            check['result'] = 'PASSED'
        else:
            check['result'] = 'NOT_CONFIRMED'
    except BaseException as error:
        check['error'] = failure_code(error)
        raise
    finally:
        try:
            ops.stop()
        finally:
            ops.resize(0)
        ops.disarm()
        ops.finish(build if verified else None)
    return verified


def initial_records():
    # Create only. Re-applying these during a session would erase its lock.
    return {'apiVersion': 'v1', 'kind': 'List', 'items': [
        {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': {'name': name, 'namespace': ns}, 'data': data}
        for name, ns, data in [(SESSION, NS, {'status': 'idle'}), (cicd.PROMOTION, cicd.NAMESPACE, {})]
    ]}


def read_record(name, namespace):
    return json.loads(kube('get', 'configmap', name, '-o', 'json', namespace=namespace))


def replace_record(record, data):
    meta = record['metadata']
    obj = {'apiVersion': 'v1', 'kind': 'ConfigMap',
           'metadata': {k: meta[k] for k in ('name', 'namespace', 'resourceVersion')}, 'data': data}
    return json.loads(kube('replace', '-f', '-', '-o', 'json', namespace=meta['namespace'], data=obj))


class Operator:
    def __init__(self, cert=None, key=None, server_ca=None, store=None):
        self.cert, self.key = cert, key
        self.store = store
        self.server_ca = server_ca
        self.check = None
        self.task = 'stop-' + secrets.token_hex(16)

    def lock(self, *, protect=None):
        record = read_record(SESSION, NS)
        if record.get('data', {}).get('status') != 'idle':
            raise RuntimeError('session_locked')
        if protect is not None and 'verified' in record['data']:
            if cicd.strict_json(record['data']['verified']) == protect:
                raise RuntimeError('awaiting_manual_approval')
        if json.loads(kube('get', 'pods', '-o', 'json'))['items']:
            raise RuntimeError('unexpected_dev_pods')
        if json.loads(kube('get', 'nodes', '-l', 'cloud.google.com/gke-nodepool=' + POOL, '-o', 'json'))['items']:
            raise RuntimeError('dev_nodes_already_present')
        for target in ('deployment/core', 'deployment/game', 'statefulset/data'):
            spec = json.loads(kube('get', target, '-o', 'json'))['spec']
            pod = spec['template']['spec']
            if (spec.get('replicas') != 0 or pod.get('nodeSelector', {}).get('cloud.google.com/gke-nodepool') != POOL
                    or spec.get('volumeClaimTemplates') or any('persistentVolumeClaim' in v for v in pod['volumes'])):
                raise RuntimeError('unexpected_dev_workload')
        self.record = replace_record(record, {'status': 'running', 'task': self.task})

    def arm(self, now):
        self.deadline = now + timedelta(hours=1)
        url = 'https://container.googleapis.com' + STOP_PATH
        command(GCLOUD + ['tasks', 'create-http-task', self.task, *TASKS, '--method=POST',
                '--url=' + url, '--header=Content-Type:application/json', '--body-content={"nodeCount":0}',
                '--schedule-time=' + self.deadline.isoformat()])

    def resize(self, count):
        if count not in (0, 1):
            raise ValueError('only_zero_or_one')
        command(GCLOUD + ['container', 'clusters', 'resize', cicd.CLUSTER, '--zone=' + cicd.ZONE,
                           '--node-pool=' + POOL, '--num-nodes=' + str(count)], timeout=600)

    def start(self, build):
        for name, patch in cicd.image_patches(build).items():
            kube('patch', 'deployment/' + name, '--type=strategic', '--patch', json.dumps(patch))
        for target in ('statefulset/data', 'deployment/core', 'deployment/game'):
            kube('scale', target, '--current-replicas=0', '--replicas=1')
            kube('rollout', 'status', target, '--timeout=480s', timeout=510)

    def verify_rollout(self, build):
        for role, patch in cicd.image_patches(build).items():
            deployed = json.loads(kube('get', 'deployment/' + role, '-o', 'json'))
            status = deployed['status']
            template = deployed['spec']['template']
            expected = patch['spec']['template']
            actual = {c['name']: c['image'] for c in template['spec']['containers']}
            if (status.get('observedGeneration') != deployed['metadata']['generation']
                    or status.get('updatedReplicas') != 1 or status.get('availableReplicas') != 1
                    or template['metadata']['annotations'].get('virtual-room.io/source-sha') != build['source_sha']
                    or any(actual.get(c['name']) != c['image'] for c in expected['spec']['containers'])):
                raise RuntimeError('dev_rollout_changed')

    def fetch_with_store(self, path):
        # curl reports every connection failure as 7. Connect here first to raise the same errors as on Mac.
        socket.create_connection((HOST, 443), timeout=10).close()
        curl = Path(os.environ['SystemRoot']) / 'System32/curl.exe'
        argv = [str(curl), '-q', '--silent', '--max-time', '10',
                '--cert', chr(92).join(('CurrentUser', 'MY', self.store)), '--output', 'NUL',
                '--write-out', '%{http_code}']
        if self.server_ca:
            # The private CA publishes no revocation list. Chain and host name checks stay on.
            argv += ['--cacert', str(self.server_ca), '--ssl-no-revoke']
        result = subprocess.run([*argv, f'https://{HOST}{path}'], capture_output=True, timeout=30,
                                stdin=subprocess.DEVNULL)
        if result.returncode == 28:
            raise TimeoutError
        if result.returncode:
            raise RuntimeError('device_request_failed')
        return int(result.stdout)

    def fetch(self, path, authenticated):
        if authenticated and self.store:
            return self.fetch_with_store(path)
        context = ssl.create_default_context(cafile=self.server_ca)
        if authenticated:
            context.load_cert_chain(self.cert, self.key)
        conn = http.client.HTTPSConnection(HOST, timeout=10, context=context)
        try:
            conn.request('GET', path)
            return conn.getresponse().status
        finally:
            conn.close()

    def probe(self):
        for attempt in range(12):
            try:
                return probe(self.fetch)
            except (ConnectionRefusedError, TimeoutError):
                if attempt == 11:
                    raise
                time.sleep(5)

    def confirm(self):
        print('Device test ready. Type PASS after checking the app, or press Enter to stop.', flush=True)
        # Reserve five minutes for deletion before the independent stop request.
        remaining = (self.deadline - datetime.now(timezone.utc)).total_seconds() - 300
        return remaining > 0 and read_answer(remaining) == 'PASS'

    def stop(self):
        try:
            kube('scale', 'deployment/core', 'deployment/game', '--replicas=0')
        finally:
            kube('scale', 'statefulset/data', '--replicas=0')
        kube('wait', '--for=delete', 'pods', '--all', '--timeout=180s', timeout=210)

    def disarm(self):
        command(GCLOUD + ['tasks', 'delete', self.task, *TASKS])

    def finish(self, result):
        data = {'status': 'idle'}
        if result:
            data['verified'] = json.dumps(result)
        if self.check:
            finished = datetime.now(timezone.utc).isoformat()
            data['last_check'] = json.dumps({**self.check, 'finished_at': finished})
        replace_record(self.record, data)


def session_status():
    data = read_record(SESSION, NS)['data']
    last = data.get('last_check')
    return {'status': data.get('status'), 'last_check': cicd.strict_json(last) if last else None,
            'manually_verified': 'verified' in data}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('initial-records')
    commands.add_parser('status')
    auto = commands.add_parser('auto')
    auto.add_argument('--sha', required=True)
    for session in (commands.add_parser('test'), auto):
        session.add_argument('--cert', required=True)
        session.add_argument('--key', help='omit on Windows to use the certificate in the user store')
        session.add_argument('--server-ca')
    approval = commands.add_parser('approve')
    approval.add_argument('--sha', required=True)
    approval.add_argument('--run-id', required=True)
    args = parser.parse_args()
    if args.action == 'initial-records':
        print(json.dumps(initial_records()))
        return
    automatic = args.action == 'auto'
    if WINDOWS and GCLOUD[0] != 'gcloud':
        # kubectl needs gke-gcloud-auth-plugin, which lives beside gcloud.
        os.environ['PATH'] = str(Path(GCLOUD[1]).parents[1] / 'bin') + os.pathsep + os.environ['PATH']
    unattended = automatic or args.action == 'status'
    if not os.environ.get('KUBECONFIG') or (not unattended and not sys.stdin.isatty()):
        raise RuntimeError('explicit_interactive_context_required')
    if args.action == 'status':
        print(json.dumps(session_status(), indent=2))
        return
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / 'release.json'
        if not select_release.select({}, output):
            raise RuntimeError('no_current_successful_build')
        build = cicd.strict_json(output.read_bytes())
    if automatic and args.sha != build['source_sha']:
        raise RuntimeError('unexpected_develop_sha')
    if args.action == 'test' or automatic:
        if WINDOWS and GCLOUD[0] == 'gcloud':
            raise RuntimeError('windows_cloud_sdk_required')
        context = ssl.create_default_context(cafile=args.server_ca)
        store = None
        if args.key:
            context.load_cert_chain(args.cert, args.key)
        elif WINDOWS:
            store = store_certificate(args.cert)
        else:
            raise RuntimeError('device_key_required')
        queue = command(GCLOUD + ['tasks', 'queues', 'describe', QUEUE, '--location=' + REGION,
                                  '--format=json'])
        if not safe_queue(json.loads(queue)):
            raise RuntimeError('stop_queue_not_ready')
        print('Selected develop', build['source_sha'], 'run', build['run_id'], flush=True)
        ops = Operator(args.cert, args.key, args.server_ca, store)
        verified = run(ops, build, datetime.now(timezone.utc), automatic=automatic)
        if automatic:
            print('AUTO_CHECK_PASSED')
        else:
            print('VERIFIED' if verified else 'STOPPED_WITHOUT_VERIFICATION')
    else:
        record = read_record(SESSION, NS)['data']
        if record.get('status') != 'idle':
            raise RuntimeError('session_not_closed')
        approved = approve(build, cicd.strict_json(record['verified']), args.sha, args.run_id)
        target = read_record(cicd.PROMOTION, cicd.NAMESPACE)
        replace_record(target, {'approved': json.dumps(approved)})
        print('APPROVED_FOR_NEXT_WINDOW')


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt):
        sys.exit('dev_operation_failed_check_lock_and_shutdown')
