"""Failure-path bounds, fairness, deadline and private-data tests; VM mocks only."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import threading
import time
import unittest

from test_phase7_runner import p, observation, MockQueue


class CleanupTransport:
    def __init__(self, *, delay=.001, enter_failures=0, exit_lost=False, snapshot_failure=False):
        self.lock = threading.Lock()
        self.sessions = {}
        self.enter_failures = enter_failures
        self.exit_lost, self.snapshot_failure = exit_lost, snapshot_failure
        self.delay = delay
        self.calls = []  # Private test-only inputs; never persisted in evidence.
        self.enter_attempts = Counter()
        self.active = self.peak = 0

    def request(self, method, path, token, body=None):
        started = time.monotonic()
        with self.lock:
            self.active += 1
            self.peak = max(self.peak, self.active)
            self.calls.append((started, token, path))
        try:
            time.sleep(self.delay)
            with self.lock:
                if path == '/api/queue/enter':
                    self.enter_attempts[token] += 1
                    if self.enter_attempts[token] <= self.enter_failures:
                        return 503, {}, self.delay * 1000
                    session = self.sessions.setdefault(token, str(p.uuid.uuid4()))
                    return 201, {'uuid': session}, self.delay * 1000
                if path == '/api/queue/exit':
                    if not self.snapshot_failure:
                        self.sessions.pop(token, None)
                    return (0 if self.exit_lost else 204), {}, self.delay * 1000
                if '/snapshot' in path:
                    return (200 if token in self.sessions else 404), {}, self.delay * 1000
                raise AssertionError('Unexpected mock operation')
        finally:
            with self.lock:
                self.active -= 1


def runner(count, transport, **kwargs):
    samples = []
    def observe():
        samples.append(time.monotonic())
        return observation()
    value = p.Runner([f'PRIVATE-SENTINEL-{i}' for i in range(count)], transport, observe,
        recovery=kwargs.pop('recovery', 1), observation_interval=.01,
        cleanup_rps=kwargs.pop('cleanup_rps', 2000),
        cleanup_backoff=kwargs.pop('cleanup_backoff', .002),
        cleanup_max_backoff=kwargs.pop('cleanup_max_backoff', .008), **kwargs)
    value.started = time.monotonic()
    value.stop.set()
    value.uncertain.update(range(count))
    return value, samples


class CleanupTests(unittest.TestCase):
    def test_1250_uncertain_accounts_are_deleted_with_bounded_concurrency_and_ongoing_observation(self):
        transport = CleanupTransport(delay=.001)
        value, samples = runner(1250, transport, cleanup_workers=8, cleanup_rps=20000, recovery=5)
        recovered = value.recover(observation())
        self.assertTrue(recovered)
        self.assertLessEqual(transport.peak, 8)
        self.assertFalse(value.pending or value.uncertain or transport.sessions)
        self.assertEqual(value.counts['cleanup_verified'], 1250)
        self.assertEqual(value.counts['cleanup_enter_requests'], 1250)
        self.assertEqual(len(transport.calls), 3750)
        self.assertGreater(len(samples), 5)
        self.assertTrue(any(transport.calls[0][0] < sample < transport.calls[-1][0] for sample in samples))
        self.assertNotIn('PRIVATE-SENTINEL', json.dumps(value.summary(recovered)))

    def test_global_http_spacing_applies_to_enter_exit_and_snapshot(self):
        transport = CleanupTransport(delay=.005)
        value, _ = runner(3, transport, cleanup_rps=25, recovery=1)
        self.assertTrue(value.recover(observation()))
        starts = sorted(row[0] for row in transport.calls)
        # All HTTP roles share one budget, rather than three independent rate limits.
        self.assertEqual(len(starts), 9)
        self.assertGreaterEqual(starts[-1] - starts[0], 8 / 25 * .95)
        self.assertLessEqual(transport.peak, 8)

    def test_many_stopped_finally_workers_share_the_same_http_concurrency_budget(self):
        transport = CleanupTransport(delay=.03)
        value, _ = runner(50, transport, cleanup_workers=8, recovery=2)
        value.uncertain.clear()
        for index, token in enumerate(value.tokens):
            session = str(p.uuid.uuid4())
            transport.sessions[token] = session
            value.pending[index] = session
        # Original VU threads may all reach finally; the retry pool alone cannot bound them.
        with ThreadPoolExecutor(max_workers=32) as pool:
            verified = list(pool.map(value.cleanup, range(50)))
        self.assertTrue(all(verified))
        self.assertGreater(transport.peak, 1)
        self.assertLessEqual(transport.peak, 8)
        self.assertEqual(len(transport.calls), 100)
        self.assertEqual(value.counts['cleanup_verified'], 50)
        self.assertFalse(value.pending or transport.sessions)
        self.assertTrue(value.recover(observation()))

    def test_attempt_cap_retains_unresolved_accounts_and_first_stop_reason(self):
        transport = CleanupTransport(enter_failures=100)
        value, _ = runner(30, transport, recovery=.3)
        value.reason = 'window_latency'
        self.assertFalse(value.recover(observation()))
        self.assertEqual(set(transport.enter_attempts.values()), {3})
        self.assertEqual(len(transport.calls), 90)
        self.assertEqual(len(value.uncertain), 30)
        self.assertEqual(len(value.cleanup_exhausted), 30)
        self.assertEqual(value.reason, 'window_latency')
        self.assertNotIn('recovery_passed', [e['event'] for e in value.events])
        self.assertEqual(value.summary(False)['uncertain_enter_count'], 30)

    def test_retry_backoff_and_fair_first_attempts(self):
        transport = CleanupTransport(enter_failures=1)
        value, _ = runner(12, transport, cleanup_workers=2, cleanup_backoff=.04,
                          cleanup_max_backoff=.08, recovery=2)
        self.assertTrue(value.recover(observation()))
        enter_calls = [row for row in transport.calls if row[2] == '/api/queue/enter']
        self.assertEqual(len({row[1] for row in enter_calls[:12]}), 12)
        for token in value.tokens:
            starts = [row[0] for row in enter_calls if row[1] == token]
            self.assertEqual(len(starts), 2)
            self.assertGreaterEqual(starts[1] - starts[0], .04)

    def test_finally_cleanup_and_recovery_share_rate_attempts_and_one_deadline(self):
        transport = CleanupTransport(snapshot_failure=True)
        value, _ = runner(1, transport, recovery=.16, cleanup_rps=2000)
        session = str(p.uuid.uuid4())
        transport.sessions[value.tokens[0]] = session
        value.uncertain.clear()
        value.pending[0] = session
        self.assertFalse(value.cleanup(0))
        deadline = value.cleanup_deadline
        time.sleep(.04)
        self.assertFalse(value.recover(observation()))
        self.assertEqual(value.recovery_deadline, deadline)
        self.assertEqual(value.cleanup_attempts[0], 3)
        self.assertEqual(len(transport.calls), 6)
        self.assertEqual(len(value.pending), 1)
        self.assertEqual(transport.active, 0)

    def test_hard_deadline_rejects_new_http_and_never_reports_recovery_pass(self):
        transport = CleanupTransport(delay=.02)
        value, _ = runner(100, transport, cleanup_rps=2000, recovery=1)
        value.hard_deadline = time.monotonic() + .065
        self.assertFalse(value.recover(observation()))
        self.assertLessEqual(value.recovery_deadline, value.hard_deadline)
        self.assertTrue(value.pending or value.uncertain)
        self.assertTrue(all(row[0] < value.recovery_deadline for row in transport.calls))
        before = len(transport.calls)
        self.assertIsNone(value.cleanup_request('POST', '/api/queue/enter', value.tokens[0], {}))
        self.assertEqual(len(transport.calls), before)
        self.assertEqual(transport.active, 0)

    def test_lost_exit_response_is_verified_by_404_without_duplicate_reentry(self):
        transport = CleanupTransport(exit_lost=True)
        value, _ = runner(5, transport)
        self.assertTrue(value.recover(observation()))
        self.assertFalse(transport.sessions)
        self.assertEqual(set(transport.enter_attempts.values()), {1})
        self.assertEqual(value.counts['cleanup_verified'], 5)

    def test_real_http_response_loss_still_removes_sessions_under_scaled_cleanup_policy(self):
        with MockQueue(lost_enter=True) as mock:
            summary = mock.runner().run()
            self.assertFalse(summary['stage_passed'])
            self.assertTrue(summary['recovery_passed'])
            self.assertFalse(mock.sessions)
            self.assertEqual(summary['pending_cleanup_count'], 0)
            self.assertEqual(summary['uncertain_enter_count'], 0)
            self.assertEqual(summary['cleanup_policy']['version'], 'bounded-cleanup-v1')

    def test_policy_validation_rejects_nonfinite_invalid_or_boolean_limits(self):
        for kwargs in ({'cleanup_workers': 0}, {'cleanup_workers': True},
                       {'cleanup_rps': float('inf')}, {'cleanup_rps': 0},
                       {'cleanup_max_attempts': False}, {'cleanup_backoff': -1},
                       {'cleanup_backoff': 3, 'cleanup_max_backoff': 2}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                p.Runner([], None, None, **kwargs)


if __name__ == '__main__':
    unittest.main()
