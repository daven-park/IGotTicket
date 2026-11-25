#!/usr/bin/env python3
"""Run frontend tests without persisting test output or assertion payloads."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
write_evidence = runpy.run_path(str(ROOT / 'scripts/ci/test-evidence.py'))['write']
COUNTERS = ('numTotalTests', 'numPassedTests', 'numFailedTests', 'numPendingTests', 'numTodoTests', 'numTotalTestSuites', 'numPassedTestSuites', 'numFailedTestSuites')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = {'passed': False, 'error': 'TEST_REPORT_UNAVAILABLE'}
    raw = None
    try:
        with tempfile.TemporaryDirectory(prefix='frontend-tests-') as directory:
            report = Path(directory) / 'result.json'
            completed = subprocess.run(['npm', 'run', 'test:coverage', '--', '--reporter=./ci-evidence-reporter.mjs', f'--outputFile={report}'], cwd=ROOT / 'frontend', capture_output=True, timeout=600)
            result['process_exit'] = completed.returncode
            result['stdout_bytes'] = len(completed.stdout)
            result['stderr_bytes'] = len(completed.stderr)
            if report.is_file():
                raw = json.loads(report.read_text())
                counts = {key: raw[key] for key in COUNTERS}
                result['failed_files'] = sorted({str(Path(item['name']).relative_to(ROOT)).replace('\\', '/') for item in raw.get('testResults', []) if item.get('status') == 'failed' and Path(item['name']).is_relative_to(ROOT)})
                if any(type(value) is not int or value < 0 for value in counts.values()):
                    raise ValueError('INVALID_TEST_COUNTS')
                passed = (completed.returncode == 0 and raw.get('success') is True and counts['numTotalTests'] > 0
                          and counts['numFailedTests'] == 0 and counts['numPendingTests'] == 0 and counts['numTodoTests'] == 0
                          and counts['numFailedTestSuites'] == 0 and counts['numPassedTests'] == counts['numTotalTests'])
                result = result | {'counts': counts, 'passed': passed, 'error': None if passed else 'TESTS_FAILED'}
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        result = {'passed': False, 'error': 'TEST_RUN_OR_REPORT_FAILED'}
    write_evidence(raw, 'vitest', ROOT, args.output.parent / 'frontend-test-evidence.json')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
