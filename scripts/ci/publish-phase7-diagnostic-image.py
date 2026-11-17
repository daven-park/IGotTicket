#!/usr/bin/env python3
"""Explicit CI-only publication, exact reviewed artifacts, safe failure reports."""
import argparse
import base64
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
HOST = 'asia-northeast3-docker.pkg.dev'
REPO = 'virtual-room-504602/virtual-room/backend'
REFS = {'refs/heads/develop', 'refs/heads/daven-park/phase7-single-pod-capacity'}
CANDIDATE_PATH = 'scripts/ci/phase7-jfr-publication-candidate.json'
VALIDATION_PATH = 'docs/evidence/phase7-single-pod/bounded-image-validation-20261024/backend-summary.json'
JRE_FILES = ('/opt/java/openjdk/release', '/opt/java/openjdk/lib/server/libjvm.so')
SOURCE_PATHS = ('backend/src/main', 'backend/build.gradle', 'backend/settings.gradle',
                'backend/gradlew', 'backend/gradle/wrapper', 'backend/Dockerfile.phase7-observe', 'backend/phase7-entrypoint.sh')
SPEC = importlib.util.spec_from_file_location('phase7_image', ROOT / 'scripts/load/build-phase7-observe-image.py')
image = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(image)
NUMERIC_SPEC = importlib.util.spec_from_file_location('publication_numeric_contract', ROOT / 'scripts/load/phase7-numeric-contract.py')
numeric = importlib.util.module_from_spec(NUMERIC_SPEC); NUMERIC_SPEC.loader.exec_module(numeric)


def command(stage, args, *, stdin=None, timeout=60, env=None):
    try:
        return subprocess.run(args, input=stdin, capture_output=True, text=True, check=True, timeout=timeout, env=env).stdout
    except (OSError, subprocess.SubprocessError) as error:
        error.publication_stage = stage
        raise


def diagnostic(error):
    value = image.diagnostics.exception_diagnostic(error)
    if isinstance(error, subprocess.CalledProcessError):
        def decoded(value):
            return value.decode(errors='replace') if isinstance(value, bytes) else (value or '')
        raw = decoded(error.stdout) + '\n' + decoded(error.stderr)
        patterns = {
            'authentication_failed': r'unauthenticated|unauthorized|authentication|oauth',
            'permission_denied': r'permission|forbidden|denied',
            'insufficient_scope': r'insufficient.*scope|ACCESS_TOKEN_SCOPE_INSUFFICIENT',
            'upload_permission_missing': r'artifactregistry.repositories.uploadArtifacts',
            'network_failed': r'no such host|connection refused|connection reset|TLS handshake|timed out',
            'registry_error': r'error from registry|unexpected status',
        }
        value['command_indicators'] = [key for key, pattern in patterns.items() if re.search(pattern, raw, re.I)]
        value['stdout_bytes'] = len(decoded(error.stdout).encode())
    return value


def reviewed_json(path):
    # Fixed repository paths, bounded input and duplicate-key rejection.
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result: raise ValueError('publication_candidate_rejected')
            result[key] = value
        return result
    with path.open('rb') as file:
        raw = file.read(65537)
    if len(raw) > 65536: raise ValueError('publication_candidate_rejected')
    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict): raise ValueError('publication_candidate_rejected')
    return value, hashlib.sha256(raw).hexdigest()


