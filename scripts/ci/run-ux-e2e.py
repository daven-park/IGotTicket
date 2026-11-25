#!/usr/bin/env python3
"""Run the implemented UX journeys without exposing browser/assertion output."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[2]
write_evidence = runpy.run_path(str(root / 'scripts/ci/test-evidence.py'))['write']


def main():
    result = {'passed': False, 'error': 'BROWSER_REPORT_UNAVAILABLE'}
    report = None
    try:
        run = subprocess.run(['npx', 'playwright', 'test', 'booking-room-queue.spec.ts', 'external-concerts.spec.ts', '--reporter=json', '--trace=off'], cwd=root / 'frontend', capture_output=True, timeout=600)
        report = json.loads(run.stdout)
        stats = report['stats']
        counts = {key: stats[key] for key in ('expected', 'unexpected', 'flaky', 'skipped')}
        result = {'passed': run.returncode == 0 and counts['expected'] > 0 and not any(counts[key] for key in ('unexpected', 'flaky', 'skipped')), 'counts': counts, 'process_exit': run.returncode}
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        pass
    write_evidence(report, 'playwright', root, Path(os.environ.get('RUNNER_TEMP', tempfile.gettempdir())) / 'ux-test-evidence.json')
    print(json.dumps(result))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
