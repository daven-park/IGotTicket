"""Pure develop release guards and image-only transaction; never handles runtime secrets."""
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import zipfile

REPOSITORY = 'daven-park/IGotTicket'
REPOSITORY_ID, OWNER_ID = '1244380804', '80505099'
PROJECT, CLUSTER, NAMESPACE, ZONE = 'igotticket-516502', 'vr-test-gke', 'vr-test-gke', 'asia-northeast3-a'
REGISTRY = f'asia-northeast3-docker.pkg.dev/{PROJECT}/vr-test'
HOST, IP = 'igott.duckdns.org', '8.230.29.95'
BUILD_WORKFLOW = '.github/workflows/gke-develop.yml'
CONTROL_WORKFLOW = '.github/workflows/gke-deploy.yml'
ROLES = {'core', 'game', 'frontend'}
HEX40, HEX64 = r'[a-f0-9]{40}', r'[a-f0-9]{64}'
KST = timezone(timedelta(hours=9))
DB_APPROVAL = 'gke-db-approval'
PROMOTION = 'gke-promotion'
DB_LABELS = {'core', 'game'}
DB_APPROVAL_WINDOW = timedelta(hours=72)


class DeploymentFailed(RuntimeError):
    """Rollout failed; the final state explicitly records whether recovery was verified."""

    def __init__(self, reason, *, db_restore_review=False):
        super().__init__(reason)
        self.db_restore_review = db_restore_review


def source_context(env):
    required = {'GITHUB_REPOSITORY_ID': REPOSITORY_ID, 'GITHUB_REPOSITORY_OWNER_ID': OWNER_ID,
                'GITHUB_REF': 'refs/heads/develop', 'GITHUB_EVENT_NAME': 'push',
                'GITHUB_WORKFLOW_REF': REPOSITORY + '/' + BUILD_WORKFLOW + '@refs/heads/develop',
                'GITHUB_ACTIONS': 'true', 'RUNNER_ENVIRONMENT': 'github-hosted'}
    if (any(env.get(k) != v for k, v in required.items())
            or not re.fullmatch(HEX40, env.get('GITHUB_SHA', ''))
            or not re.fullmatch(r'[1-9][0-9]*', env.get('GITHUB_RUN_ID', ''))):
        raise ValueError('untrusted_develop_source')
    return {'source_sha': env['GITHUB_SHA'], 'run_id': env['GITHUB_RUN_ID'], 'branch': 'develop'}


def controller_context(env, *, verify_now=False):
    required = {'GITHUB_REPOSITORY_ID': REPOSITORY_ID, 'GITHUB_REPOSITORY_OWNER_ID': OWNER_ID,
                'GITHUB_REF': 'refs/heads/main', 'GITHUB_ACTIONS': 'true',
                'RUNNER_ENVIRONMENT': 'github-hosted',
                'GITHUB_WORKFLOW_REF': REPOSITORY + '/' + CONTROL_WORKFLOW + '@refs/heads/main'}
    event = env.get('GITHUB_EVENT_NAME')
    if (any(env.get(k) != v for k, v in required.items())
            or event not in {'workflow_run', 'schedule', 'workflow_dispatch'}
            or verify_now and event != 'workflow_dispatch'):
        raise ValueError('untrusted_develop_controller')


def valid_images(images):
    if not isinstance(images, dict) or set(images) != ROLES:
        raise ValueError('three_app_images_required')
    for name, value in images.items():
        if not isinstance(value, str) or not re.fullmatch(re.escape(REGISTRY + '/' + name + '@sha256:') + HEX64, value):
            raise ValueError('approved_immutable_app_image_required')


def validate_manifest(value):
    keys = {'schema', 'repository_id', 'branch', 'source_sha', 'run_id', 'images', 'migration_fingerprint'}
    if (not isinstance(value, dict) or set(value) != keys or value['schema'] != 1
            or value['repository_id'] != REPOSITORY_ID or value['branch'] != 'develop'
            or not isinstance(value['source_sha'], str) or not re.fullmatch(HEX40, value['source_sha'])
            or not isinstance(value['run_id'], str) or not re.fullmatch(r'[1-9][0-9]*', value['run_id'])
            or not isinstance(value['migration_fingerprint'], str) or not re.fullmatch(HEX64, value['migration_fingerprint'])):
        raise ValueError('invalid_develop_manifest')
    valid_images(value['images'])


