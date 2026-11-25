#!/usr/bin/env python3
"""Run the implemented UX journeys without exposing browser/assertion output."""
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
result = {'passed': False, 'error': 'BROWSER_REPORT_UNAVAILABLE'}
try:
    run = subprocess.run(['npx', 'playwright', 'test', 'booking-room-queue.spec.ts', 'external-concerts.spec.ts', '--reporter=json', '--trace=off'], cwd=root / 'frontend', capture_output=True, timeout=600)
    report = json.loads(run.stdout)
    stats = report['stats']
    counts = {key: stats[key] for key in ('expected', 'unexpected', 'flaky', 'skipped')}
    result = {'passed': run.returncode == 0 and counts['expected'] > 0 and not any(counts[key] for key in ('unexpected', 'flaky', 'skipped')), 'counts': counts, 'process_exit': run.returncode}
except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
    pass
print(json.dumps(result))
sys.exit(0 if result['passed'] else 1)
