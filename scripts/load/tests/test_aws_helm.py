"""Render AWS safety boundaries; run on the approved remote runner/CI with Helm."""
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
CHART = ROOT / "deploy/helm/virtual-room-aws"


@unittest.skipUnless(shutil.which("helm"), "Helm is required on the approved runner")
class AwsHelmTests(unittest.TestCase):
    def render(self, *extra):
        args = ["helm", "template", "virtual-room-aws-dev", str(CHART), "--namespace", "virtual-room-aws-dev"]
        for name in ("backend", "frontend", "redis"):
            args += ["--set-string", f"{name}.image=example.invalid/{name}@sha256:" + "a" * 64]
        args += ["--set-string", "backend.databaseHost=database.example.invalid", *extra]
        return subprocess.run(args, capture_output=True, text=True, timeout=30)

    def test_valid_candidate_has_no_gcp_resources_or_public_ingress(self):
        result = self.render()
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("cloud.google.com", result.stdout)
        self.assertNotIn("kind: Ingress\n", result.stdout)
        self.assertNotIn("kind: Secret\n", result.stdout)
        self.assertIn("sslmode=verify-full", result.stdout)
        self.assertIn("strategy: {type: Recreate}", result.stdout)

    def test_multiple_backend_pods_rejected(self):
        self.assertNotEqual(self.render("--set", "backend.replicas=2").returncode, 0)

    def test_mutable_image_rejected(self):
        self.assertNotEqual(self.render("--set-string", "backend.image=example.invalid/backend:latest").returncode, 0)

    def test_public_ingress_requires_certificate_and_host(self):
        self.assertNotEqual(self.render("--set", "ingress.enabled=true").returncode, 0)

    def test_persistence_and_password_are_not_in_arguments(self):
        result = self.render()
        self.assertEqual(result.returncode, 0)
        self.assertIn("reclaimPolicy: Retain", result.stdout)
        self.assertIn("volumeBindingMode: WaitForFirstConsumer", result.stdout)
        self.assertIn("appendfsync everysec", result.stdout)
        self.assertNotIn("--requirepass", result.stdout)

    def test_https_routes_with_reviewed_inputs(self):
        result = self.render("--set", "ingress.enabled=true", "--set-string", "ingress.host=app.example.invalid",
                             "--set-string", "ingress.certificateArn=arn:aws:acm:ap-northeast-2:123456789012:certificate/example")
        self.assertEqual(result.returncode, 0)
        self.assertIn("ingressClassName: alb", result.stdout)
        self.assertIn('listen-ports: \'[{"HTTPS":443}]\'', result.stdout)
