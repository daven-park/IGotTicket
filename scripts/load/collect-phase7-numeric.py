"""Strict candidate numeric reader. Selected JFR is not a per-request Redis cause proof."""
import json
import math

FAILURES = frozenset({'NONE', 'OVERFLOW', 'INVALID_SAMPLE', 'JFR_UNAVAILABLE', 'JFR_SHARED',
    'JFR_STREAM', 'JFR_CLOSED', 'JFR_DATA_LOSS', 'REPOSITORY', 'LOOP_LIMIT', 'LOOP_REJECTED', 'OUTPUT'})
REPOSITORY_LIMIT_BYTES = 16 * 1024 * 1024
WINDOW_MS = 60000
COMMANDS = frozenset({'GET', 'HGET', 'HGETALL', 'HSET', 'ZRANK', 'EVAL', 'EVALSHA', 'EVAL_RO', 'EVALSHA_RO', 'OTHER'})
COMMON = {'schema_version', 'kind', 'seq', 'observed_epoch_ms'}
FIELDS = {
    'gc_pause': {'gc_id', 'start_epoch_ns', 'end_epoch_ns', 'duration_ns'},
    'gc_cycle': {'gc_id', 'start_epoch_ns', 'end_epoch_ns', 'duration_ns'},
    'jfr_data_loss': {'amount_bytes', 'total_bytes'},
    'event_loop_lag': {'loop_number', 'scheduled_epoch_ms', 'lag_ns'},
    'event_loop_pending': {'loop_number'},
    'heartbeat': {'heartbeat', 'failure', 'jfr_flush_epoch_ms', 'repository_bytes', 'loop_count', 'queued_records', 'jvm_start_epoch_ms', 'clock_epoch_ms', 'clock_before_ns', 'clock_after_ns'},
    'redis_client_window': {'command', 'start_epoch_ms', 'end_epoch_ms', 'count', 'first_response_sum_ns',
        'completion_sum_ns', 'first_response_max_ns', 'completion_max_ns'} |
        {f'{prefix}_bucket_{i}' for prefix in ('first', 'completion') for i in range(5)},
}


CODES = frozenset(('numeric_batch', 'numeric_buckets', 'numeric_clock', 'numeric_clock_unknown', 'numeric_collection_budget', 'numeric_data_loss', 'numeric_duplicate_field', 'numeric_heartbeat_gap', 'numeric_interval', 'numeric_logging', 'numeric_loop', 'numeric_nonfinite', 'numeric_not_ready', 'numeric_reader_overflow', 'numeric_repository', 'numeric_request_interval', 'numeric_schema', 'numeric_sequence', 'numeric_sequence_gap', 'numeric_size', 'numeric_value', 'numeric_window', 'numeric_collection_failed', 'numeric_source', 'numeric_identity_changed', 'numeric_duplicate_conflict', 'numeric_eof', 'numeric_raw_limit')) | {
    "numeric_producer_" + code.lower() for code in FAILURES - {"NONE"}
}


class NumericFailure(ValueError):
    def __init__(self, code):
        self.code = code if isinstance(code,str) and code in CODES else "numeric_schema"
        self.producer_failure = None
        self.pending_lines = ()
        self.prefix_failure = None
        self.readiness_diagnostic = None
        super().__init__(self.code)



READINESS_INTEGER_FIELDS = frozenset({'server_upper_epoch_ms','heartbeat_sequence','heartbeat_observed_epoch_ms',
    'jfr_flush_epoch_ms','loop_count','observed_age_ms','flush_age_ms','heartbeat_limit_ms',
    'raw_date_seconds','clock_derived_upper_epoch_ms'})
READINESS_FLAGS = frozenset({'heartbeat_missing','loop_count_zero','jfr_flush_missing','observed_future',
    'observed_stale','flush_future','flush_stale'})

def safe_readiness_diagnostic(value):
    if not isinstance(value,dict):return None
    result={key:v for key in READINESS_INTEGER_FIELDS if type(v:=value.get(key)) is int and -(2**63)<v<2**63}
    result.update({key:v for key in READINESS_FLAGS if type(v:=value.get(key)) is bool})
    if type(v:=value.get('roundtrip_ms')) in (int,float) and math.isfinite(v) and 0<=v<2**63:result['roundtrip_ms']=v
    if isinstance(v:=value.get('heartbeat_failure'),str) and v in FAILURES:result['heartbeat_failure']=v
    return result or None


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise NumericFailure('numeric_duplicate_field')
        result[key] = value
    return result


def reject_constant(_):
    raise NumericFailure('numeric_nonfinite')


