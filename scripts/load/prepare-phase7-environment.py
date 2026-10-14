#!/usr/bin/env python3
"""Read-only dev preflight. No accounts, queue mutations, cloud start/apply or load.

Raw Kubernetes/metric/OAuth responses stay in memory. Output is an explicit safe
allowlist with actual metric timestamps; incomplete gates remain incomplete.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime
import importlib.util
import hashlib
import json
import math
import os
import platform
from pathlib import Path
import re
import subprocess
from contextlib import contextmanager
import time
import urllib.parse
import urllib.error
import urllib.request

PROJECT = 'virtual-room-504602'
CONTEXT = 'gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev'
NAMESPACE = 'virtual-room-dev'
SELECTOR = 'app.kubernetes.io/instance=virtual-room-dev,app.kubernetes.io/component=backend'
ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('phase7_runner', Path(__file__).with_name('run-phase7-queue.py'))
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), runner.NoRedirect())

NUMERIC_SPEC = importlib.util.spec_from_file_location('numeric_contract', Path(__file__).with_name('phase7-numeric-contract.py'))
numeric_contract = importlib.util.module_from_spec(NUMERIC_SPEC); NUMERIC_SPEC.loader.exec_module(numeric_contract)


def command(args):
    result = subprocess.run(args, capture_output=True, timeout=15, check=True)
    return result.stdout.decode()


def kube(*args):
    return command(['kubectl', '--context', CONTEXT, '--request-timeout=10s', *args])


def http(url, token=None):
    request = urllib.request.Request(url, headers={} if token is None else {'Authorization': 'Bearer ' + token})
    with OPENER.open(request, timeout=10) as response:
        return response.read(8 * 1024 * 1024).decode()


def prometheus(text):
    result = []
    for line in text.splitlines():
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(.*)\})?\s+([^\s]+)(?:\s+\d+)?', line)
        if not match:
            raise ValueError('Unrecognized metric format')
        labels = {key: json.loads('"' + value + '"') for key, value in
                  re.findall(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"\\])*)"', match[2] or '')}
        value = float(match[3])
        result.append((match[1], labels, value))
    return result


def metric(rows, name, labels=None):
    values = [value for candidate, tags, value in rows if candidate == name
              and all(tags.get(key) == wanted for key, wanted in (labels or {}).items())]
    if not values or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError('Metric missing or invalid')
    return sum(values)


def timestamp(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()


def latest_cloud(response, aggregate=False):
    series = response.get('timeSeries', [])
    if not series or (not aggregate and len(series) != 1) or response.get('nextPageToken'):
        raise ValueError('Missing or ambiguous Cloud SQL metric')
    values, times = [], []
    for row in series:
        point = row['points'][0]
        value = point['value']
        number = float(value['doubleValue']) if 'doubleValue' in value else int(value['int64Value'])
        if not math.isfinite(number) or number < 0:
            raise ValueError('Invalid Cloud SQL metric')
        values.append(number)
        times.append(timestamp(point['interval']['endTime']))
    if any(t > time.time() + 5 for t in times):
        raise ValueError('Cloud SQL timestamp is in the future')
    if max(times) - min(times) > 60:
        raise ValueError('Cloud SQL series timestamps are misaligned')
    observed = min(times)
    return {'value': sum(values), 'observed_at': observed,
            'age_seconds': max(0, time.time() - observed), 'series_count': len(series)}


def cloud_metric(token, metric_type):
    end = datetime.datetime.now(datetime.timezone.utc)
    params = urllib.parse.urlencode({
        'filter': f'metric.type="cloudsql.googleapis.com/{metric_type}" AND resource.type="cloudsql_database" AND resource.labels.database_id="{PROJECT}:virtual-room-dev-postgres"',
        'interval.endTime': end.isoformat(),
        'interval.startTime': (end - datetime.timedelta(minutes=15)).isoformat(),
        'view': 'FULL', 'pageSize': 1000,
    })
    response = json.loads(http(f'https://monitoring.googleapis.com/v3/projects/{PROJECT}/timeSeries?{params}', token))
    result = latest_cloud(response, aggregate=metric_type == 'database/postgresql/num_backends')
    if metric_type == 'database/postgresql/num_backends':
        result['by_database'] = connection_series(response)
    return result


def connection_series(response):
    result = {}
    for row in response.get('timeSeries', []):
        labels = row['metric'].get('labels', {})
        name = labels.get('database', labels.get('database_name'))
        if name not in ('ticketing', 'cloudsqladmin', 'postgres', 'template1') or name in result:
            raise ValueError('Unknown or duplicate database metric label')
        result[name] = latest_cloud({'timeSeries': [row]})
    if not {'ticketing', 'cloudsqladmin'} <= set(result):
        raise ValueError('Application and management database metrics required')
    return result


def diagnostic_profile(image):
    lock = json.loads((ROOT / 'deploy/helm/virtual-room/files/phase7-tools.lock.json').read_text())
    if image == lock['diagnostic_image']:
        return dict(app_sha256=lock['backend_app_jar_sha256'], agent_sha256=lock['java_agent']['sha256'], request_enabled=False, numeric=None)
    profiles = [json.loads((ROOT / 'deploy/helm/virtual-room/files/phase7-request-profile.json').read_text())]
    rollback_path = ROOT / 'deploy/helm/virtual-room/files/phase7-numeric-rollback.json'
    if rollback_path.exists():
        try:
            rollback = json.loads(rollback_path.read_text())
            expected_paths = {'deploy/envs/dev/virtual-room-values.yaml', 'deploy/helm/virtual-room/files/phase7-request-profile.json'}
            if (set(rollback) != {'schema_version', 'baseline_revision', 'files'} or rollback['schema_version'] != 1
                    or not re.fullmatch('[0-9a-f]{40}', rollback['baseline_revision'])
                    or set(rollback['files']) != expected_paths):
                return None
            for entry in rollback['files'].values():
                if (set(entry) != {'sha256', 'contents'} or not isinstance(entry['contents'], str)
                        or hashlib.sha256(entry['contents'].encode()).hexdigest() != entry['sha256']):
                    return None
            previous = json.loads(rollback['files']['deploy/helm/virtual-room/files/phase7-request-profile.json']['contents'])
            # The recovery profile must restore the previous ON/agent-only contract.
            if previous.get('numeric') is not None or previous.get('request_diagnostics_enabled') is not True:
                return None
            profiles.append(previous)
        except (ValueError, TypeError, KeyError):
            return None
    for profile in profiles:
        reviewed = profile.get('diagnostic_image')
        if (isinstance(reviewed, str) and re.fullmatch(r'asia-northeast3-docker\.pkg\.dev/virtual-room-504602/virtual-room/backend:phase7-observe-[A-Za-z0-9_.-]+@sha256:[0-9a-f]{64}', reviewed)
                and image == reviewed and profile.get('request_diagnostics_enabled') is True
                and profile.get('java_agent_sha256') == lock['java_agent']['sha256']
                and re.fullmatch(r'[0-9a-f]{64}', profile.get('backend_app_jar_sha256', ''))):
            try: numeric = numeric_contract.profile(profile.get('numeric'))
            except ValueError: return None
            return dict(app_sha256=profile['backend_app_jar_sha256'], agent_sha256=profile['java_agent_sha256'], request_enabled=True, numeric=numeric)
    return None


def approved_tracing_configuration(container):
    profile = diagnostic_profile(container.get('image'))
    if profile is None:
        return False
    expected = {
        'JAVA_TOOL_OPTIONS': numeric_contract.OPTIONS if profile.get('numeric') else numeric_contract.AGENT_OPTIONS,
        'OTEL_JAVAAGENT_CONFIGURATION_FILE': '/opt/phase7/config/agent.properties',
    }
    entries = container.get('env', [])
    if not numeric_contract.environment(entries, bool(profile.get('numeric'))): return False
    selected = [item for item in entries if item['name'] in expected]
    if len(selected) != len(expected):
        return False
    if any(item.get('value') != expected[item['name']] or 'valueFrom' in item for item in selected):
        return False
    if {item['name'] for item in selected} != set(expected):
        return False
    flags = [item for item in entries if item['name'] == 'PHASE7_REQUEST_DIAGNOSTICS_ENABLED']
    if (len(flags) > 1 or any('valueFrom' in item for item in flags)
            or (profile['request_enabled'] and (len(flags) != 1 or flags[0].get('value') != 'true'))
            or (not profile['request_enabled'] and flags and flags[0].get('value') != 'false')):
        return False
    # SDK env overrides take precedence over the reviewed agent properties.
    return not any(item['name'].startswith('OTEL_') and item['name'] not in expected for item in entries)


def pod_state(pods):
    if len(pods['items']) != 1:
        raise ValueError('Exactly one backend Pod required')
    pod = pods['items'][0]
    if pod['metadata'].get('deletionTimestamp'):
        raise ValueError('Backend Pod is terminating')
    statuses = [status for status in pod['status']['containerStatuses'] if status['name'] == 'backend']
    containers = [c for c in pod['spec']['containers'] if c['name'] == 'backend']
    if len(statuses) != 1 or len(containers) != 1:
        raise ValueError('Backend container ambiguous')
    status, container = statuses[0], containers[0]
    env = {item['name']: item['value'] for item in container.get('env', []) if 'value' in item}
    tracing_approved = approved_tracing_configuration(container)
    profile = diagnostic_profile(container['image'])
    numeric_enabled = bool(tracing_approved and profile.get('numeric'))
    numeric_mount_ok = True
    if numeric_enabled:
        mounts = [m for m in container.get('volumeMounts', []) if m.get('name') == 'phase7-jfr']
        volumes = [v for v in pod['spec'].get('volumes', []) if v.get('name') == 'phase7-jfr']
        numeric_mount_ok = (mounts == [{'name':'phase7-jfr', 'mountPath':'/var/lib/phase7-jfr'}]
            and volumes == [{'name':'phase7-jfr', 'emptyDir':{'sizeLimit':'32Mi'}}]
            and not any(m.get('name') == 'phase7-jfr' for c in pod['spec']['containers'] if c['name'] != 'backend' for m in c.get('volumeMounts', [])))
    # Never serialize env/valueFrom or raw pod/deployment specs.
    return {'pod_uid': pod['metadata']['uid'], 'pod_name': pod['metadata']['name'],
            'node_name': pod['spec']['nodeName'], 'ready': status['ready'],
            'restarts': status['restartCount'],
            'oom_last_termination': status.get('lastState', {}).get('terminated', {}).get('reason') == 'OOMKilled',
            'image': container['image'], 'image_id': status.get('imageID'),
            'pod_resources': container['resources'],
            'hikari_config': {key: env.get(key) for key in (
                'SPRING_DATASOURCE_HIKARI_MAXIMUM_POOL_SIZE', 'SPRING_DATASOURCE_HIKARI_MINIMUM_IDLE',
                'SPRING_DATASOURCE_HIKARI_CONNECTION_TIMEOUT')},
            'approved_tracing_configuration': tracing_approved,
            'numeric_enabled': numeric_enabled,
            'request_diagnostics_enabled': tracing_approved and diagnostic_profile(container['image'])['request_enabled'],
            'external_configuration_present': bool(not numeric_mount_ok or
                not numeric_contract.environment(container.get('env', []), numeric_enabled) or
                any((item['name'] == 'JAVA_TOOL_OPTIONS' and not tracing_approved)
                    or (item['name'] == 'PHASE7_REQUEST_DIAGNOSTICS_ENABLED' and (item.get('value') != 'false' and not tracing_approved))
                    or (re.sub(r'[^a-z0-9]', '', item['name'].lower()) == 'phase7requestdiagnosticsenabled' and item['name'] != 'PHASE7_REQUEST_DIAGNOSTICS_ENABLED')
                    or item['name'] in ('SPRING_APPLICATION_JSON', 'SPRING_CONFIG_LOCATION', 'SPRING_CONFIG_ADDITIONAL_LOCATION', 'SPRING_CONFIG_IMPORT', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS', 'PHASE7_REQUESTDIAGNOSTICS_ENABLED') for item in container.get('env', []))
                or container.get('args') or container.get('command') or container.get('envFrom')),
            # Reject every queue binding spelling, including canonical Spring env
            # names without underscores and scheduler flags. Never serialize values.
            'queue_env_overrides': ['queue_configuration_override'] if any(
                re.sub(r'[^a-z0-9]', '', item['name'].lower()).startswith('queue')
                for item in container.get('env', [])) else []}


def image_admission(pod):
    if pod['external_configuration_present'] or pod['queue_env_overrides']:
        raise ValueError('Inspect runtime admission overrides before fixing conditions')
    if pod.get('approved_tracing_configuration'):
        profile = diagnostic_profile(pod['image'])
        files = ['/app/app.jar', '/opt/phase7/opentelemetry-javaagent.jar']
        if profile.get('numeric'): files.append(numeric_contract.ENTRYPOINT)
        result = kube('-n', NAMESPACE, 'exec', pod['pod_name'], '-c', 'backend', '--', 'sha256sum', *files)
        expected = [profile['app_sha256'] + '  /app/app.jar', profile['agent_sha256'] + '  /opt/phase7/opentelemetry-javaagent.jar']
        if profile.get('numeric'): expected.append(profile['numeric']['entrypoint_sha256'] + '  ' + numeric_contract.ENTRYPOINT)
        if result.splitlines() != expected:
            raise ValueError('Diagnostic artifact checksum mismatch')
    args = ('-n', NAMESPACE, 'exec', pod['pod_name'], '-c', 'backend', '--', 'unzip', '-p', '/app/app.jar')
    base = kube(*args, 'BOOT-INF/classes/application.yml')
    production = kube(*args, 'BOOT-INF/classes/application-dev.yml' if pod.get('numeric_enabled') else 'BOOT-INF/classes/application-production.yml')
    if re.search(r'(?m)^queue:', production):
        raise ValueError('Inspect production queue overrides before fixing conditions')
    section = re.search(r'(?m)^queue:\n((?:[ \t]+.*\n|\n)+)', base)
    if not section:
        raise ValueError('Image queue defaults missing')
    result = {}
    for name in ('max-concurrent', 'admit-rate-per-second', 'token-ttl-seconds', 'waiting-ttl-seconds', 'ready-ttl-seconds'):
        match = re.search(r'(?m)^  ' + name + r':\s*(\d+)', section[1])
        if not match:
            raise ValueError('Image queue default unresolved')
        result[name] = int(match[1])
    return result


def resources(node, pod):
    text = kube('get', '--raw', f'/api/v1/nodes/{node}/proxy/metrics/cadvisor')
    rows = prometheus(text)
    labels = {'namespace': NAMESPACE, 'pod': pod, 'container': 'backend'}
    wanted = {'cpu_seconds': 'container_cpu_usage_seconds_total',
              'periods': 'container_cpu_cfs_periods_total',
              'throttled_periods': 'container_cpu_cfs_throttled_periods_total',
              'memory_bytes': 'container_memory_working_set_bytes'}
    result = {key: metric(rows, name, labels) for key, name in wanted.items()}
    observed = []
    for line in text.splitlines():
        if line.split('{', 1)[0] not in wanted.values():
            continue
        if not all(f'{key}="{value}"' in line for key, value in labels.items()):
            continue
        tail = line.rsplit('}', 1)[-1].split()
        if len(tail) != 2:
            raise ValueError('cAdvisor sample timestamp unavailable')
        observed.append(float(tail[1]) / 1000)
    if not observed or any(not math.isfinite(t) or t > time.time() + 5 for t in observed):
        raise ValueError('Invalid cAdvisor timestamp')
    result['observed_at'] = min(observed)
    return result


def parse_container_counters(text, observed_at):
    lines = text.strip().splitlines()
    if not lines or lines[0] not in ('v1', 'v2'):
        raise ValueError('Container cgroup format missing')
    fields = {}
    numbers = []
    for line in lines[1:]:
        words = line.split()
        if len(words) == 1 and words[0].isdigit():
            numbers.append(int(words[0]))
        elif len(words) == 2 and words[1].isdigit():
            fields[words[0]] = int(words[1])
    if lines[0] == 'v2':
        if len(numbers) != 1 or not all(k in fields for k in ('usage_usec', 'nr_periods', 'nr_throttled')):
            raise ValueError('Container cgroup counters missing')
        usage, memory = fields['usage_usec'] / 1e6, numbers[0]
    else:
        if len(numbers) != 2 or not all(k in fields for k in ('nr_periods', 'nr_throttled')):
            raise ValueError('Container cgroup counters missing')
        usage, memory = numbers[0] / 1e9, numbers[1]
    return dict(cpu_seconds=usage, periods=fields['nr_periods'],
                throttled_periods=fields['nr_throttled'], memory_bytes=memory,
                observed_at=observed_at)


def container_counters(pod_name):
    observed_at = time.time()
    script = ("if [ -f /sys/fs/cgroup/memory.current ]; then printf 'v2\\n'; "
              "cat /sys/fs/cgroup/cpu.stat /sys/fs/cgroup/memory.current; "
              "elif [ -f /sys/fs/cgroup/cpuacct/cpuacct.usage ]; then printf 'v1\\n'; "
              "cat /sys/fs/cgroup/cpuacct/cpuacct.usage /sys/fs/cgroup/cpu/cpu.stat "
              "/sys/fs/cgroup/memory/memory.usage_in_bytes; else exit 1; fi")
    raw = command(['kubectl', '--context', CONTEXT, '--request-timeout=4s', '-n', NAMESPACE,
                   'exec', pod_name, '-c', 'backend', '--', '/bin/sh', '-c', script])
    return parse_container_counters(raw, observed_at)


def delta_rates(first, second, elapsed):
    if 'observed_at' in first and 'observed_at' in second:
        elapsed = second['observed_at'] - first['observed_at']
    if elapsed <= 0:
        raise ValueError('Invalid sampling interval')
    deltas = {key: second[key] - first[key] for key in ('cpu_seconds', 'periods', 'throttled_periods')}
    if any(value < 0 for value in deltas.values()):
        raise ValueError('Container counters reset')
    return {'cpu_cores': deltas['cpu_seconds'] / elapsed,
            'cpu_throttled_ratio': deltas['throttled_periods'] / deltas['periods'] if deltas['periods'] else 0,
            'memory_bytes': second['memory_bytes']}


def app_snapshot(origin, concert_id):
    started = time.time()
    health = json.loads(http(origin + '/actuator/health/readiness'))
    rows = prometheus(http(origin + '/actuator/prometheus'))
    result = {'observed_at': started, 'health_up': health.get('status') == 'UP'}
    for key, name in {'hikari_active': 'hikaricp_connections_active',
                      'hikari_idle': 'hikaricp_connections_idle',
                      'hikari_total': 'hikaricp_connections',
                      'hikari_max': 'hikaricp_connections_max',
                      'hikari_min': 'hikaricp_connections_min',
                      'hikari_pending': 'hikaricp_connections_pending',
                      'hikari_timeouts': 'hikaricp_connections_timeout_total'}.items():
        result[key] = metric(rows, name)
    for key, name in {'waiting': 'queue_waiting_users', 'active': 'queue_active_sessions'}.items():
        result[key] = metric(rows, name, {'concert_id': str(concert_id)})
    # Lettuce sum/count are since-process-start means, NOT recent latency.
    # Keep the counters so the supervisor can compute interval deltas.
    result['redis_command_seconds_sum'] = metric(rows, 'lettuce_seconds_sum')
    result['redis_command_count'] = metric(rows, 'lettuce_seconds_count')
    return result


def validate_origin(value):
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != 'http' or parsed.hostname != '127.0.0.1' or parsed.username
            or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('', '/')):
        raise ValueError('Internal metrics origin must use a loopback port-forward')
    return value.rstrip('/')


def collect(origin, concert_id):
    pod = pod_state(json.loads(kube('-n', NAMESPACE, 'get', 'pods', '-l', SELECTOR, '-o', 'json')))
    deployment = json.loads(kube('-n', NAMESPACE, 'get', 'deployment', 'virtual-room-dev-backend', '-o', 'json'))
    hpas = json.loads(kube('-n', NAMESPACE, 'get', 'hpa', '-o', 'json'))
    if deployment['spec']['replicas'] != 1 or any(item['spec']['scaleTargetRef']['name'] == 'virtual-room-dev-backend' for item in hpas['items']):
        raise ValueError('Single replica/no HPA gate violated')
    ingress = json.loads(kube('-n', NAMESPACE, 'get', 'ingress', 'virtual-room-dev', '-o', 'json'))
    addresses = ingress['status']['loadBalancer']['ingress']
    if len(addresses) != 1 or 'ip' not in addresses[0]:
        raise ValueError('Expected a single dev Ingress IP')
    base_url = 'http://' + addresses[0]['ip']
    apps = json.loads(kube('-n', 'argocd', 'get', 'applications', '-o', 'json'))
    selected = [a for a in apps['items'] if a['metadata']['name'] in ('virtual-room-dev', 'echo-dev')]
    if len(selected) != 2:
        raise ValueError('Missing dev GitOps Applications')
    argo = [{'name': a['metadata']['name'], 'target': a['spec']['source']['targetRevision'],
             'revision': a['status']['sync']['revision'], 'sync': a['status']['sync']['status'],
             'health': a['status']['health']['status']} for a in selected]
    admission = image_admission(pod)
    first_time = time.monotonic()
    first = container_counters(pod['pod_name'])
    db_spec = json.loads(command(['gcloud', '--project', PROJECT, 'sql', 'instances', 'describe',
                                  'virtual-room-dev-postgres',
                                  '--format=json(name,databaseVersion,settings.tier,settings.dataDiskSizeGb,settings.availabilityType,state)']))
    redis_spec = json.loads(command(['gcloud', '--project', PROJECT, 'redis', 'instances', 'describe',
                                     'virtual-room-dev-redis', '--region=asia-northeast3',
                                     '--format=json(name,tier,memorySizeGb,redisVersion,state)']))
    token = command(['gcloud', 'auth', 'print-access-token']).strip()  # Memory only.
    with ThreadPoolExecutor(max_workers=3) as pool:
        app_future = pool.submit(app_snapshot, origin, concert_id)
        cpu_future = pool.submit(cloud_metric, token, 'database/cpu/utilization')
        connections_future = pool.submit(cloud_metric, token, 'database/postgresql/num_backends')
        app = app_future.result()
        cpu = cpu_future.result()
        connections = connections_future.result()
    second = container_counters(pod['pod_name'])
    final_pod = pod_state(json.loads(kube('-n', NAMESPACE, 'get', 'pods', '-l', SELECTOR, '-o', 'json')))
    if final_pod['pod_uid'] != pod['pod_uid'] or final_pod['restarts'] != pod['restarts']:
        raise ValueError('Backend changed during preflight')
    counter_deadline = time.monotonic() + 15
    while second['observed_at'] <= first['observed_at'] and time.monotonic() < counter_deadline:
        time.sleep(1)
        second = container_counters(pod['pod_name'])
    rates = delta_rates(first, second, time.monotonic() - first_time)
    if app['waiting'] != int(app['waiting']) or app['active'] != int(app['active']):
        raise ValueError('Invalid queue counts')
    report = {'schema_version': 1, 'checked_at': time.time(), 'environment': 'gke-dev',
              'backend_replicas': 1, 'hpa_enabled': False, 'pod': pod, 'argo': argo,
              'base_url': base_url, 'db_spec': db_spec, 'redis_spec': redis_spec, 'admission_policy': admission,
              'app': app, 'container': rates, 'container_counters': second,
              'container_metric_source': 'direct-read-only-cgroup',
              'db_cpu': cpu, 'db_connections': connections,
              'fast_observation_ready': pod['ready'] and app['health_up'] and pod['restarts'] == 0,
              'strict_15_second_cloud_gate_passed': cpu['age_seconds'] <= 15 and connections['age_seconds'] <= 15,
              'execution_ready': False,
              'remaining_gates': ['cost_ceiling', 'run_accounts_and_tokens', 'observer_supervisor',
                                  'generator_saturation_and_session_integrity', 'metric_freshness_policy']}
    return report


@contextmanager
def port_forward(origin, enabled):
    if not enabled:
        yield
        return
    port = urllib.parse.urlsplit(origin).port
    if not port:
        raise ValueError('Choose an explicit loopback port')
    # Pin to the observed Pod, not a Service that could switch instances.
    pod = pod_state(json.loads(kube('-n', NAMESPACE, 'get', 'pods', '-l', SELECTOR, '-o', 'json')))
    proc = subprocess.Popen(['kubectl', '--context', CONTEXT, '--request-timeout=10s',
                             '-n', NAMESPACE, 'port-forward', '--address=127.0.0.1',
                             'pod/' + pod['pod_name'], f'{port}:8080'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise ValueError('Port-forward failed')
            try:
                http(origin + '/actuator/health')
                # Give an occupied-port failure time to surface before trusting it.
                time.sleep(.2)
                if proc.poll() is not None:
                    raise ValueError('Port-forward failed')
                break
            except (OSError, urllib.error.URLError):
                time.sleep(.1)
        else:
            raise ValueError('Port-forward not ready')
        yield
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


def prepared_manifest(report, concert_id):
    template = json.loads(Path(__file__).with_name('phase7-run-manifest.example.json').read_text())
    template.update(run_id='phase7-probe-' + datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
                    base_url=report['base_url'], concert_id=concert_id,
                    revision=next(row['revision'] for row in report['argo'] if row['name'] == 'virtual-room-dev'),
                    image=report['pod']['image_id'], pod_resources=report['pod']['pod_resources'],
                    db_spec=report['db_spec'], redis_spec=report['redis_spec'],
                    admission_policy=report['admission_policy'],
                    generator_location={'kind': 'current-local-machine', 'system': platform.system(),
                                        'architecture': platform.machine(), 'cpu_count': os.cpu_count()},
                    account_run_id=None)
    # Conditions observed above, not an execution approval or invented budget.
    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--internal-origin', default='http://127.0.0.1:18080')
    parser.add_argument('--concert-id', type=int, default=1)
    parser.add_argument('--output', required=True)
    parser.add_argument('--manage-port-forward', action='store_true')
    parser.add_argument('--manifest-output')
    args = parser.parse_args()
    try:
        origin = validate_origin(args.internal_origin)
        if args.concert_id <= 0:
            raise ValueError('Invalid concert')
        with port_forward(origin, args.manage_port_forward):
            report = collect(origin, args.concert_id)
        serialized = json.dumps(report, indent=2, allow_nan=False)
        if re.search(r'eyJ[A-Za-z0-9_-]+\.', serialized):
            raise ValueError('Credential-like output rejected')
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x') as file:
            file.write(serialized + '\n')
        if args.manifest_output:
            manifest = prepared_manifest(report, args.concert_id)
            with Path(args.manifest_output).open('x') as file:
                json.dump(manifest, file, indent=2, allow_nan=False)
                file.write('\n')
        print(json.dumps({'preflight_completed': True,
                          'strict_cloud_freshness_passed': report['strict_15_second_cloud_gate_passed'],
                          'execution_ready': False}))
        return 0
    except Exception:
        print('Preflight failed; no raw response or credential logged')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