def reviewed_candidate(lock):
    candidate, checksum = reviewed_json(ROOT / CANDIDATE_PATH)
    fields = {'schema_version', 'status', 'backend_source_revision', 'backend_app_jar_sha256',
              'java_agent_sha256', 'validation_evidence', 'numeric'}
    if (set(candidate) != fields or type(candidate['schema_version']) is not int
            or candidate['schema_version'] != 2 or candidate['status'] != 'reviewed-local-pending-publication'
            or candidate['validation_evidence'] != VALIDATION_PATH
            or not isinstance(candidate['backend_source_revision'], str)
            or not re.fullmatch(r'[0-9a-f]{40}', candidate['backend_source_revision'])
            or not isinstance(candidate['backend_app_jar_sha256'], str)
            or not re.fullmatch(r'[0-9a-f]{64}', candidate['backend_app_jar_sha256'])
            or candidate['java_agent_sha256'] != lock['java_agent']['sha256']):
        raise ValueError('publication_candidate_rejected')
    try: checked_numeric = numeric.profile(candidate['numeric'])
    except ValueError: raise ValueError('publication_candidate_rejected') from None
    if checked_numeric is None or checked_numeric['schema_version'] != 3: raise ValueError('publication_candidate_rejected')
    evidence, _ = reviewed_json(ROOT / VALIDATION_PATH)
    tests = evidence.get('tests')
    jre_hashes = evidence.get('jre_file_sha256')
    if (evidence.get('passed') is not True or type(evidence.get('gradle_exit')) is not int or evidence['gradle_exit'] != 0
            or evidence.get('runtime_fixture_passed') is not True
            or evidence.get('jre_match_dev') is not True
            or type(evidence.get('numeric_schema_version')) is not int or evidence['numeric_schema_version'] != 3
            or not isinstance(evidence.get('backend_base_image'), str)
            or evidence['backend_base_image'] != lock.get('backend_base_image')
            or not isinstance(jre_hashes, dict) or set(jre_hashes) != set(JRE_FILES)
            or any(not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value) for value in jre_hashes.values())
            or evidence.get('entrypoint_sha256') != candidate['numeric']['entrypoint_sha256']
            or evidence.get('source_revision') != candidate['backend_source_revision']
            or evidence.get('boot_jar_sha256') != candidate['backend_app_jar_sha256']
            or not isinstance(tests, dict) or type(tests.get('tests')) is not int or tests['tests'] <= 0
            or any(type(tests.get(k)) is not int or tests[k] != 0 for k in ('failures', 'errors', 'skipped'))):
        raise ValueError('publication_candidate_evidence_rejected')
    return dict(candidate, candidate_sha256=checksum, jre_file_sha256=dict(jre_hashes),
                backend_base_image=evidence['backend_base_image'])


def contract(env):
    if (env.get('GITHUB_ACTIONS') != 'true' or env.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
            or env.get('GITHUB_REPOSITORY') != 'daven-park/virtual_room_test'
            or env.get('GITHUB_REF') not in REFS or env.get('PHASE7_PUBLICATION_APPROVED') != 'true'):
        raise ValueError('publication_context_rejected')
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('publication_platform_rejected')
    for key, pattern in (('GITHUB_SHA', r'[0-9a-f]{40}'), ('GITHUB_RUN_ID', r'[1-9][0-9]*'), ('GITHUB_RUN_ATTEMPT', r'[1-9][0-9]*')):
        if not re.fullmatch(pattern, env.get(key, '')):
            raise ValueError('publication_revision_rejected')
    lock, _ = reviewed_json(ROOT / 'deploy/helm/virtual-room/files/phase7-tools.lock.json')
    return reviewed_candidate(lock), lock


def mismatch(code, expected, actual):
    error = ValueError(code)
    error.publication_hashes = {'expected_sha256': expected, 'actual_sha256': actual}
    raise error


def checkpoint(work, report, stage):
    report['stage'] = stage
    (work / 'publication-summary.json').write_text(json.dumps(report, indent=2) + '\n')


def prepare(work, env):
    profile, lock = contract(env)
    revision = command('revision', ['git', '-C', str(ROOT), 'rev-parse', 'HEAD']).strip()
    if revision != env['GITHUB_SHA']:
        raise ValueError('publication_checkout_mismatch')
    source = profile['backend_source_revision']
    for path in SOURCE_PATHS:
        current = command('source', ['git', '-C', str(ROOT), 'rev-parse', 'HEAD:' + path]).strip()
        reviewed = command('source', ['git', '-C', str(ROOT), 'rev-parse', source + ':' + path]).strip()
        if current != reviewed:
            raise ValueError('publication_backend_source_mismatch')
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    command('bootjar', [str(ROOT / 'backend/gradlew'), '-p', str(ROOT / 'backend'), '--no-daemon', 'bootJar'], timeout=600)
    jar = ROOT / 'backend/build/libs/backend-0.0.1-SNAPSHOT.jar'
    app_sha = image.sha(jar)
    if app_sha != profile['backend_app_jar_sha256']:
        mismatch('publication_jar_checksum_mismatch', profile['backend_app_jar_sha256'], app_sha)
    if image.sha(ROOT / 'backend/phase7-entrypoint.sh') != profile['numeric']['entrypoint_sha256']:
        raise ValueError('publication_entrypoint_checksum_mismatch')
    agent = work / 'opentelemetry-javaagent.jar'
    with urllib.request.urlopen(lock['java_agent']['url'], timeout=60) as response:
        raw = response.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != profile['java_agent_sha256']:
        mismatch('publication_agent_checksum_mismatch', profile['java_agent_sha256'], hashlib.sha256(raw).hexdigest())
    agent.write_bytes(raw)
    return {'source_revision': revision, 'backend_source_revision': source, 'candidate_sha256': profile['candidate_sha256'], 'backend_app_jar_sha256': image.sha(jar),
            'java_agent_sha256': image.sha(agent), 'numeric':profile['numeric'], 'jre_file_sha256':profile['jre_file_sha256'],
            'backend_base_image':profile['backend_base_image'], 'source_verified': True, 'prepared': True}