def read(line):
    if not isinstance(line, str) or len(line.encode()) > 4096:
        raise NumericFailure('numeric_size')
    try:
        row = json.loads(line, object_pairs_hook=unique, parse_constant=reject_constant)
    except (json.JSONDecodeError, TypeError):
        raise NumericFailure('numeric_schema') from None
    if not isinstance(row, dict) or not isinstance(row.get('kind'), str) or row['kind'] not in FIELDS:
        raise NumericFailure('numeric_schema')
    if set(row) != COMMON | FIELDS[row['kind']]: raise NumericFailure('numeric_schema')
    for key, value in row.items():
        if key in ('kind', 'command', 'failure'): continue
        if type(value) is not int or not 0 <= value <= 2**63 - 1: raise NumericFailure('numeric_value')
    if row['schema_version'] != 2: raise NumericFailure('numeric_schema')
    if not row['seq'] or not row['observed_epoch_ms']: raise NumericFailure('numeric_sequence')
    kind = row['kind']
    if kind.startswith('gc_') and row['end_epoch_ns'] - row['start_epoch_ns'] != row['duration_ns']:
        raise NumericFailure('numeric_interval')
    if kind == 'redis_client_window':
        if not isinstance(row['command'], str) or row['command'] not in COMMANDS or row['end_epoch_ms'] < row['start_epoch_ms'] or not row['count']:
            raise NumericFailure('numeric_window')
        if (row['completion_sum_ns'] < row['first_response_sum_ns']
                or row['completion_max_ns'] < row['first_response_max_ns']): raise NumericFailure('numeric_window')
        for prefix, label in (('first', 'first_response'), ('completion', 'completion')):
            if sum(row[f'{prefix}_bucket_{i}'] for i in range(5)) != row['count']:
                raise NumericFailure('numeric_buckets')
            if not row[label + '_max_ns'] <= row[label + '_sum_ns'] <= row[label + '_max_ns'] * row['count']:
                raise NumericFailure('numeric_window')
    if kind.startswith('event_loop') and not 1 <= row['loop_number'] <= 8:
        raise NumericFailure('numeric_loop')
    if kind == 'heartbeat':
        if (row['clock_after_ns'] < row['clock_before_ns'] or not 0 < row['jvm_start_epoch_ms'] <= row['clock_epoch_ms']
                or row['clock_epoch_ms'] > row['observed_epoch_ms']): raise NumericFailure('numeric_clock')
        if not isinstance(row['failure'], str) or row['failure'] not in FAILURES or row['loop_count'] > 8 or row['queued_records'] > 8192:
            raise NumericFailure('numeric_schema')
        if row['failure'] != 'NONE' or row['repository_bytes'] > REPOSITORY_LIMIT_BYTES:
            error = NumericFailure('numeric_producer_' + row['failure'].lower() if row['failure'] != 'NONE' else 'numeric_repository')
            # Attach only after the full strict schema/enum/numeric/clock validation above.
            # This remains a failed row: never feed it into normal evidence.
            error.producer_failure = dict(row, repository_limit_bytes=REPOSITORY_LIMIT_BYTES)
            raise error
    if kind == 'jfr_data_loss': raise NumericFailure('numeric_data_loss')
    return row


