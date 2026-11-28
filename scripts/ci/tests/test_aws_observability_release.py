import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[3]


def load(path):
    spec = importlib.util.spec_from_file_location("release_test", ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ObservabilityReleaseTests(unittest.TestCase):
    def test_obs_02_aws_enables_http_histogram(self):
        app = (ROOT / "backend/src/main/resources/application.yml").read_text(encoding="utf-8")
        self.assertIn('"[http.server.requests]": ${TICKETING_HTTP_HISTOGRAM_ENABLED:false}', app)
        deploy = (ROOT / "scripts/aws/deploy-ec2-release.py").read_text(encoding="utf-8")
        self.assertIn("'TICKETING_HTTP_HISTOGRAM_ENABLED': 'true'", deploy)

    def test_obs_17_context(self):
        release = load("scripts/aws/observability/deploy-from-ci.py")
        sha = "a" * 40
        env = {
            "CLOUD_PLATFORM": "aws", "AWS_REGION": "ap-northeast-2",
            "AWS_OBSERVABILITY_DEPLOY_ENABLED": "true", "AWS_OBSERVABILITY_DEPLOY_ROLE_ARN": release.ROLE,
            "AWS_OBSERVABILITY_INSTANCE_ID": "i-0123456789abcdef0", "GITHUB_REF": "refs/heads/develop",
            "GITHUB_SHA": sha, "DEVELOP_HEAD_SHA": sha,
        }
        self.assertEqual(("i-0123456789abcdef0", sha), release.context(env))
        for changes in (
            {"AWS_OBSERVABILITY_INSTANCE_ID": "i-0e01769ce2a30e7ab"},
            {"AWS_OBSERVABILITY_INSTANCE_ID": "other-host"},
            {"DEVELOP_HEAD_SHA": "b" * 40},
            {"AWS_REGION": "us-east-1"},
            {"AWS_OBSERVABILITY_DEPLOY_ENABLED": "false"},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                release.context(env | changes)

    def test_obs_17_workflow(self):
        workflow = (ROOT / ".github/workflows/aws-images.yml").read_text(encoding="utf-8")
        job = workflow.split("\n  observability:\n")[1]
        self.assertIn("needs: [deploy]", job)
        self.assertIn("vars.AWS_OBSERVABILITY_DEPLOY_ENABLED == 'true'", job)
        self.assertLess(job.index("--check-context"), job.index("configure-aws-credentials"))

    def test_obs_18_bundle_and_private_target(self):
        release = load("scripts/aws/observability/deploy-from-ci.py")
        remote = load("scripts/aws/observability/release.py")
        self.assertLess(len(release.remote_command("a" * 40)), 24000)
        self.assertFalse(any(".env" in path or path.endswith(".key") for path in release.FILES))
        scrape = remote.backend_scrape("10.0.0.8")
        self.assertEqual("https", scrape["scheme"])
        self.assertEqual("/actuator/prometheus", scrape["metrics_path"])
        self.assertEqual(["10.0.0.8:9443"], scrape["static_configs"][0]["targets"])
        self.assertFalse(scrape.get("follow_redirects", True))
        self.assertEqual({"ca_file": "/etc/prometheus/backend-ca.pem"}, scrape["tls_config"])
        for address in ("127.0.0.1", "8.8.8.8", "https://private.test", "10.0.0.8:443"):
            with self.subTest(address=address), self.assertRaises(ValueError):
                remote.backend_scrape(address)

    def test_obs_18_edge(self):
        snippet = (ROOT / "observability/aws/metrics.Caddyfile").read_text(encoding="utf-8")
        self.assertIn("method GET", snippet)
        self.assertIn("path /actuator/prometheus", snippet)
        self.assertRegex(snippet, r"route\s*\{\s*reverse_proxy @metrics 127\.0\.0\.1:8080\s+respond 404\s*\}")

    def test_obs_19_activation(self):
        release = load("scripts/aws/observability/release.py")
        compose, ready, mark = Mock(), Mock(side_effect=RuntimeError), Mock()
        with self.assertRaises(RuntimeError):
            release.activate("candidate", "previous", compose, ready, mark)
        self.assertEqual(
            [(("candidate", "up"),), (("previous", "up"),)],
            [(call.args,) for call in compose.call_args_list],
        )
        mark.assert_not_called()
        compose.reset_mock()
        with self.assertRaises(RuntimeError):
            release.activate("candidate", None, compose, ready, mark)
        self.assertEqual(("candidate", "down"), compose.call_args.args)
        ready.side_effect = None
        release.activate("candidate", None, compose, ready, mark)
        mark.assert_called_once_with("candidate")

    def test_obs_19_ssm_result(self):
        release = load("scripts/aws/observability/deploy-from-ci.py")
        sha = "a" * 40
        receipt = {"Status": "Success", "ResponseCode": 0, "StandardOutputContent":
                   '{"status":"PASS","source":"' + sha + '"}'}
        self.assertEqual({"status": "PASS", "source": sha}, release.verify(receipt, sha))
        for body in ({}, {"StandardOutputContent": "{}"}, {"ResponseCode": 1}):
            with self.subTest(body=body), self.assertRaises(ValueError):
                release.verify(receipt | body if body else body, sha)
