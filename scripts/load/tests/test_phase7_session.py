import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('phase7_session', Path(__file__).parents[1] / 'run-phase7-session.py')
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


class SessionTests(unittest.TestCase):
    def test_tracing_opt_in_requires_approved_profile_and_enables_observer(self):
        baseline = {'pod': {'approved_tracing_configuration': True}}
        self.assertTrue(p.observer_configuration('loopback', baseline, True)['tracing_enabled'])
        with self.assertRaises(ValueError) as error:
            p.observer_configuration('loopback', baseline, False)
        self.assertEqual(p.failure_context(error.exception, 'tracing_profile')['failure_code'], 'tracing_observation_required')
        with self.assertRaises(ValueError):
            p.observer_configuration('loopback', {'pod': {}}, True)
        self.assertFalse(p.observer_configuration('loopback', {'pod': {}}, False)['tracing_enabled'])

    def test_numeric_opt_in_must_match_profile_before_accounts(self):
        baseline={'pod':{'approved_tracing_configuration':True,'request_diagnostics_enabled':True,'numeric_enabled':True}}
        self.assertTrue(p.observer_configuration('loopback',baseline,True,True,False,True)['numeric_enabled'])
        with self.assertRaisesRegex(ValueError,'Numeric observation'):
            p.observer_configuration('loopback',baseline,True,True)
        baseline['pod']['numeric_enabled']=False
        with self.assertRaisesRegex(ValueError,'Numeric observation'):
            p.observer_configuration('loopback',baseline,True,True,False,True)

    def test_preparation_failure_keeps_fixed_reason_location_and_suppresses_message(self):
        try:
            p.observer_configuration('loopback', {'pod': {}}, True)
        except ValueError as error:
            result = p.failure_context(error, 'tracing_profile')
        self.assertEqual(result['failure_code'], 'tracing_profile_unapproved')
        self.assertEqual(result['failure_location']['function'], 'observer_configuration')
        self.assertEqual(p.failure_context(ValueError('Port-forward failed'), 'preflight_port_forward')['failure_code'], 'port_forward_failed')
        self.assertNotIn('private-sentinel', json.dumps(p.failure_context(ValueError('private-sentinel'), 'preflight_collect')))

    def test_ceiling_remains_explicit_and_cannot_skip_predecessor(self):
        self.assertIsNone(p.next_stage(1000, 1000))
        self.assertEqual(p.next_stage(1250, 1500), 1500)
        self.assertIsNone(p.next_stage(1500, 1500))
        with self.assertRaises(ValueError):
            p.next_stage(1250, 1000)
    def test_diagnostic_is_readable_immediately_and_rejects_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'events.jsonl'
            with path.open('x') as file:
                p.write_event(file, {'event': 'observation_failure', 'returncode': 1})
                self.assertEqual(json.loads(path.read_text())['returncode'], 1)
                with self.assertRaises(ValueError):
                    p.write_event(file, {'forbidden': 'eyJsynthetic.fixture'})
            self.assertNotIn('forbidden', path.read_text())

    def test_durable_event_fsync_is_required_and_failure_propagates(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'durable.jsonl'
            with path.open('x') as file:
                with patch.object(p.os, 'fsync', wraps=p.os.fsync) as sync:
                    p.write_durable_event(file, {'event': 'trace_durable_ack', 'count': 1})
                    sync.assert_called_once_with(file.fileno())
                with patch.object(p.os, 'fsync', side_effect=OSError(28, 'private')):
                    with self.assertRaises(OSError): p.write_durable_event(file, {'event': 'trace_durable_ack', 'count': 2})

    def test_explicit_user_cost_policy_does_not_invent_a_ceiling(self):
        manifest = dict(base_url='http://example.com', vus=5, concert_id=1, run_id='probe',
            environment='gke-dev', backend_replicas=1, hpa_enabled=False, max_runtime_seconds=660,
            cost_ceiling=None, cost_currency=None)
        for key in ('approval_reference', 'revision', 'image', 'pod_resources', 'db_spec',
                    'redis_spec', 'admission_policy', 'generator_location', 'account_run_id'):
            manifest[key] = 'reviewed-mock'
        with self.assertRaises(ValueError):
            p.r.validate_manifest(manifest, False)
        manifest['cost_policy'] = 'user-managed-no-agent-ceiling'
        p.r.validate_manifest(manifest, False)
        self.assertIsNone(manifest['cost_ceiling'])

    def test_evidence_refuses_jwt_pattern_and_preserves_safe_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'summary.json'
            p.write_safe(path, {'accounts_created': 5, 'stage_passed': True})
            self.assertEqual(json.loads(path.read_text())['accounts_created'], 5)
            with self.assertRaises(ValueError):
                p.write_safe(path, {'forbidden': 'eyJsynthetic.fixture'})
            self.assertNotIn('forbidden', path.read_text())
