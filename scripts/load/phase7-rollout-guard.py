#!/usr/bin/env python3
"""PreSync candidate: compare a fresh, externally receipted snapshot with its live source.

No credentials, raw source, subprocess output or exception text are emitted. A PASS is
an observed interval, never an atomic writer freeze, deletion ACK or capacity result.
"""
import argparse
import contextlib
import datetime
import errno
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import shutil
import time

# This file is shipped beside the reviewed preservation modules in the guard image.
import importlib.util
_spec = importlib.util.spec_from_file_location('guard_source', Path(__file__).with_name('phase7-trace-preservation-source.py'))
adapter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(adapter)
p = adapter.p
MAX_TTL = 900
CODES = frozenset(('input', 'receipt', 'expired', 'target', 'source', 'changed', 'budget', 'client_config'))
SERVICE_ACCOUNT_DIR = Path('/var/run/secrets/kubernetes.io/serviceaccount')
CLIENT_SCRATCH = Path('/tmp')


class GuardFailure(ValueError):
    def __init__(self, code):
        self.code = 'rollout_guard_' + (code if code in CODES else 'input')
        super().__init__(self.code)


def reject(code):
    raise GuardFailure(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def timestamp(value):
    if not isinstance(value, str): reject('input')
    try:
        parsed = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.utcoffset() != datetime.timedelta(0): reject('input')
        return parsed.timestamp()
    except (ValueError, OverflowError): reject('input')


def digest(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value): reject('input')
    return value


def read_binding(path):
    """Read the read-only projected ConfigMap, whose atomic-writer path is a root-owned symlink.

    Durable external evidence still uses retention.safe_bytes (private owner/no symlink).
    This separate reader is only for the Job's fixed /etc/guard/binding.json mount.
    """
    fd = os.open(path, os.O_RDONLY)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid not in (0, os.getuid())
                or before.st_mode & 0o022 or before.st_nlink != 1 or not 0 < before.st_size <= 262144): reject('input')
        with os.fdopen(os.dup(fd), 'rb') as stream: raw = stream.read(262145)
        after = os.fstat(fd)
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                or len(raw) != before.st_size): reject('input')
        return json.loads(raw, object_pairs_hook=p.reader.unique_object, parse_constant=p.reader.invalid_constant)
    finally: os.close(fd)


def checked(binding, target, now):
    keys = {'schema', 'observed_at', 'expires_at', 'pod', 'spec', 'source_profile',
            'collector_image', 'snapshot', 'files', 'span_count', 'manifest_sha256',
            'payload_sha256', 'controller_receipt_sha256', 'target_sha256'}
    if not isinstance(binding, dict) or set(binding) != keys or type(binding['schema']) is not int or binding['schema'] != 1:
        reject('input')
    if len(p.retention.encode(binding)) > 262144: reject('input')
    start, end = timestamp(binding['observed_at']), timestamp(binding['expires_at'])
    if type(now) not in (int, float) or not 0 < end - start <= MAX_TTL or not math.isfinite(now): reject('input')
    if not start <= now < end: reject('expired')
    if digest(binding['target_sha256']) != digest(target): reject('target')
    for key in ('manifest_sha256', 'payload_sha256', 'controller_receipt_sha256'): digest(binding[key])
    if not isinstance(binding['source_profile'], dict) or set(binding['source_profile']) != {'diagnostic_image', 'image_source_revision'}:
        reject('input')
    source = adapter.PodSource(adapter.CONTEXT, binding['pod'], binding['spec'], binding['source_profile'], binding['collector_image'])
    snapshot = p.checked_snapshot(binding['snapshot'], source.identity)
    if type(binding['span_count']) is not int: reject('input')
    p.counter_gate(snapshot, binding['span_count'])
    files = binding['files']
    if not isinstance(files, list) or len(files) != len(snapshot['files']): reject('input')
    for actual, expected in zip(files, snapshot['files']):
        if (not isinstance(actual, dict) or set(actual) != {'name', 'identity', 'size', 'read_content_sha256'}
                or {k: actual[k] for k in ('name', 'identity', 'size')} != expected): reject('input')
        digest(actual['read_content_sha256'])
    return source


