#!/usr/bin/env python3
"""Read-only, allowlisted Argo/Job evidence. Observation success is not rollout approval."""
import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
PUBLICATION = ROOT/'docs/evidence/phase7-single-pod/guard-ci-publication-40088977896/ci-publication-summary.json'
POLICY = ROOT/'scripts/ci/phase7-rollout-policy.json'
CONTEXT = 'gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev'
NAMESPACE = 'virtual-room-dev'
APP = 'virtual-room-dev'
JOB = APP + '-preservation-guard'
SELECTOR = 'app.kubernetes.io/instance=virtual-room-dev,app.kubernetes.io/component=backend'
_spec = importlib.util.spec_from_file_location('guard_observation_diagnostics', Path(__file__).with_name('phase7-diagnostics.py'))
diagnostics = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(diagnostics)
REASONS = frozenset(('Completed', 'Error', 'OOMKilled', 'DeadlineExceeded', 'BackoffLimitExceeded',
    'ErrImagePull', 'ImagePullBackOff', 'InvalidImageName', 'CrashLoopBackOff', 'CreateContainerConfigError',
    'CreateContainerError', 'RunContainerError', 'ContainerCreating', 'PodInitializing', 'Unschedulable', 'Evicted'))
GUARD_CODES = frozenset('rollout_guard_' + x for x in ('input', 'receipt', 'expired', 'target', 'source', 'changed', 'budget', 'client_config')) | frozenset(
    'preservation_' + x for x in 'input destination snapshot identity_changed inventory_changed counters_changed counter_unknown counter_mismatch metrics_missing metrics_invalid read size line schema unknown_nonce duplicate duplicate_conflict capacity partial_tail coverage roles budget evidence_write evidence_verify'.split())


class Failure(ValueError):
    def __init__(self, code):
        self.code = 'guard_observer_' + code
        super().__init__(self.code)


def require(ok, code='contract'):
    if not ok: raise Failure(code)


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'json'); value[key] = item
    return value


def decoded(raw, limit=4*1024*1024):
    require(type(raw) is bytes and len(raw) <= limit, 'size')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: require(False, 'json'))


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def checked(value, pattern, code='contract'):
    require(isinstance(value, str) and re.fullmatch(pattern, value), code); return value


