"""Durable sanitized ACK candidate. Live inventory is dry-run; unlink exists only for a stopped owned VM fixture.

No GKE mutation command or raw OTLP persistence. A consumed cursor alone is never an ACK.
"""
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

spec = importlib.util.spec_from_file_location('retention_trace_reader', Path(__file__).with_name('collect-phase7-traces.py'))
reader = importlib.util.module_from_spec(spec); spec.loader.exec_module(reader)
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 300000
BACKUP = re.compile(r'trace-[0-9TZ.:-]+(?:-size)?\.jsonl(?:\.[12])?')


CODES = frozenset(('retention_active_or_name', 'retention_capacity', 'retention_checkpoint', 'retention_checkpoint_schema', 'retention_coverage', 'retention_duplicate_conflict', 'retention_empty', 'retention_evidence_size', 'retention_identity_changed', 'retention_inventory', 'retention_nonce', 'retention_nonce_evidence', 'retention_ownership', 'retention_partial_tail', 'retention_recovery_required', 'retention_reopen', 'retention_roles', 'retention_schema', 'retention_size', 'retention_source', 'retention_symlink', 'retention_unknown_nonce', 'retention_writer_not_quiescent'))


class RetentionFailure(ValueError):
    def __init__(self, code):
        self.code = code if isinstance(code,str) and code in CODES else "retention_schema"
        super().__init__(self.code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def private_directory(path):
    path = Path(path).absolute()
    for parent in (path, *path.parents):
        if parent.is_symlink(): raise RetentionFailure('retention_symlink')
    value = path.stat()
    if not stat.S_ISDIR(value.st_mode) or value.st_uid != os.getuid() or stat.S_IMODE(value.st_mode) != 0o700:
        raise RetentionFailure('retention_ownership')
    return path


def source_identity(source):
    if not isinstance(source, dict) or set(source) != {'pod_uid', 'counter_epoch', 'source_revision', 'nonce_evidence_sha256'}:
        raise RetentionFailure('retention_source')
    if (any(not isinstance(source[k], str) or not re.fullmatch('[0-9a-f-]{36}', source[k]) for k in ('pod_uid', 'counter_epoch'))
            or not isinstance(source['nonce_evidence_sha256'], str) or not re.fullmatch('[0-9a-f]{64}', source['nonce_evidence_sha256'])
            or not isinstance(source['source_revision'], str) or not re.fullmatch('[0-9a-f]{40}', source['source_revision'])):
        raise RetentionFailure('retention_source')
    return dict(source)


def identity(value):
    return dict(device=value.st_dev, inode=value.st_ino, size=value.st_size, uid=value.st_uid,
                links=value.st_nlink, mtime_ns=value.st_mtime_ns, ctime_ns=value.st_ctime_ns)


def closed_bytes(directory, name):
    if not isinstance(name, str) or not BACKUP.fullmatch(name): raise RetentionFailure('retention_active_or_name')
    dfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dfd)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid() or before.st_nlink != 1:
                raise RetentionFailure('retention_ownership')
            if not 0 < before.st_size <= MAX_BYTES: raise RetentionFailure('retention_size')
            raw = b''
            while len(raw) <= before.st_size:
                chunk = os.read(fd, min(512 * 1024, before.st_size + 1 - len(raw)))
                if not chunk: break
                raw += chunk
            if identity(before) != identity(os.fstat(fd)) or len(raw) != before.st_size:
                raise RetentionFailure('retention_identity_changed')
            if not raw.endswith(b'\n'): raise RetentionFailure('retention_partial_tail')
            return raw, identity(before)
        finally: os.close(fd)
    finally: os.close(dfd)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def atomic_verified(path, value):
    raw = encode(value)
    if len(raw) > 32 * 1024 * 1024: raise RetentionFailure('retention_evidence_size')
    fd, temporary = tempfile.mkstemp(prefix='.phase7-writing-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(raw); out.flush(); os.fsync(out.fileno())
        with open(temporary, 'rb') as reopened:
            if reopened.read() != raw: raise RetentionFailure('retention_reopen')
        os.replace(temporary, path)
        sync_directory(path.parent)
        if path.read_bytes() != raw: raise RetentionFailure('retention_reopen')
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
    return digest(raw)


def sync_event(file, value):
    """Explicit durable boundary; ordinary high-frequency events retain their existing flush contract."""
    file.write(json.dumps(value, allow_nan=False) + '\n')
    file.flush(); os.fsync(file.fileno())


def checkpoint(directory, evidence, names, expected_ids, source):
    directory, evidence = private_directory(directory), private_directory(evidence)
    source = source_identity(source)
    if not isinstance(names, list) or not 1 <= len(names) <= 2 or len(set(names)) != len(names):
        raise RetentionFailure('retention_inventory')
    if not isinstance(expected_ids, (list, set)) or not 0 < len(expected_ids) <= 100000:
        raise RetentionFailure('retention_nonce')
    try: known = {reader.identifier(nonce, 32) for nonce in expected_ids}
    except ValueError: raise RetentionFailure('retention_nonce') from None
    if source['nonce_evidence_sha256'] != digest(encode(sorted(known))): raise RetentionFailure('retention_nonce_evidence')
    files, rows, bytes_read = [], {}, 0
    for name in names:
        raw, meta = closed_bytes(directory, name); bytes_read += len(raw)
        if bytes_read > MAX_BYTES: raise RetentionFailure('retention_size')
        try:
            if any(len(line) > 512 * 1024 for line in raw.splitlines()): raise ValueError()
            spans = reader.read_spans([io.StringIO(raw.decode())])
        except (ValueError, KeyError, TypeError, UnicodeError, OverflowError):
            raise RetentionFailure('retention_schema') from None
        if not spans: raise RetentionFailure('retention_empty')
        keys = []
        for row in spans:
            if row['request_id'] not in known: raise RetentionFailure('retention_unknown_nonce')
            key = (row['request_id'], row['span_id'])
            if key in rows and rows[key] != row: raise RetentionFailure('retention_duplicate_conflict')
            rows[key] = row; keys.append(key)
            if len(rows) > MAX_ROWS: raise RetentionFailure('retention_capacity')
        files.append(dict(name=name, identity=meta, byte_start=0, byte_end=len(raw), content_sha256=digest(raw),
                          span_keys_sha256=digest(encode(sorted(keys))), validated_entire_file=True))
    report = reader.report(list(rows.values()), known)
    if not report['coverage_complete']: raise RetentionFailure('retention_coverage')
    if not {'http.request', 'db.acquire', 'db.query', 'redis.command'} <= {r['role'] for r in rows.values()}:
        raise RetentionFailure('retention_roles')
    payload = dict(schema=1, source=source, spans=sorted(rows.values(), key=lambda r:(r['request_id'],r['span_id'])),
                   expected_ids=sorted(known), files=files)
    # Safe rows first, fsync + reopen; the checkpoint may only refer to durable bytes.
    evidence_sha = atomic_verified(evidence/'retention-spans.json', payload)
    ack = dict(schema=1, state='DURABLE', source=source, evidence_sha256=evidence_sha,
               files=files, span_count=len(rows), expected_requests=len(known), deletion_count=0)
    atomic_verified(evidence/'retention-checkpoint.json', ack)
    return ack


def safe_bytes(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        meta = os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_nlink != 1 or not 0 < meta.st_size <= 32*1024*1024:
            raise RetentionFailure('retention_checkpoint')
        with os.fdopen(os.dup(fd), 'rb') as stream: raw = stream.read(32*1024*1024+1)
        if identity(meta) != identity(os.fstat(fd)) or len(raw) != meta.st_size: raise RetentionFailure('retention_checkpoint')
        return raw
    finally: os.close(fd)


def validate_payload(payload):
    if (not isinstance(payload['spans'], list) or not 0 < len(payload['spans']) <= MAX_ROWS
            or not isinstance(payload['expected_ids'], list) or not 0 < len(payload['expected_ids']) <= 100000
            or not isinstance(payload['files'], list) or not 1 <= len(payload['files']) <= 2):
        raise RetentionFailure('retention_checkpoint_schema')
    known = {reader.identifier(nonce, 32) for nonce in payload['expected_ids']}
    if payload['expected_ids'] != sorted(known): raise RetentionFailure('retention_checkpoint_schema')
    keys = set()
    for row in payload['spans']:
        if not isinstance(row, dict) or set(row) != {'request_id','span_id','parent_span_id','role','start_unix_ns','end_unix_ns','duration_ms','error'}:
            raise RetentionFailure('retention_checkpoint_schema')
        nonce = reader.identifier(row['request_id'], 32); span = reader.identifier(row['span_id'], 16)
        if row['parent_span_id'] is not None: reader.identifier(row['parent_span_id'], 16)
        if (nonce not in known or not isinstance(row['role'], str) or row['role'] not in reader.ROLES
                or type(row['error']) is not bool or any(type(row[k]) is not int for k in ('start_unix_ns','end_unix_ns'))
                or not 0 <= row['start_unix_ns'] <= row['end_unix_ns'] <= 2**64-1
                or type(row['duration_ms']) not in (int,float) or not math.isfinite(row['duration_ms'])
                or row['duration_ms'] != (row['end_unix_ns']-row['start_unix_ns'])/1e6 or (nonce,span) in keys):
            raise RetentionFailure('retention_checkpoint_schema')
        keys.add((nonce,span))
    names=set()
    for file in payload['files']:
        if (not isinstance(file, dict) or set(file) != {'name','identity','byte_start','byte_end','content_sha256','span_keys_sha256','validated_entire_file'}
                or not isinstance(file['name'],str) or not BACKUP.fullmatch(file['name']) or file['name'] in names
                or file['validated_entire_file'] is not True):raise RetentionFailure('retention_checkpoint_schema')
        names.add(file['name']);meta=file['identity']
        if (not isinstance(meta,dict) or set(meta) != {'device','inode','size','uid','links','mtime_ns','ctime_ns'}
                or any(type(v) is not int or v < 0 for v in meta.values()) or meta['uid'] != os.getuid() or meta['links'] != 1
                or not 0 < meta['size'] <= MAX_BYTES or type(file['byte_start']) is not int or file['byte_start'] != 0
                or type(file['byte_end']) is not int or file['byte_end'] != meta['size']
                or any(not isinstance(file[k],str) or not re.fullmatch('[0-9a-f]{64}',file[k]) for k in ('content_sha256','span_keys_sha256'))):
            raise RetentionFailure('retention_checkpoint_schema')
    if (not reader.report(payload['spans'], known)['coverage_complete']
            or not {'http.request','db.acquire','db.query','redis.command'} <= {r['role'] for r in payload['spans']}):
        raise RetentionFailure('retention_checkpoint_schema')


def verify_checkpoint(evidence, source):
    evidence = private_directory(evidence); source = source_identity(source)
    try:
        ack_raw = safe_bytes(evidence/'retention-checkpoint.json')
        ack = json.loads(ack_raw, object_pairs_hook=reader.unique_object, parse_constant=reader.invalid_constant)
        raw = safe_bytes(evidence/'retention-spans.json')
        payload = json.loads(raw, object_pairs_hook=reader.unique_object, parse_constant=reader.invalid_constant)
    except (OSError, ValueError): raise RetentionFailure('retention_checkpoint') from None
    if (not isinstance(ack,dict) or not isinstance(payload,dict) or set(ack) != {'schema','state','source','evidence_sha256','files','span_count','expected_requests','deletion_count'}
            or type(ack['schema']) is not int or ack['schema'] != 1 or ack['state'] != 'DURABLE' or ack['deletion_count'] != 0
            or ack['source'] != source or digest(raw) != ack['evidence_sha256']
            or set(payload) != {'schema','source','spans','expected_ids','files'}
            or type(payload['schema']) is not int or payload['schema'] != 1 or payload['source'] != source
            or source['nonce_evidence_sha256'] != digest(encode(payload['expected_ids'])) or payload['files'] != ack['files']
            or len(payload['spans']) != ack['span_count'] or len(payload['expected_ids']) != ack['expected_requests']):
        raise RetentionFailure('retention_checkpoint')
    try: validate_payload(payload)
    except (ValueError, KeyError, TypeError): raise RetentionFailure('retention_checkpoint_schema') from None
    return ack


def dry_run(directory, evidence, source, writer=None):
    directory = private_directory(directory)
    ack = verify_checkpoint(evidence, source)
    for file in ack['files']:
        raw, meta = closed_bytes(directory, file['name'])
        if meta != file['identity'] or digest(raw) != file['content_sha256']:
            raise RetentionFailure('retention_identity_changed')
    closed = isinstance(writer, subprocess.Popen) and writer.poll() is not None and writer.returncode is not None
    return dict(state='ELIGIBLE' if closed else 'DURABLE', candidate_files=len(ack['files']),
                eligible_files=len(ack['files']) if closed else 0, deletion_count=0,
                closed_writer_verified=closed, mode='dry_run', concurrent_reclaim_ready=False)


def rehearse_quiescent_fixture(directory, evidence, source, writer):
    """No live writer reclamation: a waited subprocess and an exclusive VM temp directory are required.

    Move to a newly private quarantine, then verify the actual moved inode before unlink.
    An unexpected moved object is retained for diagnosis, never deleted.
    """
    directory, evidence = private_directory(directory), private_directory(evidence)
    if (not directory.name.startswith('phase7-retention-') or not isinstance(writer, subprocess.Popen)
            or writer.poll() is None or writer.returncode is None):
        raise RetentionFailure('retention_writer_not_quiescent')
    ack = verify_checkpoint(evidence, source)
    journal = evidence/'retention-rehearsal.json'
    # Restart after a complete replay is idempotent. Incomplete replay always stops for inspection.
    if journal.exists():
        prior = json.loads(safe_bytes(journal), object_pairs_hook=reader.unique_object)
        if prior != dict(state='RECLAIMED', evidence_sha256=ack['evidence_sha256'], deletion_count=len(ack['files'])):
            raise RetentionFailure('retention_recovery_required')
        if any((directory/f['name']).exists() for f in ack['files']): raise RetentionFailure('retention_identity_changed')
        return prior
    dry_run(directory, evidence, source, writer)
    quarantine = Path(tempfile.mkdtemp(prefix='.phase7-quarantine-', dir=directory))
    dfd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    qfd = os.open(quarantine, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    deleted = 0
    try:
        atomic_verified(journal, dict(state='RECHECKED', evidence_sha256=ack['evidence_sha256'], deletion_count=0))
        for i, file in enumerate(ack['files']):
            raw, meta = closed_bytes(directory, file['name'])
            if meta != file['identity'] or digest(raw) != file['content_sha256']:
                raise RetentionFailure('retention_identity_changed')
            os.rename(file['name'], str(i), src_dir_fd=dfd, dst_dir_fd=qfd)
            fd = os.open(str(i), os.O_RDONLY | os.O_NOFOLLOW, dir_fd=qfd)
            try:
                moved = identity(os.fstat(fd))
                # rename can change ctime; inode/dev/size/uid/link/mtime must match the validated bytes.
                if any(moved[k] != meta[k] for k in meta if k != 'ctime_ns'):
                    raise RetentionFailure('retention_identity_changed')
                if digest(os.read(fd, MAX_BYTES + 1)) != file['content_sha256']:
                    raise RetentionFailure('retention_identity_changed')
            finally: os.close(fd)
            os.unlink(str(i), dir_fd=qfd); os.fsync(qfd); os.fsync(dfd); deleted += 1
        result = dict(state='RECLAIMED', evidence_sha256=ack['evidence_sha256'], deletion_count=deleted)
        atomic_verified(journal, result)
        return result
    finally:
        os.close(qfd); os.close(dfd)
        if not any(quarantine.iterdir()): quarantine.rmdir()
