#!/usr/bin/env python3
"""Bounded read-only preservation candidate; no deletion/ACK or live GKE entrypoint.

Source protocol: snapshot(timeout) -> {identity, files, counters}, read(file,offset,count,timeout).
The reviewed adapter must bind identity/counter epoch to the actual runtime, not user claims.
"""
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import time


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


retention = module('preservation_retention', 'phase7-trace-retention.py')
stream = module('preservation_stream', 'phase7-trace-stream.py')
reader = retention.reader
diagnostics = module('preservation_diagnostics', 'phase7-diagnostics.py')
counter_contract = module('preservation_counter_contract', 'phase7-collector-counters.py')
MAX_BYTES = 16 * 1024 * 1024
MAX_SPANS = 100000
MAX_NONCES = 100000
COUNTERS = frozenset(('accepted', 'sent', 'refused', 'failed', 'receiver_failed', 'filtered'))
ROLES = frozenset(('http.request', 'db.acquire', 'db.query', 'redis.command'))
CODES = frozenset('input destination snapshot identity_changed inventory_changed counters_changed counter_unknown counter_mismatch metrics_missing metrics_invalid read size line schema unknown_nonce duplicate duplicate_conflict capacity partial_tail coverage roles budget evidence_write evidence_verify'.split())


class PreservationFailure(ValueError):
    def __init__(self, code):
        self.code = 'preservation_' + (code if code in CODES else 'input')
        super().__init__(self.code)


def reject(code):
    raise PreservationFailure(code)


def checked_identity(value):
    try:
        identity = retention.source_identity(value)
        # UUID syntax alone is insufficient in the older retention helper.
        for key in ('pod_uid', 'counter_epoch'):
            if not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', identity[key]):
                reject('input')
        return identity
    except (ValueError, TypeError):
        reject('input')


def checked_ids(expected, identity):
    if not isinstance(expected, (list, set, tuple)) or not 0 < len(expected) <= MAX_NONCES:
        reject('input')
    try:
        known = {reader.identifier(nonce, 32) for nonce in expected}
    except (ValueError, TypeError):
        reject('input')
    if len(known) != len(expected) or retention.digest(retention.encode(sorted(known))) != identity['nonce_evidence_sha256']:
        reject('input')
    return known


def checked_snapshot(value, expected):
    if not isinstance(value, dict) or not {'identity', 'files', 'counters'} <= set(value) or set(value)-{'identity', 'files', 'counters', 'counter_provenance'}:
        reject('snapshot')
    if checked_identity(value['identity']) != expected:
        reject('identity_changed')
    files = value['files']
    if not isinstance(files, list) or not 1 <= len(files) <= 3:
        reject('snapshot')
    names, identities, total = set(), set(), 0
    copied = []
    for file in files:
        if (not isinstance(file, dict) or set(file) != {'name', 'identity', 'size'}
                or not isinstance(file['name'], str) or not stream.TRACE_NAME.fullmatch(file['name'])
                or not isinstance(file['identity'], str) or not re.fullmatch('[0-9]+:[0-9]+', file['identity'])
                or type(file['size']) is not int or not 0 <= file['size'] <= MAX_BYTES
                or file['name'] in names or file['identity'] in identities):
            reject('snapshot')
        names.add(file['name']); identities.add(file['identity']); total += file['size']
        copied.append(dict(file))
    if not 0 < total <= MAX_BYTES:
        reject('size')
    counters = value['counters']
    if (not isinstance(counters, dict) or set(counters) != COUNTERS
            or any(v is not None and (type(v) is not int or not 0 <= v <= 2**53) for v in counters.values())):
        reject('snapshot')
    result = dict(identity=dict(expected), files=sorted(copied, key=lambda f: f['name']), counters=dict(counters))
    if 'counter_provenance' in value:
        if value['counter_provenance'] != counter_contract.PROVENANCE or counters['failed'] is not None:
            reject('snapshot')
        result['counter_provenance'] = dict(value['counter_provenance'])
    return result


