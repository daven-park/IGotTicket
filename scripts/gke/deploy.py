"""Fixed-target GKE adapter. All native output and HTTP bodies remain private."""
import argparse
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import time
import cicd
from select_release import get


def check_deployment(name, value):
    spec = value['spec']
    expected = {'core', 'frontend', 'edge'} if name == 'core' else {'game'}
    containers = spec['template']['spec']['containers']
    if (name not in {'core', 'game'} or spec.get('replicas') != 1
            or spec.get('strategy', {}).get('type') != 'Recreate'
            or len(containers) != len(expected) or {x['name'] for x in containers} != expected):
        raise ValueError('unreviewed_deployment_shape')


class Backend:
    def __init__(self):
        self.record = None
        self.expected = None
        self.source_head = None
        self.expected_release = None
        self.observed = None

    def call(self, *args, data=None, allow_missing=False):
        try:
            result = subprocess.run(['kubectl', '--context', f'gke_{cicd.PROJECT}_{cicd.ZONE}_{cicd.CLUSTER}',
                                     '--namespace', cicd.NAMESPACE, *args],
                                    input=None if data is None else json.dumps(data).encode(),
                                    capture_output=True, timeout=90)
        except (OSError, subprocess.TimeoutExpired):
            raise RuntimeError('kubernetes_operation_failed') from None
        if result.returncode: raise RuntimeError('kubernetes_operation_failed')
        if allow_missing and not result.stdout:
            return None
        try:
            return json.loads(result.stdout)
        except (ValueError, RecursionError):
            raise RuntimeError('kubernetes_operation_failed') from None

    def load_approval(self):
        record = self.call('get', 'configmap', cicd.DB_APPROVAL, '--ignore-not-found', '-o', 'json',
                           allow_missing=True)
        if record is None:
            return None
        try:
            return cicd.strict_json(record['data']['approval'])
        except (KeyError, TypeError, ValueError, RecursionError):
            return None

    def promotion(self):
        record = self.call('get', 'configmap', cicd.PROMOTION, '--ignore-not-found', '-o', 'json',
                           allow_missing=True)
        try:
            approved = cicd.strict_json(record['data']['approved'])
            cicd.validate_manifest(approved)
            return approved
        except (KeyError, TypeError, ValueError, RecursionError):
            return None

    def load_state(self):
        self.record = self.call('get', 'configmap', 'gke-release-state', '-o', 'json')
        state = json.loads(self.record['data']['state.json'])
        cicd.validate_state(state)
        return state

    def write_state(self, state):
        cicd.validate_state(state)
        value = {**self.record, 'data': {'state.json': json.dumps(state, sort_keys=True)}}
        self.record = self.call('replace', '-f', '-', '-o', 'json', data=value)

    def deployments(self):
        values = {name: self.call('get', 'deployment', name, '-o', 'json') for name in ('core', 'game')}
        for name, value in values.items(): check_deployment(name, value)
        return values

    def current_images(self):
        values = self.deployments()
        images = {x['name']: x['image'] for value in values.values()
                  for x in value['spec']['template']['spec']['containers'] if x['name'] in cicd.ROLES}
        cicd.valid_images(images)
        self.observed = images
        return images

    def patch_images(self, images, source_sha):
        # Rollback uses the old SHA; a new rollout must still be the current develop head.
        if self.source_head == source_sha and get('git/ref/heads/develop')['object']['sha'] != source_sha:
            raise ValueError('stale_develop_head_before_patch')
        if self.expected_release and images == self.expected_release['images'] and self.promotion() != self.expected_release:
            raise cicd.PromotionRevoked('promotion_revoked')
        current = self.deployments()
        actual = {x['name']: x['image'] for value in current.values()
                  for x in value['spec']['template']['spec']['containers'] if x['name'] in cicd.ROLES}
        if actual != self.observed: raise ValueError('manual_drift_before_patch')
        parts = {'schema': 1, 'repository_id': cicd.REPOSITORY_ID, 'branch': 'develop',
                 'source_sha': source_sha, 'run_id': '1', 'images': images, 'migration_fingerprint': '0' * 64}
        for name, patch in cicd.image_patches(parts).items():
            patch['metadata'] = {'resourceVersion': current[name]['metadata']['resourceVersion']}
            self.call('patch', 'deployment', name, '--type=strategic', '--patch-file=/dev/stdin',
                      '-o', 'json', data=patch)
        self.expected = images

    def wait_ready(self):
        if self.expected is None: self.expected = self.observed or self.current_images()
        for _ in range(48):
            values = self.deployments()
            actual = {x['name']: x['image'] for value in values.values()
                      for x in value['spec']['template']['spec']['containers'] if x['name'] in cicd.ROLES}
            if actual != self.expected: raise ValueError('midflight_runtime_drift')
            if all(value.get('status', {}).get('observedGeneration', 0) >= value['metadata']['generation']
                   and value.get('status', {}).get('availableReplicas', 0) == 1
                   and value.get('status', {}).get('updatedReplicas', 0) == 1 for value in values.values()):
                return
            time.sleep(10)
        raise RuntimeError('readiness_timeout')

    def smoke(self):
        for path, expected in [('/', 200), ('/api/concerts', 200),
                               ('/api/practice/ranking?mode=challenge&siteId=basic', 200),
                               ('/actuator/health', 404), ('/internal/practice/identity', 404)]:
            connection = http.client.HTTPSConnection(cicd.HOST, timeout=20, context=ssl.create_default_context())
            try:
                connection.connect()
                if connection.sock.getpeername()[0] != cicd.IP: return False
                connection.request('GET', path)
                response = connection.getresponse()
                if response.status != expected: return False
                response.read(1024)
            finally: connection.close()
        return True

    def worker_count(self):
        pool = 'cloud.google.com/gke-nodepool'
        nodes = self.call('get', 'nodes', '-l', f'{pool}=test-pool', '-o', 'json')['items']
        return sum(
            node.get('metadata', {}).get('labels', {}).get(pool) == 'test-pool'
            and not node['metadata'].get('deletionTimestamp')
            and not node.get('spec', {}).get('unschedulable')
            and any(c.get('type') == 'Ready' and c.get('status') == 'True'
                    for c in node.get('status', {}).get('conditions', []))
            for node in nodes
        )


