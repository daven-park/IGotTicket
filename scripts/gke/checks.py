"""Publish aggregate synthetic checks only; never print assertion values or raw output."""
import contextlib
import io
import json
from pathlib import Path
import unittest

if __name__ == '__main__':
    private = io.StringIO()
    with contextlib.redirect_stdout(private), contextlib.redirect_stderr(private):
        suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent), pattern='test_*.py')
        result = unittest.TextTestRunner(stream=private).run(suite)
    print(json.dumps({'gke_cicd_tests': result.testsRun, 'failures': len(result.failures),
                      'errors': len(result.errors), 'passed': result.wasSuccessful()}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
