"""Exercise the actual subprocess runner against disposable canary test repositories."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / 'scripts/ci/run-safe-unit-tests.py'
CANARY = 'PRIVATE-UNIT-OUTPUT-CANARY'


class SafeUnittestTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='safe-unit-test-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.repo = self.base / 'repository'
        self.tests = self.repo / 'scripts/load/tests'
        self.tests.mkdir(parents=True)
        (self.repo / 'scripts/ci/tests').mkdir(parents=True)
        self.runner = self.repo / 'scripts/ci/run-safe-unit-tests.py'
        shutil.copyfile(RUNNER, self.runner)
        self.output = self.base / 'result.json'

    def fixture(self, content):
        (self.tests / 'test_fixture.py').write_text(textwrap.dedent(content))

    def run_fixture(self, *extra, output=None):
        result = subprocess.run([sys.executable, str(self.runner), '--start-directory',
            'scripts/load/tests', '--pattern', 'test_*.py', '--output',
            str(output or self.output), *extra], cwd=self.repo, capture_output=True, timeout=20)
        self.assertNotIn(CANARY.encode(), result.stdout)
        self.assertNotIn(CANARY.encode(), result.stderr)
        summary = json.loads(result.stdout)
        report = json.loads(self.output.read_bytes()) if self.output.exists() else None
        if report is not None:
            self.assertNotIn(CANARY, json.dumps(report))
        return result, summary, report

    def test_real_failure_subtest_error_and_native_subprocess_output_are_safe(self):
        self.fixture('''
            import os,subprocess,sys,unittest
            CANARY = 'PRIVATE-UNIT-OUTPUT-CANARY'
            class Fixture(unittest.TestCase):
                def test_failure(self):
                    print(CANARY)
                    print(CANARY,file=sys.stderr)
                    os.write(1,CANARY.encode())
                    os.write(2,CANARY.encode())
                    subprocess.run([sys.executable,'-c',
                        'import os;os.write(1,b"PRIVATE-UNIT-OUTPUT-CANARY");os.write(2,b"PRIVATE-UNIT-OUTPUT-CANARY")'],check=True)
                    self.fail(CANARY)
                def test_error(self):
                    raise ValueError(CANARY)
                def test_subtest(self):
                    with self.subTest(token=CANARY):
                        self.fail(CANARY)
                def test_ok(self):
                    print(CANARY)
                @unittest.skip(CANARY)
                def test_skipped(self):
                    pass
                @unittest.expectedFailure
                def test_expected(self):
                    self.fail(CANARY)
                @unittest.expectedFailure
                def test_unexpected_success(self):
                    pass
        ''')
        result, summary, report = self.run_fixture()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(summary['test_exit_code'], 1)
        self.assertEqual(report['counts'], dict(tests_run=7, passed=1, failures=2, errors=1,
            skipped=1, expected_failures=1, unexpected_successes=1))
        self.assertGreaterEqual(report['discarded_stdout_bytes'], 3 * len(CANARY))
        self.assertGreaterEqual(report['discarded_stderr_bytes'], 3 * len(CANARY))
        self.assertTrue(any(row.get('subtest') for row in report['outcomes']))
        for row in report['outcomes']:
            self.assertNotIn('(', row.get('test_id', ''))
            for location in row.get('locations', []):
                self.assertEqual(location['path'], 'scripts/load/tests/test_fixture.py')
                self.assertGreater(location['line'], 0)
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o600)
        self.assertEqual(self.output.stat().st_nlink, 1)
        self.assertFalse(list(self.base.glob('.safe-unit-*.json')))

    def test_import_and_load_tests_errors_preserve_safe_source_locations(self):
        for source, phase in [
            ("print('PRIVATE-UNIT-OUTPUT-CANARY')\nraise RuntimeError('PRIVATE-UNIT-OUTPUT-CANARY')\n", 'import'),
            ("def load_tests(*args):\n    raise ValueError('PRIVATE-UNIT-OUTPUT-CANARY')\n", 'load_tests'),
        ]:
            with self.subTest(phase=phase):
                self.output.unlink(missing_ok=True)
                shutil.rmtree(self.tests / '__pycache__', ignore_errors=True)
                self.fixture(source)
                result, _, report = self.run_fixture()
                self.assertEqual(result.returncode, 1)
                self.assertEqual(report['counts']['errors'], 1)
                recorded = [r for r in report['outcomes'] if r['phase'] == phase]
                self.assertTrue(recorded)
                self.assertTrue(any(x['path'] == 'scripts/load/tests/test_fixture.py'
                    for x in recorded[0]['locations']))
                self.assertGreater(report['discarded_discovery_error_bytes'], 0)

    def test_import_system_exit_keeps_original_type_and_stdlib_discovery_outcome(self):
        self.fixture("raise SystemExit('PRIVATE-UNIT-OUTPUT-CANARY')\n")
        # The stdlib loader may convert import BaseException into a failed import test.
        # Observe that behavior in the same interpreter rather than redefining its exit policy.
        reference_code = """import contextlib,io,json,sys,unittest
with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
    try:
        suite=unittest.TestLoader().discover(sys.argv[1],pattern='test_*.py')
        result=unittest.TestResult()
        suite(result)
        summary=dict(discovery_completed=True,tests_run=result.testsRun,errors=len(result.errors),test_exit_code=0 if result.wasSuccessful() else 1)
    except BaseException as error:
        summary=dict(discovery_completed=False,exception_class=type(error).__name__)
