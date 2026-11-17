import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "collect-phase7-request-diagnostics.py"
SPEC = importlib.util.spec_from_file_location("request_diagnostics", SCRIPT)
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)
ID = "a" * 32


def begin():
    return f"event=BEGIN request_id={ID} epoch_ms=1791245994125"


def end(status=201, completion="RETURNED"):
    return f"event=END request_id={ID} status={status} elapsed_us=105 completion={completion}"


def raw(*events):
    return ("\n".join("irrelevant private prefix : phase7_request " + e for e in events)).encode()


class RequestDiagnosticsTests(unittest.TestCase):
    def test_safe_events_and_unrelated_secrets_are_not_serialized(self):
        result = p.report(b"unrelated synthetic-private-message\n" + raw(begin(),
                           f"event=SESSION_UNAVAILABLE request_id={ID} attempt=1",
                           f"event=CREATED request_id={ID} attempt=2", end()), [ID])
        self.assertTrue(result["coverage_complete"])
        self.assertEqual(result["requests"][0]["events"][1], {"event": "CREATED", "attempt": 2})
        self.assertNotIn("private", json.dumps(result))

    def test_missing_begin_end_and_entire_request_remain_incomplete(self):
        for contents in (raw(begin()), raw(end()), b""):
            result = p.report(contents, [ID])
            self.assertFalse(result["coverage_complete"])

    def test_thrown_exception_does_not_claim_http_500(self):
        result = p.report(raw(begin(), end(0, "THREW")), [ID])
        self.assertEqual(result["requests"][0]["status"], 0)
        self.assertEqual(result["requests"][0]["completion"], "THREW")

    def test_unknown_fields_events_numbers_and_order_are_rejected(self):
        for events in ((begin(), end() + " secret=private"),
                       (begin(), f"event=UNKNOWN request_id={ID} attempt=1"),
                       (begin(), f"event=CREATED request_id={ID} attempt=4"),
                       (begin(), begin()), (begin(), end(), end()),
                       (begin(), end(), f"event=CREATED request_id={ID} attempt=1"),
                       (begin(), end(0)), (begin(), end(500, "THREW"))):
            with self.subTest(events=events):
                with self.assertRaises(ValueError):
                    p.report(raw(*events), [ID])

    def test_unknown_nonce_is_excluded_but_still_validated(self):
        other = raw(begin(), end()).replace(ID.encode(), b"b" * 32)
        self.assertEqual(p.report(other, [ID])["arrivals"], 0)
        with self.assertRaises(ValueError):
            p.report(other + raw("event=UNREVIEWED"), [ID])

    def test_identifiers_and_input_limit_are_enforced(self):
        for ids in ([], [ID, ID], ["0" * 32], ["private-token"], "private-token", [None]):
            with self.assertRaises(ValueError):
                p.report(b"", ids)
        with self.assertRaises(ValueError):
            p.report(b"x" * (p.MAX_BYTES + 1), [ID])

    def test_failure_order_combination_completion_and_privacy(self):
        failure = f"event=FAILURE request_id={ID} source=JWT_REVOCATION code=REDIS_TIMEOUT status=503"
        row = p.report(raw(begin(), failure, end(503)), [ID])["requests"][0]
        self.assertEqual(row["failure"], dict(source="JWT_REVOCATION", code="REDIS_TIMEOUT", status=503))
        self.assertNotIn("private", json.dumps(row))
        thrown = p.report(raw(begin(), failure, end(0, "THREW")), [ID])["requests"][0]
        self.assertEqual(thrown["status"], 0)
        self.assertEqual(thrown["failure"]["status"], 503)
        for events in ((failure,), (begin(), failure, failure), (begin(), end(503), failure),
                       (begin(), failure, end(201)),
                       (begin(), failure.replace("REDIS_TIMEOUT", "DB_TIMEOUT"), end(503)),
                       (begin(), failure + " message=private", end(503))):
            with self.assertRaises(ValueError):
                p.report(raw(*events), [ID])

    def test_cli_rejection_never_displays_raw_input(self):
        with tempfile.TemporaryDirectory() as directory:
            ids = Path(directory) / "ids.json"
            ids.write_text(json.dumps([ID]))
            response = subprocess.run([sys.executable, str(SCRIPT), "--stdin", "--request-ids", str(ids)],
                                      input=raw("private-credential"), capture_output=True)
            self.assertEqual(response.returncode, 2)
            self.assertEqual(response.stdout, b"")
            self.assertNotIn(b"private-credential", response.stderr)


if __name__ == "__main__":
    unittest.main()
