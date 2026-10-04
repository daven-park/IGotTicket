from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
CHART = ROOT / "deploy/helm/virtual-room"
VALUES = ROOT / "deploy/envs/dev/virtual-room-values.yaml"


@unittest.skipUnless(shutil.which("helm"), "helm required")
class HelmTracingTests(unittest.TestCase):
    def render(self, *extra, namespace="virtual-room-dev", chart=CHART):
        return subprocess.run(
            [
                "helm",
                "template",
                "virtual-room-dev",
                str(chart),
                "--namespace",
                namespace,
                "-f",
                str(VALUES),
                *extra,
            ],
            capture_output=True,
            text=True,
        )

    def test_disabled_excludes_diagnostic_resources(self):
        result = self.render("--set", "phase7Tracing.enabled=false")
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
            "backend.image=example.invalid/backend:phase7-observe-REVIEW",
        ]
        self.assertNotEqual(self.render(*valid, namespace="production").returncode, 0)
        self.assertNotEqual(
            self.render(*valid, "--set", "backend.replicas=2").returncode, 0
        )
        self.assertNotEqual(
            self.render("--set", "phase7Tracing.enabled=true", "--set", "backend.image=example.invalid/backend:baseline").returncode, 0
        )
