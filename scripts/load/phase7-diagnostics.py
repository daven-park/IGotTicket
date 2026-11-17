"""Allowlisted failure evidence. Never serialize exception messages, commands or bodies."""
import errno
import socket
import ssl
import subprocess
import urllib.error


def exception_diagnostic(error):
    result = {'category': 'unexpected_exception'}
    if isinstance(error, RuntimeError) and str(error) == "can't start new thread":
        result.update(category='os_error', errno=errno.EAGAIN, errno_name='EAGAIN')
    elif isinstance(error, subprocess.TimeoutExpired):
        result['category'] = 'command_timeout'
        if isinstance(error.timeout, (int, float)):
            result['timeout_seconds'] = error.timeout
    elif isinstance(error, subprocess.CalledProcessError):
        result.update(category='command_failed', returncode=int(error.returncode))
        # Inspect in memory only; store fixed indicators, never excerpts.
        raw = error.stderr or b''
        text = (raw.decode(errors='replace') if isinstance(raw, bytes) else str(raw)).lower()
        patterns = {'permission_denied': ('forbidden', 'unauthorized', 'permission denied'),
                    'dns_failed': ('no such host', 'name resolution', 'nodename nor servname'),
                    'tls_failed': ('tls handshake', 'certificate', 'x509:'),
                    'connection_failed': ('connection refused', 'connection reset', 'unexpected eof'),
                    'api_loopback_fallback': ('localhost:8080', '127.0.0.1:8080', '[::1]:8080'),
                    'timeout': ('timed out', 'deadline exceeded', 'i/o timeout', 'timeout exceeded', 'request canceled'),
                    'stream_protocol_failed': ('unable to upgrade connection', 'error dialing backend', 'stream error', 'goaway', 'websocket', 'stream closed'),
                    'remote_execution_failed': ('command terminated with exit code', 'failed to exec in container', 'oci runtime exec failed'),
                    'rate_limited': ('too many requests', 'throttling'),
                    'local_resource_limit': ('too many open files', 'resource temporarily unavailable', 'cannot assign requested address')}
        result['stderr_indicators'] = [code for code, phrases in patterns.items() if any(p in text for p in phrases)]
        if 'eof' in text.split() and 'connection_failed' not in result['stderr_indicators']:
            result['stderr_indicators'].append('connection_failed')
        result['stderr_bytes'] = len(raw.encode() if isinstance(raw, str) else raw)
    elif isinstance(error, urllib.error.HTTPError):
        result.update(category='http_error', http_status=int(error.code))
    elif isinstance(error, urllib.error.URLError):
        return exception_diagnostic(error.reason) if isinstance(error.reason, Exception) else {'category': 'network_error'}
    elif isinstance(error, ssl.SSLError):
        result['category'] = 'tls_error'
    elif isinstance(error, socket.gaierror):
        result['category'] = 'dns_error'
    elif isinstance(error, TimeoutError):
        result['category'] = 'timeout'
    elif isinstance(error, OSError):
        result['category'] = 'os_error'
    elif isinstance(error, (ValueError, KeyError, TypeError, AttributeError)):
        result['category'] = 'contract_error'
    if isinstance(error, OSError) and isinstance(error.errno, int):
        result['errno'] = error.errno
        result['errno_name'] = errno.errorcode.get(error.errno, 'UNKNOWN')
    return result


def safe_diagnostic(value):
    """Validate attached structured diagnostics; unknown fields never reach logs."""
    if not isinstance(value, dict):
        return {'category': 'unexpected_exception'}
    categories = {'unexpected_exception', 'command_timeout', 'command_failed', 'http_error',
                  'network_error', 'tls_error', 'dns_error', 'timeout', 'os_error', 'contract_error'}
    result = {'category': value.get('category') if value.get('category') in categories else 'unexpected_exception'}
    for key in ('returncode', 'http_status', 'errno', 'stderr_bytes'):
        if type(value.get(key)) is int:
            result[key] = value[key]
    if 'errno' in result:
        result['errno_name'] = errno.errorcode.get(result['errno'], 'UNKNOWN')
    if type(value.get('timeout_seconds')) in (int, float) and 0 <= value['timeout_seconds'] <= 660:
        result['timeout_seconds'] = value['timeout_seconds']
    codes = {'permission_denied', 'dns_failed', 'tls_failed', 'connection_failed', 'api_loopback_fallback', 'timeout', 'rate_limited', 'local_resource_limit', 'stream_protocol_failed', 'remote_execution_failed'}
    if isinstance(value.get('stderr_indicators'), list):
        result['stderr_indicators'] = [code for code in value['stderr_indicators'] if isinstance(code, str) and code in codes]
    if isinstance(value.get('request_source'), dict):
        result['request_source'] = safe_request_source(value['request_source'])
    return result


