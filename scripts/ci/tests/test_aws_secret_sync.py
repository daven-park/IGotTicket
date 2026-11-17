import base64
import importlib.util
import json
import pathlib
import secrets
import types
import unittest
from unittest import mock

PATH = pathlib.Path(__file__).resolve().parents[2] / "aws/sync-runtime-secret.py"
SPEC = importlib.util.spec_from_file_location("aws_secret_sync", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class Fake:
    def __init__(self):
        self.calls = []
        self.account = "123456789012"
        self.arn = "arn:aws:iam::123456789012:user/test-operator"
        self.marker = "aws-dev"
        self.existing = ""
        self.version = 3
        self.values = {key: secrets.token_urlsafe(32) for key in MODULE.KEYS}
        self.write_fails = False
        self.payload = None

    def __call__(self, args, input_bytes=None, json_output=True):
        self.calls.append((list(args), input_bytes))
        if "get-caller-identity" in args:
            return {"Account": self.account, "Arn": self.arn}
        if "describe-cluster" in args:
            return {"cluster": {"arn": "arn:aws:eks:ap-northeast-2:123456789012:cluster/virtual-room-aws-dev",
                                "status": "ACTIVE", "endpoint": "https://cluster.example.invalid",
                                "certificateAuthority": {"data": base64.b64encode(b"-----BEGIN CERTIFICATE-----\ntest-only\n-----END CERTIFICATE-----").decode()}}}
        if "namespace" in args and "get" in args:
            return {"metadata": {"name": MODULE.NAMESPACE, "labels": {"virtual-room/environment": self.marker}}}
        if "secret" in args and "get" in args:
            return self.existing
        if "get-parameter" in args:
            return {"Parameter": {"Name": MODULE.PARAMETER, "Type": "SecureString", "Version": self.version,
                                  "Value": json.dumps(self.values)}}
        if "create" in args or "replace" in args:
            self.payload = json.loads(input_bytes)
            if self.write_fails:
                raise MODULE.Refused("COMMAND_TIMEOUT")
            return "secret/virtual-room-aws-runtime"
        raise AssertionError("Unexpected command kind")


class SecretSyncTests(unittest.TestCase):
    def args(self, apply=False, replace=False):
        return types.SimpleNamespace(expected_account_id="123456789012", context="test-context", parameter_version=3,
                                     apply=apply, replace_existing=replace)

    def test_check_never_reads_parameter_or_writes(self):
        fake = Fake()
        MODULE.sync(self.args(), {}, fake)
        self.assertFalse(any("get-parameter" in args for args, _ in fake.calls))
        self.assertIsNone(fake.payload)

    def test_command_failure_keeps_code_and_drops_message(self):
        private = secrets.token_urlsafe(32)
        response = types.SimpleNamespace(returncode=1, stdout=b"", stderr=("An error occurred (AccessDeniedException): " + private).encode())
        with mock.patch.object(MODULE.subprocess, "run", return_value=response):
            with self.assertRaises(MODULE.Refused) as caught:
                MODULE.command(["aws", "test-only"])
        self.assertEqual(str(caught.exception), "AccessDeniedException")
        self.assertNotIn(private, str(caught.exception))

    def test_apply_values_only_enter_stdin(self):
        fake, report = Fake(), {}
        MODULE.sync(self.args(apply=True), report, fake)
        self.assertTrue(report["secret_written"])
        for value in fake.values.values():
            self.assertNotIn(value, json.dumps([args for args, _ in fake.calls]))
            self.assertNotIn(value, json.dumps(report))
        self.assertNotIn("kubectl.kubernetes.io/last-applied-configuration", fake.payload["metadata"]["annotations"])

    def test_wrong_account_stops_before_kubernetes(self):
        fake = Fake()
        fake.account = "000000000000"
        with self.assertRaisesRegex(MODULE.Refused, "AWS_ACCOUNT_MISMATCH"):
            MODULE.sync(self.args(apply=True), {}, fake)
        self.assertEqual(len(fake.calls), 1)

    def test_root_refused(self):
        fake = Fake()
        fake.arn = "arn:aws:iam::123456789012:root"
        with self.assertRaisesRegex(MODULE.Refused, "ROOT_OR_UNKNOWN_IDENTITY"):
            MODULE.sync(self.args(), {}, fake)

    def test_namespace_marker_required(self):
        fake = Fake()
        fake.marker = "production"
        with self.assertRaisesRegex(MODULE.Refused, "NAMESPACE_MARKER_MISMATCH"):
            MODULE.sync(self.args(apply=True), {}, fake)
        self.assertIsNone(fake.payload)

    def test_parameter_version_required(self):
        fake = Fake()
        fake.version = 4
        with self.assertRaisesRegex(MODULE.Refused, "PARAMETER_IDENTITY_OR_VERSION_MISMATCH"):
            MODULE.sync(self.args(apply=True), {}, fake)
        self.assertIsNone(fake.payload)

    def test_parameter_must_be_secure_string(self):
        with self.assertRaisesRegex(MODULE.Refused, "PARAMETER_IDENTITY_OR_VERSION_MISMATCH"):
            MODULE.values_from_parameter({"Parameter": {"Name": MODULE.PARAMETER, "Type": "String", "Version": 3}}, 3)

    def test_duplicate_json_keys_refused(self):
        raw = '{"DB_PASSWORD":"a","DB_PASSWORD":"b","JWT_SECRET":"c"}'
        with self.assertRaisesRegex(MODULE.Refused, "INVALID_PARAMETER_KEYS"):
            MODULE.values_from_parameter({"Parameter": {"Name": MODULE.PARAMETER, "Type": "SecureString", "Version": 3, "Value": raw}}, 3)

    def test_redis_config_injection_refused(self):
        fake = Fake()
        fake.values["REDIS_PASSWORD"] += "\n"
        with self.assertRaisesRegex(MODULE.Refused, "INVALID_SECRET_VALUE_FORMAT"):
            MODULE.sync(self.args(apply=True), {}, fake)

    def test_existing_secret_requires_replace(self):
        fake = Fake()
        fake.existing = "42"
        with self.assertRaisesRegex(MODULE.Refused, "SECRET_EXISTS_REQUIRES_EXPLICIT_REPLACE"):
            MODULE.sync(self.args(apply=True), {}, fake)
        self.assertFalse(any("get-parameter" in args for args, _ in fake.calls))

    def test_replace_uses_resource_version(self):
        fake = Fake()
        fake.existing = "42"
        MODULE.sync(self.args(apply=True, replace=True), {}, fake)
        self.assertEqual(fake.payload["metadata"]["resourceVersion"], "42")
        self.assertIn("replace", fake.calls[-1][0])

    def test_lost_write_response_remains_unknown_and_ca_is_removed(self):
        fake, report = Fake(), {}
        fake.write_fails = True
        with self.assertRaisesRegex(MODULE.Refused, "COMMAND_TIMEOUT"):
            MODULE.sync(self.args(apply=True), report, fake)
        self.assertIsNone(report["secret_written"])
        self.assertEqual(report["write_outcome"], "UNKNOWN")
        args = fake.calls[-1][0]
        self.assertEqual(args[args.index("--server")+1], "https://cluster.example.invalid")
        self.assertIn("--insecure-skip-tls-verify=false", args)
        self.assertFalse(pathlib.Path(args[args.index("--certificate-authority")+1]).exists())