print(json.dumps(summary))
"""
        reference = subprocess.run([sys.executable, '-c', reference_code, str(self.tests)],
            cwd=self.repo, capture_output=True, timeout=20)
        self.assertNotIn(CANARY.encode(), reference.stdout)
        self.assertNotIn(CANARY.encode(), reference.stderr)
        self.assertEqual(reference.returncode, 0)
        expected = json.loads(reference.stdout)
        result, _, report = self.run_fixture()
        self.assertEqual(report['discovery_completed'], expected['discovery_completed'])
        self.assertTrue(any(row['phase'] == 'import' and row['exception_class'] == 'SystemExit'
            for row in report['outcomes']))
        if expected['discovery_completed']:
            self.assertEqual(result.returncode, expected['test_exit_code'])
            self.assertEqual(report['test_exit_code'], expected['test_exit_code'])
            self.assertEqual(report['counts']['tests_run'], expected['tests_run'])
            self.assertEqual(report['counts']['errors'], expected['errors'])
            self.assertFalse(report['infrastructure_failed'])
        else:
            self.assertEqual(result.returncode, 2)
            self.assertTrue(report['infrastructure_failed'])

    def test_discovery_abort_still_saves_partial_safe_report(self):
        self.fixture("def load_tests(*args):\n    raise SystemExit('PRIVATE-UNIT-OUTPUT-CANARY')\n")
        result, _, report = self.run_fixture()
        self.assertEqual(result.returncode, 2)
        self.assertFalse(report['discovery_completed'])
        self.assertFalse(report['execution_completed'])
        self.assertTrue(report['infrastructure_failed'])
        self.assertEqual(report['counts']['tests_run'], 0)
        self.assertTrue(any(r['phase'] == 'discovery' and r['exception_class'] == 'SystemExit'
            for r in report['outcomes']))

    def test_empty_discovery_is_not_reported_as_a_successful_verification(self):
        result, summary, report = self.run_fixture()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(summary['code'], 'no_tests_discovered')
        self.assertEqual(summary['test_exit_code'], 0)
        self.assertFalse(summary['passed'])
        self.assertEqual(report['counts']['tests_run'], 0)
        self.assertEqual(report['code'], 'no_tests_discovered')
        self.assertTrue(report['infrastructure_failed'])
        self.assertFalse(report['passed'])
        self.assertEqual(report['outcomes'], [])

    def test_skip_keeps_unittest_exit_unless_explicitly_rejected(self):
        self.fixture('''
            import unittest
            class Fixture(unittest.TestCase):
                @unittest.skip('PRIVATE-UNIT-OUTPUT-CANARY')
                def test_skipped(self):
                    pass
        ''')
        result, _, report = self.run_fixture()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(report['counts']['skipped'], 1)
        self.output.unlink()
        result, _, report = self.run_fixture('--fail-on-skip')
        self.assertEqual(result.returncode, 1)
        self.assertTrue(report['fail_on_skip'])

    def test_existing_output_and_repository_output_are_rejected_before_tests(self):
        self.fixture("raise RuntimeError('PRIVATE-UNIT-OUTPUT-CANARY')\n")
        self.output.write_text('original')
        result = subprocess.run([sys.executable, str(self.runner), '--start-directory',
            'scripts/load/tests', '--output', str(self.output)], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.output.read_text(), 'original')
        self.assertFalse(json.loads(result.stdout)['tests_started'])
        self.output.unlink()
        result, summary, report = self.run_fixture(output=self.repo / 'forbidden.json')
        self.assertEqual(result.returncode, 2)
        self.assertFalse(summary['tests_started'])
        self.assertIsNone(report)
        self.assertFalse((self.repo / 'forbidden.json').exists())

    def test_output_disk_failure_keeps_original_test_failure_and_no_raw_message(self):
        self.fixture('''
            import os,unittest
            class Fixture(unittest.TestCase):
                def test_failure(self):
                    self.fail('PRIVATE-UNIT-OUTPUT-CANARY')
                def test_output_disk_failure(self):
                    def denied(*args,**kwargs):
                        raise OSError('PRIVATE-UNIT-OUTPUT-CANARY')
                    os.link=denied
        ''')
        result, summary, report = self.run_fixture()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(summary['test_exit_code'], 1)
        self.assertEqual(summary['counts']['failures'], 1)
        self.assertFalse(summary['report_saved'])
        self.assertEqual(summary['code'], 'report_write_failed')
        self.assertIsNone(report)
        self.assertFalse(list(self.base.glob('.safe-unit-*.json')))

    def test_failure_record_limit_and_report_byte_limit_fail_closed(self):
        for failures in (True, False):
            with self.subTest(failures=failures):
                self.output.unlink(missing_ok=True)
                shutil.rmtree(self.tests / '__pycache__', ignore_errors=True)
                self.fixture('''
                    import unittest
                    class Fixture(unittest.TestCase):
                        pass
                    def case(self):
                        BODY
                    for index in range(COUNT):
                        setattr(Fixture,'test_'+str(index).zfill(4)+'_'+'x'*180,case)
                '''.replace('BODY', "self.fail('PRIVATE-UNIT-OUTPUT-CANARY')" if failures else 'pass')
                    .replace('COUNT', '101' if failures else '1500'))
                result, summary, report = self.run_fixture()
                self.assertEqual(result.returncode, 2)
                self.assertTrue(summary['report_overflow'])
                self.assertLessEqual(self.output.stat().st_size, 128 * 1024)
                self.assertEqual(report['test_exit_code'], 1 if failures else 0)
                if failures:
                    self.assertEqual(report['counts']['failures'], 101)
                    self.assertLessEqual(len(report['outcomes']), 100)


if __name__ == '__main__':
    unittest.main()
