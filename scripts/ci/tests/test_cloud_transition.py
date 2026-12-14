import importlib.util
from pathlib import Path
import unittest
import os
import subprocess
import tempfile
import yaml

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('aws_image_config', ROOT / 'scripts/aws/image-config.py')
CONFIG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CONFIG)


def read_workflow(name):
    workflow = yaml.safe_load((ROOT / f'.github/workflows/{name}.yml').read_text())
    return workflow, workflow.get('on', workflow.get(True))


class GameGateDiagnosticsTests(unittest.TestCase):
    def test_game_gate_prints_the_build_log_when_the_jar_fails(self):
        workflow, _ = read_workflow('gke-app-verification')
        step = next(s for s in workflow['jobs']['game-http']['steps']
                    if s.get('name', '').startswith('Check standalone game'))
        script = step['run'].split("<<'PY'\n", 1)[1].rsplit('PY', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            gradlew = Path(tmp, 'backend/gradlew')
            gradlew.parent.mkdir(parents=True)
            gradlew.write_text("echo 'error: sample compile failure' >&2\nexit 1\n")
            result = subprocess.run(['python3', '-B', '-c', script], cwd=tmp,
                                    capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('error: sample compile failure', result.stdout)

    def test_game_gate_keeps_the_last_error_after_many_warnings(self):
        workflow, _ = read_workflow('gke-app-verification')
        step = next(s for s in workflow['jobs']['game-http']['steps']
                    if s.get('name', '').startswith('Check standalone game'))
        script = step['run'].split("<<'PY'\n", 1)[1].rsplit('PY', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            gradlew = Path(tmp, 'backend/gradlew')
            gradlew.parent.mkdir(parents=True)
            gradlew.write_text("for i in $(seq 100); do echo \"warning $i\" >&2; done\n"
                               "echo 'error: final failure'\nexit 1\n")
            result = subprocess.run(['python3', '-B', '-c', script], cwd=tmp,
                                    capture_output=True, text=True, timeout=60)
        self.assertIn('error: final failure', result.stdout)


class GradleCacheTests(unittest.TestCase):
    WRITE_ON = "${{ github.ref != 'refs/heads/main' && github.ref != 'refs/heads/develop' }}"

    def test_gradle_jobs_restore_and_save_the_dependency_cache_on_develop(self):
        # Maven Central answers 429 to uncached runners (develop run 49248738951).
        for name, jobs in (('pr-ci', ['backend']), ('gke-app-verification', ['game-http', 'catalog'])):
            workflow, _ = read_workflow(name)
            for job in jobs:
                steps = workflow['jobs'][job]['steps']
                gradle = [s for s in steps if str(s.get('uses', '')).startswith('gradle/actions/setup-gradle@')]
                self.assertEqual(len(gradle), 1, (name, job))
                self.assertEqual(gradle[0].get('with', {}).get('cache-read-only'), self.WRITE_ON, (name, job))
                runs = [i for i, s in enumerate(steps) if 'gradlew' in str(s.get('run', ''))]
                self.assertLess(steps.index(gradle[0]), min(runs), (name, job))


class GradleMirrorTests(unittest.TestCase):
    MIRROR = 'https://maven-central.storage-download.googleapis.com/maven2/'

    def test_gradle_builds_resolve_from_the_maven_central_mirror_first(self):
        # Docker builds cannot reuse the runner cache, so they must not depend on Maven Central rate limits.
        for module in ('backend', 'practice-game', 'backend/external-concert-catalog'):
            build = (ROOT / module / 'build.gradle').read_text()
            settings = (ROOT / module / 'settings.gradle').read_text()
            repos = build.split('repositories', 1)[1]
            self.assertLess(repos.index(self.MIRROR), repos.index('mavenCentral()'), module)
            plugins = settings.split('pluginManagement', 1)[1]
            self.assertLess(plugins.index(self.MIRROR), plugins.index('gradlePluginPortal()'), module)


class WorkflowRoutingTests(unittest.TestCase):
    def assert_pr_paths(self, events, branches, paths):
        trigger = events['pull_request']
        self.assertEqual(trigger['branches'], branches)
        self.assertEqual(set(trigger.get('paths', [])), set(paths))
        self.assertNotIn('paths-ignore', trigger)

    def test_pr_workflows_cover_only_their_inputs(self):
        _, events = read_workflow('repository-checks')
        self.assertEqual(events['pull_request'], {'branches': ['develop', 'main']})

        _, events = read_workflow('pr-ci')
        self.assert_pr_paths(events, ['develop', 'main'], [
            'backend/**', 'frontend/**', 'practice-game/**', '.github/workflows/pr-ci.yml',
            'scripts/ci/coverage-gate.py', 'scripts/ci/run-frontend-tests.py',
            'scripts/ci/run-ux-e2e.py', 'scripts/ci/test-evidence.py',
            'scripts/ci/requirements-coverage.txt', 'scripts/test/**',
        ])

        with self.subTest(workflow='gke-app-verification'):
            _, events = read_workflow('gke-app-verification')
            self.assert_pr_paths(events, ['develop'], [
                'practice-game/**', 'backend/external-concert-catalog/**',
                '.github/workflows/gke-app-verification.yml', '.dockerignore',
                'backend/gradlew', 'backend/gradle/**',
                'backend/src/main/java/com/ticketing/game/**',
                'backend/src/main/java/com/ticketing/catalog/**',
                'backend/src/main/java/com/ticketing/backend/domain/practice/**',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/collector/PerformancePeriod.java',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/collector/ScrapedConcert.java',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/controller/ExternalConcertController.java',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/dto/ExternalConcertResponse.java',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/entity/ConcertSource.java',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/entity/ExternalConcert.java',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/repository/ExternalConcertRepository.java',
                'backend/src/main/java/com/ticketing/backend/domain/aggregator/service/ExternalConcertQueryService.java',
                'backend/src/main/java/com/ticketing/backend/global/response/ApiResponse.java',
                'backend/src/main/java/com/ticketing/backend/global/response/PageResponse.java',
                'backend/src/main/java/com/ticketing/backend/global/exception/UnauthorizedException.java',
                'backend/src/main/resources/db/migration/**',
            ])

        with self.subTest(workflow='gke-pipeline-checks'):
            _, events = read_workflow('gke-pipeline-checks')
            self.assert_pr_paths(events, ['develop', 'main'], [
                'deploy/**', 'scripts/gke/**', 'scripts/rollout/**', 'infra/**', '.github/**',
            ])

    def test_pr_workflows_cancel_superseded_runs_per_pull_request(self):
        for name in ('pr-ci', 'repository-checks', 'gke-pipeline-checks',
                     'gke-app-verification', 'aws-checks'):
            with self.subTest(workflow=name):
                workflow, events = read_workflow(name)
                self.assertIn('workflow_call', events)
                self.assertEqual(workflow.get('concurrency'), {
                    'group': name + "-${{ github.event_name == 'pull_request' && github.event.pull_request.number || github.run_id }}",
                    'cancel-in-progress': "${{ github.event_name == 'pull_request' }}",
                })

    def test_aws_checks_run_only_on_aws_paths(self):
        self.assertTrue((ROOT / '.github/workflows/aws-checks.yml').is_file())
        workflow, events = read_workflow('aws-checks')
        self.assertEqual(set(events), {'pull_request', 'workflow_dispatch', 'workflow_call'})
        self.assert_pr_paths(events, ['develop', 'main'], [
            'scripts/aws/**', 'infra/aws/**', 'observability/aws/**', '.github/workflows/aws-*.yml',
            'scripts/edge/caddy.py', 'scripts/edge/Caddyfile.template', 'scripts/edge/route.template',
            'deploy/aws-demo/**', 'deploy/helm/virtual-room-aws/**',
            'deploy/controllers/aws-load-balancer-lock.json',
            'deploy/controllers/aws-load-balancer-values.yaml',
            'infra/ansible/aws-runner.yml', 'infra/ansible/inventory.example.yml',
            'scripts/ci/run-safe-unit-tests.py', 'scripts/ci/tests/test_aws_demo.py',
            'scripts/ci/tests/test_aws_preflight.py', 'scripts/ci/tests/test_aws_validation.py',
            'scripts/ci/tests/test_aws_secret_sync.py', 'scripts/load/tests/test_aws_helm.py',
            'scripts/load/tests/test_aws_controller.py',
            'backend/src/main/resources/db/migration/V1__initial_schema.sql',
            'backend/src/main/resources/db/migration/V3__reconcile_concert_seat_inventory.sql',
            'backend/src/main/resources/db/migration/V4__allow_rebooking_cancelled_seats.sql',
        ])
        self.assertEqual(set(workflow['jobs']), {'aws-demo-operations', 'aws-candidate'})
        repository, _ = read_workflow('repository-checks')
        self.assertTrue({'documents', 'secrets'} <= repository['jobs'].keys())
        self.assertFalse(workflow['jobs'].keys() & repository['jobs'].keys())

    def test_image_workflows_keep_aws_checks_through_repository_checks(self):
        repository, events = read_workflow('repository-checks')
        self.assertIn('workflow_call', events)
        self.assertIn('workflow_dispatch', events)
        self.assertEqual(repository['jobs'].get('aws-checks'), {
            'uses': './.github/workflows/aws-checks.yml',
            'if': "${{ github.event_name != 'pull_request' }}",
        })
        for name, gate, publish in [('gke-develop', 'repository-checks', 'publish'),
                                    ('aws-images', 'safety', 'images')]:
            with self.subTest(workflow=name):
                workflow, _ = read_workflow(name)
                self.assertEqual(workflow['jobs'][gate]['uses'], './.github/workflows/repository-checks.yml')
                self.assertIn(gate, workflow['jobs'][publish]['needs'])

    def test_gke_develop_skips_documentation_only_pushes(self):
        _, events = read_workflow('gke-develop')
        self.assertEqual(events, {'push': {
            'branches': ['develop'],
            'paths-ignore': ['docs/**', '*.md', '.github/ISSUE_TEMPLATE/**'],
        }})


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
                self.assertEqual(step.get('if'), "${{ inputs.publish == true || (github.event_name == 'push' && vars.AWS_DEVELOP_DEPLOY_ENABLED == 'true') }}")

    def test_build_only_needs_no_cloud_role_and_tags_are_unique_by_run(self):
        env = self.environment()
        first = CONFIG.configuration(env)
        env['GITHUB_RUN_ATTEMPT'] = '2'
        self.assertNotEqual(first['tag'], CONFIG.configuration(env)['tag'])
        self.assertNotIn('latest', first['tag'])
        self.assertEqual(first['aws_account_id'], '')

    def test_publication_rejects_feature_branch_and_missing_role_before_authentication(self):
        env = self.environment() | {'PUBLISH': 'true', 'GITHUB_REF': 'refs/heads/feature/test'}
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
                                    'AWS_IMAGE_ROLE_ARN': 'arn:aws:iam::000000000000:role/test-image-role'}
        with self.assertRaisesRegex(ValueError, 'EXPLICIT_FRONTEND_API_ORIGIN_REQUIRED'):
            CONFIG.configuration(env)
        result = CONFIG.configuration(env | {'AWS_VITE_API_BASE_URL': '/api'})
        self.assertEqual(result['aws_account_id'], '000000000000')
        self.assertEqual(result['frontend_api_base_url'], '/api')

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
