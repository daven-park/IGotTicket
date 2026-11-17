import importlib.util
import pathlib
import unittest

PATH = pathlib.Path(__file__).resolve().parents[2] / "aws" / "preflight.py"
SPEC = importlib.util.spec_from_file_location("aws_preflight", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class AwsPreflightTests(unittest.TestCase):
    def test_root_is_distinguished_from_iam_profile_name(self):
        self.assertEqual(MODULE.identity_kind({"Arn": "arn:aws:iam::123456789012:root"}), "ROOT")
        self.assertEqual(MODULE.identity_kind({"Arn": "arn:aws:iam::123456789012:user/buschanny-dev"}), "IAM_USER")

    def test_missing_identity_is_unknown(self):
        for value in (None, {}, {"Arn": "root"}, {"Arn": 123}):
            self.assertEqual(MODULE.identity_kind(value), "UNKNOWN")

    def test_errors_do_not_return_arbitrary_messages(self):
        self.assertEqual(MODULE.error_code("An error occurred (AccessDenied) while calling: private-content"), "AccessDenied")
        self.assertEqual(MODULE.error_code("private-content without a fixed code"), "REQUEST_FAILED")

    def test_credit_missing_is_not_zero(self):
        self.assertIsNone(MODULE.plan_metadata({})["remaining_usd"])
        self.assertIsNone(MODULE.plan_metadata({"accountPlanRemainingCredits": {"amount": True, "unit": "USD"}})["remaining_usd"])

    def test_plan_allowlist_drops_identifiers_and_unknown_fields(self):
        result = MODULE.plan_metadata({"accountPlanType": "FREE", "accountId": "private-identifier",
                                      "accountPlanRemainingCredits": {"unit": "USD", "amount": 0},
                                      "accountPlanExpirationDate": "2026-12-02T06:19:37Z"})
        self.assertEqual(result["remaining_usd"], 0)
        self.assertNotIn("private-identifier", str(result))
        self.assertEqual(result["expiration_utc"], "2026-12-02T06:19:37+00:00")

    def test_invalid_expiration_stays_unknown(self):
        self.assertIsNone(MODULE.plan_metadata({"accountPlanExpirationDate": "untrusted"})["expiration_utc"])
