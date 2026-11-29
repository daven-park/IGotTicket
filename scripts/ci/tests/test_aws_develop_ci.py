"""AWS-CI-01..05: deployment boundaries, failure handling and workflow ordering."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import yaml

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('develop_deploy', ROOT / 'scripts/aws/deploy-from-ci.py')
DEPLOY = importlib.util.module_from_spec(SPEC)
with patch.object(sys, 'path', [str(ROOT / 'scripts/aws'), *sys.path]):
    SPEC.loader.exec_module(DEPLOY)


class DevelopPipelineTests(unittest.TestCase):
    def env(self):
        return {'CLOUD_PLATFORM': 'aws', 'GITHUB_REF': 'refs/heads/develop',
                'GITHUB_SHA': 'a' * 40, 'DEVELOP_HEAD_SHA': 'a' * 40,
                'GITHUB_EVENT_NAME': 'push', 'GITHUB_REPOSITORY': 'daven-park/virtual_room_test',
                'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1',
                'AWS_DEVELOP_DEPLOY_ENABLED': 'true', 'AWS_REGION': 'ap-northeast-2',
                'AWS_DEPLOY_ROLE_ARN': 'arn:aws:iam::762108242355:role/ticketing-aws-develop-deploy',
                'AWS_VITE_API_BASE_URL': 'https://igott.duckdns.org'}

    def images(self):
        return {s: DEPLOY.REGISTRY + s + '@sha256:' + c * 64
                for s, c in [('backend', 'b'), ('frontend', 'c')]}

    def success(self):
        return {'status': 'PASS', 'source': 'a' * 40, 'images': self.images(),
                'data_containers_preserved': True, 'baseline_reset_to_false': True,
                'migration_version': '4', 'development_seed_skipped': True,
                'business_rows_after': 34, 'target': 'live', 'mode': 'replace',
                'public_health_verified': True}

    def test_AWS_CI_03_context_rejects_wrong_branch_stale_source_and_unreviewed_targets(self):
        self.assertEqual(DEPLOY.context(self.env())['source'], 'a' * 40)
        for key, value in [('GITHUB_REF', 'refs/heads/main'), ('DEVELOP_HEAD_SHA', 'b' * 40),
                           ('AWS_DEVELOP_DEPLOY_ENABLED', 'false'), ('CLOUD_PLATFORM', 'gcp'),
                           ('AWS_REGION', 'us-east-1'), ('AWS_VITE_API_BASE_URL', 'http://igott.duckdns.org'),
                           ('AWS_DEPLOY_ROLE_ARN', 'arn:aws:iam::762108242355:role/another-role'),
                           ('GITHUB_RUN_ID', '123\nmalicious'), ('GITHUB_SHA', 'not-a-sha')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                DEPLOY.context(dict(self.env(), **{key: value}))

    def test_AWS_CI_04_remote_payload_disallows_baseline_and_pins_helper(self):
        script = DEPLOY.remote_script(DEPLOY.context(self.env()), self.images(), b'# reviewed helper\n')
        compile(script, '<remote>', 'exec')
        self.assertIn('sha256', script)
        self.assertIn('--apply', script)
        self.assertNotIn('docker compose down', script)
        self.assertNotIn('print(result.stdout)', script)
        bad = dict(self.images(), backend='evil/image:latest')
        with self.assertRaises(ValueError):
            DEPLOY.remote_script(DEPLOY.context(self.env()), bad, b'helper')

    def test_AWS_CI_04_response_requires_expected_source_images_and_preservation(self):
        good = self.success()
        result = DEPLOY.safe_result(good, DEPLOY.context(self.env()), self.images())
        self.assertEqual(result['status'], 'PASS')
        for key, value in [('source', 'b' * 40), ('images', {}), ('status', 'FAIL'),
                           ('data_containers_preserved', False), ('baseline_reset_to_false', False)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                DEPLOY.safe_result(dict(good, **{key: value}), DEPLOY.context(self.env()), self.images())
        self.assertNotIn('secret', json.dumps(DEPLOY.safe_result(dict(good, secret='canary'), DEPLOY.context(self.env()), self.images())))

    def test_AWS_CI_04_controller_only_accepts_successful_ssm_and_digest_publication(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = self.env() | {'AWS_IMAGE_RECEIPTS': directory.name}
        for service, image in self.images().items():
            (Path(directory.name) / f'{service}.json').write_text(json.dumps({
                'target': 'live', 'source': env['GITHUB_SHA'],
                'tag': f"aws-{env['GITHUB_SHA']}-123-1", 'image': image,
            }))
        head = patch.object(DEPLOY, 'latest_head', create=True, return_value=env['GITHUB_SHA'])
        head.start()
        self.addCleanup(head.stop)

        def cloud(service, operation, **kwargs):
            if service == 'sts':
                return {'Account': '762108242355',
                        'Arn': 'arn:aws:sts::762108242355:assumed-role/ticketing-aws-develop-deploy/GitHubActions'}
            if service == 'ecr':
                s = kwargs['repository-name'].split('/')[-1]
                return {'imageDetails': [{'registryId': '762108242355', 'repositoryName': kwargs['repository-name'],
                                          'imageTags': [kwargs['image-ids'][0]['imageTag']],
                                          'imageDigest': self.images()[s].split('@')[1]}]}
            if operation == 'send-command':
                self.assertEqual(kwargs['instance-ids'], DEPLOY.INSTANCE)
                self.assertEqual(kwargs['document-name'], 'AWS-RunShellScript')
                return {'Command': {'CommandId': '01234567-abcd-4abc-8abc-0123456789ab'}}
            return {'Status': 'Success', 'ResponseCode': 0,
                    'StandardOutputContent': json.dumps(self.success()), 'StandardErrorContent': 'private-canary'}
        with patch.object(DEPLOY, 'aws', side_effect=cloud), patch.object(DEPLOY.time, 'sleep'):
            result = DEPLOY.deploy(env)
        self.assertEqual(result['status'], 'PASS')
        with patch.object(DEPLOY, 'aws', return_value={'imageDetails': [{'imageDigest': 'latest'}]}):
            with self.assertRaises(ValueError):
                DEPLOY.deploy(env)
        def failed(service, operation, **kwargs):
            if operation == 'get-command-invocation':
                return {'Status': 'Failed', 'ResponseCode': 1, 'StandardOutputContent': 'private-canary'}
            return cloud(service, operation, **kwargs)
        with patch.object(DEPLOY, 'aws', side_effect=failed), patch.object(DEPLOY.time, 'sleep'), self.assertRaises(RuntimeError):
            DEPLOY.deploy(env)

    def test_AWS_CI_03_invalid_context_cannot_call_aws(self):
        with patch.object(DEPLOY, 'aws') as cloud, self.assertRaises(ValueError):
            DEPLOY.deploy(dict(self.env(), DEVELOP_HEAD_SHA='b' * 40))
        cloud.assert_not_called()

    def test_AWS_CI_04_aws_errors_do_not_expose_command_output(self):
        import subprocess
        with patch.object(DEPLOY.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', 'private-canary')):
            with self.assertRaisesRegex(RuntimeError, '^AWS_SEND_COMMAND_FAILED$'):
                DEPLOY.aws('ssm', 'send-command')
        with patch.object(DEPLOY.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', '(InvocationDoesNotExist)')):
            self.assertEqual(DEPLOY.aws('ssm', 'get-command-invocation'), {'Status': 'Pending'})

    def test_AWS_CI_01_workflow_gates_images_and_serializes_develop_deploy(self):
        doc = yaml.safe_load((ROOT / '.github/workflows/aws-images.yml').read_text())
        trigger = doc.get('on', doc.get(True))
        self.assertEqual(trigger['push']['branches'], ['develop'])
        self.assertEqual(set(doc['jobs']['images']['needs']), {'tests', 'safety'})
        job = doc['jobs']['deploy']
        self.assertIn('images', job['needs'])
        self.assertIn("refs/heads/develop", job['if'])
        self.assertIn("AWS_DEVELOP_DEPLOY_ENABLED == 'true'", job['if'])
        self.assertEqual(job['concurrency']['group'], 'aws-develop-ec2')
        self.assertFalse(job['concurrency']['cancel-in-progress'])
        self.assertIn('AWS_DEPLOY_ROLE_ARN', json.dumps(job))
        for name in ['pr-ci', 'repository-checks']:
            reused = yaml.safe_load((ROOT / f'.github/workflows/{name}.yml').read_text())
            self.assertIn('workflow_call', reused.get('on', reused.get(True)))


if __name__ == '__main__':
    unittest.main()