def prepare(evidence, receipt_path, spec, profile, collector_image, pod, target, *, ttl=300, now=None):
    """Offline only. The receipt's original observation time cannot be refreshed here."""
    now = time.time() if now is None else now
    if type(ttl) is not int or not 0 < ttl <= MAX_TTL: reject('input')
    raw = p.retention.safe_bytes(Path(receipt_path))
    receipt = json.loads(raw, object_pairs_hook=p.reader.unique_object, parse_constant=p.reader.invalid_constant)
    if (type(receipt['cli_exit_code']) is not int or receipt['cli_exit_code'] != 0
            or type(receipt['cli_invocations']) is not int or receipt['cli_invocations'] != 1
            or receipt['result']['passed'] is not True or receipt['result']['durable_snapshot'] is not True
            or receipt['load_started'] is not False or receipt['pod_or_runner_write'] is not False): reject('receipt')
    source = adapter.PodSource(adapter.CONTEXT, pod, spec, profile, collector_image)
    if receipt['expected_identity'] != source.identity: reject('receipt')
    # The caller supplies a trusted external controller receipt, not a locally reconstructed SHA.
    manifest = p.verify_evidence(evidence, source.identity, receipt['result']['manifest_sha256'])
    if manifest['passed'] is not True or manifest['payload_sha256'] != receipt['result']['payload_sha256']: reject('receipt')
    payload = adapter.read_json(Path(evidence)/'preserved-spans.json', 32*1024*1024)
    start = timestamp(receipt['started_at_utc'])
    binding = dict(schema=1, observed_at=receipt['started_at_utc'],
        expires_at=datetime.datetime.fromtimestamp(start + ttl, datetime.timezone.utc).isoformat(),
        pod=pod, spec=spec, source_profile={k: profile[k] for k in ('diagnostic_image', 'image_source_revision')}, collector_image=collector_image,
        snapshot=payload['snapshot'], span_count=manifest['span_count'],
        files=[{k: f[k] for k in ('name', 'identity', 'size', 'read_content_sha256')} for f in manifest['files']],
        manifest_sha256=receipt['result']['manifest_sha256'], payload_sha256=manifest['payload_sha256'],
        controller_receipt_sha256=sha(raw), target_sha256=target)
    checked(binding, target, now)
    return binding