def validate_run(run, workflow, current_head, manifest):
    validate_manifest(manifest)
    if (run.get('event') != 'push' or run.get('head_branch') != 'develop'
            or run.get('conclusion') != 'success'
            or str(run.get('head_repository', {}).get('id')) != REPOSITORY_ID
            or run.get('workflow_id') != workflow.get('id') or workflow.get('path') != BUILD_WORKFLOW
            or run.get('head_sha') != current_head or manifest['source_sha'] != current_head
            or manifest['run_id'] != str(run.get('id'))):
        raise ValueError('untrusted_or_stale_release_run')


def strict_json(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value: raise ValueError('duplicate_json_key')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique)


def read_artifact(raw):
    if len(raw) > 65536:
        raise ValueError('artifact_size_limit')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            files = archive.infolist()
            if (len(files) != 1 or files[0].filename != 'release.json' or files[0].is_dir()
                    or files[0].file_size > 8192 or stat.S_ISLNK(files[0].external_attr >> 16)):
                raise ValueError('unapproved_artifact_contents')
            value = strict_json(archive.read(files[0]))
        validate_manifest(value)
        return value
    except (zipfile.BadZipFile, UnicodeError, KeyError, json.JSONDecodeError):
        raise ValueError('invalid_release_artifact') from None


def migration_fingerprint(root):
    root = Path(root)
    files = sorted(p for role in ('backend', 'practice-game')
                   for p in (root / role / 'src/main/resources/db/migration').glob('*.sql'))
    if not files: raise ValueError('migration_sources_required')
    digest = hashlib.sha256()
    for file in files:
        digest.update(file.relative_to(root).as_posix().encode() + b'\0'
                      + file.read_bytes().replace(b'\r\n', b'\n') + b'\0')
    return digest.hexdigest()


def image_patches(release):
    validate_manifest(release)
    return {name: {'spec': {'template': {
        'metadata': {'annotations': {'virtual-room.io/source-sha': release['source_sha']}},
        'spec': {'containers': [{'name': role, 'image': release['images'][role]} for role in roles]},
    }}} for name, roles in [('core', ('core', 'frontend')), ('game', ('game',))]}


def rbac_manifest():
    metadata = {'name': 'gke-develop-rollout', 'namespace': NAMESPACE}
    role = {'apiVersion': 'rbac.authorization.k8s.io/v1', 'kind': 'Role', 'metadata': metadata,
            'rules': [
                {'apiGroups': ['apps'], 'resources': ['deployments'], 'resourceNames': ['core', 'game'],
                 'verbs': ['get', 'patch']},
                {'apiGroups': [''], 'resources': ['configmaps'], 'resourceNames': ['gke-release-state'],
                 'verbs': ['get', 'update']},
                {'apiGroups': [''], 'resources': ['configmaps'], 'resourceNames': [PROMOTION],
                 'verbs': ['get']},
                {'apiGroups': [''], 'resources': ['configmaps'], 'resourceNames': [DB_APPROVAL],
                 'verbs': ['get']},
            ]}
    binding = {'apiVersion': 'rbac.authorization.k8s.io/v1', 'kind': 'RoleBinding', 'metadata': metadata,
               'roleRef': {'apiGroup': 'rbac.authorization.k8s.io', 'kind': 'Role', 'name': metadata['name']},
               'subjects': [{'kind': 'User', 'name': f'vr-gke-ci-deployer@{PROJECT}.iam.gserviceaccount.com',
                             'apiGroup': 'rbac.authorization.k8s.io'}]}
    nodes = {'apiVersion': role['apiVersion'], 'kind': 'ClusterRole',
             'metadata': {'name': 'gke-develop-capacity'},
             'rules': [{'apiGroups': [''], 'resources': ['nodes'], 'verbs': ['list']}]}
    node_binding = {'apiVersion': role['apiVersion'], 'kind': 'ClusterRoleBinding',
                    'metadata': nodes['metadata'], 'subjects': binding['subjects'],
                    'roleRef': {'apiGroup': 'rbac.authorization.k8s.io', 'kind': 'ClusterRole',
                                'name': 'gke-develop-capacity'}}
    return {'apiVersion': 'v1', 'kind': 'List', 'items': [role, binding, nodes, node_binding]}


