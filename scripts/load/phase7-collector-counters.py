"""Pinned conditional-series semantics; raw absent counters remain None, never zero."""
import json
from decimal import Decimal
import re

IMAGE = 'otel/opentelemetry-collector-contrib:0.159.0@sha256:1f2c54a30e713fac6b3ae77a1ec84010c2007e29ced8ec666214fc2f6739c1cc'
CONFIG_SHA = 'aad0c21a44f94a5ff3d9cd12249503de4eb3c0c0496210e7de99772dee9c4ff3'
PROVENANCE = dict(contract='collector-0.159.0-file-safe-v1', collector_image=IMAGE,
                  collector_config_sha256=CONFIG_SHA, exporter='file/safe', failed_series='not_emitted')
ASSESSMENT = dict(mode='verified_conditional_absence', failed_counter_observed=False,
                  inferred_counter_values=False, contract=PROVENANCE['contract'])
NAMES = {'accepted': 'otelcol_receiver_accepted_spans', 'sent': 'otelcol_exporter_sent_spans',
         'failed': 'otelcol_exporter_send_failed_spans', 'refused': 'otelcol_receiver_refused_spans',
         'receiver_failed': 'otelcol_receiver_failed_spans', 'filtered': 'otelcol_processor_filter_spans_filtered'}
LABEL = r'[A-Za-z_][A-Za-z0-9_]*="(?:[^"\\]|\\.)*"'


class CounterMetricsError(ValueError):
    def __init__(self, code):
        self.safe_code = code
        super().__init__(code)


def runtime_supported(pod):
    """The adapter still fences UID/container epoch/Ready and hashes the mounted file twice."""
    try:
        containers = {c['name']: c for c in pod['spec']['containers']}
        collector = containers['phase7-collector']
        if (set(containers) != {'backend', 'phase7-collector'} or collector['image'] != IMAGE
                or collector.get('command') or collector.get('args') != ['--config=/etc/phase7/collector.yaml']
                or collector.get('envFrom') or pod['spec'].get('ephemeralContainers')
                or pod['metadata'].get('annotations', {}).get('checksum/phase7-collector') != CONFIG_SHA):
            return False
        env = collector.get('env', [])
        if len(env) != 2 or any(set(e) != {'name', 'value'} for e in env):
            return False
        if {e['name']: e['value'] for e in env} != dict(PHASE7_TRACE_OUTPUT='/var/lib/phase7-traces/trace.jsonl', PHASE7_HEALTH_ENDPOINT='0.0.0.0:13133'):
            return False
        for container, mount in ((collector, '/etc/phase7'), (containers['backend'], '/opt/phase7/config')):
            matches = [v for v in container.get('volumeMounts', []) if v.get('mountPath') == mount]
            if len(matches) != 1 or matches[0] != dict(name='phase7-config', mountPath=mount, readOnly=True):
                return False
        return True
    except (KeyError, TypeError, AttributeError):
        return False


def strict_counters(raw):
    """Reject malformed/duplicate/foreign exporter/overflow series, rather than hiding them as absence."""
    if not isinstance(raw, str) or len(raw.encode()) > 1024*1024:
        raise CounterMetricsError('counter_metrics_size')
    if raw and not raw.endswith('\n'):
        raise CounterMetricsError('counter_metrics_schema')
    values, seen, aliases = {}, set(), {}
    for line in raw.splitlines():
        if not line or line.startswith('#'):
            continue
        if not any(line.lstrip().startswith(name) for name in NAMES.values()):
            continue
        match = re.fullmatch(r'(otelcol_[a-z_]+)(?:\{([^\n]*)\})?\s+([0-9.eE+\-]+)', line)
        if not match or match[1].removesuffix('_total') not in NAMES.values():
            raise CounterMetricsError('counter_metrics_schema')
        name, label_text = match[1].removesuffix('_total'), match[2]
        if label_text is None or not re.fullmatch(LABEL+r'(?:,'+LABEL+r')*', label_text):
            raise CounterMetricsError('counter_metrics_labels')
        labels = {}
        for token in re.finditer(r'([A-Za-z_][A-Za-z0-9_]*)=("(?:[^"\\]|\\.)*")', label_text):
            if token[1] in labels:
                raise CounterMetricsError('counter_metrics_labels')
            labels[token[1]] = json.loads(token[2])
        if 'otel_metric_overflow' in labels:
            raise CounterMetricsError('counter_metrics_overflow')
        field, expected = ('exporter', 'file/safe') if name.startswith('otelcol_exporter_') else (('filter', 'filter/privacy') if name.endswith('filtered') else ('receiver', 'otlp'))
        if labels.get(field) != expected:
            raise CounterMetricsError('counter_metrics_component')
        identity = (name, tuple(sorted(labels.items())))
        if identity in seen or len(seen) >= 64 or (name in aliases and aliases[name] != match[1]):
            raise CounterMetricsError('counter_metrics_duplicate')
        seen.add(identity); aliases[name] = match[1]
        value = Decimal(match[3])
        if not value.is_finite() or not 0 <= value <= 2**53 or value != value.to_integral_value():
            raise CounterMetricsError('counter_metrics_value')
        values[name] = values.get(name, 0) + int(value)
        if values[name] > 2**53:
            raise CounterMetricsError('counter_metrics_value')
    return {key: values.get(name) for key, name in NAMES.items()}


def provenance(raw, counters):
    parsed = strict_counters(raw)
    if parsed != counters:
        raise CounterMetricsError('counter_metrics_parser_disagreement')
    if (parsed['failed'] is None and all(parsed[k] is not None for k in NAMES if k != 'failed')
            and parsed['accepted'] > 0 and parsed['sent'] > 0):
        return dict(PROVENANCE)
    return None
