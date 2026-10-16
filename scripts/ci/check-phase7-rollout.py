#!/usr/bin/env python3
"""Require a fresh verified binding for any change from the grandfathered dev target."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
CHART = ROOT/'deploy/helm/virtual-room'
_s = importlib.util.spec_from_file_location('ci_rollout_guard', ROOT/'scripts/load/phase7-rollout-guard.py')
g = importlib.util.module_from_spec(_s); _s.loader.exec_module(g)


def check(root=ROOT, now=None):
    now = time.time() if now is None else now
    chart = root/'deploy/helm/virtual-room'
    result = subprocess.run(['helm', 'template', 'virtual-room-dev', str(chart), '-n', 'virtual-room-dev',
        '-f', str(root/'deploy/envs/dev/virtual-room-values.yaml'), '--set', 'phase7RolloutGuard.inspectTarget=true'], capture_output=True, timeout=30)
    if result.returncode:
        error = g.GuardFailure('target')
        error.diagnostic = g.p.diagnostics.safe_diagnostic(g.p.diagnostics.exception_diagnostic(
            subprocess.CalledProcessError(result.returncode, ['helm'], stderr=result.stderr)))
        raise error
    targets = re.findall(rb'^# phase7-rollout-target: ([0-9a-f]{64})$', result.stdout, re.M)
    if len(targets) != 1: g.reject('target')
    target = targets[0].decode()
    policy = g.adapter.read_json(root/'scripts/ci/phase7-rollout-policy.json', 4096)
    if target == policy['grandfathered_target_sha256'] and b'kind: Job\n' not in result.stdout:
        base = os.environ.get('PHASE7_ROLLOUT_BASE_REVISION')
        if os.environ.get('GITHUB_EVENT_NAME') == 'pull_request' and not base: g.reject('target')
        if base:
            if not re.fullmatch('[0-9a-f]{40}', base): g.reject('target')
            # Grandfathering cannot be reused to bypass a later profile3 -> profile2 rollback.
            for name, expected in policy['grandfathered_files'].items():
                previous = subprocess.run(['git', 'show', base+':'+name], cwd=root, capture_output=True, timeout=10)
                if previous.returncode or g.sha(previous.stdout) != expected: g.reject('target')
        return dict(passed=True, mode='unchanged_legacy_target', enforced_live=False, target_sha256=target)
    if b'kind: Job\n' not in result.stdout or b'argocd.argoproj.io/hook: PreSync' not in result.stdout:
        g.reject('target')
    binding = g.adapter.read_json(chart/'files/phase7-rollout-binding.json', 262144)
    g.checked(binding, target, now)
    candidates = list((root/'docs/evidence/phase7-single-pod').glob('*/controller-receipt.json'))
    receipts = [f for f in candidates if g.sha(g.p.retention.safe_bytes(f)) == binding['controller_receipt_sha256']]
    if len(receipts) != 1: g.reject('receipt')
    # Tracked evidence directories need not be private. Reopen only reviewed safe files in a private copy.
    with tempfile.TemporaryDirectory(prefix='phase7-ci-receipt-') as directory:
        for name in ('preserved-spans.json', 'preservation-manifest.json'):
            raw = g.p.retention.safe_bytes(receipts[0].parent/name)
            if len(raw) > 32*1024*1024: g.reject('receipt')
            (Path(directory)/name).write_bytes(raw)
        ttl = int(g.timestamp(binding['expires_at']) - g.timestamp(binding['observed_at']))
        expected = g.prepare(directory, receipts[0], binding['spec'], binding['source_profile'], binding['collector_image'],
                             binding['pod'], target, ttl=ttl, now=now)
    if expected != binding: g.reject('receipt')
    return dict(passed=True, mode='presync_candidate_verified', enforced_live=False, target_sha256=target)


def main():
    try: report = check()
    except Exception as error:
        report = dict(passed=False, code=error.code if isinstance(error, (g.GuardFailure, g.p.PreservationFailure)) else 'rollout_guard_input',
                      diagnostic=g.p.diagnostics.safe_diagnostic(getattr(error, 'diagnostic', g.p.diagnostics.exception_diagnostic(error))))
    print(json.dumps(report))
    return 0 if report['passed'] else 2


if __name__ == '__main__': sys.exit(main())
