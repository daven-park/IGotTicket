import hashlib
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[3]


@unittest.skipUnless(shutil.which("helm"), "Helm is required on the approved runner")
class AwsControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import yaml
        cls.lock = json.loads((ROOT / "deploy/controllers/aws-load-balancer-lock.json").read_text())
        with urllib.request.urlopen(cls.lock["chart_url"], timeout=30) as response:
            archive = response.read(2 * 1024 * 1024)
        if hashlib.sha256(archive).hexdigest() != cls.lock["chart_sha256"]:
            raise ValueError("Chart integrity mismatch")
        with tempfile.TemporaryDirectory(prefix="aws-controller-test-") as directory:
            path = pathlib.Path(directory) / "controller.tgz"
            path.write_bytes(archive)
            result = subprocess.run(["helm", "template", "aws-load-balancer-controller", str(path),
                    "--namespace", "kube-system", "--kube-version", "1.35.0", "-f",
                    str(ROOT / "deploy/controllers/aws-load-balancer-values.yaml"),
                    "--set-string", "clusterName=virtual-room-aws-dev", "--set-string", "region=ap-northeast-2",
                    "--set-string", "vpcId=vpc-0123456789abcdef0"], capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise RuntimeError("Controller render rejected")
        # The chart generates a webhook TLS Secret. Parse in memory, never log/store raw manifests.
        objects = list(yaml.safe_load_all(result.stdout))
        cls.mutating_webhook_names = [webhook["name"] for obj in objects
                                     if obj and obj.get("kind") == "MutatingWebhookConfiguration"
                                     for webhook in obj.get("webhooks", [])]
        cls.deployment = next(obj for obj in objects if obj and obj.get("kind") == "Deployment")
        cls.container = cls.deployment["spec"]["template"]["spec"]["containers"][0]

    def test_upstream_policy_integrity(self):
        raw = (ROOT / self.lock["upstream_policy_file"]).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), self.lock["upstream_policy_sha256"])

    def test_paid_features_and_replicas_are_bounded(self):
        args = self.container["args"]
        for arg in ("--enable-shield=false", "--enable-waf=false", "--enable-wafv2=false"):
            self.assertIn(arg, args)
        self.assertNotIn("mservice.elbv2.k8s.aws", self.mutating_webhook_names)
        gates = next(arg for arg in args if arg.startswith("--feature-gates="))
        self.assertIn("ALBGatewayAPI=false", gates)
        self.assertIn("NLBGatewayAPI=false", gates)
        self.assertEqual(self.deployment["spec"]["replicas"], 1)
        self.assertEqual(self.container["resources"]["requests"]["memory"], "64Mi")

    def test_explicit_target_and_pod_identity_account(self):
        self.assertIn("--aws-region=ap-northeast-2", self.container["args"])
        self.assertIn("--aws-vpc-id=vpc-0123456789abcdef0", self.container["args"])
        self.assertEqual(self.deployment["spec"]["template"]["spec"]["serviceAccountName"], "aws-load-balancer-controller")
