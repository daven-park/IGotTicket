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
    def test_retry_seed_modes_are_explicit_and_never_change_production(self):
        for mode, override in (('natural',None),('ready',None),('waiting','false')):
            f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None,mode,'retry')
            self.assertEqual(f.report['fixture_controls']['scheduler_override'],override)
            self.assertFalse(f.report['fixture_controls']['production_settings_changed'])
            self.assertFalse(f.report['full_fixture_completed'])
        with self.assertRaisesRegex(fixture.FixtureFailure,'fixture_invalid_replay_mode'):
            fixture.Fixture(mock.Mock(),None,Path('/unused'),None,'invalid','all')

    def test_ready_seed_observes_real_snapshot_before_arming_and_discards_body(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None,'ready','retry')
        f.pending,f.tokens = {0:'private-session-canary'},['private-token-canary']
        f.fence = mock.Mock()
        f.transport = mock.Mock()
        f.transport.request.side_effect = [(200,dict(status='WAITING',uuid='private-body-canary'),1),
                                           (200,dict(status='READY',uuid='private-body-canary'),1)]
        with mock.patch.object(fixture.time,'sleep'):
            fixture.observe_retry_seed(f,'attempt3_success')
        row = f.report['cases']['retry_seed_observations'][0]
        self.assertTrue(row['passed'])
        self.assertEqual((row['observed'],row['polls']),('READY',2))
        self.assertNotIn('private-',json.dumps(row))

    def test_late_ready_response_cannot_pass_seed_deadline(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None,'ready','retry')
        f.pending,f.tokens = {0:'private-session-canary'},['private-token-canary']
        f.fence = mock.Mock()
        f.transport = mock.Mock()
        f.transport.request.return_value = (200,dict(status='READY'),1)
        with mock.patch.object(fixture.time,'monotonic',side_effect=[0,0,16]):
            with self.assertRaisesRegex(fixture.FixtureFailure,'fixture_retry_seed_deadline'):
                fixture.observe_retry_seed(f,'attempt3_success')
        row=f.report['cases']['retry_seed_observations'][0]
        self.assertEqual(row['actual_http_status'],200)
        self.assertEqual(row['elapsed_seconds'],16)
        self.assertFalse(row['passed'])

    def test_waiting_seed_rejects_ready_instead_of_weakening_guard(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None,'waiting','retry')
        f.pending,f.tokens = {0:'private-session-canary'},['private-token-canary']
        f.fence = mock.Mock()
        f.transport = mock.Mock()
        f.transport.request.return_value = (200,dict(status='READY'),1)
        with self.assertRaisesRegex(fixture.FixtureFailure,'fixture_retry_seed_unexpected_ready'):
            fixture.observe_retry_seed(f,'attempt3_success')
        self.assertFalse(f.report['cases']['retry_seed_observations'][0]['passed'])

    def test_partial_replay_success_never_claims_full_fixture_completed(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp);work.chmod(0o700)
            f = fixture.Fixture(mock.Mock(),None,work,None,'ready','retry')
            args=['fixture','--execute','--workdir',str(work),'--collector-bin','/unused',
                  '--retry-seed-state','ready','--through-case','retry']
            with mock.patch.object(fixture.sys,'argv',args), mock.patch.object(fixture.sys,'platform','linux'), \
                 mock.patch.object(fixture,'module',return_value=mock.Mock()), \
                 mock.patch.object(fixture,'Fixture',return_value=f), mock.patch.object(fixture,'execute'), \
                 mock.patch.object(fixture,'finish'), mock.patch('builtins.print'):
                self.assertEqual(fixture.main(),0)
            self.assertTrue(f.report['completed_requested_scope'])
            self.assertFalse(f.report['full_fixture_completed'])
            self.assertFalse(f.report['capacity_proven'])

    def test_created_and_reused_require_matching_response_contract(self):
        identifier = '11111111-1111-4111-8111-111111111111'
        for status, reused in ((201,False),(200,True)):
            self.assertTrue(fixture.enter_response_valid(status,dict(uuid=identifier,reused=reused)))
        for status, data in ((200,dict(uuid=identifier,reused=False)),
                             (201,dict(uuid=identifier,reused=True)),
                             (503,dict(uuid=identifier,reused=False)),
                             (201,dict(uuid='not-a-uuid',reused=False)),
                             (201,dict(uuid=identifier,reused=0))):
            self.assertFalse(fixture.enter_response_valid(status,data))

    def test_wave_retains_individual_http_failure_and_accepts_reused(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        f.tokens = ['credential-canary']
        f.fence = mock.Mock()
        f.cleanup = mock.Mock()
        quota = dict(sampled_enters=2,enter_requests=2,unsampled_enters=0)
        transport = mock.Mock()
        transport.trace_sampling.summary.return_value = quota
        f.quota_transport = lambda **_:transport
        def request(index, transport):
            with f.lock:
                nonce = f'{len(f.clients)+1:032x}'
                status = 200 if not f.clients else 503
                f.clients[nonce] = dict(status=status,selected=True,elapsed_ms=42,
                    response_contract_valid=status==200,
                    transport_failure=dict(category='NONE',code='NONE'))
                f.log.rows[nonce] = dict(events=[],status=status)
            return nonce,status
        f.request = request
        with self.assertRaisesRegex(fixture.FixtureFailure,'fixture_wave_worker'):
            fixture.wave(f,2)
        row = f.report['cases']['wave_observations'][0]
        self.assertEqual(row['diagnostics']['client_status_counts'],{'200':1,'503':1})
        self.assertEqual(len(row['worker_failures']),1)
        self.assertEqual(row['worker_failures'][0]['status'],503)
        self.assertEqual(row['worker_failures'][0]['failure']['code'],'fixture_wave_http_contract')
        encoded = json.dumps(row)
        self.assertNotIn('credential-canary',encoded)
        for nonce in f.clients:self.assertNotIn(nonce,encoded)
        f.cleanup.assert_not_called()

    def test_wave_observation_failure_still_records_completed_workers(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        f.tokens = ['credential-canary']
        transport = mock.Mock()
        transport.trace_sampling.summary.return_value = dict(sampled_enters=1,enter_requests=1,unsampled_enters=0)
        f.quota_transport = lambda **_:transport
        started,release = threading.Event(),threading.Event()
        nonce = '11111111111111111111111111111111'
        def request(*_):
            started.set()
            release.wait(2)
            f.clients[nonce] = dict(status=200,selected=True,response_contract_valid=True)
            return nonce,200
        def fence():
            started.wait(2)
            release.set()
            raise fixture.FixtureFailure('synthetic_observation_failed')
        f.request,f.fence = request,fence
        with self.assertRaisesRegex(fixture.FixtureFailure,'synthetic_observation_failed'):
            fixture.wave(f,1)
        row = f.report['cases']['wave_observations'][0]
        self.assertEqual(row['completed_clients'],1)
        self.assertEqual(row['diagnostics']['client_status_counts'],{'200':1})
        self.assertNotIn(nonce,json.dumps(row))

    def test_observed_storage_crossing_prevents_any_new_http(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        f.milestone = lambda name:dict(phase=name,du_kib=4096,http_inflight=0,selected_http_inflight=0)
        f.quota_transport = mock.Mock()
        gate = mock.Mock()
        error = ValueError('discard-canary')
        error.safe_reason = 'collector_storage_rotation_risk'
        gate.bounded_trace_budget.side_effect = error
        fixture.wave(f,8,gate=gate)
        f.quota_transport.assert_not_called()
        self.assertTrue(f.stop_event.is_set())
        self.assertEqual(f.report['cases']['storage_first_stop']['first_observed_threshold']['phase'],'before_http_wave')
        with self.assertRaisesRegex(fixture.FixtureFailure,'fixture_http_launch_after_stop'):
            fixture.wave(f,8)

    def test_near_boundary_fast_cohort_is_guarded_and_stop_skips_new_cohort(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        gate = mock.Mock()
        def wave(*args,**kwargs):
            self.assertIs(kwargs['gate'],gate)
            self.assertTrue(kwargs['defer_cleanup'])
            f.stop_event.set()
        with mock.patch.object(fixture,'wave',side_effect=wave) as called, mock.patch.object(fixture,'SQLLock') as lock:
            fixture.near_boundary_wave(f,gate,1234)
        self.assertEqual(called.call_count,1)
        lock.assert_not_called()

    def test_alternate_span_budget_is_not_reported_as_storage_stop(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        gate = mock.Mock()
        error = ValueError('discard-canary');error.safe_reason='trace_stream_capacity'
        gate.bounded_trace_budget.side_effect = error
        with self.assertRaisesRegex(fixture.FixtureFailure,'trace_stream_capacity'):
            fixture.storage_checkpoint(f,gate,dict(du_kib=123))
        self.assertFalse(f.stop_event.is_set())
        self.assertNotIn('storage_first_stop',f.report['cases'])

    def test_retry_last_success_uses_reused_200_and_exhaustion_503(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        f.tokens,f.user_ids = ['credential-canary'],['synthetic-user']
        f.proxy = mock.Mock()
        scenario = {}
        def arm(*args, outcome):
            scenario.update(completed=True,attempts=3,legal_deletions=2 if outcome=='attempt3_success' else 3,
                            legal_recreations=2,outcome=outcome)
        f.proxy.arm_retry.side_effect = arm
        f.proxy.summary.side_effect = lambda:dict(scenario=dict(scenario))
        f.quota_transport = mock.Mock()
        f.cleanup = lambda:scenario.clear()
        f.settle = mock.Mock()
        def request(index):
            nonce = f'{len(f.clients)+1:032x}'
            injected = bool(scenario)
            status = (200 if scenario['outcome']=='attempt3_success' else 503) if injected else 201
            f.clients[nonce] = dict(status=status,selected=True,response_contract_valid=status!=503)
            f.log.rows[nonce] = dict(status=status,completion='RETURNED',events=[dict(
                event='REUSED' if status==200 else 'RETRY_EXHAUSTED' if status==503 else 'CREATED',
                attempt=3 if injected else 1)])
            return nonce,status
        f.request = request
        fixture.retry_cases(f)
        self.assertEqual(f.report['cases']['attempt3_success']['actual_http_status'],200)
        self.assertEqual(f.report['cases']['attempt3_exhausted']['actual_http_status'],503)

    def test_aggregate_preserves_fixed_server_errors_without_request_ids(self):
        reader = fixture.RequestLog()
        nonce = '11111111111111111111111111111111'
        for line in (f'event=BEGIN request_id={nonce} epoch_ms=123',
                     f'event=RETRY_EXHAUSTED request_id={nonce} attempt=3',
                     f'event=FAILURE request_id={nonce} source=CONTROLLER code=DB_TIMEOUT status=503',
                     f'event=END request_id={nonce} status=503 elapsed_us=42 completion=RETURNED'):
            reader.line(('phase7_request '+line+'\n').encode())
        row = fixture.request_aggregate({nonce:dict(status=503,selected=True)},reader.rows)
        self.assertEqual(row['fixed_server_failures'],[dict(source='CONTROLLER',code='DB_TIMEOUT',status=503,count=1)])
        self.assertEqual(row['event_counts'],[dict(event='RETRY_EXHAUSTED',attempt=3,count=1)])
        self.assertNotIn(nonce,json.dumps(row))

    def test_failed_drain_does_not_prevent_preservation_or_mask_original_failure(self):
        f = fixture.Fixture(mock.Mock(),None,Path('/unused'),None)
        f.incremental = mock.Mock(known={'synthetic'})
        f.failure(fixture.FixtureFailure('synthetic_original'))
        calls = []
        def settle(*args,**kwargs):
            calls.append('drain')
            raise fixture.FixtureFailure('fixture_drain_deadline')
        f.settle = settle
        f.preserve = lambda _:calls.append('preserve')
        f.runtime.cleanup.return_value = dict(passed=True)
        fixture.finish(f)
        self.assertEqual(calls,['drain','preserve'])
        self.assertEqual(f.report['first_failure']['code'],'synthetic_original')
        self.assertEqual(f.report['secondary_failures'][0]['code'],'fixture_drain_deadline')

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
