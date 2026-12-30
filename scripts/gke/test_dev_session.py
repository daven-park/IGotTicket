"""Offline DEV-03 tests. No native commands or remote requests."""
from datetime import datetime, timedelta, timezone
import copy
import json
from pathlib import Path
import ssl
import tempfile
import types
import unittest
from unittest.mock import Mock, call, patch

import cicd
import deploy
from test_cicd import release, state

NOW = datetime(2026, 12, 19, 1, tzinfo=timezone.utc)


def tls_error(reason, kind=ssl.SSLError):
    error = kind(1, reason)
    error.reason = reason
    return error


REJECTED = tls_error('TLSV13_ALERT_CERTIFICATE_REQUIRED')


class DevSession(unittest.TestCase):
    def test_order_and_cleanup(self):
        import dev_session as dev
        ops = Mock()
        ops.confirm.return_value = True
        dev.run(ops, release(), NOW)
        self.assertEqual(ops.mock_calls, [
            call.lock(), call.arm(NOW), call.resize(1), call.start(release()), call.probe(),
            call.confirm(), call.verify_rollout(release()), call.stop(), call.resize(0), call.disarm(), call.finish(release())])
        ops.reset_mock()
        ops.confirm.return_value = False
        dev.run(ops, release(), NOW)
        ops.finish.assert_called_once_with(None)

    def test_start_or_cleanup_failure(self):
        import dev_session as dev
        for stage in ('arm', 'start', 'probe', 'stop', 'disarm'):
            ops = Mock()
            getattr(ops, stage).side_effect = RuntimeError('fixture')
            with self.subTest(stage=stage), self.assertRaises(RuntimeError):
                dev.run(ops, release(), NOW)
            if stage == 'arm':
                ops.resize.assert_not_called()
            else:
                self.assertIn(call.resize(0), ops.mock_calls)
            self.assertNotIn(call.finish(release()), ops.mock_calls)

    def test_reject_overlap_and_invalid_build(self):
        import dev_session as dev
        ops = Mock()
        with self.assertRaises(ValueError):
            dev.run(ops, dict(release(), branch='main'), NOW)
        ops.lock.assert_not_called()
        ops.lock.side_effect = RuntimeError('busy')
        with self.assertRaises(RuntimeError):
            dev.run(ops, release(), NOW)
        ops.arm.assert_not_called()
        ops.resize.assert_not_called()

    def test_exact_approval(self):
        import dev_session as dev
        build = release()
        self.assertEqual(dev.approve(build, build, build['source_sha'], build['run_id']), build)
        for field, value in [('source_sha', 'a' * 40), ('run_id', '99'), ('migration_fingerprint', 'd' * 64),
                             ('images', {**build['images'], 'core': build['images']['core'][:-64] + 'f' * 64})]:
            changed = {**build, field: value}
            with self.assertRaises(ValueError):
                dev.approve(build, changed, build['source_sha'], build['run_id'])
        for sha, run in [('1' * 40, '12'), (build['source_sha'], '88')]:
            with self.assertRaises(ValueError):
                dev.approve(build, build, sha, run)

    def test_controller_requires_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'release.json'
            source.write_text(json.dumps(release()))
            args = types.SimpleNamespace(release=source, verify_now=True)
            with patch.object(cicd, 'controller_context'), patch.object(deploy, 'Backend') as factory, \
                    patch.object(deploy, 'get', return_value={'object': {'sha': release()['source_sha']}}), \
                    patch.object(cicd, 'deploy', return_value='VERIFIED') as rollout:
                backend = factory.return_value
                backend.load_state.return_value = state()
                backend.current_images.return_value = state()['verified']['images']
                backend.worker_count.return_value = 1
                for approved in [None, {}, dict(release(), run_id='99')]:
                    backend.promotion.return_value = approved
                    self.assertEqual(deploy.main(args), 'PROMOTION_REQUIRED')
                rollout.assert_not_called()
                backend.promotion.return_value = release()
                with patch.object(cicd, 'in_window', return_value=False):
                    self.assertEqual(deploy.main(args), 'VERIFIED')
                rollout.assert_called_once()
                self.assertFalse(rollout.call_args.kwargs['verify_now'])
                with patch.object(cicd, 'in_window', return_value=True):
                    deploy.main(args)
                self.assertTrue(rollout.call_args.kwargs['verify_now'])

    def test_read_only_approval(self):
        rules = cicd.rbac_manifest()['items'][0]['rules']
        self.assertEqual([rule['verbs'] for rule in rules if 'gke-promotion' in rule['resourceNames']], [['get']])
        backend = deploy.Backend()
        for record in (None, {}, {'data': {'approved': 'broken'}}, {'data': {'approved': '{}'}}):
            backend.call = Mock(return_value=record)
            self.assertIsNone(backend.promotion())
        backend.call = Mock(return_value={'data': {'approved': json.dumps(release())}})
        self.assertEqual(backend.promotion(), release())
        backend.call.assert_called_once_with('get', 'configmap', 'gke-promotion', '--ignore-not-found',
                                             '-o', 'json', allow_missing=True)

    def test_fixed_targets(self):
        import dev_session as dev
        ops = dev.Operator()
        with patch.object(dev, 'command', return_value=b'') as command:
            ops.resize(1)
            ops.resize(0)
            ops.stop()
            ops.arm(NOW)
            commands = [' '.join(c.args[0]) for c in command.call_args_list]
        self.assertTrue(all('dev-pool' in cmd for cmd in commands if ' resize ' in cmd))
        self.assertIn('--num-nodes=0', commands[1])
        self.assertTrue(all('--namespace=vr-dev' in c for c in commands if c.startswith('kubectl ')))
        self.assertTrue(any('wait' in c and '--for=delete' in c for c in commands))
        self.assertIn('nodePools/dev-pool:setSize', commands[-1])
        self.assertNotIn('--oauth-service-account-email', commands[-1])
        self.assertIn('nodeCount":0', commands[-1])
        self.assertIn('2026-12-19T02:00:00', commands[-1])
        self.assertNotIn('test-pool', str(commands))
        with self.assertRaises(ValueError):
            ops.resize(2)

    def test_mobile_probe(self):
        import dev_session as dev
        fetch = Mock(side_effect=[REJECTED, 200, 200, 200, 404, 404])
        dev.probe(fetch)
        self.assertEqual(fetch.call_count, 6)
        for results in [[200], [REJECTED, 500], [TimeoutError()]]:
            with self.assertRaises((RuntimeError, TimeoutError)):
                dev.probe(Mock(side_effect=results))

    def test_lock_checks_namespace_and_pool(self):
        import dev_session as dev
        initial = {'metadata': {'name': 'dev-session', 'namespace': 'vr-dev', 'resourceVersion': '31'},
                   'data': {'status': 'idle'}}
        pod = {'nodeSelector': {'cloud.google.com/gke-nodepool': 'dev-pool'}, 'volumes': []}
        spec = {'replicas': 0, 'template': {'spec': pod}}
        for change in ('busy', 'other', 'storage', 'node', 'ok'):
            record = copy.deepcopy(initial)
            workload = copy.deepcopy(spec)
            nodes = []
            if change == 'busy':
                record['data']['status'] = 'running'
            if change == 'other':
                workload['template']['spec']['nodeSelector'] = {}
            if change == 'storage':
                workload['template']['spec']['volumes'] = [{'persistentVolumeClaim': {}}]
            if change == 'node':
                nodes.append({'metadata': {'name': 'active'}})

            def fixture(*args, **kwargs):
                if args[1] == 'pods':
                    return b'{"items":[]}'
                if args[1] == 'nodes':
                    return json.dumps({'items': nodes})
                if args[0] == 'replace':
                    self.assertEqual(kwargs['data']['metadata'], initial['metadata'])
                    return json.dumps(kwargs['data'])
                return json.dumps({'spec': workload})

            with patch.object(dev, 'read_record', return_value=record), patch.object(dev, 'kube', side_effect=fixture):
                ops = dev.Operator()
                if change == 'ok':
                    ops.lock()
                    self.assertEqual(ops.record['data']['status'], 'running')
                else:
                    with self.assertRaises(RuntimeError):
                        ops.lock()

    def test_session_manifests(self):
        import dev_session as dev
        session, approval = dev.initial_records()['items']
        self.assertEqual(session['metadata'], {'namespace': 'vr-dev', 'name': 'dev-session'})
        self.assertEqual(session['data'], {'status': 'idle'})
        self.assertEqual(approval['metadata'], {'namespace': 'vr-test-gke', 'name': 'gke-promotion'})
        self.assertEqual(approval['data'], {})

    def test_no_stale_evidence(self):
        import dev_session as dev
        ops = dev.Operator()
        ops.record = {'data': {'verified': 'old'}}
        with patch.object(dev, 'replace_record') as replace:
            ops.finish(None)
            replace.assert_called_once_with(ops.record, {'status': 'idle'})

    def test_verify_rollout_identity(self):
        import dev_session as dev
        ops = dev.Operator()
        build = release()
        values = []
        for role, patch_data in cicd.image_patches(build).items():
            values.append({**patch_data, 'metadata': {'generation': 3},
                           'status': {'observedGeneration': 3, 'availableReplicas': 1, 'updatedReplicas': 1}})
        with patch.object(dev, 'kube', side_effect=[json.dumps(v) for v in values]):
            ops.verify_rollout(build)
        for field in ('generation', 'image'):
            changed = copy.deepcopy(values)
            if field == 'generation':
                changed[0]['metadata']['generation'] += 1
            else:
                changed[0]['spec']['template']['spec']['containers'][0]['image'] = 'other'
            with patch.object(dev, 'kube', side_effect=[json.dumps(v) for v in changed]):
                with self.assertRaises(RuntimeError):
                    ops.verify_rollout(build)

    def test_revoke_before_patch(self):
        backend = deploy.Backend()
        backend.expected_release = release()
        backend.promotion = Mock(return_value=None)
        backend.call = Mock()
        with self.assertRaisesRegex(ValueError, 'promotion_revoked'):
            backend.patch_images(release()['images'], release()['source_sha'])
        backend.call.assert_not_called()

    def test_fixed_queue_required(self):
        import dev_session as dev
        queue = {'state': 'RUNNING', 'httpTarget': {
            'httpMethod': 'POST', 'oauthToken': {'serviceAccountEmail': 'vr-dev-stop@igotticket-516502.iam.gserviceaccount.com'},
            'uriOverride': {'scheme': 'HTTPS', 'host': 'container.googleapis.com', 'port': '443',
                            'uriOverrideEnforceMode': 'ALWAYS', 'pathOverride': {'path':
                                '/v1/projects/igotticket-516502/locations/asia-northeast3-a/clusters/vr-test-gke/nodePools/dev-pool:setSize'}}}}
        self.assertTrue(dev.safe_queue(queue))
        for path, bad in [('state', 'PAUSED'), ('httpTarget.httpMethod', 'GET'), ('httpTarget', {}),
                          ('httpTarget.uriOverride.host', 'other'), ('httpTarget.uriOverride.scheme', 'HTTP'),
                          ('httpTarget.uriOverride.uriOverrideEnforceMode', 'IF_NOT_EXISTS'),
                          ('httpTarget.uriOverride.pathOverride.path', '/test-pool:setSize'),
                          ('httpTarget.oauthToken.serviceAccountEmail', 'other')]:
            altered = copy.deepcopy(queue)
            obj = altered
            *parts, key = path.split('.')
            for part in parts:
                obj = obj[part]
            obj[key] = bad
            self.assertFalse(dev.safe_queue(altered))
    def test_DEV_04_cancel_before_migration(self):
        from test_cicd import Backend, db_approval, db_release, datetime, timezone
        backend = Backend(approval=db_approval())
        backend.patch_images = Mock(side_effect=cicd.PromotionRevoked('promotion_revoked'))
        now = datetime(2026, 12, 7, 1, tzinfo=timezone.utc)
        self.assertEqual(cicd.deploy(db_release(), state(), now, 1, backend), 'PROMOTION_REQUIRED')
        self.assertEqual(backend.writes[-1], state())
        backend.patch_images.assert_called_once()

    def test_DEV_06_server_ca(self):
        import dev_session as dev
        with patch.object(ssl, 'create_default_context') as context, patch.object(
                dev.http.client, 'HTTPSConnection') as connect:
            dev.Operator('device', 'key', 'root.pem').fetch('/', True)
            context.assert_called_once_with(cafile='root.pem')
            connect.assert_called_once_with(dev.HOST, timeout=10, context=context.return_value)

    def test_DEV_06_edge_ready(self):
        import dev_session as dev
        with patch.object(dev.time, 'sleep'), patch.object(dev, 'probe') as check:
            check.side_effect = [ConnectionRefusedError(), TimeoutError(), None]
            dev.Operator().probe()
            self.assertEqual(check.call_count, 3)
            check.reset_mock()
            check.side_effect = RuntimeError('device_auth_required')
            with self.assertRaisesRegex(RuntimeError, 'device_auth_required'):
                dev.Operator().probe()
            check.assert_called_once()
            check.reset_mock()
            check.side_effect = ConnectionRefusedError()
            with self.assertRaises(ConnectionRefusedError):
                dev.Operator().probe()
            self.assertEqual(check.call_count, 12)


