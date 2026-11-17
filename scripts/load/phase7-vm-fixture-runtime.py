"""VM-only disposable fixture primitives. Importing this module never executes commands.

The outer controller owns service state, VM/runner fences, pulls and evidence writing.
Only selected metadata is returned; raw command output/tails remain RAM-only.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import selectors
import socket
import stat
import subprocess
import tarfile
import threading
import time
import uuid

COLLECTOR_SHA = '977816fd6c999ba93db76c66fca458d0434175edb1bc220a2c920df418fc8aa0'
# Same reviewed file/safe configuration as phase7-collector-counters.CONFIG_SHA.
# A newly calculated checksum alone cannot establish conditional-absence semantics.
COLLECTOR_CONFIG_SHA = 'aad0c21a44f94a5ff3d9cd12249503de4eb3c0c0496210e7de99772dee9c4ff3'
AGENT_CONFIG_SHA = 'ef1846ee85818240408634d30b89559891f009d40c958dd2c3bbf9c2c5c6838a'
ENTRYPOINT = '/opt/phase7/entrypoint.sh'
JRE_FILES = ('/opt/java/openjdk/release', '/opt/java/openjdk/lib/server/libjvm.so')
LABEL = 'io.virtual-room.phase7.fixture-owner'
LIMIT = 131072
CODES = frozenset('input workdir command_start command_timeout command_output_limit command_exit image_metadata image_missing image_contract artifact_checksum jre_metadata collector_missing collector_checksum collector_config agent_config collector_archive collector_version contract container_name container_options container_environment container_identifier container_ownership container_unknown cleanup process_cleanup'.split())


class FixtureFailure(ValueError):
    def __init__(self, code, *, returncode=None, stdout_bytes=0, stderr_bytes=0):
        self.code = 'fixture_' + (code if code in CODES else 'input')
        self.returncode = returncode
        self.stdout_bytes = stdout_bytes
        self.stderr_bytes = stderr_bytes
        super().__init__(self.code)

    def summary(self):
        value = dict(code=self.code, returncode=self.returncode,
                     stdout_bytes=self.stdout_bytes, stderr_bytes=self.stderr_bytes,
                     raw_output_stored=False)
        if hasattr(self, 'cleanup_failure'):
            value['cleanup_failure'] = self.cleanup_failure
        return value


def require(ok, code):
    if not ok:
        raise FixtureFailure(code)


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'input')
        value[key] = item
    return value


def invalid(_):
    raise FixtureFailure('input')


def json_value(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    except (ValueError, UnicodeError):
        raise FixtureFailure('input') from None


def sha_file(path, limit=512 * 1024 * 1024):
    path = Path(path)
    try:
        with path.open('rb') as stream:
            state = os.fstat(stream.fileno())
            require(not path.is_symlink() and stat.S_ISREG(state.st_mode)
                    and state.st_uid in {0, os.getuid()} and not state.st_mode & 0o022
                    and 0 <= state.st_size <= limit, 'input')
            result = hashlib.sha256()
            count = 0
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                count += len(chunk)
                require(count <= limit, 'input')
                result.update(chunk)
            after = os.fstat(stream.fileno())
            require((state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns)
                    == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                    and count == state.st_size, 'input')
            return result.hexdigest()
    except OSError:
        raise FixtureFailure('input') from None


def freeport():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def environment(values=None):
    result = dict(PATH=os.environ.get('PATH', os.defpath), LANG='C.UTF-8')
    for key, value in (values or {}).items():
        require(isinstance(key, str) and re.fullmatch('[A-Za-z_][A-Za-z0-9_]*', key)
                and isinstance(value, str) and '\0' not in value and len(value) <= 65536, 'input')
        result[key] = value
    return result


def command(argv, env=None, timeout=30, output_limit=LIMIT):
    """Bounded stdout bytes; stderr is counted/discarded, never in an exception."""
    require(isinstance(argv, (tuple, list)) and argv and all(isinstance(x, str)
            and '\0' not in x and len(x) <= 4096 for x in argv)
            and sum(map(len, argv)) <= 65536 and type(timeout) in (int, float)
            and 0 < timeout <= 180 and type(output_limit) is int and 0 < output_limit <= 4194304, 'input')
    try:
        process = subprocess.Popen(argv, env=environment(env), stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
    except OSError:
        raise FixtureFailure('command_start') from None
    selector = selectors.DefaultSelector()
    data = bytearray()
    counts = dict(stdout=0, stderr=0)
    reason = None
    try:
        for stream, name in ((process.stdout, 'stdout'), (process.stderr, 'stderr')):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, name)
        end = time.monotonic() + timeout
        while selector.get_map():
            remaining = end - time.monotonic()
            if remaining <= 0:
                reason = 'command_timeout'
                break
            for key, _ in selector.select(min(remaining, .2)):
                chunk = os.read(key.fileobj.fileno(), 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                counts[key.data] += len(chunk)
                if key.data == 'stdout':
                    if len(data) + len(chunk) > output_limit:
                        reason = 'command_output_limit'
                        break
                    data.extend(chunk)
            if reason:
                break
        if reason is None:
            try:
                process.wait(timeout=max(.01, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                reason = 'command_timeout'
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
        selector.close()
        process.stdout.close()
        process.stderr.close()
    if reason or process.returncode:
        raise FixtureFailure(reason or 'command_exit', returncode=process.returncode,
                             stdout_bytes=counts['stdout'], stderr_bytes=counts['stderr'])
    return bytes(data)


class Contract:
    def __init__(self, repo, profile, lock, proof):
        self.repo = repo
        self.profile = profile
        self.lock = lock
        self.proof = proof
        self.image = profile['diagnostic_image']
        self.collector_config = repo / 'deploy/helm/virtual-room/files/phase7-collector.yaml'
        self.agent_config = repo / 'deploy/helm/virtual-room/files/phase7-agent.properties'
        self.collector_config_sha256 = sha_file(self.collector_config)
        self.agent_config_sha256 = sha_file(self.agent_config)
        require(self.collector_config_sha256 == COLLECTOR_CONFIG_SHA, 'collector_config')
        require(self.agent_config_sha256 == AGENT_CONFIG_SHA, 'agent_config')

    def __getitem__(self, key):
        require(key in {'profile', 'lock', 'proof', 'image', 'repo', 'collector_config', 'agent_config', 'collector_config_sha256', 'agent_config_sha256'}, 'contract')
        return getattr(self, key)


def load_contract(repo_root):
    repo = Path(repo_root).resolve()
    try:
        profile = json_value((repo / 'deploy/helm/virtual-room/files/phase7-request-profile.json').read_bytes())
        lock = json_value((repo / 'deploy/helm/virtual-room/files/phase7-tools.lock.json').read_bytes())
        proof = json_value((repo / 'docs/evidence/phase7-single-pod/bounded-image-validation-20261024/backend-summary.json').read_bytes())
        require(re.fullmatch(r'[a-z0-9./:_-]+@sha256:[0-9a-f]{64}', profile['diagnostic_image'])
                and profile['numeric']['enabled'] is True and profile['numeric']['schema_version'] == 3
                and profile['numeric']['spring_profile'] == 'dev'
                and profile['request_diagnostics_enabled'] is True
                and profile['request_diagnostics_trace_flags'] == ['00', '01'], 'contract')
        require(proof['passed'] is True and proof['runtime_fixture_passed'] is True
                and proof['jre_match_dev'] is True
                and proof['source_revision'] == profile['backend_source_revision']
                and proof['boot_jar_sha256'] == profile['backend_app_jar_sha256']
                and proof['entrypoint_sha256'] == profile['numeric']['entrypoint_sha256']
                and profile['java_agent_sha256'] == lock['java_agent']['sha256']
                and set(proof['jre_file_sha256']) == set(JRE_FILES)
                and lock['collector']['version'] == '0.159.0', 'contract')
        hashes = [profile['backend_app_jar_sha256'], profile['java_agent_sha256'],
                  profile['numeric']['entrypoint_sha256'], *proof['jre_file_sha256'].values()]
        require(all(isinstance(v, str) and re.fullmatch('[0-9a-f]{64}', v) for v in hashes), 'contract')
        return Contract(repo, profile, lock, proof)
    except (KeyError, TypeError, OSError):
        raise FixtureFailure('contract') from None


class Runtime:
    """Own exact labelled container IDs/direct children; never alter daemon/service state."""
    def __init__(self, workdir, repo_root):
        self.workdir = Path(workdir).resolve()
        self.repo = Path(repo_root).resolve()
        require(self.workdir.is_dir() and not Path(workdir).is_symlink()
                and self.workdir.stat().st_uid == os.getuid()
                and self.workdir.stat().st_mode & 0o777 == 0o700, 'workdir')
        self.prefix = 'phase7-local-' + uuid.uuid4().hex[:8]
        self.owner = uuid.uuid4().hex
        self.containers = {}
        self.pending = {}
        self.processes = []
        self._tails = {}
        self._threads = {}

    command = staticmethod(command)
    freeport = staticmethod(freeport)

    def _name(self, name):
        require(isinstance(name, str) and re.fullmatch(re.escape(self.prefix) + r'-(?:app|sql|redis|probe(?:-[a-z0-9]{1,12})?)', name), 'container_name')

    def _options(self, name, args, env):
        args = list(args)
        index = 0
        while index < len(args):
            flag = args[index]
            key, sep, value = flag.partition('=')
            if key in {'--read-only', '--init'}:
                require(not sep, 'container_options')
                index += 1
                continue
            require(key in {'--network', '--cpus', '--memory', '--mount', '--volume', '--tmpfs', '--env', '--entrypoint'}, 'container_options')
            if not sep:
                index += 1
                require(index < len(args), 'container_options')
                value = args[index]
            require(isinstance(value, str) and value and '\0' not in value, 'container_options')
            if key == '--network':
                require(value in {'host', 'none'}, 'container_options')
            elif key in {'--cpus', '--memory'}:
                require(re.fullmatch(r'[.0-9]+[kKmMgG]?', value), 'container_options')
            elif key == '--env':
                require(re.fullmatch('[A-Z_][A-Z0-9_]*', value) and value in (env or {}), 'container_environment')
            elif key == '--volume':
                require(re.fullmatch(r'/[A-Za-z0-9_/-]+', value), 'container_options')
            elif key == '--tmpfs':
                require(re.fullmatch(r'/[A-Za-z0-9_/-]+(?::[A-Za-z0-9_=,]+)?', value), 'container_options')
            elif key == '--entrypoint':
                require('-probe' in name and value in {'/bin/sh', 'sha256sum'}, 'container_options')
            elif key == '--mount':
                fields = value.split(',')
                require(len(fields) == 4 and fields[0] == 'type=bind' and fields[-1] == 'readonly'
                        and fields[1].startswith('source=') and fields[2].startswith('target=/'), 'container_options')
                source = Path(fields[1][7:]).resolve()
                require(source.is_file() and not Path(fields[1][7:]).is_symlink()
                        and (source.is_relative_to(self.workdir) or source.is_relative_to(self.repo / 'deploy/helm/virtual-room/files')), 'container_options')
            index += 1
        return args

    def cached_image_id(self, image):
        require(isinstance(image, str) and re.fullmatch(r'[A-Za-z0-9./:_@-]+', image), 'image_metadata')
        try:
            value = self.command(['docker', 'image', 'inspect', '--format', '{{json .Id}}', image])
            identity = json_value(value)
        except FixtureFailure as error:
            if error.code == 'fixture_command_exit':
                raise FixtureFailure('image_missing') from None
            raise
        require(isinstance(identity, str) and re.fullmatch('sha256:[0-9a-f]{64}', identity), 'image_metadata')
        return identity

    def _inspect(self, reference):
        template = '{"id":{{json .Id}},"name":{{json .Name}},"owner":{{json (index .Config.Labels "' + LABEL + '")}},"image":{{json .Image}}}'
        value = json_value(self.command(['docker', 'container', 'inspect', '--format', template, reference]))
        require(isinstance(value, dict) and set(value) == {'id', 'name', 'owner', 'image'}, 'container_ownership')
        return value

    def _fence(self, cid, record):
        value = self._inspect(cid)
        require(value == dict(id=cid, name='/' + record['name'], owner=self.owner,
                              image=record['image_id']), 'container_ownership')

    def start_container(self, name, image, args=(), env=None, container_command=()):
        self._name(name)
        require(isinstance(image, str) and (re.fullmatch('sha256:[0-9a-f]{64}', image)
                or re.fullmatch(r'[a-z0-9./:_-]+@sha256:[0-9a-f]{64}', image)), 'image_contract')
        require(name not in self.pending and all(r['name'] != name for r in self.containers.values()), 'container_name')
        options = self._options(name, args, env)
        require(isinstance(container_command, (tuple, list)) and all(isinstance(x, str) and '\0' not in x for x in container_command), 'container_options')
        record = dict(name=name, image_id=self.cached_image_id(image))
        self.pending[name] = record
        raw = self.command(['docker', 'create', '--name', name, '--label', LABEL + '=' + self.owner,
                            *options, image, *container_command], env=env)
        require(re.fullmatch(rb'[0-9a-f]{64}\s*', raw), 'container_identifier')
        cid = raw.decode('ascii').strip()
        self.containers[cid] = record
        self.pending.pop(name)
        self._fence(cid, record)
        self.command(['docker', 'start', cid])
        return cid

    def remove_container(self, cid):
        require(cid in self.containers, 'container_unknown')
        self._fence(cid, self.containers[cid])
        self.command(['docker', 'rm', '--force', '--volumes', cid])
        del self.containers[cid]

    def _process(self, args, env, follow=False):
        try:
            child = subprocess.Popen(args, env=environment(env), stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE if follow else subprocess.STDOUT,
                                     start_new_session=True)
        except OSError:
            raise FixtureFailure('command_start') from None
        self.processes.append(child)
        self._tails[child] = bytearray()
        stream = child.stderr if follow else child.stdout
        def drain():
            while True:
                block = stream.read1(4096)
                if not block:
                    break
                tail = self._tails[child]
                tail.extend(block)
                if len(tail) > 65536:
                    del tail[:-65536]
        thread = threading.Thread(target=drain, daemon=True)
        thread.start()
        self._threads[child] = thread
        return child

    def spawn(self, args, env=None):
        return self._process(args, env)

    def follow_logs(self, cid):
        require(cid in self.containers, 'container_unknown')
        self._fence(cid, self.containers[cid])
        return self._process(['docker', 'logs', '--follow', cid], None, follow=True)

    def cleanup(self):
        result = dict(passed=True, containers_removed=0, processes_exited=0,
                      failures=[], raw_output_stored=False, images_removed=0,
                      existing_volumes_removed=0)
        for child in reversed(self.processes):
            try:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait(timeout=3)
                thread = self._threads[child]
                thread.join(timeout=2)
                require(not thread.is_alive(), 'process_cleanup')
                for stream in (child.stdout, child.stderr):
                    if stream:
                        stream.close()
                self._tails[child].clear()
                result['processes_exited'] += 1
            except (FixtureFailure, OSError, subprocess.SubprocessError):
                result['passed'] = False
                result['failures'].append('fixture_process_cleanup')
        for name, record in list(self.pending.items()):
            try:
                observed = self._inspect(name)
                cid = observed['id']
                require(isinstance(cid, str) and re.fullmatch('[0-9a-f]{64}', cid), 'container_identifier')
                self._fence(cid, record)
                self.containers[cid] = record
                del self.pending[name]
            except FixtureFailure:
                result['passed'] = False
                result['failures'].append('fixture_container_ownership')
        for cid in list(self.containers):
            try:
                self.remove_container(cid)
                result['containers_removed'] += 1
            except FixtureFailure:
                result['passed'] = False
                result['failures'].append('fixture_container_ownership')
        result['remaining_owned_containers'] = len(self.containers)
        result['unresolved_pending_creates'] = len(self.pending)
        return result


def verify_cached_image(runtime, contract):
    """Validate cached published digest/labels and embedded files; never pull/build."""
    fields = {'id': '.Id', 'os': '.Os', 'architecture': '.Architecture',
              'digests': '.RepoDigests', 'entrypoint': '.Config.Entrypoint'}
    template = '{' + ','.join(json.dumps(k) + ':{{json ' + v + '}}' for k, v in fields.items())
    for key in ('org.opencontainers.image.revision', 'io.virtual-room.phase7.app-sha256',
                'io.virtual-room.phase7.agent-sha256', 'io.virtual-room.phase7.entrypoint-sha256'):
        template += ',' + json.dumps(key) + ':{{json (index .Config.Labels ' + json.dumps(key) + ')}}'
    template += '}'
    value = json_value(runtime.command(['docker', 'image', 'inspect', '--format', template, contract.image]))
    base, digest = contract.image.split('@')
    repository = base[:base.rfind(':')] if base.rfind(':') > base.rfind('/') else base
    profile = contract.profile
    require(value.get('os') == 'linux' and value.get('architecture') == 'amd64'
            and repository + '@' + digest in (value.get('digests') or [])
            and value.get('entrypoint') == [ENTRYPOINT]
            and value.get('org.opencontainers.image.revision') == profile['image_source_revision']
            and value.get('io.virtual-room.phase7.app-sha256') == profile['backend_app_jar_sha256']
            and value.get('io.virtual-room.phase7.agent-sha256') == profile['java_agent_sha256']
            and value.get('io.virtual-room.phase7.entrypoint-sha256') == profile['numeric']['entrypoint_sha256'], 'image_contract')
    cid = runtime.start_container(runtime.prefix + '-probe', contract.image,
                                  args=['--network=none', '--entrypoint=/bin/sh'],
                                  container_command=['-c', 'sleep 300'])
    primary = None
    try:
        expected = {'/app/app.jar': profile['backend_app_jar_sha256'],
                    '/opt/phase7/opentelemetry-javaagent.jar': profile['java_agent_sha256'],
                    ENTRYPOINT: profile['numeric']['entrypoint_sha256'],
                    **contract.proof['jre_file_sha256']}
        lines = runtime.command(['docker', 'exec', cid, 'sha256sum', *expected]).decode().splitlines()
        require(lines == [digest + '  ' + path for path, digest in expected.items()], 'artifact_checksum')
        spec = importlib.util.spec_from_file_location('fixture_checked_jre', contract.repo / 'scripts/load/phase7-jre-runtime.py')
        jre = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(jre)
        release = jre.release_metadata(runtime.command(['docker', 'exec', cid, 'cat', JRE_FILES[0]]).decode())
        require(release['java_runtime_version'] == contract.proof['java_runtime_version'], 'jre_metadata')
        modules = runtime.command(['docker', 'exec', cid, 'env', '-u', 'JAVA_TOOL_OPTIONS', '-u', 'JDK_JAVA_OPTIONS', '-u', '_JAVA_OPTIONS', 'java', '--list-modules']).decode()
        require(any(re.fullmatch(r'jdk\.jfr@21[0-9A-Za-z.+_-]*', line) for line in modules.splitlines()), 'jre_metadata')
        return dict(passed=True, image=contract.image, image_id=value['id'], artifact_sha256_verified=True,
                    jre_file_sha256=contract.proof['jre_file_sha256'], jre=release,
                    jfr_module_present=True, numeric_enabled_contract=True,
                    raw_output_stored=False)
    except Exception as error:
        primary = error
        raise
    finally:
        try:
            runtime.remove_container(cid)
        except FixtureFailure as cleanup_error:
            if primary is None:
                raise
            primary.cleanup_failure = cleanup_error.summary()


class VerifiedCollector:
    def __init__(self, path, summary):
        self.path = path
        self.summary = summary


def verify_collector(binary_path, contract, archive_path=None):
    binary = Path(binary_path)
    require(binary.is_file() and os.access(binary, os.X_OK), 'collector_missing')
    require(sha_file(binary) == COLLECTOR_SHA, 'collector_checksum')
    archive_verified = False
    if archive_path is not None:
        archive = Path(archive_path)
        require(sha_file(archive, 256 * 1024 * 1024) == contract.lock['collector']['linux_amd64_archive_sha256'], 'collector_archive')
        try:
            with tarfile.open(archive, 'r:gz') as bundle:
                candidates = [m for m in bundle.getmembers() if m.name in {'otelcol-contrib', './otelcol-contrib'}]
                require(len(candidates) == 1 and candidates[0].isfile() and candidates[0].size <= 512 * 1024 * 1024, 'collector_archive')
                content = hashlib.sha256()
                with bundle.extractfile(candidates[0]) as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b''):
                        content.update(block)
                require(content.hexdigest() == COLLECTOR_SHA, 'collector_archive')
            archive_verified = True
        except (OSError, tarfile.TarError):
            raise FixtureFailure('collector_archive') from None
    version = command([str(binary), '--version']).decode()
    require(re.fullmatch(r'otelcol-contrib version 0\.159\.0\s*', version), 'collector_version')
    return VerifiedCollector(binary, dict(passed=True, version='0.159.0', binary_sha256=COLLECTOR_SHA,
            collector_config_sha256=contract.collector_config_sha256,
            archive_reverified=archive_verified, fixed_prior_binary_sha_verified=True,
            downloaded=False, raw_output_stored=False))


def discover_collector(cache, contract, archive_path=None):
    cache = Path(cache)
    candidates = [cache / 'otelcol-contrib-0.159.0', cache / 'otelcol-contrib']
    existing = [p for p in candidates if p.is_file()]
    require(len(existing) == 1, 'collector_missing')
    return verify_collector(existing[0], contract, archive_path)