def safe_guard_client(value):
    if not isinstance(value, dict): return {}
    result = {'mode': 'explicit_projected_refs'}
    for key in ('endpoint_valid', 'token_readable', 'ca_readable', 'namespace_matched', 'config_verified', 'config_removed', 'cleanup_failed'):
        if type(value.get(key)) is bool: result[key] = value[key]
    reasons = {'missing_service_environment', 'invalid_service_endpoint', 'service_account_token', 'service_account_ca.crt',
               'service_account_namespace', 'config_write', 'config_verify', 'config_cleanup'}
    reason=value.get('reason')
    result['reason'] = reason if isinstance(reason,str) and reason in reasons else None if reason is None else 'UNKNOWN'
    errors={'not_regular','owner','writable','empty','oversize','missing','permission_denied','io_error'}
    file_error=value.get('file_error')
    result['file_error']=file_error if isinstance(file_error,str) and file_error in errors else None if file_error is None else 'UNKNOWN'
    if type(value.get('errno')) is int and 0<=value['errno']<=4095:
        result['errno']=value['errno'];result['errno_name']=errno.errorcode.get(value['errno'],'UNKNOWN')
    return result

SAFE_TRACING_METRICS = (
    'otelcol_receiver_accepted_spans', 'otelcol_receiver_refused_spans',
    'otelcol_receiver_failed_spans', 'otelcol_exporter_sent_spans',
    'otelcol_exporter_send_failed_spans', 'otelcol_processor_filter_spans_filtered',
    'otelcol_process_uptime', 'otelcol_process_memory_rss', 'trace_storage_kib',
    'collector_restarts', 'collector_oom_events', 'collector_ready',
)
SAFE_TRACING_REASONS = {
    'collector_metric_invalid', 'collector_metrics_missing', 'collector_receiver_refused',
    'collector_receiver_failed', 'collector_export_failed', 'collector_filtered_spans',
    'collector_counter_reset', 'collector_storage_unavailable', 'collector_storage_rotation_risk',
    'collector_container_unhealthy',
    'trace_stream_inventory', 'trace_stream_identity_changed', 'trace_stream_truncated',
    'trace_stream_evicted_unread', 'trace_stream_chunk_limit', 'trace_stream_line_limit',
    'trace_stream_schema', 'trace_stream_duplicate_conflict', 'trace_stream_capacity',
    'trace_stream_budget', 'trace_stream_partial_tail', 'trace_stream_coverage',
    'trace_stream_roles', 'trace_stream_counter_reset', 'trace_stream_logging', 'trace_stream_read',
}


def safe_tracing_metrics(value):
    import math
    if not isinstance(value, dict):
        return {}
    return {key: number for key, number in value.items()
            if key in SAFE_TRACING_METRICS and type(number) in (int, float)
            and math.isfinite(number) and number >= 0}


def safe_request_source(value):
    import math
    import re
    if not isinstance(value, dict):
        return {}
    result = {'component': 'request_source'}
    if value.get('phase') in {'fence', 'snapshot', 'follow', 'poll', 'initialize', 'coverage'}:
        result['phase'] = value['phase']
    if value.get('exception_class') in {'EvidenceFailure', 'RequestSourceFailure'}:
        result['exception_class'] = value['exception_class']
    stamp = value.get('failure_utc')
    if isinstance(stamp, str) and re.fullmatch(r'[0-9T:+.Z-]{20,40}', stamp):
        result['failure_utc'] = stamp
    if type(value.get('process_exit_code')) is int:
        result['process_exit_code'] = value['process_exit_code']
    if type(value.get('owned_termination')) is bool:
        result['owned_termination'] = value['owned_termination']
    numbers = {'stderr_bytes', 'first_log_epoch_seconds', 'last_log_epoch_seconds', 'stdout_bytes',
        'parsed_events', 'queued_events', 'queue_peak', 'actual', 'limit', 'line_limit_bytes',
        'rate_limit_bytes_per_second', 'queue_limit_events', 'snapshot_limit_bytes', 'stderr_limit_bytes',
        'follow_request_timeout_seconds', 'finite_request_timeout_seconds', 'initialize_budget_seconds',
        'buffered_requests', 'request_limit', 'grace_seconds', 'earliest_pending_age_seconds'}
    result.update({k: v for k, v in value.items() if k in numbers and type(v) in (int, float)
                   and math.isfinite(v) and v >= 0})
    classes = {'context_deadline_exceeded', 'client_timeout', 'timeout', 'forbidden', 'unauthorized',
               'connection_refused', 'tls_error', 'unclassified'}
    if isinstance(value.get('stderr_classes'), list):
        result['stderr_classes'] = [v for v in value['stderr_classes'][:8] if isinstance(v, str) and v in classes]
    result['failure_locations'] = []
    for frame in value.get('failure_locations', [])[:12] if isinstance(value.get('failure_locations'), list) else []:
        if (isinstance(frame, dict) and ((frame.get('file') == 'phase7-request-source.py'
                and frame.get('function') in {'reject', 'command', 'fence', 'parse', 'drain_stdout',
                    'drain_stderr', 'initialize', 'poll', 'check'})
                or (frame.get('file') == 'phase7-evidence-observer.py'
                    and frame.get('function') in {'failed', '__call__', 'note'}))
                and type(frame.get('line')) is int and 0 < frame['line'] < 10000):
            result['failure_locations'].append({k: frame[k] for k in ('file', 'function', 'line')})
    return result