def validate_state(value):
    if (set(value) != {'schema', 'phase', 'verified', 'pending'} or value['schema'] != 1
            or value['phase'] not in {'verified', 'pending', 'deploying', 'rolled_back', 'failed'}):
        raise ValueError('invalid_release_state')
    verified = value['verified']
    if (set(verified) != {'source_sha', 'images', 'migration_fingerprint'}
            or not re.fullmatch(HEX40, verified['source_sha'])
            or not re.fullmatch(HEX64, verified['migration_fingerprint'])):
        raise ValueError('invalid_verified_release')
    valid_images(verified['images'])
    if value['pending'] is not None: validate_manifest(value['pending'])


def in_window(now):
    if now.tzinfo is None: raise ValueError('aware_clock_required')
    local = now.astimezone(KST)
    minute = local.hour * 60 + local.minute
    return local.weekday() < 5 and 9 * 60 + 10 <= minute <= 17 * 60 + 30


def release_state(phase, verified, pending=None):
    return {'schema': 1, 'phase': phase, 'verified': verified, 'pending': pending}


def verified_part(release):
    return {key: release[key] for key in ('source_sha', 'images', 'migration_fingerprint')}


def is_hex(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def utc_instant(value, error):
    if not isinstance(value, str):
        raise ValueError(error)
    stamp = re.fullmatch(r'([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})'
                         r'(?:\.([0-9]+))?(?:Z|\+00:00)', value.upper())
    if stamp is None:
        raise ValueError(error)
    whole, fraction = stamp.group(1), stamp.group(2) or ''
    instant = datetime.fromisoformat(whole + '+00:00').replace(
        microsecond=int(fraction[:6].ljust(6, '0')))
    # Account for fractions beyond datetime's precision at the inclusive time boundaries.
    return instant, bool(fraction[6:].rstrip('0'))


def within_db_approval_window(instant, now):
    return (now - DB_APPROVAL_WINDOW, False) <= instant <= (now, False)


def validate_backups(backups, *, now=None):
    if not isinstance(backups, list) or len(backups) != len(DB_LABELS):
        raise ValueError('invalid_db_backups')
    databases = set()
    for entry in backups:
        if (not isinstance(entry, dict) or set(entry) != {'database', 'sha256', 'bytes', 'backed_up_at'}
                or not isinstance(entry['database'], str) or entry['database'] not in DB_LABELS
                or not is_hex(entry['sha256'], HEX64)
                or type(entry['bytes']) is not int or entry['bytes'] <= 0):
            raise ValueError('invalid_db_backups')
        backed_up = utc_instant(entry['backed_up_at'], 'invalid_db_backups')
        if now is not None and not within_db_approval_window(backed_up, now):
            raise ValueError('db_backup_outside_validity_period')
        databases.add(entry['database'])
    if databases != DB_LABELS:
        raise ValueError('invalid_db_backups')


def validate_db_approval(value, now):
    keys = {'schema', 'from_fingerprint', 'to_fingerprint', 'source_sha', 'backups', 'approved_by', 'approved_at'}
    if (not isinstance(value, dict) or set(value) != keys
            or type(value['schema']) is not int or value['schema'] != 1
            or not is_hex(value['from_fingerprint'], HEX64) or not is_hex(value['to_fingerprint'], HEX64)
            or not is_hex(value['source_sha'], HEX40)
            or not isinstance(value['approved_by'], str) or not value['approved_by'].strip()):
        raise ValueError('invalid_db_approval')
    validate_backups(value['backups'])
    approved = utc_instant(value['approved_at'], 'invalid_db_approval')
    if not within_db_approval_window(approved, now):
        raise ValueError('db_approval_outside_validity_period')


def approved_db_change(release, verified, now, backend):
    approval = backend.load_approval()
    try:
        validate_db_approval(approval, now)
    except ValueError:
        return False
    return (approval['from_fingerprint'] == verified['migration_fingerprint']
            and approval['to_fingerprint'] == release['migration_fingerprint']
            and approval['source_sha'] == release['source_sha'])


def owned_transition(current, before, after):
    return set(current) == ROLES and all(current[k] in (before[k], after[k]) for k in ROLES)


def rollback(backend, verified, pending, *, images_already_restored=False):
    db_changed = pending['migration_fingerprint'] != verified['migration_fingerprint']
    reason = 'rollback_not_verified'
    try:
        current = backend.current_images()
        if not owned_transition(current, verified['images'], pending['images']):
            if not db_changed:
                reason = 'manual_drift_during_release'
            raise ValueError(reason)
        if not images_already_restored or current != verified['images']:
            backend.patch_images(verified['images'], verified['source_sha'])
        backend.wait_ready()
        if not backend.smoke(): raise RuntimeError('rollback_smoke_failed')
        backend.write_state(release_state('rolled_back', verified, pending))
    except Exception:
        try:
            backend.write_state(release_state('failed', verified, pending))
        finally:
            raise DeploymentFailed(reason, db_restore_review=db_changed) from None
    reason = 'previous_release_restored_db_migrated' if db_changed else 'previous_release_restored'
    raise DeploymentFailed(reason, db_restore_review=db_changed)


def reconcile(state, nodes, backend):
    """Recover an owned transaction even when the newest source has no successful build."""
    validate_state(state)
    verified, pending = state['verified'], state['pending']
    current = backend.current_images(); valid_images(current)
    # A job can end after recording a transaction but before updating its final status.
    if state['phase'] in {'deploying', 'failed'} and pending is not None:
        if nodes < 1:
            if not owned_transition(current, verified['images'], pending['images']):
                raise ValueError('unreviewed_runtime_drift')
            return state, False
        if current == pending['images']:
            try:
                backend.wait_ready()
                if not backend.smoke(): raise RuntimeError('recovery_smoke_failed')
            except Exception:
                rollback(backend, verified, pending)
            verified = verified_part(pending)
            state = release_state('verified', verified)
            backend.write_state(state)
        elif current != verified['images']:
            rollback(backend, verified, pending)
        else:
            if pending['migration_fingerprint'] != verified['migration_fingerprint']:
                # An interruption can leave the old images in place after migration and rollback.
                rollback(backend, verified, pending, images_already_restored=True)
            state = release_state('rolled_back', verified, pending)
            backend.write_state(state)
        return state, True
    if current != verified['images']:
        raise ValueError('unreviewed_runtime_drift')
    return state, False


class PromotionRevoked(ValueError):
    """Authorization withdrawn before any deployment patch."""


def deploy(release, state, now, nodes, backend, *, verify_now=False):
    validate_manifest(release)
    state, recovered = reconcile(state, nodes, backend)
    verified, pending = state['verified'], state['pending']
    if state['phase'] in {'deploying', 'failed'} and nodes < 1:
        return 'DEFERRED'
    current = backend.current_images()
    if current != verified['images']:
        raise ValueError('unreviewed_runtime_drift')
    db_changed = release['migration_fingerprint'] != verified['migration_fingerprint']
    if db_changed and not approved_db_change(release, verified, now, backend):
        return 'DB_REVIEW_REQUIRED'
    if (state['phase'] == 'rolled_back' and pending is not None
            and pending['source_sha'] == release['source_sha'] and not verify_now):
        return 'PREVIOUSLY_FAILED'
    if not db_changed and release['images'] == verified['images'] and release['source_sha'] == verified['source_sha']:
        return 'VERIFIED' if recovered else 'UNCHANGED'
    if nodes < 1 or not (in_window(now) or verify_now):
        backend.write_state(release_state('pending', verified, release))
        return 'DEFERRED'
    backend.write_state(release_state('deploying', verified, release))
    try:
        backend.patch_images(release['images'], release['source_sha'])
        backend.wait_ready()
        if not backend.smoke(): raise RuntimeError('release_smoke_failed')
    except PromotionRevoked:
        backend.write_state(state)
        return 'PROMOTION_REQUIRED'
    except Exception:
        rollback(backend, verified, release)
    backend.write_state(release_state('verified', verified_part(release)))
    return 'VERIFIED'