def manifest(reference, token):
    request = urllib.request.Request('https://' + HOST + '/v2/' + REPO + '/manifests/' + reference,
        headers={'Authorization': 'Basic ' + base64.b64encode(('oauth2accesstoken:' + token).encode()).decode(),
                 'Accept': 'application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json'})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
        digest = response.headers.get('Docker-Content-Digest', '')
    if len(raw) > 2 * 1024 * 1024 or digest != 'sha256:' + hashlib.sha256(raw).hexdigest():
        raise ValueError('publication_manifest_hash_mismatch')
    return digest, json.loads(raw)


def verify(ref, expected_id, revision, profile, docker):
    inspected = json.loads(docker('image', 'inspect', ref))[0]
    labels = inspected['Config'].get('Labels', {})
    if (inspected['Id'] != expected_id or inspected['Os'] != 'linux' or inspected['Architecture'] != 'amd64'
            or labels.get('org.opencontainers.image.revision') != revision
            or labels.get('io.virtual-room.phase7.app-sha256') != profile['backend_app_jar_sha256']
            or labels.get('io.virtual-room.phase7.agent-sha256') != profile['java_agent_sha256']
            or labels.get('io.virtual-room.phase7.entrypoint-sha256') != profile['numeric']['entrypoint_sha256']
            or inspected['Config'].get('Entrypoint') != [numeric.ENTRYPOINT]):
        raise ValueError('publication_image_contract_mismatch')
    lines = docker('run', '--rm', '--network=none', '--entrypoint=sha256sum', ref,
                   '/app/app.jar', '/opt/phase7/opentelemetry-javaagent.jar', numeric.ENTRYPOINT, *JRE_FILES).splitlines()
    if lines != [profile['backend_app_jar_sha256'] + '  /app/app.jar',
                 profile['java_agent_sha256'] + '  /opt/phase7/opentelemetry-javaagent.jar',
                 profile['numeric']['entrypoint_sha256'] + '  ' + numeric.ENTRYPOINT] + [
                     profile['jre_file_sha256'][path] + '  ' + path for path in JRE_FILES]:
        raise ValueError('publication_embedded_checksum_mismatch')
    return inspected