SAFE_EVIDENCE_REASONS = {
    'request_event_source', 'request_event_timeout', 'request_event_command_failed',
    'request_event_identity_changed', 'request_event_stderr_limit', 'request_event_line_limit',
    'request_event_raw_limit', 'request_event_reader_overflow', 'request_event_partial_tail',
    'request_event_eof', 'request_event_not_ready', 'request_event_collection_budget',
    'request_event_duplicate_conflict', 'request_event_overlap_incomplete', 'request_event_unregistered_expired',
    'request_event_client_contract', 'request_event_clock_or_delay', 'request_event_duplicate_client',
    'request_event_pending_limit', 'request_event_truncation_risk', 'request_event_schema',
    'request_event_coverage_incomplete', 'redis_stats_reset', 'redis_stats_counters_missing',
    'redis_stats_timestamp_invalid',
    'redis_stats_sample_missing', 'redis_stats_schema',
    'redis_stats_errorstats_disabled',
}


def safe_request_metrics(value):
    keys = ('expected_requests', 'arrivals', 'completions', 'pending_requests')
    if not isinstance(value, dict):
        return {}
    result = {key: value[key] for key in keys if type(value.get(key)) is int and value[key] >= 0}
    if len(result) != len(keys) or any(result[key] > result['expected_requests'] for key in keys[1:]):
        return {}
    return result


def safe_observer_code(value):
    import re
    if not isinstance(value, str):
        return None
    if re.fullmatch(r'observer_(pod|cgroup|app|redis|cloudsql|generator|tracing|requests|redis_stats|numeric)_(timeout|command_failed|network_failed|contract_failed)', value):
        return value
    if value.startswith('observer_tracing_') and value.removeprefix('observer_tracing_') in SAFE_TRACING_REASONS:
        return value
    if any(value == 'observer_' + component + '_' + reason
           for component in ('requests', 'redis_stats') for reason in SAFE_EVIDENCE_REASONS):
        return value
    return None


def safe_redis_stats(value):
    import math
    if not isinstance(value, dict):
        return {}
    def numeric(number, nullable=False):
        if nullable and number is None:
            return None
        if type(number) not in (int, float) or not math.isfinite(number) or number < 0:
            raise ValueError('Redis evidence numeric contract invalid')
        return number
    commands = {'get', 'hget', 'hgetall', 'hset', 'zrank', 'eval', 'evalsha', 'eval_ro', 'evalsha_ro'}
    counters = {'calls', 'usec', 'rejected_calls', 'failed_calls'}
    required = {'uptime_in_seconds', 'connected_clients', 'blocked_clients', 'total_commands_processed', 'used_cpu_sys', 'used_cpu_user'}
    cpu = {'used_cpu_sys', 'used_cpu_user', 'used_cpu_sys_main_thread', 'used_cpu_user_main_thread'}
    def section(raw, interval=False):
        if not isinstance(raw, dict) or (not interval and not required <= raw.keys()):
            raise ValueError('Redis evidence numeric contract invalid')
        if not isinstance(raw.get('commands', {}), dict) or not isinstance(raw.get('latency_percentiles_usec', {}), dict):
            raise ValueError('Redis evidence numeric contract invalid')
        allowed = {key + '_delta' for key in cpu | {'total_commands_processed', 'total_error_replies'}} if interval else required | cpu | {'total_error_replies'}
        result = {key: numeric(number) for key, number in raw.items() if key in allowed}
        result['commands'] = {}
        prefixes = {'ERR', 'NOSCRIPT', 'WRONGTYPE', 'NOAUTH', 'WRONGPASS', 'NOPERM', 'OOM', 'BUSY', 'READONLY', 'MISCONF', 'LOADING'}
        if not isinstance(raw.get('error_prefix_counts', {}), dict):
            raise ValueError('Redis evidence numeric contract invalid')
        result['error_prefix_counts'] = {key: numeric(number) for key, number in raw.get('error_prefix_counts', {}).items() if key in prefixes}
        for name, fields in raw.get('commands', {}).items():
            if name not in commands:
                continue
            if not isinstance(fields, dict) or not {'calls', 'usec'} <= fields.keys():
                raise ValueError('Redis evidence numeric contract invalid')
            result['commands'][name] = {key: numeric(number, key == 'mean_cpu_usec_per_call')
                for key, number in fields.items() if key in counters | ({'mean_cpu_usec_per_call'} if interval else set())}
        if not interval:
            if any(not isinstance(fields, dict) for name, fields in raw.get('latency_percentiles_usec', {}).items() if name in commands):
                raise ValueError('Redis evidence numeric contract invalid')
            result['latency_percentiles_usec'] = {name: {key: numeric(number) for key, number in fields.items() if key in {'p50', 'p99', 'p999'}}
                for name, fields in raw.get('latency_percentiles_usec', {}).items() if name in commands}
        return result
    if not {'observed_at', 'collection_seconds', 'server'} <= value.keys():
        raise ValueError('Redis evidence numeric contract invalid')
    return dict(observed_at=numeric(value['observed_at']), collection_seconds=numeric(value['collection_seconds']),
                server=section(value['server']), interval=section(value['interval'], True) if value.get('interval') is not None else None)