def counter_gate(snapshot, span_count):
    counters = snapshot['counters']
    if any(counters[k] is not None and counters[k] > 0 for k in ('refused', 'failed', 'receiver_failed', 'filtered')):
        reject('counter_mismatch')
    missing = {k for k, v in counters.items() if v is None}
    conditional = missing == {'failed'} and snapshot.get('counter_provenance') == counter_contract.PROVENANCE
    if missing and not conditional:
        reject('counter_unknown')
    if counters['accepted'] != counters['sent'] or counters['sent'] != span_count or span_count <= 0:
        reject('counter_mismatch')
    return dict(counter_contract.ASSESSMENT) if conditional else None


def check_coverage(rows, known):
    report = reader.report(rows, known)
    complete = report['coverage_complete']
    roles = all(ROLES <= {s['role'] for s in request['spans']} for request in report['requests'])
    missing = sorted(r['request_id'] for r in report['requests'] if not r['server_span_present'] or r['orphan_spans'])
    return dict(coverage_complete=complete, required_roles_present=roles, missing_or_orphan_nonces=missing,
                missing_role_nonces=sorted(r['request_id'] for r in report['requests'] if not ROLES <= {s['role'] for s in r['spans']}))


def validate_rows(rows, known):
    if not isinstance(rows, list) or len(rows) > MAX_SPANS:
        reject('evidence_verify')
    keys = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'request_id','span_id','parent_span_id','role','start_unix_ns','end_unix_ns','duration_ms','error'}:
            reject('evidence_verify')
        try:
            nonce = reader.identifier(row['request_id'], 32)
            span = reader.identifier(row['span_id'], 16)
            if row['parent_span_id'] is not None: reader.identifier(row['parent_span_id'], 16)
        except (TypeError, ValueError):
            reject('evidence_verify')
        if (nonce not in known or (nonce, span) in keys or row['role'] not in reader.ROLES
                or type(row['error']) is not bool
                or any(type(row[k]) is not int for k in ('start_unix_ns','end_unix_ns'))
                or not 0 <= row['start_unix_ns'] <= row['end_unix_ns'] <= 2**64-1
                or type(row['duration_ms']) not in (int,float) or not math.isfinite(row['duration_ms'])
                or row['duration_ms'] != (row['end_unix_ns']-row['start_unix_ns'])/1e6):
            reject('evidence_verify')
        keys.add((nonce, span))


def compare_snapshot(current, pinned):
    if current['files'] != pinned['files']: reject('inventory_changed')
    if current['counters'] != pinned['counters']: reject('counters_changed')
    if current.get('counter_provenance') != pinned.get('counter_provenance'): reject('counters_changed')