def publish(work, env, report):
    profile, _ = contract(env)
    prepared = json.loads((work / 'preparation-summary.json').read_text())
    if (prepared.get('source_revision') != env['GITHUB_SHA'] or prepared.get('prepared') is not True
            or prepared.get('passed') is not True or prepared.get('source_verified') is not True
            or prepared.get('candidate_sha256') != profile['candidate_sha256']
            or prepared.get('backend_source_revision') != profile['backend_source_revision']
            or prepared.get('backend_app_jar_sha256') != profile['backend_app_jar_sha256']
            or prepared.get('java_agent_sha256') != profile['java_agent_sha256']
            or prepared.get('numeric') != profile['numeric']
            or prepared.get('jre_file_sha256') != profile['jre_file_sha256']
            or prepared.get('backend_base_image') != profile['backend_base_image']):
        raise ValueError('publication_preparation_missing')
    jar = ROOT / 'backend/build/libs/backend-0.0.1-SNAPSHOT.jar'
    agent = work / 'opentelemetry-javaagent.jar'
    if (image.sha(jar) != profile['backend_app_jar_sha256'] or image.sha(agent) != profile['java_agent_sha256']
            or image.sha(ROOT / 'backend/phase7-entrypoint.sh') != profile['numeric']['entrypoint_sha256']):
        raise ValueError('publication_prepared_checksum_mismatch')
    report.update(source_revision=env['GITHUB_SHA'], backend_source_revision=profile['backend_source_revision'], candidate_sha256=profile['candidate_sha256'],
                  backend_app_jar_sha256=profile['backend_app_jar_sha256'], java_agent_sha256=profile['java_agent_sha256'],
                  numeric=profile['numeric'], jre_file_sha256=profile['jre_file_sha256'],
                  backend_base_image=profile['backend_base_image'], source_verified=True, prepared=True)
    tag = 'phase7-observe-' + env['GITHUB_SHA'][:12] + '-request-ci-' + env['GITHUB_RUN_ID'] + '-' + env['GITHUB_RUN_ATTEMPT']
    report['tag'] = HOST + '/' + REPO + ':' + tag
    checkpoint(work, report, 'authenticate')
    token = command('authenticate', ['gcloud', 'auth', 'print-access-token']).strip()
    if not token or any(c.isspace() for c in token):
        raise ValueError('publication_token_invalid')
    checkpoint(work, report, 'tag_preflight')
    try:
        manifest(tag, token)
    except urllib.error.HTTPError as error:
        report['tag_preflight_http_status'] = error.code
        if error.code != 404:
            raise
    else:
        raise ValueError('publication_tag_already_exists')
    # All Docker auth state is private and finally removed, including on command failure.
    directory = None
    try:
        with tempfile.TemporaryDirectory(prefix='phase7-registry-') as directory:
            def docker(*args):
                return command(report['stage'], ['docker', '--config', directory, *args], timeout=600)
            try:
                checkpoint(work, report, 'login')
                command('login', ['docker', '--config', directory, 'login', HOST, '--username', 'oauth2accesstoken', '--password-stdin'], stdin=token + '\n')
                checkpoint(work, report, 'build')
                previous = os.environ.get('DOCKER_CONFIG')
                os.environ['DOCKER_CONFIG'] = directory
                try:
                    built = image.build(jar, agent, env['GITHUB_SHA'])
                finally:
                    if previous is None: os.environ.pop('DOCKER_CONFIG', None)
                    else: os.environ['DOCKER_CONFIG'] = previous
                report['local_image_id'] = built['local_image_id']
                checkpoint(work, report, 'local_verify')
                verify(built['local_tag'], built['local_image_id'], env['GITHUB_SHA'], profile, docker)
                checkpoint(work, report, 'tag')
                docker('tag', built['local_tag'], report['tag'])
                report['push_attempted'] = True
                checkpoint(work, report, 'push')
                docker('push', report['tag'])
                report['pushed'] = True
                checkpoint(work, report, 'registry_manifest')
                digest, data = manifest(tag, token)
                repeated_digest, repeated = manifest(digest, token)
                if (digest != repeated_digest or data != repeated or data.get('config', {}).get('digest') != built['local_image_id']):
                    raise ValueError('publication_registry_config_mismatch')
                report['registry_digest'] = digest
                immutable = HOST + '/' + REPO + '@' + digest
                checkpoint(work, report, 'pull_verify')
                docker('pull', immutable)
                inspected = verify(immutable, built['local_image_id'], env['GITHUB_SHA'], profile, docker)
                if immutable not in inspected.get('RepoDigests', []):
                    raise ValueError('publication_repo_digest_mismatch')
                report.update(diagnostic_image=report['tag'] + '@' + digest, manifest_hash_verified=True,
                              pulled_artifact_verified=True, jre_verified=True, platform='linux/amd64', passed=True, stage='complete')
            finally:
                token = None

    finally:
        report['temporary_registry_config_removed'] = directory is None or not Path(directory).exists()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('validate', 'prepare', 'publish'))
    parser.add_argument('--work-dir', required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    report = {'schema_version': 1, 'observed_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'passed': False, 'pushed': False, 'push_attempted': False, 'registry_digest': None, 'stage': 'context' if args.mode == 'validate' else args.mode, 'failure_code': 'publication_incomplete'}
    try:
        if args.mode == 'validate':
            profile, _ = contract(dict(os.environ))
            report.update(context_validated=True, candidate_validated=True, candidate_sha256=profile['candidate_sha256'],
                          backend_source_revision=profile['backend_source_revision'], validation_evidence=VALIDATION_PATH, passed=True)
        elif args.mode == 'prepare':
            report.update(prepare(args.work_dir, dict(os.environ)), passed=True)
        else:
            publish(args.work_dir, dict(os.environ), report)
    except Exception as error:
        report['passed'] = False
        code = str(error) if isinstance(error, ValueError) else ''
        report['failure_code'] = code if re.fullmatch(r'publication_[a-z_]+', code) else 'publication_' + args.mode + '_failed'
        stage = getattr(error, 'publication_stage', getattr(error, 'image_build_stage', report['stage']))
        report['stage'] = stage if stage in {'context', 'validate', 'prepare', 'publish', 'revision', 'source', 'bootjar', 'authenticate', 'tag_preflight', 'login', 'build', 'verify', 'inspect', 'local_verify', 'tag', 'push', 'registry_manifest', 'pull_verify'} else args.mode
        report['diagnostic'] = diagnostic(error)
        hashes = getattr(error, 'publication_hashes', {})
        if isinstance(hashes, dict):
            for key in ('expected_sha256', 'actual_sha256'):
                if isinstance(hashes.get(key), str) and re.fullmatch(r'[0-9a-f]{64}', hashes[key]):
                    report[key] = hashes[key]
    if report['passed']:
        report['failure_code'] = None
    report['finished_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    report['elapsed_seconds'] = round(time.monotonic() - started, 3)
    args.work_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = {'validate': 'context-summary.json', 'prepare': 'preparation-summary.json', 'publish': 'publication-summary.json'}[args.mode]
    (args.work_dir / name).write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    return 0 if report['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