def main(args):
    cicd.controller_context(os.environ, verify_now=args.verify_now)
    backend = Backend()
    state = backend.load_state()
    nodes = backend.worker_count()
    if args.release and args.release.exists():
        release = json.loads(args.release.read_text(encoding='utf-8'))
        cicd.validate_manifest(release)
        if get('git/ref/heads/develop')['object']['sha'] != release['source_sha']:
            state, changed = cicd.reconcile(state, nodes, backend)
            return 'RECOVERED' if changed else 'STALE_SOURCE_SKIPPED'
        if backend.promotion() != release:
            _, changed = cicd.reconcile(state, nodes, backend)
            return 'RECOVERED' if changed else 'PROMOTION_REQUIRED'
        backend.expected_release = release
        backend.source_head = release['source_sha']
        now = datetime.now(timezone.utc)
        return cicd.deploy(release, state, now, nodes, backend, verify_now=args.verify_now and cicd.in_window(now))
    state, changed = cicd.reconcile(state, nodes, backend)
    return 'RECOVERED' if changed else 'NO_CURRENT_SUCCESSFUL_BUILD'


def report_failure(error):
    review = isinstance(error, cicd.DeploymentFailed) and error.db_restore_review
    print(json.dumps({'gke_develop': 'DB_RESTORE_REVIEW' if review else 'FAILED', 'details_omitted': True}))
    output_path = os.environ.get('GITHUB_OUTPUT')
    if review and output_path:
        with open(output_path, 'a', encoding='utf-8') as output:
            output.write('db_restore_review=true\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', type=Path)
    parser.add_argument('--verify-now', action='store_true')
    try:
        status = main(parser.parse_args())
        print(json.dumps({'gke_develop': status}))
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as output:
            output.write('Develop test release: **' + status + '**. Main app source is validation only.\n')
        sys.exit(1 if status in {'DB_REVIEW_REQUIRED', 'PREVIOUSLY_FAILED'} else 0)
    except Exception as error:
        report_failure(error)
        sys.exit(1)
