import copy
import importlib.util
from pathlib import Path
import unittest

s = importlib.util.spec_from_file_location('collector_counters', Path(__file__).parents[1]/'phase7-collector-counters.py')
c = importlib.util.module_from_spec(s); s.loader.exec_module(c)


def metrics(failed=None, suffix=''):
    lines = ['otelcol_process_uptime 10']
    for key, name in c.NAMES.items():
        if key == 'failed' and failed is None:
            continue
        field, value = ('exporter', 'file/safe') if key in ('sent', 'failed') else (('filter', 'filter/privacy') if key == 'filtered' else ('receiver', 'otlp'))
        count = failed if key == 'failed' else (4 if key in ('accepted', 'sent') else 0)
        lines.append(f'{name}{suffix}{{{field}="{value}"}} {count}')
    return '\n'.join(lines)+'\n'


def runtime():
    return dict(metadata=dict(annotations={'checksum/phase7-collector': c.CONFIG_SHA}), spec=dict(containers=[
        dict(name='backend', volumeMounts=[dict(name='phase7-config', mountPath='/opt/phase7/config', readOnly=True)]),
        dict(name='phase7-collector', image=c.IMAGE, args=['--config=/etc/phase7/collector.yaml'],
             env=[dict(name='PHASE7_TRACE_OUTPUT', value='/var/lib/phase7-traces/trace.jsonl'),
                  dict(name='PHASE7_HEALTH_ENDPOINT', value='0.0.0.0:13133')],
             volumeMounts=[dict(name='phase7-config', mountPath='/etc/phase7', readOnly=True)])]))


class CounterContractTests(unittest.TestCase):
    def test_conditional_absence_preserves_null_and_has_pinned_provenance(self):
        raw = metrics(); values = c.strict_counters(raw)
        self.assertIsNone(values['failed']); self.assertEqual(c.provenance(raw, values), c.PROVENANCE)
        self.assertIsNone(values['failed']); self.assertFalse(c.ASSESSMENT['inferred_counter_values'])
    def test_observed_zero_or_failure_has_no_absence_provenance(self):
        for count in (0, 4):
            raw = metrics(count)
            self.assertIsNone(c.provenance(raw, c.strict_counters(raw)))
    def test_missing_other_counters_and_before_first_trace_remain_unknown(self):
        raw = metrics().replace('otelcol_receiver_refused_spans{receiver="otlp"} 0\n', '')
        self.assertIsNone(c.provenance(raw, c.strict_counters(raw)))
        self.assertIsNone(c.provenance('', c.strict_counters('')))
    def test_suffix_and_multiple_distinct_labels_sum_without_double_count(self):
        raw = metrics(suffix='_total')
        self.assertEqual(c.strict_counters(raw)['sent'], 4)
        raw += 'otelcol_exporter_sent_spans_total{exporter="file/safe",instance="second"} 2\n'
        self.assertEqual(c.strict_counters(raw)['sent'], 6)
    def test_malformed_foreign_overflow_duplicate_and_nonfinite_rejected(self):
        for extra in ('otelcol_exporter_send_failed_spans{exporter="file/safe"} NaN',
                      'otelcol_exporter_send_failed_spans{exporter="file/safe"} 0.5',
                      ' otelcol_exporter_send_failed_spans{exporter="file/safe"} 4',
                      'otelcol_exporter_send_failed_spans{exporter="file/safe"} 0.0000000000000000001',
                      'otelcol_exporter_send_failed_spans{exporter="file/safe"} 9007199254740993',
                      'otelcol_exporter_send_failed_spans{exporter="other"} 0',
                      'otelcol_exporter_send_failed_spans{otel_metric_overflow="true"} 0',
                      'otelcol_exporter_send_failed_spans{exporter="file/safe",exporter="file/safe"} 0',
                      'otelcol_exporter_sent_spans{exporter="file/safe"} 4',
                      'otelcol_exporter_sent_spans_total{exporter="file/safe"} 4',
                      'otelcol_exporter_send_failed_spans 0'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                c.strict_counters(metrics()+extra+'\n')
    def test_legacy_parser_disagreement_never_creates_proof(self):
        with self.assertRaises(ValueError):
            c.provenance(metrics(), dict(c.strict_counters(metrics()), sent=99))
    def test_runtime_fences_args_env_mount_annotation_image_and_extra_container(self):
        self.assertTrue(c.runtime_supported(runtime()))
        changes = [lambda p: p['spec']['containers'][1].update(args=['--config=/tmp/other']),
                   lambda p: p['spec']['containers'][1]['env'].append(dict(name='OTEL_METRICS_EXPORTER', value='none')),
                   lambda p: p['spec']['containers'][1].update(envFrom=[{}]),
                   lambda p: p['spec']['containers'][1].update(command=['other']),
                   lambda p: p['spec']['containers'][1].update(image='other'),
                   lambda p: p['metadata']['annotations'].update({'checksum/phase7-collector': '0'*64}),
                   lambda p: p['spec']['containers'][0]['volumeMounts'][0].update(readOnly=False),
                   lambda p: p['spec']['containers'].append(dict(name='extra')),
                   lambda p: p['spec'].update(ephemeralContainers=[{}])]
        for change in changes:
            p = runtime(); change(p)
            with self.subTest(change=changes.index(change)):
                self.assertFalse(c.runtime_supported(p))


if __name__ == '__main__': unittest.main()