@contextlib.contextmanager
def projected_client(state):
    """Explicit file references only. Never read/copy a token into config, argv or evidence."""
    directory = None
    identity = None
    failed = False
    state.update(mode='explicit_projected_refs', endpoint_valid=False, token_readable=False,
                 ca_readable=False, namespace_matched=False, config_verified=False,
                 config_removed=False, cleanup_failed=False, reason=None, file_error=None)
    def invalid(reason):
        if state['reason'] is None: state['reason'] = reason
        reject('client_config')
    def projected_file(filename, limit):
        # Kubernetes atomic-writer symlinks are expected here, unlike the private config below.
        try:
            descriptor=os.open(SERVICE_ACCOUNT_DIR/filename,os.O_RDONLY|os.O_NONBLOCK)
            with os.fdopen(descriptor,'rb') as source:
                value = os.fstat(source.fileno())
                violation = ('not_regular' if not stat.S_ISREG(value.st_mode) else 'owner' if value.st_uid not in (0, os.getuid())
                    else 'writable' if value.st_mode & 0o022 else 'empty' if value.st_size == 0 else 'oversize' if value.st_size > limit else None)
                if violation:state['file_error']=violation;invalid('service_account_'+filename)
                return source.read(254) if filename == 'namespace' else None
        except OSError as error:
            state['errno']=error.errno
            state['file_error']='missing' if error.errno==errno.ENOENT else 'permission_denied' if error.errno in (errno.EACCES,errno.EPERM) else 'io_error'
            invalid('service_account_'+filename)
    try:
        host = os.environ.get('KUBERNETES_SERVICE_HOST', '')
        port = os.environ.get('KUBERNETES_SERVICE_PORT', '')
        if not host or not port: invalid('missing_service_environment')
        try: address = ipaddress.ip_address(host)
        except ValueError: invalid('invalid_service_endpoint')
        effective = address.ipv4_mapped if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped else address
        if (effective.is_loopback or effective.is_unspecified or effective.is_multicast or effective.is_link_local
                or not re.fullmatch('[1-9][0-9]{0,4}', port) or int(port) > 65535):
            invalid('invalid_service_endpoint')
        state['endpoint_valid'] = True
        projected_file('token', 262144); state['token_readable'] = True
        projected_file('ca.crt', 1048576); state['ca_readable'] = True
        namespace = projected_file('namespace', 253)
        if namespace.rstrip(b'\n') != b'virtual-room-dev': invalid('service_account_namespace')
        state['namespace_matched'] = True
        endpoint = '['+str(address)+']' if address.version == 6 else str(address)
        value = dict(apiVersion='v1', kind='Config',
            clusters=[dict(name='in-cluster', cluster={'server':'https://'+endpoint+':'+port,
                'certificate-authority':str(SERVICE_ACCOUNT_DIR/'ca.crt')})],
            users=[dict(name='projected', user={'tokenFile':str(SERVICE_ACCOUNT_DIR/'token')})],
            contexts=[dict(name='guard', context=dict(cluster='in-cluster', user='projected', namespace='virtual-room-dev'))],
            **{'current-context':'guard'})
        raw = p.retention.encode(value)
        operation = 'config_write'
        try:
            directory = Path(tempfile.mkdtemp(prefix='phase7-kubeclient-', dir=CLIENT_SCRATCH))
            identity = directory.stat()
            path = directory/'config.json'
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, 'wb') as out:
                out.write(raw); out.flush(); os.fsync(out.fileno())
            operation = 'config_verify'
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(descriptor, 'rb') as check:
                metadata = os.fstat(check.fileno())
                if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
                        or stat.S_IMODE(metadata.st_mode) != 0o600 or metadata.st_nlink != 1
                        or metadata.st_size != len(raw) or check.read(len(raw)+1) != raw): invalid('config_verify')
            state['config_verified'] = True
        except OSError as error:state['errno']=error.errno;invalid(operation)
        yield path
    except BaseException:
        failed = True
        raise
    finally:
        if directory is not None:
            try:
                current = directory.lstat()
                if (identity is None or not stat.S_ISDIR(current.st_mode) or (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino)):
                    raise OSError('directory_identity')
                shutil.rmtree(directory)
                state['config_removed'] = not directory.exists()
                if not state['config_removed']: raise OSError('cleanup')
            except OSError as error:
                state['cleanup_failed'] = True
                if 'errno' not in state:state['errno']=error.errno
                if not failed: invalid('config_cleanup')


class InClusterSource(adapter.PodSource):
    def command(self, args, timeout):
        began = time.monotonic()
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0: reject('budget')
        self.client_diagnostic = {}
        with projected_client(self.client_diagnostic) as config:
            remaining = min(10, timeout - (time.monotonic() - began))
            if remaining <= 0: reject('budget')
            response = subprocess.run(['kubectl', '--kubeconfig', str(config), '--request-timeout=3s', '-n', 'virtual-room-dev', *args],
                                      capture_output=True, check=True, timeout=remaining)
        if len(response.stdout) > 4*1024*1024: p.reject('size')
        return response.stdout