class AutomaticDev(unittest.TestCase):
    def test_DEV_07_auto_cleanup(self):
        import dev_session as dev
        ops = Mock()
        self.assertFalse(dev.run(ops, release(), NOW, automatic=True))
        self.assertEqual(ops.mock_calls, [
            call.lock(protect=release()), call.arm(NOW), call.resize(1), call.start(release()),
            call.probe(), call.verify_rollout(release()), call.stop(), call.resize(0),
            call.disarm(), call.finish(None)])

    def test_DEV_07_auto_failure(self):
        import dev_session as dev
        for stage in ('probe', 'verify_rollout', 'stop', 'resize', 'disarm', 'finish'):
            ops = Mock()
            getattr(ops, stage).side_effect = RuntimeError('fixture')
            with self.subTest(stage=stage), self.assertRaises(RuntimeError):
                dev.run(ops, release(), NOW, automatic=True)
            self.assertIn(call.resize(0), ops.mock_calls)
            ops.confirm.assert_not_called()
            self.assertNotIn(call.finish(release()), ops.mock_calls)
        record = {'data': {'status': 'idle', 'verified': json.dumps(release())}}
        with patch.object(dev, 'read_record', return_value=record), patch.object(dev, 'kube') as kube:
            with self.assertRaisesRegex(RuntimeError, 'awaiting_manual_approval'):
                dev.Operator().lock(protect=release())
            kube.assert_not_called()

    def test_DEV_07_auto_cli(self):
        import dev_session as dev
        args = ['dev', 'auto', '--cert', 'client', '--key', 'key', '--sha', release()['source_sha']]
        def select(event, output):
            output.write_text(json.dumps(release()))
            return True

        with patch.object(dev.sys, 'argv', args), patch.object(dev.sys.stdin, 'isatty', return_value=False), \
                patch.object(dev, 'WINDOWS', False), patch.object(dev, 'GCLOUD', ['gcloud']), \
                patch.dict(dev.os.environ, KUBECONFIG='fixture'), patch.object(dev.select_release, 'select', select), \
                patch.object(ssl, 'create_default_context'), patch.object(dev, 'command', return_value=b'{}'), \
                patch.object(dev, 'safe_queue', return_value=False) as queue, patch.object(dev, 'run') as run, \
                patch('builtins.print') as output:
            with self.assertRaisesRegex(RuntimeError, 'stop_queue_not_ready'):
                dev.main()
            queue.return_value = True
            args[-1] = '0' * 40
            with self.assertRaisesRegex(RuntimeError, 'unexpected_develop_sha'):
                dev.main()
            run.assert_not_called()
            args[-1] = release()['source_sha']
            dev.main()
            self.assertTrue(run.call_args.kwargs['automatic'])
            self.assertEqual(run.call_args.args[1], release())
            output.assert_called_with('AUTO_CHECK_PASSED')

    def test_DEV_07_manual_stays_interactive(self):
        import dev_session as dev
        for action in [['test', '--cert', 'client', '--key', 'key'], ['approve', '--sha', 'abc', '--run-id', '1']]:
            with patch.object(dev.sys, 'argv', ['dev', *action]), patch.object(dev.sys.stdin, 'isatty', return_value=False), \
                    patch.dict(dev.os.environ, KUBECONFIG='fixture'), patch.object(dev.select_release, 'select') as select:
                with self.assertRaisesRegex(RuntimeError, 'explicit_interactive_context_required'):
                    dev.main()
                select.assert_not_called()


