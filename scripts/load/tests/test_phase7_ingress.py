import importlib.util
import json
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('ingress', Path(__file__).parents[1] / 'collect-phase7-ingress.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class IngressTests(unittest.TestCase):
    def test_match_failure_without_retaining_raw_headers_or_url(self):
        key = 'a' * 32
        events = [dict(operation='enter', http_status=0, latency_ms=5001,
                       transport_trace=dict(request_id=key, phase='response_headers', unsafe='private'))]
        logs = [dict(httpRequest=dict(requestUrl='http://host/enter?phase7Request='+key,
                                      status=201, latency='0.3s', authorization='private'))]
        result = p.correlate(events, logs, 10)
        self.assertEqual(result['matched_request_count'], 1)
        self.assertEqual(result['failure_correlations'][0]['ingress_matches'][0]['http_status'], 201)
        self.assertNotIn('private', json.dumps(result))
        self.assertNotIn('requestUrl', json.dumps(result))

    def test_lb_rejection_reason_preserved_unknown_details_suppressed(self):
        key = 'c' * 32
        events = [dict(operation='enter', http_status=502, latency_ms=1, transport_trace=dict(request_id=key))]
        logs = [dict(httpRequest=dict(requestUrl='http://host/enter?phase7Request='+key, status=502, latency='0.001s'),
                     jsonPayload={'statusDetails': 'failed_to_pick_backend'})]
        result = p.correlate(events, logs, 10)
        self.assertEqual(result['request_matches'][0]['ingress_matches'][0]['status_detail'], 'failed_to_pick_backend')
        logs[0]['jsonPayload']['statusDetails'] = 'client_disconnected_after_partial_response'
        self.assertEqual(p.correlate(events, logs, 10)['request_matches'][0]['ingress_matches'][0]['status_detail'], 'client_disconnected_after_partial_response')
        logs[0]['jsonPayload']['statusDetails'] = 'private-sentinel'
        self.assertNotIn('private-sentinel', json.dumps(p.correlate(events, logs, 10)))

    def test_missing_log_is_unmatched_not_proof_of_no_request(self):
        result = p.correlate([dict(operation='enter', http_status=201, transport_trace=dict(request_id='b'*32))], [], 10)
        self.assertEqual(result['unmatched_request_count'], 1)

    def test_truncation_rejected(self):
        with self.assertRaises(ValueError):
            p.correlate([], [{}], 1)
