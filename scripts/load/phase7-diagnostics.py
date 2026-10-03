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
    codes = {'permission_denied', 'dns_failed', 'tls_failed', 'connection_failed', 'timeout', 'rate_limited', 'local_resource_limit', 'stream_protocol_failed', 'remote_execution_failed'}
    if isinstance(value.get('stderr_indicators'), list):
        result['stderr_indicators'] = [code for code in value['stderr_indicators'] if isinstance(code, str) and code in codes]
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
}


def safe_tracing_metrics(value):
    import math
    if not isinstance(value, dict):
        return {}
    return {key: number for key, number in value.items()
            if key in SAFE_TRACING_METRICS and type(number) in (int, float)
            and math.isfinite(number) and number >= 0}
