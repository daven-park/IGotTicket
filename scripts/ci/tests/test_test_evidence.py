"""CI-EVIDENCE: synthetic reporter fixtures only; never launches app test tools."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CI = Path(__file__).resolve().parents[1]
ROOT = CI.parents[1]
FIXTURES = Path(__file__).parent / 'fixtures'


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, CI / filename)
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, 'path', [str(CI), *sys.path]):
        spec.loader.exec_module(module)
    return module


class TestEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.evidence = load('test_evidence', 'test-evidence.py')
        self.vitest = json.loads((FIXTURES / 'vitest-evidence.json').read_text())
        self.playwright = json.loads((FIXTURES / 'playwright-evidence.json').read_text())

    def test_vitest_records(self):
        result = self.evidence.collect(self.vitest, 'vitest', ROOT)
        self.assertEqual(set(result), {'schema_version', 'runner', 'tests', 'redacted_fields', 'redacted_titles', 'error'})
        self.assertEqual(result['tests'][0], {'file': 'frontend/src/example.test.ts',
            'title_path': ['account', 'login', 'accepts input'], 'status': 'passed', 'duration_ms': 2})
        self.assertEqual([r['status'] for r in result['tests']], ['passed', 'failed', 'skipped', 'todo'])
        self.assertEqual(result['tests'][1]['failure_class'], 'ASSERTION')
        self.assertIsNone(result['tests'][2]['duration_ms'])

    def test_playwright_records(self):
        result = self.evidence.collect(self.playwright, 'playwright', ROOT)
        rows = result['tests']
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0], {'file': 'frontend/e2e/sample.spec.ts', 'title_path': ['booking', 'reserves a seat'],
            'project': 'chromium', 'attempt': 0, 'status': 'failed', 'duration_ms': 30000, 'failure_class': 'TIMEOUT'})
        self.assertEqual(rows[1]['attempt'], 1)
        self.assertEqual(rows[1]['status'], 'passed')
        self.assertEqual(rows[2]['project'], 'firefox')
        self.assertEqual(rows[3]['status'], 'skipped')

    def test_classification_allowlist(self):
        assertion = self.vitest['testResults'][0]['assertionResults'][1]
        for name, expected in [('AssertionError', 'ASSERTION'), ('ModuleNotFoundError', 'MODULE_NOT_FOUND'),
                ('TypeError', 'TYPE_ERROR'), ('TimeoutError', 'TIMEOUT'), ('RAW-CANARY', 'OTHER')]:
            assertion['errors'] = [{'name': name, 'message': 'RAW-CANARY'}]
            result = self.evidence.collect(self.vitest, 'vitest', ROOT)
            self.assertEqual(result['tests'][1]['failure_class'], expected)
        assertion.pop('errors')
        self.assertEqual(self.evidence.collect(self.vitest, 'vitest', ROOT)['tests'][1]['failure_class'], 'OTHER')

    def test_secret_stripping(self):
        # Deliberately incomplete synthetic patterns, never credentials.
        patterns = ['ey' + 'Jsynthetic.', 'BEGIN ' + 'PRIVATE KEY',
                    'Authorization' + ': Bearer synthetic', '"private' + '_key":', 'setup' + '_data']
        for value in patterns:
            self.vitest['testResults'][0]['assertionResults'][0]['title'] = value
            self.vitest['testResults'][0]['assertionResults'][0]['ancestorTitles'] = [value]
            result = self.evidence.collect(self.vitest, 'vitest', ROOT)
            self.assertEqual(result['tests'][0]['title_path'], ['[REDACTED]', '[REDACTED]'])
            self.assertEqual(result['redacted_titles'], 2)
            self.assertEqual(result['redacted_fields'], 2)
            self.assertNotIn(value, json.dumps(result))
            self.playwright['suites'][0]['suites'][0]['specs'][0]['tests'][0]['projectName'] = value
            result = self.evidence.collect(self.playwright, 'playwright', ROOT)
            self.assertEqual(result['tests'][0]['project'], '[REDACTED]')

    def test_paths(self):
        for path in ['../outside.test.ts', '/outside/test.ts', 'C:\\outside\\test.ts',
                     'frontend/../outside.ts', 'frontend/ey' + 'Jsynthetic.test.ts']:
            self.vitest['testResults'][0]['name'] = path
            result = self.evidence.collect(self.vitest, 'vitest', ROOT)
            self.assertEqual(result['tests'][0]['file'], '[REDACTED]')
        self.vitest['testResults'][0]['name'] = str(ROOT / 'frontend/src/example.test.ts')
        self.assertEqual(self.evidence.collect(self.vitest, 'vitest', ROOT)['tests'][0]['file'], 'frontend/src/example.test.ts')

    def test_no_raw_payload(self):
        forbidden = ('message', 'stack', 'diff', 'expected', 'actual', 'stdout', 'stderr', 'parameters', 'meta', 'attachments')
        for key in forbidden:
            self.vitest['testResults'][0]['assertionResults'][0][key] = 'RAW-CANARY'
        for runner, fixture in [('vitest', self.vitest), ('playwright', self.playwright)]:
            with tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / 'evidence.json'
                self.assertTrue(self.evidence.write(fixture, runner, ROOT, output))
                saved = output.read_text()
                self.assertNotIn('RAW-CANARY', saved)
                for row in json.loads(saved)['tests']:
                    self.assertFalse(set(forbidden) & set(row))
                    if row['status'] != 'failed':
                        self.assertNotIn('failure_class', row)

    def test_parameterized_metadata(self):
        test = self.vitest['testResults'][0]['assertionResults'][1]
        test['title'] = 'RAW-CANARY'
        test['meta'] = {'ciEvidence': {'titlePath': ['account', '[PARAMETERIZED_TEST]'],
                                      'errorNames': ['TypeError']}}
        test.pop('errors')
        result = self.evidence.collect(self.vitest, 'vitest', ROOT)
        self.assertEqual(result['tests'][1]['title_path'], ['account', '[PARAMETERIZED_TEST]'])
        self.assertEqual(result['tests'][1]['case_index'], 1)
        self.assertEqual(result['tests'][1]['failure_class'], 'TYPE_ERROR')
        self.assertEqual(result['redacted_titles'], 1)
        self.assertNotIn('RAW-CANARY', json.dumps(result))

    def test_vitest_adapter(self):
        # Synthetic Task objects and a stub base reporter; no Vitest/app execution.
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            adapter = base / 'reporter.mjs'
            shutil.copyfile(ROOT / 'frontend/ci-evidence-reporter.mjs', adapter)
            package = base / 'node_modules/vitest'
            package.mkdir(parents=True)
            (package / 'package.json').write_text(json.dumps({'type': 'module', 'exports': {'./reporters': './reporters.mjs'}}))
            (package / 'reporters.mjs').write_text('export class JsonReporter { async onFinished(files) { this.finished = files; } }')
            script = """
                const {default: Reporter} = await import(process.argv[1]);
                const test = {type:'test', name:'RAW-CANARY', each:true, meta:{},
                    result:{errors:[{name:'TypeError', message:'RAW-CANARY', stack:'RAW-CANARY'}, {name:'RAW-CANARY'}]}};
                const files = [{tasks:[{type:'suite', name:'RAW-CANARY', each:true, tasks:[test]}]}];
                const reporter = new Reporter();
                await reporter.onFinished(files, [], null);
                console.log(JSON.stringify({meta:test.meta.ciEvidence,
                    preserved:reporter.finished === files && test.name === 'RAW-CANARY'}));
            """
            completed = subprocess.run(['node', '--input-type=module', '-e', script, adapter.as_uri()], capture_output=True, timeout=20, check=True)
            self.assertNotIn(b'RAW-CANARY', completed.stdout)
            value = json.loads(completed.stdout)
            self.assertEqual(value['meta'], {'titlePath': ['[PARAMETERIZED_TEST]', '[PARAMETERIZED_TEST]'], 'errorNames': ['TypeError']})
            self.assertTrue(value['preserved'])

    def test_invalid_values(self):
        for field, value in [('status', 'RAW-CANARY'), ('duration', float('nan')),
                             ('duration', -1), ('duration', True), ('title', {}), ('ancestorTitles', 'bad')]:
            with self.subTest(field=field):
                fixture = json.loads((FIXTURES / 'vitest-evidence.json').read_text())
                fixture['testResults'][0]['assertionResults'][0][field] = value
                with tempfile.TemporaryDirectory() as folder:
                    output = Path(folder) / 'evidence.json'
                    self.assertFalse(self.evidence.write(fixture, 'vitest', ROOT, output))
                    result = json.loads(output.read_text())
                    self.assertEqual(result['error'], 'EVIDENCE_INVALID')
                    self.assertEqual(result['tests'], [])
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'missing.json'
            self.assertFalse(self.evidence.write(None, 'vitest', ROOT, output))
            self.assertEqual(json.loads(output.read_text())['error'], 'EVIDENCE_UNAVAILABLE')

    def test_runner_integration(self):
        frontend = load('frontend_runner', 'run-frontend-tests.py')
        ux = load('ux_runner', 'run-ux-e2e.py')
        with tempfile.TemporaryDirectory() as folder:
            summary = Path(folder) / 'counts.json'
            def fake_vitest(command, **kwargs):
                report = Path(next(arg.split('=', 1)[1] for arg in command if arg.startswith('--outputFile=')))
                report.write_text(json.dumps(self.vitest))
                return subprocess.CompletedProcess(command, 1, b'RAW-CANARY', b'RAW-CANARY')
            with patch.object(sys, 'argv', ['runner', '--output', str(summary)]), patch.object(frontend.subprocess, 'run', side_effect=fake_vitest), contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(frontend.main(), 1)
            self.assertNotIn('RAW-CANARY', stdout.getvalue())
            self.assertEqual(json.loads(summary.read_text())['counts']['numTotalTests'], 4)
            self.assertEqual(len(json.loads((Path(folder) / 'frontend-test-evidence.json').read_text())['tests']), 4)
            with patch.dict(os.environ, {'RUNNER_TEMP': folder}), patch.object(ux.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, json.dumps(self.playwright).encode(), b'RAW-CANARY')), contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(ux.main(), 1)
            self.assertNotIn('RAW-CANARY', stdout.getvalue())
            self.assertEqual(json.loads(stdout.getvalue())['counts']['flaky'], 1)
            self.assertEqual(len(json.loads((Path(folder) / 'ux-test-evidence.json').read_text())['tests']), 4)
            with patch.object(self.evidence.Path, 'write_text', side_effect=OSError('RAW-CANARY')), contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertFalse(self.evidence.write(self.vitest, 'vitest', ROOT, Path(folder) / 'blocked.json'))
            self.assertNotIn('RAW-CANARY', stdout.getvalue())
            self.assertIn('EVIDENCE_WRITE_FAILED', stdout.getvalue())
            # Valid counts still determine PASS even if diagnostic data is malformed.
            self.vitest.update(success=True, numTotalTests=1, numPassedTests=1,
                               numFailedTests=0, numPendingTests=0, numTodoTests=0,
                               numPassedTestSuites=1, numFailedTestSuites=0)
            self.vitest['testResults'][0]['assertionResults'][0]['status'] = 'invalid'
            def successful_vitest(command, **kwargs):
                completed = fake_vitest(command, **kwargs)
                completed.returncode = 0
                return completed
            with patch.object(sys, 'argv', ['runner', '--output', str(summary)]), patch.object(frontend.subprocess, 'run', side_effect=successful_vitest), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(frontend.main(), 0)
            self.assertTrue(json.loads(summary.read_text())['passed'])
            self.assertEqual(json.loads((Path(folder) / 'frontend-test-evidence.json').read_text())['error'], 'EVIDENCE_INVALID')


if __name__ == '__main__':
    unittest.main()
