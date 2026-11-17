import importlib.util
from pathlib import Path
import unittest
import time


def load(file):
    spec = importlib.util.spec_from_file_location(file, Path(__file__).resolve().parents[1] / file)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


e = load('phase7-evidence-observer.py')
r = load('run-phase7-queue.py')
ID = 'a' * 32


class StopCauseTests(unittest.TestCase):
    def test_late_or_early_evidence_preserves_first_stop(self):
        evidence = dict(event='request_server_evidence', request_id=ID,
            failure=dict(source='JWT_REVOCATION', code='REDIS_TIMEOUT', status=503))
        stop = dict(event='stop_requested', trigger=dict(request_id=ID))
        for order in ((stop, evidence), (evidence, stop)):
            link = e.StopCauseLink()
            self.assertIsNone(link.note(order[0]))
            result = link.note(order[1])
            self.assertTrue(result['evidence_present'])
            self.assertEqual(result['server_cause']['code'], 'REDIS_TIMEOUT')
            self.assertIsNone(link.note(dict(event='stop_requested', trigger=dict(request_id='b' * 32))))
            self.assertIsNone(link.note({}, final=True))

    def test_unknown_and_rejected_raw_cause(self):
        link = e.StopCauseLink()
        link.note(dict(event='stop_requested', trigger=dict(request_id=ID)))
        link.note(dict(event='request_server_evidence', request_id=ID,
            failure=dict(source='JWT_REVOCATION', code='private-message', status=503)))
        result = link.note({}, final=True)
        self.assertEqual(result['server_cause'], 'UNKNOWN')
        self.assertFalse(result['evidence_present'])

    def test_first_abort_is_immutable_and_snapshot_does_not_log_session(self):
        class T:
            local = type('L', (), {'trace': {'request_id': ID}, 'failure': None})()
            def request(self, *args): return 503, {}, 1
        stage = r.Runner([], T(), lambda: {})
        stage.started = time.monotonic()
        stage.request('GET', '/api/queue/status/private-session/snapshot', 'private-token')
        stage.abort('cleanup_failed', stage.request_local.trigger)
        stage.request_local.trigger['operation'] = 'enter'
        stage.abort('observation_failed', {'request_id': ID})
        stop = next(x for x in stage.events if x['event'] == 'stop_requested')
        self.assertEqual(stop['trigger']['operation'], 'snapshot')
        self.assertNotIn('request_id', stop['trigger'])
        self.assertEqual(stage.reason, 'cleanup_failed')
        self.assertEqual(stage.stop_trigger, stop['trigger'])

    def test_transport_timeout_has_fixed_code(self):
        class T:
            local = type('L', (), {'trace': {'request_id': ID}, 'failure': {'category': 'timeout'}})()
            def request(self, *args): return 0, {}, 5
        stage = r.Runner([], T(), lambda: {})
        stage.started = time.monotonic()
        stage.request('POST', '/api/queue/enter', 'private-token')
        self.assertEqual(stage.request_local.trigger['transport_code'], 'TIMEOUT')
        self.assertEqual(stage.request_local.trigger['request_id'], ID)