class NumericEvidence:
    def __init__(self, sink=None):
        self.sink = sink
        self.rows = []
        self.sequence = 0
        self.heartbeat = None
        self.last_observed = 0
        self.clock_error_ms = None
        self.jvm_start = None
        self.baseline_sequence = 0
        self.preserved_sequence = 0

    def bootstrap(self, heartbeat):
        row = read(heartbeat)
        if self.sequence or row['kind'] != 'heartbeat': raise NumericFailure('numeric_sequence')
        self.sequence = row['seq'] - 1
        self.baseline_sequence = row['seq']
        self.feed([heartbeat])
        return {'baseline_sequence': self.baseline_sequence, 'skipped_before_baseline': self.baseline_sequence-1,
                'jvm_start_epoch_ms': row['jvm_start_epoch_ms'], 'previous_coverage': 'UNKNOWN'}

    def feed(self, lines):
        if not isinstance(lines, (list, tuple)) or len(lines) > 512 or any(not isinstance(line,str) for line in lines):
            raise NumericFailure('numeric_batch')
        if sum(len(line.encode()) for line in lines) > 64 * 1024: raise NumericFailure('numeric_batch')
        for line in lines:
            row = read(line)
            if row['seq'] != self.sequence + 1: raise NumericFailure('numeric_sequence_gap')
            # GC delivery can lag; observation timestamp still must not move backwards.
            if row['observed_epoch_ms'] < self.last_observed: raise NumericFailure('numeric_clock')
            self.rows = [sample for sample in self.rows if sample['observed_epoch_ms'] >= row['observed_epoch_ms']-WINDOW_MS]
            if len(self.rows) == 8192: raise NumericFailure('numeric_reader_overflow')
            self.rows.append(row)
            self.sequence = row['seq']; self.last_observed = row['observed_epoch_ms']
            if row['kind'] == 'heartbeat':
                if self.heartbeat and row['heartbeat'] != self.heartbeat['heartbeat'] + 1:
                    raise NumericFailure('numeric_heartbeat_gap')
                previous = self.heartbeat
                if self.jvm_start is not None and self.jvm_start != row['jvm_start_epoch_ms']:
                    raise NumericFailure('numeric_clock')
                self.jvm_start = row['jvm_start_epoch_ms']
                if previous:
                    low = (row['clock_before_ns']-previous['clock_after_ns'])/1e6
                    high = (row['clock_after_ns']-previous['clock_before_ns'])/1e6
                    delta = row['clock_epoch_ms']-previous['clock_epoch_ms']
                    uncertainty = (high-low)+2
                    if low < -2 or not low-2 <= delta <= high+2 or uncertainty > 100:
                        raise NumericFailure('numeric_clock_unknown')
                    self.clock_error_ms = uncertainty
                self.heartbeat = row
            if self.sink:
                try: self.sink(dict(row))
                except Exception: raise NumericFailure('numeric_logging') from None
            self.preserved_sequence = row['seq']

    def ready(self, server_epoch_ms, clock_error_ms=None):
        if clock_error_ms is None: clock_error_ms = self.clock_error_ms
        if self.clock_error_ms is None or clock_error_ms is None or clock_error_ms < self.clock_error_ms:
            raise NumericFailure('numeric_clock_unknown')
        if (type(clock_error_ms) not in (int, float) or not math.isfinite(clock_error_ms)
                or not 0 <= clock_error_ms <= 100): raise NumericFailure('numeric_clock_unknown')
        if type(server_epoch_ms) is not int: raise NumericFailure('numeric_clock_unknown')
        h = self.heartbeat
        if (not h or not h['loop_count'] or not h['jfr_flush_epoch_ms']
                or not 0 <= server_epoch_ms - h['observed_epoch_ms'] <= 5000
                or not 0 <= server_epoch_ms - h['jfr_flush_epoch_ms'] <= 5000):
            observed_age=server_epoch_ms-h['observed_epoch_ms'] if h else None
            flush_age=server_epoch_ms-h['jfr_flush_epoch_ms'] if h else None
            error=NumericFailure('numeric_not_ready')
            error.readiness_diagnostic=safe_readiness_diagnostic(dict(
                server_upper_epoch_ms=server_epoch_ms,heartbeat_sequence=h['seq'] if h else None,
                heartbeat_observed_epoch_ms=h['observed_epoch_ms'] if h else None,
                jfr_flush_epoch_ms=h['jfr_flush_epoch_ms'] if h else None,
                loop_count=h['loop_count'] if h else None,heartbeat_failure=h['failure'] if h else None,
                observed_age_ms=observed_age,flush_age_ms=flush_age,heartbeat_limit_ms=5000,
                heartbeat_missing=not bool(h),loop_count_zero=bool(h and not h['loop_count']),
                jfr_flush_missing=bool(h and not h['jfr_flush_epoch_ms']),
                observed_future=observed_age is not None and observed_age<0,
                observed_stale=observed_age is not None and observed_age>5000,
                flush_future=flush_age is not None and flush_age<0,
                flush_stale=flush_age is not None and flush_age>5000))
            raise error
        return True

    def overlap(self, start_ns, end_ns, server_epoch_ms, clock_error_ms=None):
        self.ready(server_epoch_ms, clock_error_ms)
        if type(start_ns) is not int or type(end_ns) is not int or start_ns < 0 or end_ns < start_ns:
            raise NumericFailure('numeric_request_interval')
        # Observation bounds are necessary; onFlush is not an event-time completeness watermark.
        coverage = (self.rows[0]['observed_epoch_ms'] * 1000000 <= start_ns
                    and self.last_observed * 1000000 >= end_ns)
        if not coverage: return {'observed_gc_pause_overlap_ns': None, 'exclusive_cause': 'UNKNOWN', 'coverage': 'UNKNOWN'}
        ranges = sorted((max(start_ns, r['start_epoch_ns']), min(end_ns, r['end_epoch_ns']))
            for r in self.rows if r['kind'] == 'gc_pause' and r['end_epoch_ns'] > start_ns and r['start_epoch_ns'] < end_ns)
        total = 0; right = start_ns
        for left, end in ranges:
            total += max(0, end - max(left, right)); right = max(right, end)
        return {'observed_gc_pause_overlap_ns': total if total else None,
                'source_clock_consistency_ms': self.clock_error_ms, 'coverage': 'UNKNOWN', 'exclusive_cause': 'UNKNOWN'}
