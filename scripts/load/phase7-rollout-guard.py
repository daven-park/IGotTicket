#!/usr/bin/env python3
"""PreSync candidate: compare a fresh, externally receipted snapshot with its live source.

No credentials, raw source, subprocess output or exception text are emitted. A PASS is
an observed interval, never an atomic writer freeze, deletion ACK or capacity result.
"""
import argparse
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

# This file is shipped beside the reviewed preservation modules in the guard image.
import importlib.util
_spec = importlib.util.spec_from_file_location('guard_source', Path(__file__).with_name('phase7-trace-preservation-source.py'))
adapter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(adapter)
p = adapter.p
MAX_TTL = 900
CODES = frozenset(('input', 'receipt', 'expired', 'target', 'source', 'changed', 'budget'))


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


class InClusterSource(adapter.PodSource):
    def command(self, args, timeout):
        # kubectl loads only the projected in-cluster identity. Do not mount kubeconfig/ADC.
        response = subprocess.run(['kubectl', '--request-timeout=3s', '-n', 'virtual-room-dev', *args],
                                  capture_output=True, check=True, timeout=timeout)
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