def guard(binding, target, *, source=None, budget=90, clock=time.monotonic, wall=time.time):
    began = clock()
    phase = 'binding'
    report = dict(schema=1, passed=False, code=None, phase=phase, atomic_source_snapshot=False,
                  sdk_loss='UNKNOWN', durable_ack=False, rollout_ready=False, deletion_count=0)
    def left():
        remaining = budget - (clock() - began)
        if remaining <= 0: reject('budget')
        checked(binding, target, wall())
        return remaining
    try:
        if type(budget) not in (int, float) or not math.isfinite(budget) or not 0 < budget <= 90: reject('input')
        expected = checked(binding, target, wall())
        if source is None:
            source = InClusterSource(adapter.CONTEXT, binding['pod'], binding['spec'], binding['source_profile'], binding['collector_image'])
        if source.identity != expected.identity: reject('source')
        def snapshot():
            value = p.checked_snapshot(source.snapshot(left()), expected.identity)
            if value != binding['snapshot']: reject('changed')
            left()
        phase = 'source'; snapshot()
        read = 0
        for file in binding['files']:
            checksum = hashlib.sha256(); offset = 0
            while offset < file['size']:
                phase = 'fence'; snapshot()
                phase = 'read'
                count = min(p.stream.CHUNK_BYTES, file['size'] - offset)
                chunk = source.read(file, offset, count, left())
                if type(chunk) is not bytes or len(chunk) != count: reject('source')
                checksum.update(chunk); offset += count; read += count
                snapshot()
            if checksum.hexdigest() != file['read_content_sha256']: reject('changed')
        phase = 'final_fence'; snapshot()
        report.update(passed=True, phase='complete', bytes_read=read,
                      manifest_sha256=binding['manifest_sha256'], target_sha256=target)
    except Exception as error:
        code = error.code if isinstance(error, (GuardFailure, p.PreservationFailure)) else 'rollout_guard_source'
        report.update(code=code, phase=phase, diagnostic=p.diagnostics.safe_diagnostic(p.diagnostics.exception_diagnostic(error)))
    if isinstance(source, InClusterSource) and hasattr(source, 'client_diagnostic'):
        report['client'] = p.diagnostics.safe_guard_client(source.client_diagnostic)
    report['elapsed_seconds'] = round(max(0, clock() - began), 6)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    prep = commands.add_parser('prepare')
    for key in ('evidence', 'receipt', 'spec', 'profile', 'lock', 'output'): prep.add_argument('--'+key, type=Path, required=True)
    prep.add_argument('--pod', required=True); prep.add_argument('--ttl', type=int, default=300)
    prep.add_argument('--target-sha256', required=True)
    check = commands.add_parser('check')
    check.add_argument('--binding', type=Path, required=True); check.add_argument('--target-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            binding = prepare(args.evidence, args.receipt, adapter.read_json(args.spec, 4*1024*1024),
                adapter.read_json(args.profile, 65536), adapter.read_json(args.lock, 65536)['collector']['image'],
                args.pod, args.target_sha256, ttl=args.ttl)
            # Fail on existing files/symlinks; only compact safe binding is persisted.
            fd = os.open(args.output, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as out:
                out.write(p.retention.encode(binding)); out.flush(); os.fsync(out.fileno())
            if p.retention.safe_bytes(args.output) != p.retention.encode(binding): reject('receipt')
            result = dict(passed=True, binding_sha256=sha(p.retention.encode(binding)), rollout_ready=False, durable_ack=False, deletion_count=0)
        else:
            result = guard(read_binding(args.binding), args.target_sha256)
    except Exception as error:
        result = dict(passed=False, code=error.code if isinstance(error, (GuardFailure, p.PreservationFailure)) else 'rollout_guard_input',
                      diagnostic=p.diagnostics.safe_diagnostic(p.diagnostics.exception_diagnostic(error)),
                      rollout_ready=False, durable_ack=False, deletion_count=0)
    print(json.dumps(result, allow_nan=False))
    return 0 if result['passed'] else 2


if __name__ == '__main__': sys.exit(main())
