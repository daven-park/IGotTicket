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
    cleanup = g.adapter.read_json(directory/'ci-cleanup-summary.json', 65536)
    workflow = g.adapter.read_json(directory/'ci-workflow-summary.json', 65536)
    reviewed = g.adapter.read_json(directory/'source-review-summary.json', 65536)
    if (cleanup.get('passed') is not True or cleanup.get('stage') != 'cleanup'
            or workflow.get('passed') is not True or workflow.get('first_failed_stage') is not None
            or workflow.get('stages') != dict.fromkeys(('context','prepare','auth','sdk','publish'),'success')
            or reviewed.get('passed') is not True or reviewed.get('source_revision') != publication['source_revision']
            or reviewed.get('candidate_sha256') != checksum or reviewed.get('source_files_matched') != 13
            or reviewed.get('native_cases_passed') != 15 or reviewed.get('smoke_cases_passed') != 7
            or reviewed.get('explicit_subnet_verified') is not True or reviewed.get('image_config_matched') is not True):
        g.reject('receipt')
    return declared


def rendered_documents(raw):
    """Safe YAML semantics with duplicate/alias and bounded composition rejection."""
    import yaml
    if type(raw) is not bytes or len(raw) > 4*1024*1024: g.reject('target')
    class StrictLoader(yaml.SafeLoader):
        def __init__(self, stream):
            self.depth = 0; self.nodes = 0
            super().__init__(stream)
        def compose_node(self, parent, index):
            self.depth += 1; self.nodes += 1
            try:
                if self.depth > 64 or self.nodes > 100000 or self.check_event(yaml.AliasEvent): g.reject('target')
                return super().compose_node(parent, index)
            finally: self.depth -= 1
        def construct_mapping(self, node, deep=False):
            result = {}
            for key_node, value_node in node.value:
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, str) or key in result: g.reject('target')
                result[key] = self.construct_object(value_node, deep=deep)
            return result
    result = []
    try:
        for value in yaml.load_all(raw, Loader=StrictLoader):
            if value is None: continue
            if len(result) >= 64 or not isinstance(value, dict) or not isinstance(value.get('kind'), str): g.reject('target')
            result.append(value)
    except yaml.YAMLError: g.reject('target')
    return result