def preserve(source, evidence, expected_ids, identity, *, budget=60, clock=time.monotonic):
    """Return a safe FAIL even when failure evidence cannot be persisted. Never retries or deletes source.

    PASS is a stable observed interval plus durable sanitized snapshot, not an atomic writer freeze,
    SDK loss proof, permission to reclaim files, or an automatic Pod-rollout authorization.
    """
    began = clock(); phase = 'input'; destination = None; pinned = None
    known = set(); rows = {}; files = []; bytes_read = 0; current_file = None
    result = dict(schema=1, passed=False, state='FAILED', code=None, phase=phase,
                  durable_snapshot=False, durable_ack=False, rollout_ready=False,
                  deletion_count=0, atomic_source_snapshot=False, sdk_loss='UNKNOWN')

    def remaining():
        left = budget - (clock() - began)
        if left <= 0: reject('budget')
        return left

    def snapshot():
        value = checked_snapshot(source.snapshot(remaining()), identity)
        remaining()
        return value

    try:
        if type(budget) not in (int,float) or not math.isfinite(budget) or not 0 < budget <= 120:
            reject('input')
        identity = checked_identity(identity); known = checked_ids(expected_ids, identity)
        phase = 'destination'
        directory = retention.private_directory(evidence)
        if any(directory.iterdir()): reject('destination')
        destination = directory
        phase = 'snapshot'; pinned = snapshot()
        for file in pinned['files']:
            current_file = dict(file, bytes_read=0, validated_through_byte=0,
                                read_content_sha256=None, validated_entire_file=False)
            files.append(current_file); digest = hashlib.sha256(); tail = b''
            while current_file['bytes_read'] < file['size']:
                phase = 'read'
                compare_snapshot(snapshot(), pinned)
                count = min(stream.CHUNK_BYTES, file['size']-current_file['bytes_read'])
                chunk = source.read(dict(file), current_file['bytes_read'], count, remaining())
                remaining()
                if type(chunk) is not bytes or len(chunk) != count: reject('read')
                digest.update(chunk); bytes_read += len(chunk); current_file['bytes_read'] += len(chunk)
                current_file['read_content_sha256'] = digest.hexdigest()
                tail += chunk
                while b'\n' in tail:
                    line, _, tail = tail.partition(b'\n')
                    if len(line) > stream.LINE_BYTES: reject('line')
                    phase = 'schema'
                    try:
                        parsed = reader.read_spans([io.StringIO(line.decode('utf-8'))])
                    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError, AttributeError):
                        reject('schema')
                    # A line is committed to the safe prefix only after all its rows pass.
                    staged = {}
                    for row in parsed:
                        if row['request_id'] not in known: reject('unknown_nonce')
                        key = (row['request_id'], row['span_id'])
                        previous = staged.get(key, rows.get(key))
                        if previous is not None:
                            reject('duplicate_conflict' if previous != row else 'duplicate')
                        staged[key] = row
                    if len(rows.keys() | staged.keys()) > MAX_SPANS: reject('capacity')
                    rows.update(staged)
                    current_file['validated_through_byte'] += len(line)+1
                    remaining()
                if len(tail) > stream.LINE_BYTES: reject('line')
                phase = 'fence'; compare_snapshot(snapshot(), pinned)
            phase = 'schema'
            if tail: reject('partial_tail')
            current_file['read_content_sha256'] = digest.hexdigest()
            current_file['validated_entire_file'] = True
        phase = 'coverage'
        coverage = check_coverage(list(rows.values()), known)
        if not coverage['coverage_complete']: reject('coverage')
        if not coverage['required_roles_present']: reject('roles')
        phase = 'counters'
        assessment = counter_gate(pinned, len(rows))
        if assessment is not None:
            result['counter_assessment'] = assessment
        phase = 'fence'; compare_snapshot(snapshot(), pinned)
        remaining()
        result.update(passed=True, state='OBSERVED_STABLE_SNAPSHOT', phase='complete')
    except Exception as error:
        result.update(code=error.code if isinstance(error, PreservationFailure) else 'preservation_'+('destination' if phase=='destination' else 'read'),
                      phase=phase, diagnostic=diagnostics.safe_diagnostic(diagnostics.exception_diagnostic(error)))

    # Valid prefix and first error survive later sink/manifest failures. No raw source bytes are written.
    result.update(bytes_read=bytes_read, validated_bytes=sum(f['validated_through_byte'] for f in files),
                  pinned_bytes=sum(f['size'] for f in pinned['files']) if pinned else None,
                  span_count=len(rows), expected_requests=len(known), files=files,
                  unpreserved_bytes=(sum(f['size'] for f in pinned['files'])-sum(f['validated_through_byte'] for f in files) if pinned else None),
                  elapsed_seconds=round(max(0, clock()-began),6))
    if known: result['coverage'] = check_coverage(list(rows.values()), known)
    if destination is not None:
        try:
            payload = dict(schema=1, source=identity, expected_ids=sorted(known), spans=sorted(rows.values(),key=lambda r:(r['request_id'],r['span_id'])),
                           snapshot=pinned, files=files)
            validate_rows(payload['spans'], known)
            checksum = retention.atomic_verified(destination/'preserved-spans.json', payload)
            result.update(payload_sha256=checksum, prefix_durable=True)
            if result['passed']:
                try:
                    phase = 'fence'
                    compare_snapshot(snapshot(), pinned)
                except Exception as error:
                    result.update(passed=False, state='FAILED', code=error.code if isinstance(error,PreservationFailure) else 'preservation_read',
                                  phase=phase, diagnostic=diagnostics.safe_diagnostic(diagnostics.exception_diagnostic(error)))
            result['durable_snapshot'] = result['passed']
            manifest_sha = retention.atomic_verified(destination/'preservation-manifest.json', result)
            verify_evidence(destination, identity, manifest_sha)
            if result['passed'] and clock()-began > budget:
                result.update(passed=False, state='FAILED', durable_snapshot=False, code='preservation_budget', phase='evidence_write')
                manifest_sha = retention.atomic_verified(destination/'preservation-manifest.json', result)
                verify_evidence(destination, identity, manifest_sha)
            result['manifest_sha256'] = manifest_sha
        except Exception as error:
            if result['code'] is None: result.update(code='preservation_evidence_write',phase='evidence_write')
            result.update(passed=False, state='FAILED', durable_snapshot=False, evidence_write_failure=True,
                          evidence_diagnostic=diagnostics.safe_diagnostic(diagnostics.exception_diagnostic(error)))
    result['total_elapsed_seconds'] = round(max(0,clock()-began),6)
    return result