def name(value): return checked(value, r'[a-z0-9][a-z0-9.-]{0,252}')
def uid(value): return checked(value, r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
def revision(value): return checked(value, '[0-9a-f]{40}', 'revision')
def image(value): return checked(value, r'[a-z0-9./:_-]+@sha256:[0-9a-f]{64}')


def stamp(value):
    checked(value, r'[0-9TZ:.+-]{20,35}')
    parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(parsed.utcoffset() == dt.timedelta(0)); return value


def number(value, maximum=2**31-1):
    require(type(value) is int and 0 <= value <= maximum); return value


def choice(value, allowed): return value if isinstance(value, str) and value in allowed else 'UNKNOWN'


def items(value):
    require(isinstance(value, dict) and isinstance(value.get('items'), list))
    require(not value.get('metadata', {}).get('continue'), 'pagination')
    return value['items']


class Kubectl:
    """Only fixed read operations below; no shell, exec, writes, contexts or credentials from input."""
    def __init__(self, budget=90): self.deadline = time.monotonic() + budget
    def command(self, namespace, args):
        require(namespace in ('argocd', NAMESPACE))
        remaining = min(10, self.deadline - time.monotonic())
        require(remaining > 0, 'budget')
        result = subprocess.run(['kubectl', '--context', CONTEXT, '--request-timeout=8s', '-n', namespace, *args],
            capture_output=True, timeout=remaining, check=True)
        require(len(result.stdout) <= 4*1024*1024, 'size')
        return result.stdout
    def get(self, namespace, resource, *args, optional=False):
        self.last_read_resource = choice(resource, {'pods', 'pod', 'applications', 'application', 'appproject', 'deployment', 'deployments', 'networkpolicies', 'job', 'events'})
        raw = self.command(namespace, ['get', resource, *args, *(['--ignore-not-found'] if optional else []), '-o', 'json'])
        return None if optional and not raw.strip() else decoded(raw)
    def log(self, pod):
        return self.command(NAMESPACE, ['logs', name(pod), '-c', 'guard', '--tail=1', '--limit-bytes=4096', '--timestamps=false'])


def backend(kube):
    pods = items(kube.get(NAMESPACE, 'pods', '-l', SELECTOR, '--chunk-size=2'))
    require(len(pods) == 1, 'backend_count')
    pod = pods[0]; require(not pod['metadata'].get('deletionTimestamp'), 'backend_changed')
    statuses = {s['name']: s for s in pod['status'].get('containerStatuses', [])}
    containers = {c['name']: c for c in pod['spec']['containers']}
    require(set(statuses) == set(containers) == {'backend', 'phase7-collector'}, 'backend_unhealthy')
    result = dict(name=name(pod['metadata']['name']), uid=uid(pod['metadata']['uid']),
        template_spec_sha256=sha(pod['spec']), containers=[])
    for key in ('backend', 'phase7-collector'):
        status = statuses[key]; running = status.get('state', {}).get('running')
        require(status.get('ready') is True and type(status.get('restartCount')) is int and status['restartCount'] == 0 and running
            and status.get('lastState', {}).get('terminated', {}).get('reason') != 'OOMKilled', 'backend_unhealthy')
        result['containers'].append(dict(name=key, image=image(containers[key]['image']),
            container_id=checked(status['containerID'], r'containerd://[0-9a-f]{64}'),
            started_at=stamp(running['startedAt']), ready=True, restart_count=0))
    return result


def baseline(kube):
    before = backend(kube)
    applications = items(kube.get('argocd', 'applications', APP, 'echo-dev'))
    require(len(applications) == 2)
    apps = []
    for app in applications:
        aname = app['metadata']['name']; require(aname in (APP, 'echo-dev'))
        spec = app['spec']; status = app.get('status', {})
        require(spec['source']['targetRevision'] == 'develop', 'application_policy')
        retry_limit = spec.get('syncPolicy', {}).get('retry', {}).get('limit')
        require(retry_limit is None or type(retry_limit) is int and 0 <= retry_limit <= 10, 'application_policy')
        apps.append(dict(name=aname, uid=uid(app['metadata']['uid']), source_sha256=sha(spec['source']),
            sync_policy_sha256=sha(spec.get('syncPolicy', {})),
            retry_limit=retry_limit,
            sync=choice(status.get('sync', {}).get('status'), {'Synced', 'OutOfSync', 'Unknown'}),
            health=choice(status.get('health', {}).get('status'), {'Healthy', 'Progressing', 'Degraded', 'Missing', 'Unknown'}),
            revision=revision(status['sync']['revision'])))
    project = kube.get('argocd', 'appproject', APP)
    server = kube.get('argocd', 'deployment', 'argocd-server')
    versions = [c['image'] for c in server['spec']['template']['spec']['containers'] if c['name'] in ('server', 'argocd-server')]
    require(len(versions) == 1, 'argo_container')
    version = checked(versions[0], r'(?:quay.io/argoproj/argocd|ghcr.io/argoproj/argo-cd):v[0-9][0-9A-Za-z.+_-]*(?:@sha256:[0-9a-f]{64})?')
    deployment = kube.get(NAMESPACE, 'deployment', APP+'-backend')
    require(deployment['spec']['replicas'] == 1, 'backend_count')
    require(deployment['spec']['selector']['matchLabels'] == dict(part.split('=') for part in SELECTOR.split(',')), 'backend_selector')
    policies = items(kube.get(NAMESPACE, 'networkpolicies', '--chunk-size=100'))
    after = backend(kube); require(before == after, 'backend_changed')
    require(all(a['sync'] == 'Synced' and a['health'] == 'Healthy' for a in apps), 'application_unhealthy')
    publication = decoded(PUBLICATION.read_bytes(), 65536); policy = decoded(POLICY.read_bytes(), 4096)
    require(publication.get('passed') is True and publication.get('pushed') is True and publication.get('pulled_artifact_verified') is True, 'publication')
    return dict(guard_image=image(publication['guard_image']), target_sha256=checked(policy['grandfathered_target_sha256'], '[0-9a-f]{64}'),
        schema=1, passed=True, mode='baseline', observed_at=dt.datetime.now(dt.timezone.utc).isoformat(),
        backend=before, deployment=dict(name=name(deployment['metadata']['name']), uid=uid(deployment['metadata']['uid']),
            replicas=1, pod_template_sha256=sha(deployment['spec']['template'])), applications=apps,
        argo_image=version, project_spec_sha256=sha(project['spec']),
        project_guard_kinds_allowed={kind: {'group': group, 'kind': kind} in project['spec'].get('namespaceResourceWhitelist', [])
            for kind, group in (('ServiceAccount', ''), ('Job', 'batch'), ('Role', 'rbac.authorization.k8s.io'), ('RoleBinding', 'rbac.authorization.k8s.io'))},
        network_policies=[dict(name=name(p['metadata']['name']), spec_sha256=sha(p['spec'])) for p in policies],
        read_only=True, raw_output_stored=False, rollout_ready=False)


def fixed_indicators(text):
    """Messages remain in RAM. Output uses fixed vocabulary only."""
    text = text.lower()
    return [code for code, words in (
        ('permission_denied', ('forbidden', 'unauthorized', 'permission denied')),
        ('image_pull', ('errimagepull', 'imagepullbackoff', 'failed to pull image')),
        ('scheduling', ('unschedulable', 'failedscheduling')),
        ('deadline', ('deadlineexceeded', 'deadline exceeded', 'timed out')),
        ('render', ('helm template', 'failed to generate manifest', 'failed to load target state')),
        ('project_denied', ('not permitted in project', 'not allowed in project')),
    ) if any(word in text for word in words)]


def guard_log(raw):
    value = decoded(raw, 4096)
    require(isinstance(value, dict) and type(value.get('passed')) is bool, 'log_invalid')
    code = value.get('code'); require(code is None if value['passed'] else code in GUARD_CODES, 'log_invalid')
    require(value.get('rollout_ready') is False and value.get('durable_ack') is False
        and value.get('deletion_count') == 0, 'log_invalid')
    result = dict(passed=value['passed'], code=code,
        phase=choice(value.get('phase'), {'binding', 'source', 'fence', 'read', 'final_fence', 'complete'}),
        diagnostic=diagnostics.safe_diagnostic(value['diagnostic']) if isinstance(value.get('diagnostic'), dict) else None)
    if isinstance(value.get('client'), dict): result['client'] = diagnostics.safe_guard_client(value['client'])
    if value['passed']:
        result['target_sha256'] = checked(value.get('target_sha256'), '[0-9a-f]{64}', 'log_invalid')
        result['bytes_read'] = number(value.get('bytes_read'))
    return result


def deployment_fence(kube, base):
    value = kube.get(NAMESPACE, 'deployment', APP+'-backend')
    expected = base.get('deployment', {})
    require(value['metadata']['uid'] == expected.get('uid') and value['spec'].get('replicas') == 1
        and sha(value['spec']['template']) == expected.get('pod_template_sha256'), 'deployment_changed')


def blocked(report, code):
    report['observed_outcome'] = 'blocked'
    if report['first_failure'] is None: report['first_failure'] = code
    if code not in report['failures']: report['failures'].append(code)


def collect(kube, base, expected_revision, started_at):
    partial = {}
    try: return _collect(kube, base, expected_revision, started_at, partial)
    except Exception as error:
        error.safe_partial = {key: value for key, value in partial.items() if key != 'passed'}
        raise


def _collect(kube, base, expected_revision, started_at, report):
    revision(expected_revision); stamp(started_at)
    require(base.get('passed') is True and base.get('mode') == 'baseline', 'baseline')
    require(base.get('guard_image') == decoded(PUBLICATION.read_bytes(), 65536)['guard_image'], 'baseline')
    deployment_fence(kube, base)
    before = backend(kube); require(before == base['backend'], 'backend_changed')
    app = kube.get('argocd', 'application', APP)
    operation = app.get('status', {}).get('operationState', {})
    if operation.get('startedAt') != started_at or operation.get('syncResult', {}).get('revision') != expected_revision:
        conditions = app.get('status', {}).get('conditions', [])
        report.update(argo_condition_indicators=sorted(set(i for c in conditions if c.get('type') in ('ComparisonError', 'InvalidSpecError', 'SyncError') for i in fixed_indicators(str(c.get('message', ''))))), operation_matched=False)
        raise Failure('operation_identity')
    phase = choice(operation.get('phase'), {'Running', 'Succeeded', 'Failed', 'Error', 'Terminating'})
    require(phase != 'UNKNOWN', 'operation_identity')
    report.update(schema=1, passed=True, mode='observe', operation_revision=expected_revision, operation_started_at=started_at,
        argo_phase=phase, operation_finished_at=stamp(operation['finishedAt']) if operation.get('finishedAt') else None, backend_uid=before['uid'], backend_unchanged=None, final_fence_verified=False, observed_outcome='pending', first_failure=None,
        read_only=True, raw_output_stored=False, rollout_ready=False, guard=None, job=None, pods=[], failures=[])
    resources = operation.get('syncResult', {}).get('resources', [])
    messages = [operation.get('message', '')] + [r.get('message', '') for r in resources]
    indicators = sorted(set(i for text in messages if isinstance(text, str) for i in fixed_indicators(text)))
    report['argo_indicators'] = indicators
    if phase in ('Failed', 'Error'):
        report.update(observed_outcome='blocked', argo_failure='argo_' + next((i for i in ('render', 'project_denied', 'permission_denied', 'image_pull', 'scheduling', 'deadline') if i in indicators), 'unknown'))
    job = kube.get(NAMESPACE, 'job', JOB, optional=True)
    if job is not None:
        require(any(r.get('kind') == 'Job' and r.get('name') == JOB and r.get('namespace') == NAMESPACE and r.get('hookType') == 'PreSync' for r in resources), 'job_identity')
        meta = job['metadata']; jid = uid(meta['uid']); created = stamp(meta['creationTimestamp'])
        require(dt.datetime.fromisoformat(created.replace('Z', '+00:00')) >= dt.datetime.fromisoformat(started_at.replace('Z', '+00:00')), 'job_identity')
        require(meta.get('annotations', {}).get('argocd.argoproj.io/hook') == 'PreSync', 'job_identity')
        podspec = job['spec']['template']['spec']
        require(podspec.get('serviceAccountName') == JOB and podspec.get('restartPolicy') == 'Never'
            and job['spec'].get('backoffLimit') == 0 and job['spec'].get('activeDeadlineSeconds') == 120, 'job_identity')
        containers = job['spec']['template']['spec']['containers']; require(len(containers) == 1 and containers[0]['name'] == 'guard', 'job_identity')
        require(containers[0].get('command') == ['python3', '/opt/guard/phase7-rollout-guard.py']
            and containers[0].get('args') == ['check', '--binding', '/etc/guard/binding.json', '--target-sha256', base.get('target_sha256')], 'job_identity')
        expected_image = base.get('guard_image'); require(containers[0]['image'] == expected_image and isinstance(expected_image, str), 'job_identity')
        report['job'] = dict(uid=jid, created_at=created, image=image(expected_image))
        owned = items(kube.get(NAMESPACE, 'pods', '-l', 'job-name='+JOB, '--chunk-size=3'))
        require(len(owned) <= 1, 'job_identity')
        for pod in owned:
            require(any(o.get('kind') == 'Job' and o.get('uid') == jid and o.get('controller') is True for o in pod['metadata'].get('ownerReferences', [])), 'pod_identity')
            require(len(pod.get('spec', {}).get('containers', [])) == 1 and pod['spec']['containers'][0].get('name') == 'guard'
                and pod['spec']['containers'][0].get('image') == expected_image, 'pod_identity')
            pid = uid(pod['metadata']['uid']); pname = name(pod['metadata']['name'])
            statuses = pod.get('status', {}).get('containerStatuses', [])
            require(len(statuses) <= 1, 'pod_identity')
            info = dict(uid=pid, name=pname, created_at=stamp(pod['metadata']['creationTimestamp']) if pod['metadata'].get('creationTimestamp') else None, phase=choice(pod.get('status', {}).get('phase'), {'Pending', 'Running', 'Succeeded', 'Failed', 'Unknown'}))
            for condition in pod.get('status', {}).get('conditions', []):
                if condition.get('type') == 'PodScheduled' and condition.get('status') == 'False':
                    info['scheduling'] = choice(condition.get('reason'), REASONS)
                    blocked(report, 'pod_scheduling')
            if statuses:
                status = statuses[0]; require(status.get('name') == 'guard', 'pod_identity')
                info['restart_count'] = number(status.get('restartCount')); require(info['restart_count'] == 0, 'pod_identity')
                image_id = status.get('imageID')
                if image_id:
                    match = re.search(r'(sha256:[0-9a-f]{64})$', image_id) if isinstance(image_id, str) else None
                    require(match is not None and match[1] == expected_image.rsplit('@', 1)[1], 'pod_image')
                    info['image_digest'] = match[1]
                state = status.get('state', {})
                if 'waiting' in state:
                    reason = choice(state['waiting'].get('reason'), REASONS); info['reason'] = reason
                    if reason not in ('ContainerCreating', 'PodInitializing'):
                        blocked(report, 'pod_' + (reason if reason != 'UNKNOWN' else 'unknown'))
                if 'terminated' in state:
                    terminated = state['terminated']
                    require(info.get('image_digest') == expected_image.rsplit('@', 1)[1], 'pod_image')
                    info.update(started_at=stamp(terminated['startedAt']) if terminated.get('startedAt') else None,
                        finished_at=stamp(terminated['finishedAt']) if terminated.get('finishedAt') else None, exit_code=number(terminated['exitCode'], 255), reason=choice(terminated.get('reason'), REASONS))
                    if info['exit_code'] == 0 or (info['exit_code'] == 2 and info['reason'] == 'Error'):
                        parsed = guard_log(kube.log(pname)); report['guard'] = parsed
                        if parsed['passed']: require(parsed['target_sha256'] == base.get('target_sha256'), 'log_target')
                        after_pod = kube.get(NAMESPACE, 'pod', pname)
                        require(after_pod['metadata']['uid'] == pid and after_pod.get('status', {}).get('containerStatuses') == statuses, 'pod_identity')
                        require(parsed['passed'] == (info['exit_code'] == 0), 'log_exit_mismatch')
                        if not parsed['passed']: blocked(report, parsed['code'])
                    else: blocked(report, 'pod_' + (info['reason'] if info['reason'] != 'UNKNOWN' else 'unknown'))
            report['pods'].append(info)
        events = items(kube.get(NAMESPACE, 'events', '--field-selector', 'involvedObject.uid='+jid, '--chunk-size=100'))
        report['job_event_indicators'] = sorted(set(i for event in events if event.get('involvedObject', {}).get('uid') == jid for i in fixed_indicators(str(event.get('reason', ''))+' '+str(event.get('message', '')))))
        if 'permission_denied' in report['job_event_indicators']: blocked(report, 'job_permission_denied')
        conditions = job.get('status', {}).get('conditions', [])
        for condition in conditions:
            if condition.get('type') == 'Failed' and condition.get('status') == 'True' and report['first_failure'] is None:
                blocked(report, 'job_' + choice(condition.get('reason'), REASONS))
        again = kube.get(NAMESPACE, 'job', JOB)
        require(again['metadata']['uid'] == jid, 'job_identity')
    if report.get('argo_failure'): blocked(report, report['argo_failure'])
    if phase == 'Succeeded':
        require(report['guard'] is not None and report['guard']['passed'] is True and report['first_failure'] is None, 'success_without_guard')
        require(any(r.get('kind') == 'Job' and r.get('name') == JOB and r.get('hookPhase') == 'Succeeded' for r in resources), 'success_without_guard')
        report['observed_outcome'] = 'guard_and_sync_succeeded'
    after_app = kube.get('argocd', 'application', APP)
    require(after_app.get('status', {}).get('operationState') == operation, 'operation_changed')
    require(backend(kube) == before, 'backend_changed')
    deployment_fence(kube, base)
    report.update(backend_unchanged=True, final_fence_verified=True)
    return report


def write(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'w') as out:
        json.dump(value, out, allow_nan=False, indent=2); out.write('\n'); out.flush(); os.fsync(out.fileno())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('baseline', 'observe'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--expected-revision')
    parser.add_argument('--operation-started-at')
    args = parser.parse_args(argv)
    try:
        kube = Kubectl()
        if args.mode == 'baseline': result = baseline(kube)
        else:
            require(args.baseline is not None, 'baseline')
            raw = args.baseline.read_bytes(); base = decoded(raw, 65536)
            result = collect(kube, base, args.expected_revision, args.operation_started_at)
    except Exception as error:
        result = dict(schema=1, passed=False, mode=args.mode, code=error.code if isinstance(error, Failure) else 'guard_observer_observation_failed',
            diagnostic=diagnostics.safe_diagnostic(diagnostics.exception_diagnostic(error)), read_only=True,
            raw_output_stored=False, rollout_ready=False, last_read_resource=getattr(kube, 'last_read_resource', 'UNKNOWN'), partial=getattr(error, 'safe_partial', {}))
    result.setdefault('observed_at', dt.datetime.now(dt.timezone.utc).isoformat())
    try: write(args.output, result)
    except OSError as error:
        print(json.dumps(dict(passed=False, code='guard_observer_output_failed', diagnostic=diagnostics.safe_diagnostic(diagnostics.exception_diagnostic(error)))))
        return 2
    print(json.dumps(result, allow_nan=False)); return 0 if result['passed'] else 2


if __name__ == '__main__': raise SystemExit(main())
