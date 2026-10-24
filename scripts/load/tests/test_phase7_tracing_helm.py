from pathlib import Path
import json
import shutil
import subprocess
import unittest
import tempfile

ROOT = Path(__file__).resolve().parents[3]
CHART = ROOT / "deploy/helm/virtual-room"
VALUES = ROOT / "deploy/envs/dev/virtual-room-values.yaml"


@unittest.skipUnless(shutil.which("helm"), "helm required")
class HelmTracingTests(unittest.TestCase):
    def test_request_diagnostics_default_off_and_unreviewed_image_blocked(self):
        result = self.render(values=None)
        self.assertEqual(result.returncode, 0)
        self.assertIn('name: PHASE7_REQUEST_DIAGNOSTICS_ENABLED\n              value: "false"', result.stdout)
        self.assertNotEqual(self.render('--set', 'phase7Tracing.requestDiagnosticsEnabled=true', '--set', 'backend.image=unapproved').returncode, 0)
        with tempfile.TemporaryDirectory() as directory:
            chart = Path(directory) / 'chart'
            shutil.copytree(CHART, chart)
            path = chart / 'files/phase7-request-profile.json'
            profile = json.loads(path.read_text())
            image = 'asia-northeast3-docker.pkg.dev/virtual-room-504602/virtual-room/backend:phase7-observe-test@sha256:' + 'a' * 64
            profile.pop('numeric', None)
            profile['diagnostic_image'] = image
            path.write_text(json.dumps(profile))
            flags = ['--set', 'phase7Tracing.numericEnabled=false', '--set', 'phase7Tracing.requestDiagnosticsEnabled=true', '--set', 'backend.image=' + image]
            result = self.render(*flags, chart=chart)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('name: PHASE7_REQUEST_DIAGNOSTICS_ENABLED\n              value: "true"', result.stdout)
            for extra in (['--set', 'backend.replicas=2'], ['--set', 'phase7Tracing.enabled=false'], ['--set', 'backend.image=unapproved']):
                self.assertNotEqual(self.render(*flags, *extra, chart=chart).returncode, 0)
            self.assertNotEqual(self.render(*flags, chart=chart, namespace='production').returncode, 0)

    def test_current_published_profile_requires_exact_image_and_preserves_chart_default_off(self):
        profile = json.loads((CHART / 'files/phase7-request-profile.json').read_text())
        image = profile.get('diagnostic_image')
        result = self.render(values=None)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('name: PHASE7_REQUEST_DIAGNOSTICS_ENABLED\n              value: "false"', result.stdout)
        if image is None:
            self.assertNotEqual(self.render('--set', 'phase7Tracing.requestDiagnosticsEnabled=true').returncode, 0)
            return
        flags = ['--set', 'backend.image=' + image, '--set', 'phase7Tracing.requestDiagnosticsEnabled=true']
        result = self.render(*flags)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('name: PHASE7_REQUEST_DIAGNOSTICS_ENABLED\n              value: "true"', result.stdout)
        self.assertNotEqual(self.render(*flags, '--set', 'backend.image=' + image.split('@')[0]).returncode, 0)
        self.assertNotEqual(self.render(*flags, namespace='production').returncode, 0)

    def test_dev_values_explicitly_enable_only_published_request_profile(self):
        profile = json.loads((CHART / 'files/phase7-request-profile.json').read_text())
        result = self.render()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('image: "' + profile['diagnostic_image'] + '"', result.stdout)
        self.assertIn('name: PHASE7_REQUEST_DIAGNOSTICS_ENABLED\n              value: "true"', result.stdout)
        self.assertIn('type: Recreate', result.stdout)
        self.assertNotEqual(self.render('--set', 'backend.replicas=2').returncode, 0)
        self.assertNotEqual(self.render(namespace='production').returncode, 0)

    def test_numeric_default_off_and_candidate_requires_exact_dev_mount_contract(self):
        self.assertNotIn('name: phase7-jfr',self.render(values=None).stdout)
        self.assertEqual(self.render('--set','phase7Tracing.numericEnabled=true').returncode,0)
        with tempfile.TemporaryDirectory() as directory:
            chart=Path(directory)/'chart';shutil.copytree(CHART,chart)
            path=chart/'files/phase7-request-profile.json';profile=json.loads(path.read_text())
            profile['numeric']=dict(schema_version=3,enabled=True,repository='/var/lib/phase7-jfr/repository',spring_profile='dev',entrypoint_sha256='a'*64)
            path.write_text(json.dumps(profile))
            flags=['--set','phase7Tracing.numericEnabled=true']
            result=self.render(*flags,chart=chart);self.assertEqual(result.returncode,0,result.stderr)
            for required in ('sizeLimit: 32Mi','mountPath: /var/lib/phase7-jfr','value: dev','FlightRecorderOptions=repository=/var/lib/phase7-jfr/repository,maxchunksize=1m'):
                self.assertIn(required,result.stdout)
            self.assertIn('mountPath: /var/lib/phase7-traces\n              readOnly: true',result.stdout)
            for extra in (['--set','backend.replicas=2'],['--set','phase7Tracing.enabled=false'],['--set','phase7Tracing.requestDiagnosticsEnabled=false']):
                self.assertNotEqual(self.render(*flags,*extra,chart=chart).returncode,0)
            self.assertNotEqual(self.render(*flags,chart=chart,namespace='production').returncode,0)

    def render(self, *extra, namespace="virtual-room-dev", chart=CHART, values=VALUES):
        value_args = ["-f", str(values)] if values is not None else [
            "--set", "backend.image=example.invalid/backend:baseline",
            "--set", "frontend.image=example.invalid/frontend:baseline",
            "--set", "backend.cloudSqlHost=127.0.0.1",
            "--set", "backend.redisHost=127.0.0.1",
        ]
        return subprocess.run(
            [
                "helm",
                "template",
                "virtual-room-dev",
                str(chart),
                "--namespace",
                namespace,
                *value_args,
                # These fixtures vary tracing/profile inputs independently of
                # the active dev guard's exact target/source binding. Dedicated
                # rollout-guard tests retain the real guarded-declaration gate.
                "--set", "phase7RolloutGuard.enabled=false",
                *extra,
            ],
            capture_output=True,
            text=True,
        )

    def test_disabled_excludes_diagnostic_resources(self):
        result = self.render("--set", "phase7Tracing.numericEnabled=false", "--set", "phase7Tracing.enabled=false", "--set", "phase7Tracing.requestDiagnosticsEnabled=false")
        self.assertEqual(result.returncode, 0, result.stderr)
        for diagnostic in (
            "phase7-collector",
            "JAVA_TOOL_OPTIONS",
            "checksum/phase7-",
            "trace.jsonl",
            "sizeLimit: 64Mi",
        ):
            self.assertNotIn(diagnostic, result.stdout)

    def test_diagnostic_rollout_single_pod_loopback_and_bounded_storage(self):
        result = self.render(
            "--set",
            "phase7Tracing.enabled=true",
            "--set",
            "phase7Tracing.requestDiagnosticsEnabled=false",
            "--set", "phase7Tracing.numericEnabled=false",
            "--set",
            "backend.image=example.invalid/backend:phase7-observe-REVIEW",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for required in (
            "type: Recreate",
            "127.0.0.1:4318",
            "sizeLimit: 64Mi",
            "name: phase7-collector",
            "replicas: 1",
        ):
            self.assertIn(required, result.stdout)
        self.assertNotIn("containerPort: 4318", result.stdout)

    def test_wrong_namespace_replica_and_image_rejected(self):
        valid = [
            "--set",
            "phase7Tracing.enabled=true",
            "--set",
            "phase7Tracing.requestDiagnosticsEnabled=false",
            "--set", "phase7Tracing.numericEnabled=false",
            "--set",
            "backend.image=example.invalid/backend:phase7-observe-REVIEW",
        ]
        self.assertNotEqual(self.render(*valid, namespace="production").returncode, 0)
        self.assertNotEqual(
            self.render(*valid, "--set", "backend.replicas=2").returncode, 0
        )
        self.assertNotEqual(
            self.render("--set", "phase7Tracing.enabled=true", "--set", "phase7Tracing.requestDiagnosticsEnabled=false", "--set", "backend.image=example.invalid/backend:baseline").returncode, 0
        )