def validate_manifest(value, payload, known):
    required = set('schema passed state code phase durable_snapshot durable_ack rollout_ready deletion_count atomic_source_snapshot sdk_loss bytes_read validated_bytes pinned_bytes span_count expected_requests files unpreserved_bytes elapsed_seconds coverage payload_sha256 prefix_durable'.split())
    if not isinstance(value, dict) or not required <= set(value) or set(value)-required-{'diagnostic', 'counter_assessment'}:
        reject('evidence_verify')
    if (type(value['schema']) is not int or value['schema'] != 1
            or any(type(value[k]) is not bool for k in ('passed','durable_snapshot','durable_ack','rollout_ready','atomic_source_snapshot','prefix_durable'))
            or value['state'] != ('OBSERVED_STABLE_SNAPSHOT' if value['passed'] else 'FAILED')
            or value['sdk_loss'] != 'UNKNOWN' or value['prefix_durable'] is not True
            or value['phase'] not in {'input','destination','snapshot','read','schema','fence','coverage','counters','evidence_write','complete'}
            or (value['code'] is not None and value['code'] not in {'preservation_'+c for c in CODES})
            or value['passed'] != (value['code'] is None)
            or value['durable_snapshot'] != value['passed']
            or not isinstance(value['payload_sha256'],str) or not re.fullmatch('[0-9a-f]{64}',value['payload_sha256'])
            or type(value['elapsed_seconds']) not in (int,float) or not math.isfinite(value['elapsed_seconds']) or value['elapsed_seconds'] < 0):
        reject('evidence_verify')
    for key in ('bytes_read','validated_bytes','span_count','expected_requests','deletion_count'):
        if type(value[key]) is not int or not 0 <= value[key] <= MAX_BYTES: reject('evidence_verify')
    if 'diagnostic' in value and value['diagnostic'] != diagnostics.safe_diagnostic(value['diagnostic']):
        reject('evidence_verify')
    snapshot = payload['snapshot']
    if 'counter_assessment' in value:
        assessment = value['counter_assessment']
        if (not isinstance(assessment,dict) or assessment.get('failed_counter_observed') is not False
                or assessment.get('inferred_counter_values') is not False
                or snapshot is None or assessment != counter_gate(snapshot, len(payload['spans']))):
            reject('evidence_verify')
    pinned = snapshot['files'] if snapshot else []
    files = payload['files']
    if not isinstance(files,list) or len(files)>len(pinned): reject('evidence_verify')
    for index, file in enumerate(files):
        if not isinstance(file,dict) or set(file) != {'name','identity','size','bytes_read','validated_through_byte','read_content_sha256','validated_entire_file'}:
            reject('evidence_verify')
        if any(file.get(k) != pinned[index][k] for k in ('name','identity','size')):
            reject('evidence_verify')
        if (any(type(file[k]) is not int for k in ('size','bytes_read','validated_through_byte'))
                or not 0 <= file['validated_through_byte'] <= file['bytes_read'] <= file['size']
                or type(file['validated_entire_file']) is not bool
                or (file['validated_entire_file'] and file['validated_through_byte'] != file['size'])
                or (file['read_content_sha256'] is None and file['bytes_read'] != 0)
                or (file['read_content_sha256'] is not None and (not isinstance(file['read_content_sha256'],str)
                    or not re.fullmatch('[0-9a-f]{64}',file['read_content_sha256'])))):
            reject('evidence_verify')
    expected_bytes = sum(f['size'] for f in pinned) if snapshot else None
    if (value['files'] != files or value['expected_requests'] != len(known)
            or value['coverage'] != check_coverage(payload['spans'],known)
            or value['bytes_read'] != sum(f['bytes_read'] for f in files)
            or value['validated_bytes'] != sum(f['validated_through_byte'] for f in files)
            or value['pinned_bytes'] != expected_bytes
            or value['unpreserved_bytes'] != (expected_bytes-value['validated_bytes'] if snapshot else None)):
        reject('evidence_verify')