class CrossPlatform(unittest.TestCase):
    def test_DEV_08_gcloud_command(self):
        import dev_session as dev
        with patch.object(dev, 'WINDOWS', False):
            self.assertEqual(dev.gcloud_command(), ['gcloud'])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'Google/Cloud SDK/google-cloud-sdk'
            python, entry = root / 'platform/bundledpython/python.exe', root / 'lib/gcloud.py'
            with patch.object(dev, 'WINDOWS', True), patch.dict(dev.os.environ, LOCALAPPDATA=directory), \
                    patch.object(dev.shutil, 'which', return_value=None) as which:
                self.assertEqual(dev.gcloud_command(), ['gcloud'])
                for path in (python, entry):
                    path.parent.mkdir(parents=True)
                    path.touch()
                self.assertEqual(dev.gcloud_command(), [str(python), str(entry)])
                which.return_value = str(root / 'bin/gcloud.cmd')
                dev.os.environ['LOCALAPPDATA'] = str(root / 'missing')
                self.assertEqual(dev.gcloud_command(), [str(python), str(entry)])

    def test_DEV_08_windows_sdk_required(self):
        import dev_session as dev
        args = ['dev', 'auto', '--cert', 'device.cer', '--sha', release()['source_sha']]

        def select(event, output):
            output.write_text(json.dumps(release()))
            return True

        with patch.object(dev.sys, 'argv', args), patch.object(dev, 'WINDOWS', True),                 patch.object(dev, 'GCLOUD', ['gcloud', '--quiet']), patch.dict(dev.os.environ, KUBECONFIG='fixture'),                 patch.object(dev.select_release, 'select', select), patch.object(ssl, 'create_default_context'),                 patch.object(dev, 'store_certificate', return_value='ab12', create=True),                 patch.object(dev, 'safe_queue', return_value=True), patch('builtins.print'),                 patch.object(dev, 'command', return_value=b'{}') as command, patch.object(dev, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'windows_cloud_sdk_required'):
                dev.main()
            command.assert_not_called()
            run.assert_not_called()

    def test_DEV_08_stop_body_preserved(self):
        import dev_session as dev
        native = dev.command
        echo = [dev.sys.executable, '-c', 'import json, sys; print(json.dumps(sys.argv[1:]))']
        received = []
        with patch.object(dev, 'GCLOUD', echo), patch.object(
                dev, 'command', side_effect=lambda argv: received.extend(json.loads(native(argv)))):
            dev.Operator().arm(NOW)
        self.assertIn('--body-content={"nodeCount":0}', received)

    def test_DEV_08_only_certificate_required(self):
        import dev_session as dev
        rest = [200, 200, 200, 404, 404]
        dev.probe(Mock(side_effect=[REJECTED, *rest]))
        for error in (tls_error('CERTIFICATE_VERIFY_FAILED', ssl.SSLCertVerificationError),
                      tls_error('UNEXPECTED_EOF_WHILE_READING', ssl.SSLEOFError),
                      tls_error('SSLV3_ALERT_HANDSHAKE_FAILURE'), ssl.SSLError('no reason')):
            fetch = Mock(side_effect=[error, *rest])
            with self.subTest(error=error), self.assertRaises(ssl.SSLError):
                dev.probe(fetch)
            fetch.assert_called_once_with('/', False)

    def test_DEV_08_patch_argument(self):
        import dev_session as dev
        with patch.object(dev, 'kube') as kube:
            dev.Operator().start(release())
        patches = [c for c in kube.call_args_list if c.args[0] == 'patch']
        self.assertEqual([c.args[1] for c in patches],
                         ['deployment/' + role for role in cicd.image_patches(release())])
        for item, expected in zip(patches, cicd.image_patches(release()).values()):
            self.assertEqual(item.args[2:4], ('--type=strategic', '--patch'))
            self.assertEqual(json.loads(item.args[4]), expected)
            self.assertEqual(item.kwargs, {})
        self.assertNotIn('/dev/stdin', str(kube.call_args_list))

    def test_DEV_08_windows_store_certificate(self):
        import dev_session as dev
        der = b'fixture certificate'
        with tempfile.TemporaryDirectory() as directory:
            binary, text = Path(directory) / 'device.cer', Path(directory) / 'device.pem'
            binary.write_bytes(der)
            text.write_text(ssl.DER_cert_to_PEM_cert(der))
            digest = dev.hashlib.sha1(der).hexdigest()
            with patch.object(dev, 'user_store_has', return_value=True) as store:
                for path in (binary, text):
                    self.assertEqual(dev.store_certificate(path), digest)
                    store.assert_called_with(digest)
                store.return_value = False
                with self.assertRaisesRegex(RuntimeError, 'device_certificate_not_in_store'):
                    dev.store_certificate(binary)

    def test_DEV_08_current_user_store_only(self):
        import dev_session as dev
        digest = 'ab' * 20
        for found, key, expected in [(9, 1, True), (9, 0, False), (None, 1, False)]:
            crypt = Mock()
            crypt.CertOpenStore.return_value = 7
            crypt.CertFindCertificateInStore.return_value = found
            crypt.CertGetCertificateContextProperty.return_value = 1
            crypt.CryptAcquireCertificatePrivateKey.return_value = key
            with self.subTest(found=found, key=key), \
                    patch.object(dev.ctypes, 'WinDLL', return_value=crypt, create=True):
                self.assertIs(dev.user_store_has(digest), expected)
            provider, _, _, flags, name = crypt.CertOpenStore.call_args.args
            self.assertEqual((provider, name), (10, 'MY'))
            self.assertEqual(flags & 0xFF0000, 0x10000)
            self.assertTrue(flags & 0x8000)
            crypt.CertCloseStore.assert_called_once_with(7, 0)
            if found:
                # 확인 창 없이 열고, 공개 키와 대조하고, 핸들은 인증서와 함께 해제한다.
                self.assertEqual(crypt.CryptAcquireCertificatePrivateKey.call_args.args[:2], (9, 0x10045))
                crypt.CertFreeCertificateContext.assert_called_once_with(9)
        crypt = Mock()
        crypt.CertOpenStore.return_value = None
        with patch.object(dev.ctypes, 'WinDLL', return_value=crypt, create=True):
            self.assertIs(dev.user_store_has(digest), False)

    def test_DEV_08_key_required_elsewhere(self):
        import dev_session as dev
        args = ['dev', 'auto', '--cert', 'device.cer', '--sha', release()['source_sha']]

        def select(event, output):
            output.write_text(json.dumps(release()))
            return True

        with patch.object(dev.sys, 'argv', args), patch.object(dev, 'WINDOWS', False), \
                patch.dict(dev.os.environ, KUBECONFIG='fixture'), patch.object(dev.select_release, 'select', select), \
                patch.object(ssl, 'create_default_context'), patch.object(dev, 'command') as command:
            with self.assertRaisesRegex(RuntimeError, 'device_key_required'):
                dev.main()
            command.assert_not_called()

    def test_DEV_08_windows_request(self):
        import dev_session as dev
        ops = dev.Operator('device.cer', None, 'root.pem', store='ab12')
        done = types.SimpleNamespace(returncode=0, stdout=b'404')
        with patch.object(dev.subprocess, 'run', return_value=done) as run, \
                patch.object(dev.socket, 'create_connection', create=True) as connection, \
                patch.dict(dev.os.environ, SystemRoot='C:/Windows'):
            self.assertEqual(ops.fetch('/actuator/health', True), 404)
            connection.assert_called_once_with((dev.HOST, 443), timeout=10)
            argv = run.call_args.args[0]
            self.assertEqual(argv[1], '-q')
            self.assertTrue(argv[0].endswith('curl.exe'))
            self.assertEqual(argv[argv.index('--cert') + 1], chr(92).join(('CurrentUser', 'MY', 'ab12')))
            self.assertEqual(argv[argv.index('--cacert') + 1], 'root.pem')
            self.assertEqual(argv[-1], 'https://igott-dev.duckdns.org/actuator/health')
            self.assertFalse({'-k', '--insecure', '-L', '--location'} & set(argv))
            self.assertIn('--ssl-no-revoke', argv)
            dev.Operator('device.cer', store='ab12').fetch('/', True)
            self.assertFalse({'--ssl-no-revoke', '--cacert'} & set(run.call_args.args[0]))
            for code, error in [(7, RuntimeError), (28, TimeoutError), (35, RuntimeError), (60, RuntimeError)]:
                done.returncode = code
                with self.subTest(code=code), self.assertRaises(error):
                    ops.fetch('/', True)
            run.reset_mock()
            with patch.object(ssl, 'create_default_context') as context, patch.object(
                    dev.http.client, 'HTTPSConnection') as connect:
                connect.return_value.request.side_effect = ssl.SSLError('client certificate required')
                with self.assertRaises(ssl.SSLError):
                    ops.fetch('/', False)
                context.return_value.load_cert_chain.assert_not_called()
            run.assert_not_called()

    def test_DEV_08_windows_retry_scope(self):
        import errno
        import socket
        import dev_session as dev
        cases = [(ConnectionRefusedError(), 12), (TimeoutError(), 12),
                 (OSError(errno.ENETUNREACH, 'fixture'), 1), (socket.gaierror('fixture'), 1)]
        for error, attempts in cases:
            ops = dev.Operator('device.cer', None, 'root.pem', store='ab12')
            with self.subTest(error=error), patch.object(dev.time, 'sleep'), \
                    patch.object(dev, 'probe', side_effect=lambda fetch: fetch('/', True)), \
                    patch.object(dev.socket, 'create_connection', side_effect=error) as connection, \
                    patch.object(dev.subprocess, 'run') as run, \
                    patch.dict(dev.os.environ, SystemRoot='C:/Windows'):
                with self.assertRaises(type(error)):
                    ops.probe()
                self.assertEqual(connection.call_count, attempts)
                run.assert_not_called()

    def test_DEV_08_windows_confirm(self):
        import dev_session as dev

        def answer(keys, seconds=5):
            pending = list(keys)
            console = Mock()
            console.kbhit.side_effect = lambda: bool(pending)
            console.getwch.side_effect = lambda: pending.pop(0)
            clock = iter(range(100))
            with patch.object(dev, 'WINDOWS', True), patch.dict(dev.sys.modules, msvcrt=console), \
                    patch.object(dev.time, 'monotonic', side_effect=lambda: next(clock)), \
                    patch.object(dev.time, 'sleep'):
                return dev.read_answer(seconds)

        self.assertEqual(answer('PASS\r', 20), 'PASS')
        self.assertEqual(answer('PASX\bS\r', 20), 'PASS')
        self.assertEqual(answer('\r'), '')
        self.assertEqual(answer('PAS'), '')
        with self.assertRaises(KeyboardInterrupt):
            answer('\x03')
        ops = dev.Operator()
        ops.deadline = datetime.now(timezone.utc) + timedelta(hours=1)
        with patch('builtins.print'), patch.object(dev, 'read_answer', side_effect=['PASS', '', 'pass']) as read:
            self.assertEqual([ops.confirm() for _ in range(3)], [True, False, False])
            self.assertLessEqual(read.call_args.args[0], 3300)
            ops.deadline = datetime.now(timezone.utc) + timedelta(minutes=4)
            self.assertFalse(ops.confirm())
            self.assertEqual(read.call_count, 3)


