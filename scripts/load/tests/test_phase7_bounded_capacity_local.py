import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock


LOAD = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('bounded_capacity_fixture', LOAD/'check-phase7-bounded-capacity-local.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class LocalBoundaryTests(unittest.TestCase):
    def test_drain_allows_real_export_before_complete_stability_window(self):
        window = fixture.DrainWindow()
        self.assertFalse(window.observe(('empty',None),0,False))
        self.assertFalse(window.observe(('actual-nine-spans',9),10,True))
        self.assertFalse(window.observe(('actual-nine-spans',9),20,True))
        self.assertTrue(window.observe(('actual-nine-spans',9),30,True))

    def test_drain_changed_file_resets_window_and_incomplete_never_passes(self):
        window = fixture.DrainWindow()
        for now in (0,10,20):
            self.assertFalse(window.observe(('same-empty',None),now,False))
        self.assertFalse(window.observe(('prefix',9),30,True))
        self.assertFalse(window.observe(('prefix',9),40,True))
        self.assertFalse(window.observe(('longer',18),50,True))
        self.assertFalse(window.observe(('longer',18),60,True))
        self.assertTrue(window.observe(('longer',18),70,True))

    def test_three_immediate_samples_do_not_prove_drain(self):
        window = fixture.DrainWindow()
        for now in (0,.1,.2,10,10.1,19.999):
            self.assertFalse(window.observe(('complete',9),now,True))
        self.assertTrue(window.observe(('complete',9),20,True))

    def test_drain_observation_over_deadline_cannot_pass(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        f.fence = lambda:None
        f.files = mock.Mock(inventory=lambda _:('synthetic',[]))
        f.incremental = mock.Mock()
        f.milestone = lambda _:dict(counters={},http_inflight=0)
        with mock.patch.object(fixture.time,'monotonic',side_effect=[0,0,0,61]):
            with self.assertRaisesRegex(fixture.FixtureFailure,'fixture_drain_deadline'):
                f.settle('synthetic',strict=False)
        self.assertNotIn('synthetic',f.report['cases'])

    def test_continuous_reader_retains_events_beyond_old_tail(self):
        reader = fixture.RequestLog()
        clients = {}
        for i in range(1, 400):
            nonce = f'{i:032x}'
            clients[nonce] = dict(status=201)
            reader.line(('prefix phase7_request event=BEGIN request_id='+nonce+' epoch_ms=123\n').encode())
            reader.line(('prefix phase7_request event=CREATED request_id='+nonce+' attempt=1\n').encode())
            reader.line(('prefix phase7_request event=END request_id='+nonce+' status=201 elapsed_us=42 completion=RETURNED\n').encode())
        self.assertGreater(reader.raw_bytes_discarded, 65536)
        reader.check(clients, require_numeric=False)
        self.assertEqual(len(reader.rows), 399)

    def test_unknown_server_nonce_rejected(self):
        reader = fixture.RequestLog()
        reader.line(b'phase7_request event=BEGIN request_id=11111111111111111111111111111111 epoch_ms=123\n')
        with self.assertRaisesRegex(fixture.FixtureFailure, 'fixture_unknown_server_request'):
            reader.check({}, require_numeric=False)

    def test_truncated_and_oversized_log_lines_rejected(self):
        reader = fixture.RequestLog()
        for raw in (b'partial', b'x'*65536+b'\n'):
            with self.assertRaisesRegex(fixture.FixtureFailure, 'fixture_log_line'):
                reader.line(raw)

    def test_raw_jwt_canary_is_never_retained(self):
        reader = fixture.RequestLog()
        reader.line(b'arbitrary header secret-canary-token-with-no-diagnostic-marker\n')
        encoded = json.dumps(reader.rows)+json.dumps(reader.failure)
        self.assertNotIn('secret-canary', encoded)
        self.assertEqual(reader.rows, {})

    def test_duplicate_completion_is_failure(self):
        reader = fixture.RequestLog()
        line = b'phase7_request event=END request_id=11111111111111111111111111111111 status=201 elapsed_us=42 completion=RETURNED\n'
        reader.line(line)
        with self.assertRaises(ValueError):
            reader.line(line)

    def test_failure_report_discards_exception_message(self):
        try:
            raise RuntimeError('credential-canary-should-not-appear')
        except RuntimeError as error:
            result = fixture.safe_failure(error, 'synthetic')
        self.assertNotIn('credential-canary', json.dumps(result))
        self.assertEqual(result['code'], 'fixture_operation_failed')

    def test_known_runtime_and_proxy_errors_keep_fixed_diagnostics(self):
        runtime = fixture.module('capacity_vm_runtime', 'phase7-vm-fixture-runtime.py')
        proxy = fixture.module('capacity_vm_proxy', 'phase7-redis-fixture-proxy.py')
        value = fixture.safe_failure(runtime.FixtureFailure('command_exit', returncode=17,
                                    stdout_bytes=3, stderr_bytes=5), 'preflight')
        self.assertEqual(value['code'], 'fixture_command_exit')
        self.assertEqual((value['returncode'],value['stdout_bytes'],value['stderr_bytes']), (17,3,5))
        self.assertEqual(fixture.safe_failure(proxy.FixtureFailure('fixture_waiting_required'),
                         'injection')['code'], 'fixture_waiting_required')

    def test_changed_config_cannot_issue_conditional_counter_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            binary, config = path/'collector', path/'collector.yaml'
            binary.write_bytes(b'fixed-synthetic-binary')
            config.write_bytes((fixture.ROOT/'deploy/helm/virtual-room/files/phase7-collector.yaml').read_bytes())
            process = mock.Mock(poll=lambda:None, args=[str(binary),'--config',str(config)])
            provider = fixture.LocalFiles(path, process, binary=binary, config=config)
            config.write_bytes(config.read_bytes()+b'\n# synthetic mutation\n')
            with self.assertRaisesRegex(fixture.FixtureFailure, 'fixture_collector_config_changed'):
                provider.metrics()

    def test_collector_binary_replacement_is_rejected_before_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            binary, config = path/'collector', path/'collector.yaml'
            binary.write_bytes(b'fixed-synthetic-binary')
            config.write_bytes((fixture.ROOT/'deploy/helm/virtual-room/files/phase7-collector.yaml').read_bytes())
            process = mock.Mock(poll=lambda:None, args=[str(binary),'--config',str(config)])
            provider = fixture.LocalFiles(path, process, binary=binary, config=config)
            replacement = path/'other'
            replacement.write_bytes(binary.read_bytes())
            os.replace(replacement,binary)
            with self.assertRaisesRegex(fixture.FixtureFailure, 'fixture_collector_binary_changed'):
                provider.metrics()

    def test_same_file_name_replacement_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            trace = path/'trace.jsonl'
            trace.write_bytes(b'old\n')
            provider = fixture.LocalFiles(path, mock.Mock(poll=lambda:None))
            _, inventory = provider.inventory(1)
            other = path/'new'
            other.write_bytes(b'new\n')
            os.replace(other, trace)
            with self.assertRaisesRegex(fixture.FixtureFailure, 'fixture_trace_identity'):
                provider.read(inventory[0], 0, 4, 1)

    def test_file_truncation_and_symlink_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            trace = path/'trace.jsonl'
            trace.write_bytes(b'old\n')
            provider = fixture.LocalFiles(path, mock.Mock(poll=lambda:None))
            _, inventory = provider.inventory(1)
            trace.write_bytes(b'x')
            with self.assertRaisesRegex(fixture.FixtureFailure, 'fixture_trace_identity'):
                provider.read(inventory[0], 0, 4, 1)
            trace.unlink()
            trace.symlink_to(path/'missing')
            with self.assertRaisesRegex(fixture.FixtureFailure, 'fixture_trace_inventory'):
                provider.inventory(1)

    def test_shared_synthetic_clock_cap_has_no_refund(self):
        sampling = fixture.runner.TraceSampling(fixture.runner.BOUNDED_TRACE_POLICY,
                                                 clock=fixture.SyntheticQuotaClock())
        with __import__('concurrent.futures').futures.ThreadPoolExecutor(max_workers=72) as pool:
            selected = list(pool.map(lambda _:sampling.choose(), range(72)))
        self.assertEqual(sum(selected), 64)
        self.assertFalse(sampling.choose(cleanup=True))
        self.assertFalse(sampling.choose())
        self.assertEqual(sampling.summary()['sampled_enters'], 64)

    def test_evidence_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'summary.json'
            fixture.write_json(path, dict(original=False))
            with self.assertRaises(FileExistsError):
                fixture.write_json(path, dict(original=True))
            self.assertFalse(json.loads(path.read_text())['original'])

    def test_cleanup_failure_does_not_mask_primary(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        f.phase = 'synthetic'
        primary = fixture.FixtureFailure('synthetic_primary')
        def cleanup():
            raise fixture.FixtureFailure('synthetic_secondary')
        with self.assertRaises(fixture.FixtureFailure) as caught:
            with f.secondary_cleanup(cleanup):
                raise primary
        self.assertIs(caught.exception, primary)
        f.failure(primary)
        self.assertEqual(f.report['first_failure']['code'], 'synthetic_primary')
        self.assertEqual([x['code'] for x in f.report['secondary_failures']], ['synthetic_secondary'])

    def test_sql_lock_kills_and_reaps_after_commit_timeout(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        lock = fixture.SQLLock(f,1234)
        class Child:
            stdin = io.BytesIO()
            returncode = None
            killed = False
            def poll(self):return self.returncode
            def terminate(self):pass
            def kill(self):self.killed=True;self.returncode=-9
            def wait(self, timeout):
                if self.returncode is None:
                    raise fixture.subprocess.TimeoutExpired('discard-this-canary',timeout)
                return self.returncode
        child = Child()
        lock.child,lock.reaped = child,False
        with self.assertRaises(fixture.subprocess.TimeoutExpired):
            lock.release()
        self.assertTrue(child.killed and child.stdin.closed and lock.reaped)
        self.assertIsNone(lock.child)
        self.assertNotIn('discard-this-canary',json.dumps(f.report))

    def test_interruption_runs_finally_and_does_not_interrupt_cleanup_again(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        previous = fixture.signal.getsignal(fixture.signal.SIGTERM)
        finally_ran = False
        with fixture.interruption_guard(f):
            with self.assertRaisesRegex(fixture.FixtureFailure,'fixture_interrupted'):
                try:
                    os.kill(os.getpid(),fixture.signal.SIGTERM)
                except fixture.FixtureFailure as error:
                    f.failure(error)
                    raise
                finally:
                    finally_ran = True
                    f.phase = 'finally_cleanup'
                    os.kill(os.getpid(),fixture.signal.SIGTERM)
        self.assertTrue(finally_ran and f.stop_event.is_set())
        self.assertEqual(f.report['first_failure']['code'],'fixture_interrupted')
        self.assertEqual(f.report['secondary_failures'][0]['code'],'fixture_interrupted_during_cleanup')
        self.assertIs(fixture.signal.getsignal(fixture.signal.SIGTERM),previous)


if __name__ == '__main__':
    unittest.main()