def verify_evidence(evidence, expected_identity, expected_manifest_sha256):
    """Reopen the durable safe snapshot. This never grants deletion or rollout authorization."""
    try:
        directory = retention.private_directory(evidence)
        raw = retention.safe_bytes(directory/'preserved-spans.json')
        payload = json.loads(raw, object_pairs_hook=reader.unique_object, parse_constant=reader.invalid_constant)
        manifest_raw = retention.safe_bytes(directory/'preservation-manifest.json')
        if not isinstance(expected_manifest_sha256,str) or not re.fullmatch('[0-9a-f]{64}',expected_manifest_sha256) or retention.digest(manifest_raw) != expected_manifest_sha256:
            reject('evidence_verify')
        manifest = json.loads(manifest_raw, object_pairs_hook=reader.unique_object, parse_constant=reader.invalid_constant)
        if (set(payload) != {'schema','source','expected_ids','spans','snapshot','files'} or type(payload['schema']) is not int or payload['schema'] != 1
                or payload['source'] != checked_identity(expected_identity) or retention.digest(raw) != manifest['payload_sha256']):
            reject('evidence_verify')
        known = checked_ids(payload['expected_ids'], expected_identity); validate_rows(payload['spans'], known)
        if payload['snapshot'] is not None: checked_snapshot(payload['snapshot'], expected_identity)
        validate_manifest(manifest, payload, known)
        if payload['files'] != manifest['files'] or len(payload['spans']) != manifest['span_count']:
            reject('evidence_verify')
        if any(manifest[k] is not False for k in ('durable_ack','rollout_ready','atomic_source_snapshot')) or manifest['deletion_count'] != 0:
            reject('evidence_verify')
        if manifest['passed']:
            cov = check_coverage(payload['spans'], known); snapshot = checked_snapshot(payload['snapshot'], expected_identity)
            if (not manifest['durable_snapshot'] or manifest['code'] is not None or not cov['coverage_complete'] or not cov['required_roles_present']
                    or len(payload['files']) != len(snapshot['files']) or any(not f['validated_entire_file'] or f['validated_through_byte'] != f['size'] for f in payload['files'])
                    or value_assessment_mismatch(manifest, snapshot, len(payload['spans']))):
                reject('evidence_verify')
        return manifest
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        reject('evidence_verify')


def value_assessment_mismatch(manifest, snapshot, span_count):
    return manifest.get('counter_assessment') != counter_gate(snapshot, span_count)
