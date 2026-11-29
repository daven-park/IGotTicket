import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml


ROOT = Path(__file__).resolve().parents[3]
INFRA = ROOT / 'infra/aws/envs/ec2-test'
FILES = INFRA / 'files'
TEST_PROFILE = {'origin': 'https://isolated.example.com', 'address': '8.8.8.8'}


def load(name, path):
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


class TestEc2TestHost(unittest.TestCase):
    def test_EC2_SPLIT_02A_state_and_identity(self):
        versions = (INFRA / 'versions.tf').read_text()
        iam = (INFRA / 'iam.tf').read_text()
        host = (INFRA / 'host.tf').read_text()
        network = (INFRA / 'network.tf').read_text()
        self.assertIn('virtual-room/aws-ec2-test/terraform.tfstate', versions)
        self.assertIn('use_lockfile = true', versions)
        self.assertIn('allowed_account_ids', versions)
        self.assertIn('ssm:GetParameter', iam)
        self.assertNotIn('ssm:GetParametersByPath', iam)
        self.assertNotIn('ecr:PutImage', iam)
        self.assertIn('AmazonSSMManagedInstanceCore', iam)
        self.assertNotRegex(host, r'(?m)^\s*key_name\s*=')
        self.assertNotRegex(network, r'(?m)^\s*ingress\s*(=|\{)')
        policy = load('test_profile_policy', ROOT / 'scripts/aws/ec2_release_policy.py')
        self.assertIsNone(policy.PROFILES['test'])

    def test_EC2_SPLIT_02B_compose_and_https(self):
        compose = yaml.safe_load((FILES / 'compose.test.yml').read_text())['services']
        self.assertEqual(set(compose), {'postgres', 'redis', 'backend', 'frontend'})
        for service in ('postgres', 'redis'):
            self.assertEqual(compose[service]['container_name'], 'ticketing-' + service)
            self.assertFalse(compose[service].get('ports'))
            self.assertIn('healthcheck', compose[service])
        self.assertEqual(compose['backend']['ports'], ['127.0.0.1:8080:8080'])
        self.assertEqual(compose['frontend']['ports'], ['127.0.0.1:5173:80'])
        self.assertEqual(compose['backend']['environment']['SPRING_FLYWAY_BASELINE_ON_MIGRATE'], 'false')
        edge = yaml.safe_load((FILES / 'compose.edge.yml').read_text())
        self.assertEqual(edge['services']['edge']['ports'], ['443:443'])
        self.assertEqual(edge['networks']['app']['name'], 'virtual_room_default')
        config = (FILES / 'Caddyfile').read_text()
        for directive in ('tls ', 'flush_interval -1', 'respond 404', 'ticketing-backend:8080', 'ticketing-frontend:80'):
            self.assertIn(directive, config)

    def test_EC2_SPLIT_02B_secret_validation_and_mount_guard(self):
        bootstrap = load('test_ec2_bootstrap', FILES / 'test-host.py')
        params = {key: 'a' * 48 + str(index) for index, key in enumerate(bootstrap.SECRET_KEYS)}
        self.assertEqual(bootstrap.validate_runtime(params), params)
        for invalid in ({**params, 'JWT_SECRET': 'short'}, {**params, 'JWT_SECRET': 'a'*48+'\n'},
                        dict.fromkeys(params, 'a' * 48), {**params, 'SOURCE': 'live'}):
            with self.assertRaises(ValueError):
                bootstrap.validate_runtime(invalid)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(RuntimeError):
                bootstrap.require_mount(Path(td))

    def load_runner(self):
        return load('ec2_split_phase7_runner', ROOT / 'scripts/load/run-phase7-queue.py')

    def test_EC2_SPLIT_02C_preflight_rejects_other_target_or_unhealthy_edge(self):
        runner = self.load_runner()
        with patch.object(runner, 'ec2_profile', return_value=TEST_PROFILE), \
                patch.object(runner.socket, 'getaddrinfo', return_value=[(0, 0, 0, '', ('8.8.8.8', 443))]), \
                patch.object(runner, 'ec2_https_status', side_effect=[200, 200, 302]) as status:
            with self.assertRaises(ValueError):
                runner.preflight_ec2('https://igott.duckdns.org')
            status.assert_not_called()
            self.assertEqual(runner.preflight_ec2(TEST_PROFILE['origin']), TEST_PROFILE)
            with self.assertRaises(ValueError):
                runner.preflight_ec2(TEST_PROFILE['origin'])
            self.assertEqual(status.call_count, 3)
        with patch.object(runner, 'ec2_profile', return_value=TEST_PROFILE), \
                patch.object(runner.socket, 'getaddrinfo', return_value=[(0, 0, 0, '', ('1.1.1.1', 443))]), \
                patch.object(runner, 'ec2_https_status') as status:
            with self.assertRaises(ValueError):
                runner.preflight_ec2(TEST_PROFILE['origin'])
            status.assert_not_called()

    def test_EC2_SPLIT_02C_transport_binds_tls_connection(self):
        runner = self.load_runner()
        transport = runner.Transport(TEST_PROFILE['origin'], address=TEST_PROFILE['address'])
        transport.local.trace = {}
        connection_type = transport.tracer.connection(runner.http.client.HTTPSConnection)
        conn = connection_type('isolated.example.com', timeout=2)
        with patch.object(runner.socket, 'create_connection') as dial, \
                patch.object(conn._context, 'wrap_socket') as tls:
            conn.connect()
            self.assertEqual(dial.call_args.args[0], ('8.8.8.8', 443))
            self.assertEqual(tls.call_args.kwargs['server_hostname'], 'isolated.example.com')
            self.assertTrue(conn._context.check_hostname)

    def test_EC2_SPLIT_02C_manifest_fails_closed(self):
        runner = self.load_runner()
        manifest = dict(base_url=TEST_PROFILE['origin'], environment='ec2-test', vus=5, concert_id=1,
                        run_id='test-run', approval_reference='test-review', revision='a'*40,
                        image='sha256:'+'1'*64, pod_resources='2cpu/4GiB', db_spec='postgres',
                        redis_spec='redis', admission_policy={'admit-rate-per-second': 5},
                        generator_location='separate-validation-host', account_run_id='fixture-run',
                        backend_replicas=1, hpa_enabled=False, max_runtime_seconds=660,
                        cost_ceiling=1, cost_currency='USD')
        with self.assertRaises(ValueError):
            runner.validate_manifest(manifest, False)
        runner.validate_manifest(manifest, False, ec2=True)
        for overrides in ({'vus': 10}, {'environment': 'gke-dev'}, {'approval_reference': ''}):
            with self.assertRaises(ValueError):
                runner.validate_manifest({**manifest, **overrides}, False, ec2=True)
