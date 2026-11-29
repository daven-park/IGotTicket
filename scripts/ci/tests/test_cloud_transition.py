import importlib.util
from pathlib import Path
import unittest
import os
import subprocess
import sys
import tempfile
import yaml
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('aws_image_config', ROOT / 'scripts/aws/image-config.py')
CONFIG = importlib.util.module_from_spec(SPEC)
with patch.object(sys, 'path', [str(ROOT / 'scripts/aws'), *sys.path]):
    SPEC.loader.exec_module(CONFIG)


class CloudTransitionTests(unittest.TestCase):
    def environment(self):
        return {'CLOUD_PLATFORM': 'aws', 'PUBLISH': 'false', 'GITHUB_SHA': 'a' * 40,
                'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1', 'SERVICE': 'backend',
                'AWS_REGION': 'ap-northeast-2', 'ECR_REPOSITORY': 'ticketing-aws-baseline/backend'}

    def test_every_legacy_gcp_job_requires_platform_and_explicit_legacy_switch(self):
        guard = "vars.CLOUD_PLATFORM == 'gcp' && vars.LEGACY_GCP_EXECUTION_ENABLED == 'true'"
        for name in ('build-images', 'deploy-dev-vm', 'deploy-production-vm', 'phase7-diagnostic-image', 'phase7-guard-image'):
            document = yaml.safe_load((ROOT / f'.github/workflows/{name}.yml').read_text())
            self.assertTrue(document['jobs'])
            for job in document['jobs'].values():
                condition = job['if']
                self.assertTrue(condition.startswith('${{ ' + guard))
                self.assertTrue(condition.endswith(' }}'))
                remaining = condition[len('${{ ' + guard):-3]
                if remaining:
                    self.assertTrue(remaining.startswith(' && (') and remaining.endswith(')'))
                    depth = 0
                    for index, character in enumerate(remaining[4:]):
                        depth += (character == '(') - (character == ')')
                        self.assertGreaterEqual(depth, 0)
                        if depth == 0:
                            self.assertEqual(index, len(remaining[4:]) - 1)

    def test_aws_images_are_manual_and_publication_is_off_by_default(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/aws-images.yml').read_text())
        events = workflow.get('on', workflow.get(True))
        self.assertEqual(set(events), {'workflow_dispatch', 'push'})
        self.assertEqual(events['push']['branches'], ['develop'])
        self.assertIs(events['workflow_dispatch']['inputs']['publish']['default'], False)
        for step in workflow['jobs']['images']['steps']:
            if 'aws-actions/' in step.get('uses', ''):
                self.assertEqual(step.get('if'), "${{ steps.metadata.outputs.publish == 'true' }}")

    def test_build_only_needs_no_cloud_role_and_tags_are_unique_by_run(self):
        env = self.environment()
        first = CONFIG.configuration(env)
        env['GITHUB_RUN_ATTEMPT'] = '2'
        self.assertNotEqual(first['tag'], CONFIG.configuration(env)['tag'])
        self.assertNotIn('latest', first['tag'])
        self.assertEqual(first['aws_account_id'], '')

    def test_publication_rejects_feature_branch_and_missing_role_before_authentication(self):
        env = self.environment() | {'PUBLISH': 'true', 'GITHUB_REF': 'refs/heads/feature/test',
                                    'GITHUB_EVENT_NAME': 'workflow_dispatch',
                                    'GITHUB_REPOSITORY': 'daven-park/virtual_room_test'}
        with self.assertRaisesRegex(ValueError, 'PUBLICATION_REQUIRES_INTEGRATION_BRANCH'):
            CONFIG.configuration(env)
        env['GITHUB_REF'] = 'refs/heads/develop'
        with self.assertRaisesRegex(ValueError, 'AWS_OIDC_IMAGE_ROLE_REQUIRED'):
            CONFIG.configuration(env)

    def test_no_gcp_fallback_for_unknown_provider_or_region(self):
        for key, value in [('CLOUD_PLATFORM', 'gcp'), ('CLOUD_PLATFORM', ''), ('AWS_REGION', 'us-east-1')]:
            with self.assertRaises(ValueError):
                CONFIG.configuration(self.environment() | {key: value})

    def test_api_url_cannot_embed_credentials_or_query_tokens(self):
        for api in ('https://user@example.test', 'https://example.test?token=canary', 'https://example.test/#fragment', 'https://example.test:invalid', 'file:///tmp/test', '/api\nvalue'):
            with self.assertRaises(ValueError):
                CONFIG.configuration(self.environment() | {'AWS_VITE_API_BASE_URL': api})

    def test_metadata_rejects_multiline_repository_and_unknown_service(self):
        for key, value in [('ECR_REPOSITORY', 'backend\nextra=value'), ('SERVICE', 'unknown'), ('GITHUB_RUN_ID', '1\n2')]:
            with self.assertRaises(ValueError):
                CONFIG.configuration(self.environment() | {key: value})

    def test_publication_requires_explicit_api_and_accepts_reviewed_oidc_role(self):
        env = self.environment() | {'PUBLISH': 'true', 'GITHUB_REF': 'refs/heads/develop',
                                    'GITHUB_EVENT_NAME': 'workflow_dispatch',
                                    'GITHUB_REPOSITORY': 'daven-park/virtual_room_test',
                                    'AWS_IMAGE_ROLE_ARN': 'arn:aws:iam::762108242355:role/ticketing-aws-baseline-github-build'}
        with self.assertRaisesRegex(ValueError, 'EXPLICIT_FRONTEND_API_ORIGIN_REQUIRED'):
            CONFIG.configuration(env)
        result = CONFIG.configuration(env | {'AWS_VITE_API_BASE_URL': 'https://igott.duckdns.org'})
        self.assertEqual(result['aws_account_id'], '762108242355')
        self.assertEqual(result['frontend_api_base_url'], 'https://igott.duckdns.org')

    def test_retired_setup_scripts_stop_before_any_external_cloud_command(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / 'called'
            for tool in ('gcloud', 'gh'):
                stub = Path(directory) / tool
                stub.write_text(f'#!/bin/sh\ntouch "{marker}"\nexit 99\n')
                stub.chmod(0o700)
            env = {'PATH': directory + os.pathsep + os.defpath, 'CLOUD_PLATFORM': 'aws',
                   'LEGACY_GCP_EXECUTION_ENABLED': 'false'}
            for script in ('setup-gcp-mvp-ci.sh', 'set-github-actions-vars.sh'):
                result = subprocess.run(['bash', str(ROOT / 'scripts/ci' / script), '--help'],
                                        env=env, capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(marker.exists())
