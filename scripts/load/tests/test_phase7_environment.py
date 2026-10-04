import copy
import importlib.util
import json
from pathlib import Path
import time
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('phase7_env', Path(__file__).parents[1] / 'prepare-phase7-environment.py')
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


class EnvironmentTests(unittest.TestCase):
    def test_approved_agent_passes_admission_gate_without_relaxing_other_overrides(self):
        lock = json.loads((p.ROOT / 'deploy/helm/virtual-room/files/phase7-tools.lock.json').read_text())
        container = {'name': 'backend', 'image': lock['diagnostic_image'], 'resources': {}, 'env': [
            {'name': 'JAVA_TOOL_OPTIONS', 'value': '-javaagent:/opt/phase7/opentelemetry-javaagent.jar'},
            {'name': 'OTEL_JAVAAGENT_CONFIGURATION_FILE', 'value': '/opt/phase7/config/agent.properties'}]}
        def state(value):
            return p.pod_state({'items': [{'metadata': {'uid': 'pod', 'name': 'backend'},
                'spec': {'nodeName': 'node', 'containers': [value]},
                'status': {'containerStatuses': [{'name': 'backend', 'ready': True, 'restartCount': 0}]}}]})
        allowed = state(container)
        self.assertTrue(allowed['approved_tracing_configuration'])
        self.assertFalse(allowed['external_configuration_present'])
        base = 'queue:\n  max-concurrent: 50\n  admit-rate-per-second: 5\n  token-ttl-seconds: 300\n  waiting-ttl-seconds: 900\n  ready-ttl-seconds: 300\n'
        with patch.object(p, 'kube', side_effect=[base, 'logging: {}\n']):
            self.assertEqual(p.image_admission(allowed)['max-concurrent'], 50)
        changes = [
            ('image', 'unreviewed/backend:phase7-observe-x'),
            ('agent', '-javaagent:/opt/phase7/opentelemetry-javaagent.jar -Dqueue.max-concurrent=999'),
            ('config', '/private/other.properties'),
            ('extra', {'name': 'OTEL_TRACES_SAMPLER', 'value': 'always_on'}),
            ('extra', {'name': 'JDK_JAVA_OPTIONS', 'value': '-Dqueue.max-concurrent=999'}),
            ('extra', {'name': 'SPRING_APPLICATION_JSON', 'value': 'PRIVATE-SENTINEL'}),
            ('extra', container['env'][0]),
        ]
        for kind, value in changes:
            changed = copy.deepcopy(container)
            if kind == 'image': changed['image'] = value
            elif kind == 'agent': changed['env'][0]['value'] = value
            elif kind == 'config': changed['env'][1]['value'] = value
            else: changed['env'].append(value)
            result = state(changed)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                p.image_admission(result)
            self.assertNotIn('PRIVATE-SENTINEL', json.dumps(result))

    def test_connection_series_separates_application_and_management_without_raw_labels(self):
        import datetime
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
        def row(name, value):
            return {'metric': {'labels': {'database': name, 'ignored_secret': 'PRIVATE-SENTINEL'}},
                    'points': [{'interval': {'endTime': stamp}, 'value': {'int64Value': str(value)}}]}
        response = {'timeSeries': [row('ticketing', 8), row('cloudsqladmin', 2)]}
        result = p.connection_series(response)
        self.assertEqual(result['ticketing']['value'], 8)
        self.assertEqual(result['cloudsqladmin']['value'], 2)
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(result))
        with self.assertRaises(ValueError):
            p.connection_series({'timeSeries': [row('unexpected-private-db', 1)]})
        with self.assertRaises(ValueError):
            p.connection_series({'timeSeries': [row('ticketing', 1)]})

    def test_prometheus_labels_escapes_and_sum(self):
        rows = p.prometheus('# help\nqueue_waiting_users{concert_id="1",tag="a\\\\b"} 3\nqueue_waiting_users{concert_id="2"} 9\n')
        self.assertEqual(p.metric(rows, 'queue_waiting_users', {'concert_id': '1'}), 3)
        self.assertEqual(rows[0][1]['tag'], 'a\\b')
        with self.assertRaises(ValueError):
            p.metric(rows, 'missing')
        with self.assertRaises(ValueError):
            p.metric(p.prometheus('bad NaN'), 'bad')

    def test_cloud_series_sum_uses_oldest_real_timestamp(self):
        def series(value, instant):
            import datetime
            return {'points': [{'interval': {'endTime': datetime.datetime.fromtimestamp(instant, datetime.timezone.utc).isoformat()},
                                'value': {'int64Value': str(value)}}]}
        instant = time.time() - 120
        response = {'timeSeries': [series(5, instant), series(3, instant + 10)]}
        result = p.latest_cloud(response, aggregate=True)
        self.assertEqual(result['value'], 8)
        self.assertAlmostEqual(result['observed_at'], instant, places=4)
        self.assertGreaterEqual(result['age_seconds'], 120)
        with self.assertRaises(ValueError):
            p.latest_cloud(response)
        with self.assertRaises(ValueError):
            p.latest_cloud(dict(response, nextPageToken='more'), aggregate=True)
        with self.assertRaises(ValueError):
            p.latest_cloud({'timeSeries': []})
        with self.assertRaises(ValueError):
            p.latest_cloud({'timeSeries': [series(1, time.time() + 100)]})

    def test_counter_delta_and_reset(self):
        first = dict(cpu_seconds=10, periods=10, throttled_periods=1, memory_bytes=100)
        second = dict(cpu_seconds=11, periods=30, throttled_periods=3, memory_bytes=200)
        self.assertEqual(p.delta_rates(first, second, 2), dict(cpu_cores=.5, cpu_throttled_ratio=.1, memory_bytes=200))
        with self.assertRaises(ValueError):
            p.delta_rates(second, first, 2)

    def test_origin_does_not_expose_prometheus(self):
        self.assertEqual(p.validate_origin('http://127.0.0.1:18080'), 'http://127.0.0.1:18080')
        for origin in ('http://example.com', 'http://secret@127.0.0.1', 'http://127.0.0.1/?token=private'):
            with self.assertRaises(ValueError):
                p.validate_origin(origin)

    def test_pod_filter_does_not_copy_secrets(self):
        pod = {'metadata': {'uid': 'pod', 'name': 'backend'}, 'spec': {'nodeName': 'node', 'containers': [
            {'name': 'backend', 'image': 'image', 'resources': {'limits': {'cpu': '750m'}}, 'env': [
                {'name': 'DB_PASSWORD', 'value': 'PRIVATE-SENTINEL'},
                {'name': 'JWT_SECRET', 'valueFrom': {'secretKeyRef': {'name': 'private'}}}]}]},
            'status': {'containerStatuses': [{'name': 'backend', 'ready': True, 'restartCount': 0}]}}
        result = p.pod_state({'items': [pod]})
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(result))
        self.assertNotIn('JWT_SECRET', json.dumps(result))
        self.assertTrue(result['ready'])
        with self.assertRaises(ValueError):
            p.pod_state({'items': [pod, pod]})

    def test_live_cgroup_counters_v1_v2_and_missing_values(self):
        result = p.parse_container_counters('v2\nusage_usec 2500000\nnr_periods 10\nnr_throttled 2\n4096\n', 10)
        self.assertEqual(result['cpu_seconds'], 2.5)
        self.assertEqual(result['memory_bytes'], 4096)
        self.assertEqual(result['observed_at'], 10)
        result = p.parse_container_counters('v1\n2500000000\nnr_periods 10\nnr_throttled 2\n4096\n', 10)
        self.assertEqual(result['cpu_seconds'], 2.5)
        with self.assertRaises(ValueError):
            p.parse_container_counters('v2\nusage_usec 1\n4096', 10)

    def test_managed_port_forward_is_stopped_on_error(self):
        class Process:
            stopped = False
            def poll(self):
                return 0 if self.stopped else None
            def terminate(self):
                self.stopped = True
            def wait(self, timeout):
                return 0
        proc = Process()
        with patch.object(p, 'kube', return_value='{}'), patch.object(p, 'pod_state', return_value={'pod_name': 'backend'}), \
             patch.object(p.subprocess, 'Popen', return_value=proc), patch.object(p, 'http', return_value='{}'):
            with self.assertRaises(RuntimeError):
                with p.port_forward('http://127.0.0.1:18082', True):
                    raise RuntimeError('test interruption')
        self.assertTrue(proc.stopped)


if __name__ == '__main__':
    unittest.main()
