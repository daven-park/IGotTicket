"""EC2-SPLIT-01 admission, publication provenance and host safety regressions."""
import contextlib
import fcntl
import http.client
import json
from pathlib import Path
import socket
import ssl
import tempfile
import unittest
from unittest import mock
import urllib.request

import yaml

import test_aws_develop_ci as develop_tests
from test_aws_develop_ci import DEPLOY, ROOT
import test_aws_ec2_release as release_tests
from test_aws_ec2_release import MODULE as RELEASE
from test_cloud_transition import CONFIG


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.live = develop_tests.DevelopPipelineTests()
        self.env = self.live.env() | {
            'GITHUB_EVENT_NAME': 'push', 'GITHUB_REPOSITORY': 'daven-park/virtual_room_test',
        }
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.receipts = Path(directory.name)
        self.env['AWS_IMAGE_RECEIPTS'] = str(self.receipts)

    def sample_policy(self):
        return {
            'instance': 'i-0123456789abcdef0',
            'origin': 'https://test.example.net',
            'address': '8.8.4.4',
            'host_role': 'ticketing-test-host',
            'image_role': 'arn:aws:iam::762108242355:role/ticketing-test-build',
            'deploy_role': 'arn:aws:iam::762108242355:role/ticketing-test-deploy',
            'repository': 'ticketing-aws-baseline/',
        }

    def test_EC2_SPLIT_01A_workflow_boundaries(self):
        doc = yaml.safe_load((ROOT / '.github/workflows/aws-images.yml').read_text())
        self.assertEqual(doc.get('on', doc.get(True))['push']['branches'], ['develop'])
        jobs = doc['jobs']
        self.assertEqual(set(jobs['production-plan']['needs']), {'tests', 'safety'})
        self.assertIn("refs/heads/main", jobs['production-plan']['if'])
        self.assertNotIn('id-token', json.dumps(jobs['production-plan']))
        self.assertNotIn('aws-actions/', json.dumps(jobs['production-plan']))
        self.assertNotIn('id-token', json.dumps(jobs['build-only']))
        self.assertIn("refs/heads/develop", jobs['images']['steps'][0].get('if', jobs['images']['if']))
        self.assertIn('AWS_EC2_TARGET', jobs['observability']['if'])
        self.assertNotIn('AWS_TEST', json.dumps(jobs['observability']))

    def test_EC2_SPLIT_01A_live_test_and_production_context(self):
        self.assertEqual(DEPLOY.context(self.env)['source'], self.env['GITHUB_SHA'])
        for scope in (
            {'GITHUB_EVENT_NAME': 'pull_request_target'},
            {'GITHUB_EVENT_NAME': 'workflow_dispatch'},
            {'GITHUB_REF': 'refs/pull/1/merge'},
            {'AWS_EC2_TARGET': 'tests'},
            {'AWS_EC2_TARGET': 'test'},
        ):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                DEPLOY.context(self.env | scope)
        with mock.patch.dict(DEPLOY.POLICY.PROFILES, test=self.sample_policy()):
            args = self.env | {'AWS_EC2_TARGET': 'test'}
            self.assertEqual(DEPLOY.context(args)['profile'], self.sample_policy())
            manual = {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'AWS_DEPLOY_REQUESTED': 'true',
                      'AWS_PUBLISH_REQUESTED': 'true', 'AWS_FIRST_INSTALL': 'true'}
            self.assertEqual(DEPLOY.context(args | manual)['mode'], 'first-install')
            for denied in (self.env | manual, args | {'AWS_FIRST_INSTALL': 'true'}):
                with self.assertRaises(ValueError):
                    DEPLOY.context(denied)
            with mock.patch.dict(DEPLOY.POLICY.PROFILES, test=self.sample_policy() | {'origin': DEPLOY.ORIGIN}):
                with self.assertRaises(ValueError):
                    DEPLOY.context(args)
        main = self.env | {'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
                           'EXPECTED_MAIN_SHA': 'a' * 40, 'MAIN_HEAD_SHA': 'a' * 40}
        plan = DEPLOY.production_plan(main)
        self.assertEqual(plan['source'], 'a' * 40)
        self.assertIs(plan['apply_enabled'], False)
        for change in ({'MAIN_HEAD_SHA': 'b' * 40}, {'EXPECTED_MAIN_SHA': ''},
                       {'GITHUB_REF': 'refs/heads/develop'}, {'GITHUB_EVENT_NAME': 'push'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                DEPLOY.production_plan(main | change)

    def test_EC2_SPLIT_01A_publication_context(self):
        env = self.env | {
            'PUBLISH': 'true', 'SERVICE': 'backend', 'ECR_REPOSITORY': 'ticketing-aws-baseline/backend',
            'AWS_IMAGE_ROLE_ARN': 'arn:aws:iam::762108242355:role/ticketing-aws-baseline-github-build',
        }
        self.assertEqual(CONFIG.configuration(env)['repository'], 'ticketing-aws-baseline/backend')
        for fields in ({'GITHUB_REF': 'refs/heads/main'}, {'GITHUB_EVENT_NAME': 'pull_request_target'},
                       {'AWS_IMAGE_ROLE_ARN': DEPLOY.ROLE}, {'ECR_REPOSITORY': 'other/backend'},
                       {'AWS_VITE_API_BASE_URL': 'https://test.example.net'}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                CONFIG.configuration(env | fields)
        with mock.patch.dict(DEPLOY.POLICY.PROFILES, test=self.sample_policy()):
            result = CONFIG.configuration(env | {'AWS_EC2_TARGET': 'test'})
            self.assertEqual(result['frontend_api_base_url'], self.sample_policy()['origin'])
            self.assertEqual(result['image_role'], self.sample_policy()['image_role'])

    def write_receipts(self, tag=None):
        for service, image in self.live.images().items():
            receipt = {
                'target': self.env.get('AWS_EC2_TARGET', 'live'),
                'source': self.env['GITHUB_SHA'],
                'tag': tag or 'aws-' + self.env['GITHUB_SHA'] + '-123-1',
                'image': image,
            }
            (self.receipts / f'{service}.json').write_text(json.dumps(receipt))

    def cloud(self, service, operation, **kwargs):
        if service == 'sts':
            role = (self.sample_policy()['deploy_role'] if self.env.get('AWS_EC2_TARGET') == 'test'
                    else DEPLOY.ROLE)
            return {'Account': '762108242355', 'Arn': 'arn:aws:sts::762108242355:assumed-role/'
                    + role.split('/')[-1] + '/GitHubActions'}
        if service == 'ecr':
            self.assertEqual(kwargs['registry-id'], '762108242355')
            name = kwargs['repository-name'].split('/')[-1]
            return {'imageDetails': [{'registryId': '762108242355', 'repositoryName': kwargs['repository-name'],
                                      'imageTags': [kwargs['image-ids'][0]['imageTag']],
                                      'imageDigest': self.live.images()[name].split('@')[1]}]}
        if operation == 'send-command':
            return {'Command': {'CommandId': '01234567-abcd-4abc-8abc-0123456789ab'}}
        return {'Status': 'Success', 'ResponseCode': 0,
                'StandardOutputContent': json.dumps(self.live.success() | {'target': self.env.get('AWS_EC2_TARGET', 'live'),
                                                    'mode': 'replace', 'public_health_verified': True})}

    def controller(self, cloud=None, latest=None):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        aws = stack.enter_context(mock.patch.object(DEPLOY, 'aws', side_effect=cloud or self.cloud))
        head = stack.enter_context(mock.patch.object(DEPLOY, 'latest_head', create=True,
                                                    return_value=latest or self.env['GITHUB_SHA']))
        stack.enter_context(mock.patch.object(DEPLOY.time, 'sleep'))
        return aws, head

    def test_EC2_SPLIT_01B_controller_uses_only_verified_publication_and_target(self):
        self.env['AWS_EC2_TARGET'] = 'test'
        self.write_receipts()
        aws, head = self.controller()
        with mock.patch.dict(DEPLOY.POLICY.PROFILES, test=self.sample_policy()):
            result = DEPLOY.deploy(self.env)
        self.assertEqual(result['target'], 'test')
        self.assertEqual(result['images'], self.live.images())
        self.assertEqual(head.call_count, 1)
        writes = [call.kwargs for call in aws.call_args_list if call.args[0] == 'ssm']
        self.assertEqual(writes[0]['instance-ids'], self.sample_policy()['instance'])
        self.assertEqual(writes[1]['instance-id'], self.sample_policy()['instance'])

    def test_EC2_SPLIT_01B_rejects_digest_role_or_stale_before_ssm(self):
        for failure in ('attempt', 'digest', 'role', 'stale'):
            with self.subTest(failure=failure):
                self.write_receipts('aws-' + 'a' * 40 + '-123-5' if failure == 'attempt' else None)

                def cloud(service, operation, **kwargs):
                    if service == 'sts' and failure == 'role':
                        return {'Account': '762108242355', 'Arn': 'arn:aws:sts::762108242355:assumed-role/another/GitHubActions'}
                    if service == 'ecr' and failure == 'digest':
                        return {'imageDetails': [{'registryId': '762108242355', 'repositoryName': kwargs['repository-name'],
                                                  'imageTags': [kwargs['image-ids'][0]['imageTag']],
                                                  'imageDigest': 'sha256:' + 'e' * 64}]}
                    if service == 'ssm':
                        self.fail('unverified deployment reached SSM')
                    return self.cloud(service, operation, **kwargs)

                aws, _ = self.controller(cloud, 'b' * 40 if failure == 'stale' else None)
                with self.assertRaises(ValueError):
                    DEPLOY.deploy(self.env)
                self.assertFalse(any(call.args[0] == 'ssm' for call in aws.call_args_list))

    def test_EC2_SPLIT_01C_remote_profile_and_public_health(self):
        profile = self.sample_policy()
        manifest = {'target': 'test', 'frontend_origin': profile['origin'], 'api_origin': profile['origin']}
        with mock.patch.dict(RELEASE.POLICY.PROFILES, test=profile), \
             mock.patch.object(RELEASE, 'metadata_instance', return_value=profile['instance']) as identity, \
             mock.patch.object(RELEASE.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', (profile['address'], 443))]):
            self.assertEqual(RELEASE.remote_profile(manifest), profile)
            with self.assertRaises(RuntimeError):
                RELEASE.remote_profile(manifest | {'api_origin': DEPLOY.ORIGIN})
            identity.return_value = DEPLOY.INSTANCE
            with self.assertRaises(RuntimeError):
                RELEASE.remote_profile(manifest)
        handler = RELEASE.NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, '', {}, 'https://other.example.net'))
        with mock.patch.object(RELEASE, 'public_status', side_effect=[200, 302]):
            with mock.patch.object(RELEASE, 'validate_dns'):
                with self.assertRaisesRegex(RuntimeError, 'public_application_health_failed'):
                    RELEASE.public_health(profile['origin'])

    def test_EC2_SPLIT_01C_public_health_rechecks_dns_and_pins_tls_endpoint(self):
        profile = self.sample_policy()
        with mock.patch.object(RELEASE, 'validate_dns', side_effect=RuntimeError('https_dns_not_current_app')), \
             mock.patch.object(RELEASE, 'public_status', return_value=200) as status:
            with self.assertRaisesRegex(RuntimeError, 'https_dns_not_current_app'):
                RELEASE.public_health(profile['origin'])
            status.assert_not_called()
        with mock.patch.object(socket, 'create_connection') as connect, \
             mock.patch.object(ssl, 'create_default_context') as context, \
             mock.patch.object(http.client, 'HTTPSConnection') as https, \
             mock.patch.object(urllib.request, 'build_opener', side_effect=AssertionError('unpinned transport')):
            raw = connect.return_value.__enter__.return_value
            tls = context.return_value
            https.return_value.getresponse.return_value.__enter__.return_value.status = 200
            self.assertEqual(RELEASE.public_status(profile['origin'], '/health', profile['address']), 200)
            self.assertEqual(connect.call_args.args[0], (profile['address'], 443))
            tls.wrap_socket.assert_called_once_with(raw, server_hostname='test.example.net')
            https.return_value.request.assert_called_once_with('GET', '/health')

    def release_fixture(self, mode):
        case = release_tests.Ec2ReleaseTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.config = case.app / 'compose.test.yml'
        case.config.write_text('{}')
        profile = self.sample_policy()
        case.value.update(target='test', mode=mode, baseline_existing_empty_schema=False,
                          frontend_origin=profile['origin'], api_origin=profile['origin'])
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(mock.patch.object(RELEASE, 'remote_profile', create=True, return_value=profile))
        self.stack.enter_context(mock.patch.object(RELEASE, 'public_health', create=True))
        self.stack.enter_context(mock.patch.object(RELEASE, 'validate_dns'))
        return case

    def test_EC2_SPLIT_01C_remote_checks_serialize_and_recover(self):
        case = self.release_fixture('replace')
        case.value['previous_ids'] = {s: 'old-' + s for s in RELEASE.SERVICES}
        with open(case.app / '.aws-release.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                case.execute(apply=True)
        self.assertEqual(case.calls, [])
        case.value['previous_ids']['frontend'] = 'drift'
        with self.assertRaisesRegex(RuntimeError, 'deployment_changed_since_review'):
            case.execute(apply=True)
        self.assertEqual(case.calls, [])
        case.value['previous_ids']['frontend'] = 'old-frontend'
        with mock.patch.object(RELEASE, 'public_health', create=True,
                               side_effect=[None, RuntimeError('public_application_health_failed'), None]):
            with self.assertRaisesRegex(RuntimeError, 'public_application_health_failed'):
                case.execute(apply=True)
        self.assertIn('rollback_failed', [stage for _, stage in case.calls])
        self.assertFalse(case.deployed)

    def first_install_fixture(self):
        case = self.release_fixture('first-install')
        case.value.pop('previous_images')
        original_sql, original_run, original_inspect = case.sql, case.fake_run, case.inspect
        case.public_tables = '0'
        case.present = b''
        self.stack.enter_context(mock.patch.object(RELEASE, 'public_status', return_value=503))

        def sql(query):
            if 'pg_catalog.pg_class' in query:
                return case.public_tables
            if "version IN ('1','2')" in query:
                return '2'
            if "version='2'" in query and 'success' in query:
                return '1'
            return original_sql(query)

        def run(command, stage, **kwargs):
            original_run(command, stage, **kwargs)
            if command[:3] == ['docker', 'ps', '-a']:
                return case.present
            return b''

        def inspect(name):
            return original_inspect(name) | {'State': {'Running': True}}

        case.sql, case.fake_run, case.inspect = sql, run, inspect
        return case

    def test_EC2_SPLIT_01D_first_install_accepts_only_clean_test_bootstrap(self):
        case = self.first_install_fixture()
        for present, tables, reason in (
            (b'ticketing-frontend\n', '0', 'first_install_app_already_present'),
            (b'', '1', 'first_install_schema_not_empty'),
        ):
            case.present, case.public_tables = present, tables
            with self.assertRaisesRegex(RuntimeError, reason):
                case.execute(apply=True)
            self.assertFalse((case.app / 'releases').exists())
        case.present, case.public_tables = b'', '0'
        case.execute(apply=True)
        result = json.loads((next((case.app / 'releases').iterdir()) / 'result.json').read_text())
        self.assertIs(result['development_seed_skipped'], False)
        self.assertIs(result['data_containers_preserved'], True)
        stages = [stage for _, stage in case.calls]
        self.assertLess(stages.index('database_backup_invalid'), stages.index('application_start_failed'))
        self.assertFalse(any('down' in command for command, _ in case.calls))

    def test_EC2_SPLIT_01D_first_install_cleanup_and_safe_result(self):
        case = self.first_install_fixture()
        case.fail_start = True
        with self.assertRaisesRegex(RuntimeError, 'application_start_failed'):
            case.execute(apply=True)
        cleanup = [command for command, stage in case.calls if stage == 'first_install_cleanup_failed']
        self.assertEqual(len(cleanup), 1)
        self.assertEqual(cleanup[0][-5:], ['rm', '-s', '-f', 'backend', 'frontend'])
        cfg = DEPLOY.context(self.env)
        row = self.live.success() | {'target': 'live', 'mode': 'replace', 'public_health_verified': True,
                                     'raw': 'private-canary'}
        self.assertNotIn('raw', DEPLOY.safe_result(row, cfg, self.live.images()))
        with self.assertRaises(ValueError):
            DEPLOY.safe_result(row | {'public_health_verified': False}, cfg, self.live.images())