def external_intent(rendered, target, chart, root=ROOT, documents=None):
    """Validate effective resource structures; comments cannot establish guard behavior."""
    documents = rendered_documents(rendered) if documents is None else documents
    hooks = [v for v in documents if v.get('metadata', {}).get('annotations', {}).get('argocd.argoproj.io/hook') == 'PreSync']
    if len(hooks) != 4 or {v['kind'] for v in hooks} != {'ServiceAccount','Role','RoleBinding','Job'}: g.reject('target')
    by_kind = {v['kind']: v for v in hooks}; job = by_kind['Job']; namespace = 'virtual-room-dev'
    guard_name = namespace+'-preservation-guard'
    annotations = job['metadata']['annotations']
    if annotations.get('phase7.virtual-room/binding-mode') != 'externalConfigMap': g.reject('target')
    name = annotations.get('phase7.virtual-room/external-binding-config-map')
    pod = annotations.get('phase7.virtual-room/source-pod-name'); uid = annotations.get('phase7.virtual-room/source-pod-uid')
    if (not isinstance(pod, str) or not re.fullmatch(r'virtual-room-dev-backend-[a-z0-9]+-[a-z0-9]+', pod) or len(pod) > 253
            or not isinstance(uid, str) or not re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', uid)):
        g.reject('target')
    expected = 'phase7-preservation-approved-' + target[:12] + '-' + uid.replace('-', '')[:12]
    if name != expected: g.reject('target')
    for kind, api in (('ServiceAccount','v1'),('Role','rbac.authorization.k8s.io/v1'),('RoleBinding','rbac.authorization.k8s.io/v1'),('Job','batch/v1')):
        value = by_kind[kind]; meta = value.get('metadata', {}); ann = meta.get('annotations', {})
        if (value.get('apiVersion') != api or meta.get('name') != guard_name or meta.get('namespace', namespace) != namespace
                or ann.get('argocd.argoproj.io/sync-wave') != ('-10' if kind == 'Job' else '-20')
                or ann.get('argocd.argoproj.io/hook-delete-policy') != 'BeforeHookCreation'):
            g.reject('target')
    privileged = {'ServiceAccount','Role','RoleBinding','Job','ClusterRole','ClusterRoleBinding'}
    if len([v for v in documents if v['kind'] in privileged]) != 4: g.reject('target')
    if (chart/'files/phase7-rollout-binding.json').exists() or any(
            v['kind'] == 'ConfigMap' and ('binding.json' in v.get('data', {}) or v.get('metadata', {}).get('name') == name) for v in documents):
        g.reject('receipt')
    if by_kind['ServiceAccount'].get('automountServiceAccountToken') is not False: g.reject('target')
    rules = [dict(apiGroups=[''], resources=[resource], resourceNames=[pod], verbs=verbs)
        for resource, verbs in (('pods',['get']),('pods/exec',['get','create']))]
    if by_kind['Role'].get('rules') != rules: g.reject('target')
    if (by_kind['RoleBinding'].get('subjects') != [dict(kind='ServiceAccount',name=guard_name,namespace=namespace)]
            or by_kind['RoleBinding'].get('roleRef') != dict(apiGroup='rbac.authorization.k8s.io',kind='Role',name=guard_name)):
        g.reject('target')
    spec = job.get('spec', {})
    if set(spec) != {'backoffLimit','activeDeadlineSeconds','template'} or spec.get('backoffLimit') != 0 or spec.get('activeDeadlineSeconds') != 120:
        g.reject('target')
    if set(spec['template']) != {'spec'}: g.reject('target')
    ps = spec['template']['spec']
    if (set(ps) != {'serviceAccountName','automountServiceAccountToken','restartPolicy','securityContext','containers','volumes'}
            or ps.get('serviceAccountName') != guard_name or ps.get('automountServiceAccountToken') is not True
            or ps.get('restartPolicy') != 'Never' or ps.get('securityContext') != dict(runAsNonRoot=True,runAsUser=65532,runAsGroup=65532,seccompProfile=dict(type='RuntimeDefault'))):
        g.reject('target')
    containers = ps.get('containers')
    if not isinstance(containers, list) or len(containers) != 1: g.reject('target')
    container = containers[0]
    if (set(container) != {'name','image','command','args','env','securityContext','resources','volumeMounts'}
            or container.get('name') != 'guard'
            or container.get('command') != ['python3','/opt/guard/phase7-rollout-guard.py']
            or container.get('args') != ['check','--binding','/etc/guard/binding.json','--target-sha256',target]
            or container.get('env') != [dict(name=name,value=value) for name,value in (('KUBECONFIG','/dev/null'),('HOME','/tmp'),('PYTHONDONTWRITEBYTECODE','1'))]
            or container.get('securityContext') != dict(readOnlyRootFilesystem=True,allowPrivilegeEscalation=False,capabilities=dict(drop=['ALL']))
            or container.get('resources') != dict(requests=dict(cpu='50m',memory='64Mi'),limits=dict(cpu='250m',memory='192Mi'))
            or container.get('volumeMounts') != [dict(name='binding',mountPath='/etc/guard',readOnly=True),dict(name='scratch',mountPath='/tmp')]
            or ps.get('volumes') != [dict(name='binding',configMap=dict(name=name)),dict(name='scratch',emptyDir=dict(sizeLimit='8Mi'))]):
        g.reject('target')
    approved_guard_image(root, container['image'])
    return dict(passed=True, mode='external_binding_intent_verified', enforced_live=False,
        target_sha256=target, external_binding_config_map=name, source_pod_name=pod, source_pod_uid=uid,
        guard_image=container['image'], binding_provenance='operator_receipt_required',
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
    documents = rendered_documents(result.stdout)
    jobs = [value for value in documents if value['kind'] == 'Job']
    policy = g.adapter.read_json(root/'scripts/ci/phase7-rollout-policy.json', 4096)
    if target == policy['grandfathered_target_sha256'] and not jobs:
        base = os.environ.get('PHASE7_ROLLOUT_BASE_REVISION')
        if os.environ.get('GITHUB_EVENT_NAME') == 'pull_request' and not base: g.reject('target')
        if base:
            if not re.fullmatch('[0-9a-f]{40}', base): g.reject('target')
            # Grandfathering cannot be reused to bypass a later profile3 -> profile2 rollback.
            for name, expected in policy['grandfathered_files'].items():
                previous = subprocess.run(['git', 'show', base+':'+name], cwd=root, capture_output=True, timeout=10)
                if previous.returncode or g.sha(previous.stdout) != expected: g.reject('target')
        return dict(passed=True, mode='unchanged_legacy_target', enforced_live=False, target_sha256=target)
    if len(jobs) != 1 or jobs[0].get('metadata', {}).get('annotations', {}).get('argocd.argoproj.io/hook') != 'PreSync':
        g.reject('target')
    if jobs[0].get('metadata', {}).get('annotations', {}).get('phase7.virtual-room/binding-mode') == 'externalConfigMap':
        return external_intent(result.stdout, target, chart, root=root, documents=documents)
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
