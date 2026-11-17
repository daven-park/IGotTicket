import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import types
import unittest
from unittest import mock

PATH = pathlib.Path(__file__).resolve().parents[2] / "aws/validate.py"
SPEC = importlib.util.spec_from_file_location("aws_validation", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class AwsValidationTests(unittest.TestCase):
    def test_failed_suite_report_survives_temporary_cleanup(self):
        failed = {"passed": False, "counts": {"tests_run": 1, "passed": 0, "failures": 1, "errors": 0, "skipped": 0},
                  "outcomes": [{"test_id": "fixture.Failure.test_failure", "status": "FAIL"}]}
        def fake_run(args, **kwargs):
            if "--output" in args:
                pathlib.Path(args[args.index("--output")+1]).write_text(json.dumps(failed))
                return types.SimpleNamespace(returncode=1, stdout=b"{}", stderr=b"")
            return types.SimpleNamespace(returncode=0, stdout=b"Success! 5 passed, 0 failed.", stderr=b"")
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / "infra/aws").mkdir(parents=True)
            output = io.StringIO()
            with mock.patch.object(MODULE, "ROOT", root), mock.patch.object(MODULE.platform, "system", return_value="Linux"), mock.patch.object(MODULE.shutil, "which", return_value="tool"), mock.patch.object(MODULE.subprocess, "run", side_effect=fake_run), contextlib.redirect_stdout(output):
                code = MODULE.main()
        report = json.loads(output.getvalue())
        self.assertEqual(code, 2)
        self.assertFalse(report["passed"])
        self.assertEqual(report["failure"], "UNIT_SUITE_FAILED")
        self.assertEqual(report["unit_reports"][0]["counts"]["failures"], 1)
        self.assertEqual(report["unit_reports"][0]["outcomes"], failed["outcomes"])
