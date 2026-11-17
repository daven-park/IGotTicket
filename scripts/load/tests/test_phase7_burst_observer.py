import importlib.util
import json
from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('burst', Path(__file__).parents[1] / 'phase7-burst-observer.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class BurstTests(unittest.TestCase):
    def test_labels_and_unknown_metrics_never_escape(self):
        rows = [(name, {'sensitive': 'private-token'}, 1.0) for name in p.REQUIRED]
        rows += [('unknown_secret', {}, 7), ('lettuce_seconds_max', {}, 4), ('lettuce_seconds_max', {}, 3)]
        value = p.server_values(rows)
        self.assertEqual(value['lettuce_seconds_max'], 4)
        self.assertNotIn('private', json.dumps(value))
        self.assertNotIn('unknown_secret', value)

    def test_missing_required_metric_fails_before_load(self):
        with self.assertRaises(ValueError):
            p.server_values([])

    def test_sampling_failure_aborts_without_exception_text(self):
        events, reasons = [], []
        def fail():
            raise ValueError('private exception')
        sampler = p.Sampler(fail, lambda event, **fields: events.append(dict(event=event, **fields)), reasons.append, 'server_burst_sample')
        with self.assertRaises(ValueError):
            sampler.start()
        self.assertEqual(reasons, ['observation_failed'])
        self.assertNotIn('private', json.dumps(events))
        self.assertEqual(events[0]['exception_class'], 'ValueError')
        self.assertEqual(events[0]['diagnostic']['category'], 'contract_error')
        self.assertTrue(events[0]['source_locations'])
        sampler.close()

    def test_linux_process_interval_and_target_states_are_numeric_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = root / '42'
            (base / 'fd').mkdir(parents=True)
            (base / 'status').write_text('Threads: 8\nVmRSS: 12 kB\nvoluntary_ctxt_switches: 2\nnonvoluntary_ctxt_switches: 3\n')
            fields = ['S'] + ['0'] * 21
            fields[11] = '100'
            (base / 'stat').write_text('42 (private process name) ' + ' '.join(fields))
            (root / 'net').mkdir()
            (root / 'net/snmp').write_text('Tcp: RetransSegs CurrEstab\nTcp: 9 4\n')
            (root / 'net/tcp').write_text('header\n 0: 00000000:1111 196F4588:0050 02\n')
            sampler = p.LinuxProcess(root, 42)
            with patch.object(p.time, 'monotonic', side_effect=[1, 2]), patch.object(p.os, 'cpu_count', return_value=2), patch.object(p.os, 'sysconf', return_value=100):
                first = sampler()
                fields[11] = '150'
                (base / 'stat').write_text('42 (private process name) ' + ' '.join(fields))
                second = sampler()
            self.assertIsNone(first['cpu_interval_ratio'])
            self.assertEqual(second['cpu_interval_ratio'], .25)
            self.assertEqual(second['target_tcp_syn_sent'], 1)
            self.assertEqual(second['rss_bytes'], 12288)
            self.assertNotIn('private', json.dumps(second))

    def test_logging_failure_still_aborts(self):
        reasons = []
        def fail(*args, **kwargs):
            raise OSError('private')
        sampler = p.Sampler(lambda: {}, fail, reasons.append, 'server_burst_sample')
        with self.assertRaises(ValueError):
            sampler.start()
        self.assertIn('diagnostic_logging_failed', reasons)
