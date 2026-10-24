#!/usr/bin/env python3
"""Check tracked receipts or reviewed external runtime-binding deployment intent."""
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


def approved_guard_image(root, declared):
    """Bind external mode to the published image and unchanged thirteen reviewed sources."""
    contract = g.adapter.read_json(root/'deploy/candidates/phase7-guard-check/contract.json', 65536)
    path = contract.get('publication_evidence', '')
    if not isinstance(path, str) or not re.fullmatch(
            r'docs/evidence/phase7-single-pod/guard-ci-publication-[1-9][0-9]*/ci-publication-summary\.json', path):
        g.reject('receipt')
    publication = g.adapter.read_json(root/path, 65536)
    directory = (root/path).parent
    observer_spec = importlib.util.spec_from_file_location('external_guard_observer', root/'scripts/load/phase7-guard-observer.py')
    observer = importlib.util.module_from_spec(observer_spec); observer_spec.loader.exec_module(observer)
    if observer.PUBLICATION != root/path: g.reject('receipt')
    image_spec = importlib.util.spec_from_file_location('external_guard_builder', root/'scripts/load/build-phase7-guard-image.py')
    image = importlib.util.module_from_spec(image_spec); image_spec.loader.exec_module(image)
    candidate, lock, checksum = image.candidate(root)
    if (contract.get('guard_image') != declared or publication.get('guard_image') != declared
            or publication.get('candidate_sha256') != checksum
            or any(publication.get(key) is not True for key in ('passed','pushed','manifest_hash_verified','pulled_artifact_verified','temporary_registry_config_removed'))
            or publication.get('stage') != 'complete'
            or not re.fullmatch('[0-9a-f]{40}', publication.get('source_revision', ''))
            or declared != publication.get('tag', '') + '@' + publication.get('registry_digest', '')):
        g.reject('receipt')
    expected_modules = {name: candidate['source_sha256']['scripts/load/'+name] for name in image.MODULES}
    def probe(proof):
        runtime = proof.get('runtime_probe', {})
        return (proof.get('passed') is True and proof.get('candidate_sha256') == checksum
            and proof.get('source_sha256') == candidate['source_sha256'] and proof.get('inputs') == lock
            and runtime.get('passed') is True and runtime.get('uid') == 65532 and runtime.get('gid') == 65532
            and runtime.get('module_sha256') == expected_modules
            and runtime.get('kubectl_binary_sha256') == lock['kubectl_binary_sha256']
            and runtime.get('kubectl_version') == lock['kubectl_version']
            and runtime.get('root_write_blocked') is True and runtime.get('kubeconfig_empty') is True
            and runtime.get('write_errno') == 30 and re.fullmatch(r'3\.12\.[0-9]+', runtime.get('python_version',''))
            and image.native_verified(proof.get('native_client'))
            and image.native_output_verified(proof.get('native_output'))
            and image.native_network_verified(proof.get('native_network'))
            and proof.get('native_network_removed') is True and proof.get('private_build_directory_removed') is True
            and not proof.get('cleanup_failed'))
    prepared = g.adapter.read_json(directory/'ci-preparation-summary.json', 65536)
    vm = g.adapter.read_json(root/candidate['validation_evidence'], 65536)
    if (not probe(prepared) or not probe(vm) or vm.get('local_image_retained') is not False
            or prepared.get('source_revision') != publication['source_revision']
            or prepared.get('local_image_id') != publication.get('local_image_id')):
        g.reject('receipt')
    return declared


def external_intent(rendered, target, chart, root=ROOT):
    """Static proof only. The approved operator and live PreSync own fresh provenance."""
    jobs = [part for part in rendered.split(b'---\n') if re.search(rb'^kind: Job$', part, re.M)]
    if len(jobs) != 1: g.reject('target')
    job = jobs[0]
    def annotation(key):
        matches = re.findall(rb'^    phase7\.virtual-room/' + key.encode() + rb': ("[^"\r\n]+")$', job, re.M)
        if len(matches) != 1: g.reject('target')
        return json.loads(matches[0])
    if annotation('binding-mode') != 'externalConfigMap': g.reject('target')
    name = annotation('external-binding-config-map')
    pod = annotation('source-pod-name'); uid = annotation('source-pod-uid')
    if (not re.fullmatch(r'virtual-room-dev-backend-[a-z0-9]+-[a-z0-9]+', pod) or len(pod) > 253
            or not re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', uid)):
        g.reject('target')
    expected = 'phase7-preservation-approved-' + target[:12] + '-' + uid.replace('-', '')[:12]
    if name != expected: g.reject('target')
    if (chart/'files/phase7-rollout-binding.json').exists() or b'binding.json:' in rendered:
        g.reject('receipt')
    if (b'configMap: {name: ' + name.encode() + b'}') not in job: g.reject('target')
    if rendered.count(('resourceNames: ["' + pod + '"]').encode()) != 2: g.reject('target')
    if (b'--target-sha256, ' + target.encode() + b']') not in job: g.reject('target')
    images = re.findall(rb'^          image: ([a-z0-9./:_-]+@sha256:[0-9a-f]{64})$', job, re.M)
    if len(images) != 1: g.reject('target')
    approved_guard_image(root, images[0].decode())
    for required in (b'argocd.argoproj.io/hook: PreSync', b'backoffLimit: 0', b'activeDeadlineSeconds: 120',
                     b'command: [python3, /opt/guard/phase7-rollout-guard.py]',
                     b'serviceAccountName: virtual-room-dev-preservation-guard', b'restartPolicy: Never',
                     b'runAsNonRoot: true', b'runAsUser: 65532', b'runAsGroup: 65532',
                     b'readOnlyRootFilesystem: true', b'allowPrivilegeEscalation: false',
                     b'capabilities: {drop: [ALL]}', b'mountPath: /etc/guard, readOnly: true'):
        if required not in job: g.reject('target')
    if b'optional: true' in job: g.reject('target')
    roles = [part for part in rendered.split(b'---\n') if re.search(rb'^kind: Role$', part, re.M)]
    if len(roles) != 1: g.reject('target')
    rules = ('rules:\n  - apiGroups: [""]\n    resources: [pods]\n    resourceNames: ["'+pod+'"]\n    verbs: [get]\n'
        '  - apiGroups: [""]\n    resources: [pods/exec]\n    resourceNames: ["'+pod+'"]\n    verbs: [get, create]').encode()
    if not roles[0].rstrip().endswith(rules): g.reject('target')
    return dict(passed=True, mode='external_binding_intent_verified', enforced_live=False,
        target_sha256=target, external_binding_config_map=name, source_pod_name=pod, source_pod_uid=uid,
        guard_image=images[0].decode(), binding_provenance='operator_receipt_required',
        runtime_binding='NOT_VERIFIED', rollout_ready=False)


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
    if b'phase7.virtual-room/binding-mode: "externalConfigMap"' in result.stdout:
        return external_intent(result.stdout, target, chart, root=root)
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
