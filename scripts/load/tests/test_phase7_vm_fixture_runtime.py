"""Run on the existing load VM. Docker is mocked; command child probes are local only."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('vm_fixture_runtime_test', Path(__file__).parents[1] / 'phase7-vm-fixture-runtime.py')
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


class DockerFake:
    def __init__(self, runtime):
        self.runtime = runtime
        self.calls = []
        self.cid = '2' * 64
        self.image_id = 'sha256:' + '1' * 64
        self.created = False
        self.owner = runtime.owner
        self.create_timeout = False

    def __call__(self, args, env=None, **kwargs):
        self.calls.append((list(args), env))
        if args[1:3] == ['image', 'inspect']:
            return json.dumps(self.image_id).encode()
        if args[1] == 'create':
            self.created = True
            self.name = args[args.index('--name') + 1]
            if self.create_timeout:
                raise p.FixtureFailure('command_timeout')
            return (self.cid + '\n').encode()
        if args[1:3] == ['container', 'inspect']:
            return json.dumps(dict(id=self.cid, name='/' + self.name,
                                  owner=self.owner, image=self.image_id)).encode()
        if args[1] in {'start', 'rm'}:
            return self.cid.encode()
        raise AssertionError('unexpected_mock_command')


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='phase7-runtime-test-')
        self.base = Path(self.temp.name)
        self.work = self.base / 'work'
        self.repo = self.base / 'repo'
        self.work.mkdir(mode=0o700)
        self.repo.mkdir()
        self.runtime = p.Runtime(self.work, self.repo)
        self.fake = DockerFake(self.runtime)
        self.runtime.command = self.fake

    def tearDown(self):
        self.temp.cleanup()

    def create(self, **kwargs):
        return self.runtime.start_container(self.runtime.prefix + '-sql', self.fake.image_id,
                                            args=['--network=host'], **kwargs)

    def test_exact_owned_id_cleanup_and_anonymous_volumes_only(self):
        cid = self.create()
        self.assertEqual(cid, self.fake.cid)
        result = self.runtime.cleanup()
        self.assertTrue(result['passed'])
        removes = [args for args, _ in self.fake.calls if args[1] == 'rm']
        self.assertEqual(removes, [['docker', 'rm', '--force', '--volumes', cid]])
        self.assertEqual(result['images_removed'], 0)
        self.assertEqual(result['existing_volumes_removed'], 0)

    def test_cleanup_rejects_changed_owner_without_removal(self):
        self.create()
        self.fake.owner = 'unowned'
        result = self.runtime.cleanup()
        self.assertFalse(result['passed'])
        self.assertFalse(any(args[1] == 'rm' for args, _ in self.fake.calls))

    def test_cleanup_recovers_timeout_created_owned_id(self):
        self.fake.create_timeout = True
        with self.assertRaisesRegex(p.FixtureFailure, 'fixture_command_timeout'):
            self.create()
        result = self.runtime.cleanup()
        self.assertTrue(result['passed'])
        self.assertEqual(result['containers_removed'], 1)
        self.assertEqual(result['unresolved_pending_creates'], 0)

    def test_unknown_id_and_foreign_name_are_rejected(self):
        with self.assertRaisesRegex(p.FixtureFailure, 'fixture_container_unknown'):
            self.runtime.remove_container('f' * 64)
        with self.assertRaisesRegex(p.FixtureFailure, 'fixture_container_name'):
            self.runtime.start_container('existing-container', self.fake.image_id)
        self.assertEqual(self.fake.calls, [])

    def test_named_volume_host_volume_and_privileged_options_rejected(self):
        for args in (['--volume', 'existing:/data'], ['--volume', '/host:/data'],
                     ['--privileged'], ['--volumes-from', 'existing'], ['--rm'],
                     ['--name', 'existing'], ['--network=bridge']):
            with self.subTest(option=args[0]):
                with self.assertRaises(p.FixtureFailure):
                    self.runtime.start_container(self.runtime.prefix + '-sql', self.fake.image_id, args=args)
        self.assertEqual(self.fake.calls, [])

    def test_mutable_image_tag_rejected(self):
        with self.assertRaisesRegex(p.FixtureFailure, 'fixture_image_contract'):
            self.runtime.start_container(self.runtime.prefix + '-sql', 'postgres:16')
        self.assertEqual(self.fake.calls, [])

    def test_env_values_stay_out_of_argv(self):
        secret = 'PRIVATE_ENV_CANARY'
        env = dict(DB_PASSWORD=secret)
        self.runtime.start_container(self.runtime.prefix + '-sql', self.fake.image_id,
                                     args=['--network=host', '--env', 'DB_PASSWORD'], env=env)
        self.assertNotIn(secret, json.dumps([a for a, _ in self.fake.calls]))
        create = next((a, e) for a, e in self.fake.calls if a[1] == 'create')
        self.assertEqual(create[1], env)

    def test_env_assignment_and_missing_env_rejected_before_create(self):
        for name in ('DB_PASSWORD=PRIVATE_CANARY', 'DB_PASSWORD'):
            with self.assertRaises(p.FixtureFailure):
                self.runtime.start_container(self.runtime.prefix + '-sql', self.fake.image_id,
                                             args=['--env', name], env={})
        self.assertEqual(self.fake.calls, [])

    def test_only_owned_or_reviewed_readonly_config_bind_is_allowed(self):
        outside = self.base / 'outside'
        outside.write_text('PRIVATE_CANARY')
        args = ['--mount', 'type=bind,source=' + str(outside) + ',target=/config,readonly']
        with self.assertRaises(p.FixtureFailure):
            self.runtime.start_container(self.runtime.prefix + '-sql', self.fake.image_id, args=args)
        owned = self.work / 'config'
        owned.write_text('fixture')
        args[1] = 'type=bind,source=' + str(owned) + ',target=/config,readonly'
        self.runtime.start_container(self.runtime.prefix + '-sql', self.fake.image_id, args=args)
        self.assertTrue(self.fake.created)

    def test_probe_entrypoint_only_and_app_default_entrypoint_preserved(self):
        with self.assertRaises(p.FixtureFailure):
            self.runtime.start_container(self.runtime.prefix + '-app', self.fake.image_id,
                                         args=['--entrypoint=/bin/sh'])
        self.runtime.start_container(self.runtime.prefix + '-probe', self.fake.image_id,
                                     args=['--network=none', '--entrypoint=/bin/sh'],
                                     container_command=['-c', 'sleep 300'])
        create = next(a for a, _ in self.fake.calls if a[1] == 'create')
        self.assertEqual(create[-2:], ['-c', 'sleep 300'])

    def test_workdir_symlink_or_public_mode_is_rejected(self):
        link = self.base / 'link'
        link.symlink_to(self.work)
        with self.assertRaises(p.FixtureFailure):
            p.Runtime(link, self.repo)
        self.work.chmod(0o755)
        with self.assertRaises(p.FixtureFailure):
            p.Runtime(self.work, self.repo)

    def test_safe_error_summary_has_no_args_or_raw_output(self):
        result = p.FixtureFailure('command_exit', returncode=7, stdout_bytes=12, stderr_bytes=34).summary()
        self.assertEqual(result['code'], 'fixture_command_exit')
        self.assertFalse(result['raw_output_stored'])
        self.assertNotIn('args', result)
        self.assertNotIn('stdout', result)


class ContractTests(unittest.TestCase):
    FILES = (
        'deploy/helm/virtual-room/files/phase7-request-profile.json',
        'deploy/helm/virtual-room/files/phase7-tools.lock.json',
        'deploy/helm/virtual-room/files/phase7-collector.yaml',
        'deploy/helm/virtual-room/files/phase7-agent.properties',
        'docs/evidence/phase7-single-pod/bounded-image-validation-20261024/backend-summary.json',
    )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='phase7-contract-test-')
        self.repo = Path(self.temp.name)
        source = Path(__file__).resolve().parents[3]
        for name in self.FILES:
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)

    def tearDown(self):
        self.temp.cleanup()

    def test_reviewed_config_pins_match_actual_contract(self):
        with patch.object(p, 'command') as command:
            contract = p.load_contract(self.repo)
        self.assertEqual(contract.collector_config_sha256, p.COLLECTOR_CONFIG_SHA)
        self.assertEqual(contract.agent_config_sha256, p.AGENT_CONFIG_SHA)
        command.assert_not_called()
        counter_path = Path(__file__).parents[1] / 'phase7-collector-counters.py'
        spec = importlib.util.spec_from_file_location('fixture_counter_contract_test', counter_path)
        counter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(counter)
        self.assertEqual(p.COLLECTOR_CONFIG_SHA, counter.CONFIG_SHA)

    def test_changed_collector_config_rejected_before_any_command(self):
        target = self.repo / self.FILES[2]
        target.write_bytes(target.read_bytes() + b'\n# changed fixture\n')
        with patch.object(p, 'command') as command:
            with self.assertRaisesRegex(p.FixtureFailure, '^fixture_collector_config$'):
                p.load_contract(self.repo)
        command.assert_not_called()

    def test_changed_agent_config_rejected_before_any_command(self):
        target = self.repo / self.FILES[3]
        target.write_bytes(target.read_bytes() + b'\n# changed fixture\n')
        with patch.object(p, 'command') as command:
            with self.assertRaisesRegex(p.FixtureFailure, '^fixture_agent_config$'):
                p.load_contract(self.repo)
        command.assert_not_called()


class CommandTests(unittest.TestCase):
    def test_stdout_bytes_and_stderr_discard(self):
        result = p.command([sys.executable, '-c', 'import sys;sys.stdout.write("fixture");sys.stderr.write("PRIVATE_CANARY")'])
        self.assertEqual(result, b'fixture')

    def test_failure_and_timeout_do_not_expose_stderr(self):
        for code in ('import sys;sys.stderr.write("PRIVATE_CANARY");sys.exit(3)',
                     'import time;time.sleep(2)'):
            with self.assertRaises(p.FixtureFailure) as error:
                p.command([sys.executable, '-c', code], timeout=.1)
            self.assertNotIn('PRIVATE_CANARY', str(error.exception))
            self.assertNotIn('PRIVATE_CANARY', json.dumps(error.exception.summary()))

    def test_stdout_budget_is_enforced_without_raw_exception(self):
        with self.assertRaisesRegex(p.FixtureFailure, 'fixture_command_output_limit') as error:
            p.command([sys.executable, '-c', 'print("PRIVATE_CANARY"*10000)'], output_limit=64)
        self.assertNotIn('PRIVATE_CANARY', json.dumps(error.exception.summary()))

    def test_invalid_command_shape_rejected(self):
        for value in ('echo fixture', [], ['echo', '\0']):
            with self.assertRaises(p.FixtureFailure):
                p.command(value)


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.profile = dict(diagnostic_image='registry/repo:tag@sha256:' + '1' * 64,
                            image_source_revision='f' * 40,
                            backend_app_jar_sha256='a' * 64, java_agent_sha256='b' * 64,
                            numeric=dict(entrypoint_sha256='c' * 64))
        self.proof = dict(jre_file_sha256={p.JRE_FILES[0]: 'd' * 64, p.JRE_FILES[1]: 'e' * 64},
                          java_runtime_version='21.0.12.1+1-LTS')
        self.contract = types.SimpleNamespace(repo=Path(__file__).resolve().parents[3],
                        image=self.profile['diagnostic_image'], profile=self.profile, proof=self.proof)
        self.metadata = dict(id='sha256:' + '9' * 64, os='linux', architecture='amd64',
                        digests=['registry/repo@sha256:' + '1' * 64], entrypoint=[p.ENTRYPOINT],
                        **{'org.opencontainers.image.revision': 'f' * 40,
                           'io.virtual-room.phase7.app-sha256': 'a' * 64,
                           'io.virtual-room.phase7.agent-sha256': 'b' * 64,
                           'io.virtual-room.phase7.entrypoint-sha256': 'c' * 64})
        self.calls = []
        self.removed = []
        self.artifact_bad = False
        self.cleanup_bad = False
        def run(args):
            self.calls.append(args)
            if args[1:3] == ['image', 'inspect']:
                return json.dumps(self.metadata).encode()
            if 'sha256sum' in args:
                values = {'/app/app.jar': 'a' * 64, '/opt/phase7/opentelemetry-javaagent.jar': 'b' * 64,
                          p.ENTRYPOINT: 'c' * 64, **self.proof['jre_file_sha256']}
                if self.artifact_bad:
                    values['/app/app.jar'] = '0' * 64
                return ('\n'.join(value + '  ' + path for path, value in values.items()) + '\n').encode()
            if 'cat' in args:
                return b'JAVA_VERSION="21.0.12.1"\nJAVA_RUNTIME_VERSION="21.0.12.1+1-LTS"\nIMPLEMENTOR="Eclipse Adoptium"\nOS_ARCH="x86_64"\nOS_NAME="Linux"\nUNSELECTED="PRIVATE_CANARY"\n'
            return b'java.base@21.0.12.1\njdk.jfr@21.0.12.1\n'
        def remove(cid):
            self.removed.append(cid)
            if self.cleanup_bad:
                raise p.FixtureFailure('container_ownership')
        self.runtime = types.SimpleNamespace(prefix='phase7-local-1234abcd', command=run,
                        start_container=lambda *a, **k: '2' * 64, remove_container=remove)

    def test_fixed_published_digest_artifacts_and_jre_pass(self):
        result = p.verify_cached_image(self.runtime, self.contract)
        self.assertTrue(result['passed'])
        self.assertTrue(result['jfr_module_present'])
        self.assertEqual(self.removed, ['2' * 64])
        self.assertNotIn('PRIVATE_CANARY', json.dumps(result))
        inspection = self.calls[0]
        self.assertIn('--format', inspection)
        self.assertNotIn('.Config.Env', inspection[inspection.index('--format') + 1])
        modules = next(args for args in self.calls if '--list-modules' in args)
        self.assertEqual(modules[4:10], ['-u', 'JAVA_TOOL_OPTIONS', '-u', 'JDK_JAVA_OPTIONS', '-u', '_JAVA_OPTIONS'])

    def test_wrong_digest_or_label_rejected_before_probe(self):
        for field, value in [('digests', []), ('io.virtual-room.phase7.app-sha256', '0' * 64)]:
            previous = self.metadata[field]
            self.metadata[field] = value
            with self.assertRaisesRegex(p.FixtureFailure, 'fixture_image_contract'):
                p.verify_cached_image(self.runtime, self.contract)
            self.metadata[field] = previous
        self.assertEqual(self.removed, [])

    def test_wrong_embedded_artifact_still_removes_owned_probe(self):
        self.artifact_bad = True
        with self.assertRaisesRegex(p.FixtureFailure, 'fixture_artifact_checksum'):
            p.verify_cached_image(self.runtime, self.contract)
        self.assertEqual(self.removed, ['2' * 64])

    def test_cleanup_failure_does_not_replace_first_artifact_failure(self):
        self.artifact_bad = self.cleanup_bad = True
        with self.assertRaises(p.FixtureFailure) as caught:
            p.verify_cached_image(self.runtime, self.contract)
        self.assertEqual(caught.exception.code, 'fixture_artifact_checksum')
        self.assertEqual(caught.exception.summary()['cleanup_failure']['code'], 'fixture_container_ownership')


class CollectorTests(unittest.TestCase):
    def test_known_binary_checksum_and_version_without_automatic_download(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'otelcol-contrib-0.159.0'
            binary.write_text('fixture')
            binary.chmod(0o700)
            contract = types.SimpleNamespace(lock=dict(collector=dict(linux_amd64_archive_sha256='a' * 64)), collector_config_sha256='b' * 64)
            with patch.object(p, 'sha_file', return_value=p.COLLECTOR_SHA), patch.object(p, 'command', return_value=b'otelcol-contrib version 0.159.0\n'):
                result = p.verify_collector(binary, contract)
            self.assertEqual(result.path, binary)
            self.assertFalse(result.summary['archive_reverified'])
            self.assertFalse(result.summary['downloaded'])

    def test_wrong_or_missing_collector_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'otelcol-contrib'
            contract = types.SimpleNamespace(lock={})
            with self.assertRaisesRegex(p.FixtureFailure, 'fixture_collector_missing'):
                p.verify_collector(binary, contract)
            binary.write_text('fixture')
            binary.chmod(0o700)
            with self.assertRaisesRegex(p.FixtureFailure, 'fixture_collector_checksum'):
                p.verify_collector(binary, contract)

    def test_duplicate_cache_candidates_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ('otelcol-contrib', 'otelcol-contrib-0.159.0'):
                (Path(directory) / name).write_text('fixture')
            with self.assertRaisesRegex(p.FixtureFailure, 'fixture_collector_missing'):
                p.discover_collector(directory, types.SimpleNamespace())


if __name__ == '__main__':
    unittest.main()