def safe_trace_stream_metrics(value):
    import math
    if not isinstance(value, dict): return {}
    numbers = {'bytes_read', 'poll_bytes', 'remaining_bytes', 'partial_tail_bytes', 'spans',
        'matched_spans', 'duplicate_spans', 'expected_requests', 'server_traces', 'orphan_spans', 'elapsed_seconds'}
    result = {k: v for k, v in value.items() if k in numbers and type(v) in (int, float)
              and math.isfinite(v) and v >= 0}
    result.update({k: value[k] for k in ('coverage_complete', 'required_roles_present') if type(value.get(k)) is bool})
    if value.get('sdk_loss') == 'UNKNOWN': result['sdk_loss'] = 'UNKNOWN'
    raw = value.get('collector_deltas')
    if isinstance(raw, dict):
        result['collector_deltas'] = {k: v for k, v in raw.items()
            if k in {'otelcol_receiver_accepted_spans', 'otelcol_exporter_sent_spans'}
            and type(v) in (int, float) and math.isfinite(v) and v >= 0}
    return result


def safe_runtime_log_markers(raw):
    """Bounded in-memory fixture tail: fixed logger/type markers, never messages."""
    import re
    if not isinstance(raw, bytes) or len(raw) > 65536:
        return {'observed': False}
    result = dict(observed=True, error_marker_present=b'ERROR' in raw,
                  scheduler_error_headers=0, agent_error_headers=0, unknown_error_headers=0)
    for line in raw.splitlines():
        if not re.search(rb'\bERROR\b', line): continue
        if line.startswith(b'[otel.javaagent'):
            result['agent_error_headers'] += 1
        elif re.match(rb'[0-9]{4}-[0-9]{2}-[0-9]{2}', line):
            key = 'scheduler_error_headers' if b'TaskUtils$LoggingErrorHandler' in line else 'unknown_error_headers'
            result[key] += 1
    result['redis_timeout_type_present'] = b'io.lettuce.core.RedisCommandTimeoutException:' in raw
    result['query_timeout_type_present'] = b'org.springframework.dao.QueryTimeoutException:' in raw
    return result


def safe_numeric_metrics(value):
    """Independent final status, with fixed codes only; never arbitrary exception text."""
    if not isinstance(value,dict) or type(value.get('sequence')) is not int or not 0 <= value['sequence'] <= 2**63-1:
        return {}
    import importlib.util
    from pathlib import Path
    spec=importlib.util.spec_from_file_location('final_numeric_reader',Path(__file__).with_name('collect-phase7-numeric.py'))
    reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
    failure=value.get('failure')
    if failure is not None and (not isinstance(failure,str) or failure not in reader.CODES):return {}
    if value.get('exclusive_cause')!='UNKNOWN':return {}
    result=dict(sequence=value['sequence'],failure=failure,exclusive_cause='UNKNOWN')
    preserved=value.get('preserved_sequence')
    if type(preserved) is int and 0 <= preserved <= value['sequence']:result['preserved_sequence']=preserved
    return result