class LastCheck(unittest.TestCase):
    def finish(self, ops):
        """Run the real finish() against a fixture record and return the saved data."""
        import dev_session as dev
        record = {'metadata': {}, 'data': {'status': 'running'}}
        real = dev.Operator()
        real.record, real.check = record, ops.check
        with patch.object(dev, 'replace_record') as replace, patch.object(dev, 'datetime', wraps=datetime) as clock:
            clock.now.return_value = NOW + timedelta(minutes=5)
            real.finish(ops.finish.call_args.args[0])
        replace.assert_called_once()
        return replace.call_args.args[1]

    def test_DEV_09_result_after_cleanup(self):
        import dev_session as dev
        build = release()
        for automatic, confirmed, result in [(True, None, 'PASSED'), (False, True, 'PASSED'),
                                             (False, False, 'NOT_CONFIRMED')]:
            ops = Mock()
            ops.confirm.return_value = confirmed
            with self.subTest(result=result, automatic=automatic):
                dev.run(ops, build, NOW, automatic=automatic)
                data = self.finish(ops)
                check = json.loads(data['last_check'])
                self.assertEqual(data['status'], 'idle')
                self.assertEqual('verified' in data, confirmed is True)
                self.assertEqual(check['result'], result)
                self.assertEqual(check['mode'], 'auto' if automatic else 'test')
                self.assertEqual((check['source_sha'], check['run_id']), (build['source_sha'], build['run_id']))
                self.assertEqual(check['started_at'], NOW.isoformat())
                self.assertEqual(check['finished_at'], (NOW + timedelta(minutes=5)).isoformat())
                self.assertEqual(check['os'], dev.sys.platform)
                self.assertNotIn('error', check)

    def test_DEV_09_cleanup_failure_keeps_lock(self):
        import dev_session as dev
        for stage in ('stop', 'resize', 'disarm'):
            ops = Mock()
            # 노드는 기동 요청에 성공하고 축소 요청에만 실패하게 한다.
            getattr(ops, stage).side_effect = [None, RuntimeError('fixture')] if stage == 'resize' else RuntimeError('fixture')
            with self.subTest(stage=stage), self.assertRaises(RuntimeError):
                dev.run(ops, release(), NOW, automatic=True)
            self.assertEqual(ops.resize.call_args, call(0))
            ops.finish.assert_not_called()

    def test_DEV_09_failure_code_is_safe(self):
        import dev_session as dev
        secret = 'https://user:token@example.test/ failed'
        for stage, error, code in [('start', RuntimeError('operator_command_failed'), 'operator_command_failed'),
                                   ('probe', RuntimeError('dev_smoke_failed'), 'dev_smoke_failed'),
                                   ('probe', RuntimeError(secret), 'RuntimeError'),
                                   ('probe', RuntimeError('fixture_private_token'), 'RuntimeError'),
                                   ('probe', tls_error(secret), 'SSLError'),
                                   ('verify_rollout', KeyboardInterrupt(), 'KeyboardInterrupt')]:
            ops = Mock()
            getattr(ops, stage).side_effect = error
            with self.subTest(stage=stage, code=code):
                with self.assertRaises(type(error)):
                    dev.run(ops, release(), NOW, automatic=True)
                data = self.finish(ops)
                check = json.loads(data['last_check'])
                self.assertEqual((check['result'], check['stage'], check['error']), ('FAILED', stage, code))
                self.assertNotIn('verified', data)
                self.assertNotIn('token', data['last_check'])

    def test_DEV_09_never_approves(self):
        import dev_session as dev
        build = release()
        check = json.dumps({'result': 'PASSED', 'source_sha': build['source_sha'], 'run_id': build['run_id']})
        args = ['dev', 'approve', '--sha', build['source_sha'], '--run-id', build['run_id']]

        def select(event, output):
            output.write_text(json.dumps(build))
            return True

        with patch.object(dev.sys, 'argv', args), patch.object(dev.sys.stdin, 'isatty', return_value=True), \
                patch.dict(dev.os.environ, KUBECONFIG='fixture'), patch.object(dev.select_release, 'select', select), \
                patch.object(dev, 'read_record', return_value={'data': {'status': 'idle', 'last_check': check}}), \
                patch.object(dev, 'replace_record') as replace:
            with self.assertRaises(KeyError):
                dev.main()
            replace.assert_not_called()

    def test_DEV_09_status_is_read_only(self):
        import dev_session as dev
        check = {'result': 'PASSED', 'mode': 'auto'}
        for data, expected in [
                ({'status': 'idle', 'last_check': json.dumps(check), 'verified': json.dumps(release())},
                 {'status': 'idle', 'last_check': check, 'manually_verified': True}),
                ({'status': 'running', 'task': 'stop-fixture'},
                 {'status': 'running', 'last_check': None, 'manually_verified': False})]:
            with self.subTest(status=data['status']), patch.object(dev.sys, 'argv', ['dev', 'status']), \
                    patch.object(dev.sys.stdin, 'isatty', return_value=False), \
                    patch.dict(dev.os.environ, KUBECONFIG='fixture'), \
                    patch.object(dev.select_release, 'select') as select, \
                    patch.object(dev, 'command', return_value=json.dumps({'data': data})) as command, \
                    patch('builtins.print') as output:
                dev.main()
                select.assert_not_called()
                command.assert_called_once()
                self.assertIn('get', command.call_args.args[0])
                self.assertEqual(json.loads(output.call_args.args[0]), expected)
        with patch.object(dev.sys, 'argv', ['dev', 'status']), patch.dict(dev.os.environ, KUBECONFIG=''), \
                patch.object(dev, 'command') as command:
            with self.assertRaisesRegex(RuntimeError, 'explicit_interactive_context_required'):
                dev.main()
            command.assert_not_called()
