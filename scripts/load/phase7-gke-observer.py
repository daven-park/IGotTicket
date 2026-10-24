#!/usr/bin/env python3
"""In-process, read-only GKE observer; credentials never leave the backend env.

Fast metric age remains real (15s). Cloud SQL retains its own sample timestamp
(240s); recovery requires a post-load sample, never a cached pre-load value.
"""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time
import urllib.error


class ObservationFailure(ValueError):
    """Safe component/category code; never retains command or response text."""


def observed_call(component, operation, timings=None):
    began = time.monotonic()
    try:
        return operation()
    except Exception as error:
        diagnostic = env.runner.diagnostics.safe_diagnostic(getattr(error, 'diagnostic',
            env.runner.diagnostics.exception_diagnostic(error)))
        category = ('timeout' if isinstance(error, (subprocess.TimeoutExpired, TimeoutError)) else
                    'command_failed' if isinstance(error, subprocess.CalledProcessError) else
                    'network_failed' if isinstance(error, urllib.error.URLError) else 'contract_failed')
        reason = getattr(error, 'safe_reason', None)
        code = f'observer_{component}_{category}'
        if component == 'tracing' and reason in env.runner.diagnostics.SAFE_TRACING_REASONS:
            code = 'observer_tracing_' + reason
        if component in ('requests', 'redis_stats') and reason in env.runner.diagnostics.SAFE_EVIDENCE_REASONS:
            code = 'observer_' + component + '_' + reason
        failure = ObservationFailure(code)
        failure.tracing_metrics = env.runner.diagnostics.safe_tracing_metrics(getattr(error, 'tracing_metrics', None))
        failure.evidence_metrics = env.runner.diagnostics.safe_request_metrics(getattr(error, 'evidence_metrics', None))
        failure.diagnostic = diagnostic
        raise failure from None
    finally:
        if timings is not None:
            timings[component] = round(time.monotonic() - began, 4)


def pool_recovery_checks(base, app, connections):
    """Bound retained idle connections by the frozen pool, not its initial occupancy."""
    maximum = base['app']['hikari_max']
    application_overhead = max(0, base['db_connections']['by_database']['ticketing']['value'] - base['app']['hikari_total'])
    values = {
        'db_application_connections': (connections['by_database']['ticketing']['value'], maximum + application_overhead),
        'db_management_connections': (connections['by_database']['cloudsqladmin']['value'], base['db_connections']['by_database']['cloudsqladmin']['value'] + 2),
        'hikari_total': (app['hikari_total'], maximum),
        'hikari_idle': (app['hikari_idle'], maximum),
    }
    return {key: {'actual': actual, 'limit': limit, 'passed': actual <= limit} for key, (actual, limit) in values.items()}

SPEC = importlib.util.spec_from_file_location('phase7_environment', Path(__file__).with_name('prepare-phase7-environment.py'))
env = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(env)

REDIS_READ = """
local concert = ARGV[1]
local waiting = 'queue:{' .. concert .. '}:waiting'
local active = 'queue:{' .. concert .. '}:active'
local residual, invalid = 0, 0
for i=2,#ARGV do
  local user = ARGV[i]
  local id = redis.call('GET', 'queue:{' .. concert .. '}:user:' .. user .. ':session')
  if id then
    residual = residual + 1
    local key = 'queue:session:' .. id
    local status = redis.call('HGET', key, 'status')
    if redis.call('HGET', key, 'userId') ~= user or redis.call('HGET', key, 'concertId') ~= concert
       or redis.call('HGET', key, 'ownerClientId') ~= 'phase7-' .. (i-2) then
      invalid = invalid + 1
    elseif status == 'WAITING' then
      if not redis.call('ZSCORE', waiting, id) or redis.call('SISMEMBER', active, id) ~= 0 then
        invalid = invalid + 1
      end
    elseif status == 'READY' then
      if redis.call('SISMEMBER', active, id) ~= 1 or redis.call('ZSCORE', waiting, id) then
        invalid = invalid + 1
      end
    else invalid = invalid + 1 end
  end
end
return {residual, invalid}
"""
# Builtin printf reads pod env; credential never appears in command args or local output.
REDIS_SHELL = r'''{ printf '*2\r\n$4\r\nAUTH\r\n$%s\r\n%s\r\n' "${#REDIS_PASSWORD}" "$REDIS_PASSWORD"; cat; printf '*1\r\n$4\r\nQUIT\r\n'; } | nc -w 3 "$REDIS_HOST" "${REDIS_PORT:-6379}"'''


def resp(parts):
    encoded = [str(part).encode() for part in parts]
    return ('*' + str(len(encoded)) + '\r\n').encode() + b''.join(
        ('$' + str(len(part)) + '\r\n').encode() + part + b'\r\n' for part in encoded)


def parse_redis_counts(raw):
    match = re.fullmatch(rb'\+OK\r\n\*2\r\n:(\d+)\r\n:(\d+)\r\n\+OK\r\n', raw)
    if not match:
        raise ValueError('Read-only Redis observation failed')
    return int(match[1]), int(match[2])


def redis_state(pod_name, concert, user_ids):
    if not all(re.fullmatch(r'\d+', str(user)) for user in user_ids):
        raise ValueError('Invalid run user identifiers')
    result = subprocess.run(['kubectl', '--context', env.CONTEXT, '--request-timeout=4s',
                             '-n', env.NAMESPACE, 'exec', '-i', pod_name, '-c', 'backend',
                             '--', '/bin/sh', '-c', REDIS_SHELL],
                            input=resp(['EVAL_RO', REDIS_READ, 0, concert, *user_ids]),
                            capture_output=True, timeout=5, check=True)
    residual, invalid = parse_redis_counts(result.stdout)
    if residual > len(user_ids) or invalid > residual:
        raise ValueError('Run session observation inconsistent')
    return residual, invalid == 0


def generator():
    values = env.command(['ps', '-p', str(os.getpid()), '-o', '%cpu=', '-o', 'rss=']).split()
    cpu = float(values[0]) / (100 * (os.cpu_count() or 1))
    memory = int(values[1]) * 1024
    if platform.system() == 'Darwin':
        total = int(env.command(['sysctl', '-n', 'hw.memsize']).strip())
    else:
        match = re.search(r'^MemTotal:\s+(\d+) kB$', Path('/proc/meminfo').read_text(), re.M)
        if not match:
            raise ValueError('Generator memory unavailable')
        total = int(match[1]) * 1024
    return {'generator_cpu_ratio': cpu, 'generator_memory_bytes': memory,
            'generator_saturated': int(cpu > .8 or memory > total * .8)}


def require_bounded_trace_profile(pod):
    """A reviewed new image must declare 00/01 diagnostic support before accounts."""
    profile = json.loads((env.ROOT / 'deploy/helm/virtual-room/files/phase7-request-profile.json').read_text())
    if (profile.get('request_diagnostics_trace_flags') != ['00', '01']
            or profile.get('diagnostic_image') != pod.get('image')
            or not pod.get('approved_tracing_configuration')
            or not pod.get('request_diagnostics_enabled') or not pod.get('numeric_enabled')):
        raise ValueError('Bounded tracing requires reviewed unsampled diagnostic support')


class GkeObserver:
    uses_runner_error_window = True
    recovery_policy_version = 'pool-aware-v2'

    def __init__(self, config, user_ids, concert_id, numeric_sink=None):
        self.origin = env.validate_origin(config['internal_origin'])
        self.baseline_report = config['baseline']
        self.users, self.concert = user_ids, concert_id
        self.pod = self.baseline_report['pod']
        self.trace_sampling = env.runner.checked_trace_sampling(config.get('trace_sampling'))
        if self.trace_sampling is not None:
            if not all(config.get(key) for key in ('tracing_enabled', 'request_diagnostics_enabled', 'numeric_enabled', 'redis_stats_enabled')):
                raise ValueError('Bounded tracing requires all diagnostic observers')
            if not callable(numeric_sink):
                raise ValueError('Bounded tracing requires an evidence sink')
            require_bounded_trace_profile(self.pod)
        self.sampling_sink = numeric_sink
        self.previous = self.baseline_report['container_counters']
        self.previous_rates = self.baseline_report['container']
        self.previous_app = None
        self.cloud = None
        self.cloud_checked = 0
        self.recovery_started = None
        self.timings = {}
        self.numeric = None
        if not user_ids:
            raise ValueError("Run-scoped observer requires explicit account subjects")
        self.tracing = None
        self.trace_stream = None
        self.requests = self.redis_stats = None
        if config.get('request_diagnostics_enabled') or config.get('redis_stats_enabled'):
            evidence_spec = importlib.util.spec_from_file_location('phase7_evidence', Path(__file__).with_name('phase7-evidence-observer.py'))
            evidence = importlib.util.module_from_spec(evidence_spec)
            evidence_spec.loader.exec_module(evidence)
            if config.get('request_diagnostics_enabled'):
                if not self.pod.get('request_diagnostics_enabled') or not config.get('tracing_enabled'):
                    raise ValueError('Request diagnostics requires approved profile and tracing')
            if config.get('redis_stats_enabled'):
                self.redis_stats = evidence.RedisStats(env.CONTEXT, self.pod['pod_name'])
        if config.get('tracing_enabled'):
            tracing_spec = importlib.util.spec_from_file_location('phase7_tracing', Path(__file__).with_name('phase7-tracing-observer.py'))
            tracing_module = importlib.util.module_from_spec(tracing_spec)
            tracing_spec.loader.exec_module(tracing_module)
            self.tracing = tracing_module.TracingObserver(env.CONTEXT, env.NAMESPACE, self.pod['pod_name'])
            stream_spec = importlib.util.spec_from_file_location('phase7_trace_stream', Path(__file__).with_name('phase7-trace-stream.py'))
            stream_module = importlib.util.module_from_spec(stream_spec)
            stream_spec.loader.exec_module(stream_module)
            self.trace_stream = stream_module.IncrementalTraces(stream_module.PodFiles(env.CONTEXT, env.NAMESPACE, self.pod['pod_name']))
            initial = observed_call('tracing', self.tracing, self.timings)
            observed_call('tracing', lambda: self.bounded_trace_baseline(initial), self.timings)
            observed_call('tracing', lambda: self.trace_stream.initialize(initial), self.timings)
        if config.get('numeric_enabled'):
            if not self.pod.get('numeric_enabled') or numeric_sink is None:
                raise ValueError('Numeric observation requires approved profile and evidence sink')
            numeric_spec = importlib.util.spec_from_file_location('numeric_observer', Path(__file__).with_name('phase7-numeric-observer.py'))
            numeric_module = importlib.util.module_from_spec(numeric_spec); numeric_spec.loader.exec_module(numeric_module)
            self.numeric = numeric_module.NumericObserver.connect(env.CONTEXT, env.NAMESPACE, self.pod['pod_name'], numeric_sink, expected=self.pod)

        # Open the request tap last: later initialization errors must not leak a follow.
        if config.get('request_diagnostics_enabled'):
            try:
                self.requests = observed_call('requests', lambda: evidence.RequestEvents(
                    env.CONTEXT, self.pod['pod_name'], expected=self.pod), self.timings)
            except Exception:
                self.close()
                raise

    def note_event(self, record):
        if self.requests:
            self.requests.note(record)
        if self.trace_stream:
            if (record.get('operation') == 'enter'
                    and record.get('event') in ('http_trace', 'http_failure', 'http_expected')):
                trace = record.get('transport_trace')
                selected = trace.get('trace_sampled') if isinstance(trace, dict) else None
                if getattr(self, 'trace_sampling', None) is not None:
                    if type(selected) is not bool:
                        raise ValueError('Bounded trace sampling metadata missing')
                    if not selected:
                        return  # RequestEvents above still checks every enter nonce.
                elif selected is False:
                    raise ValueError('Trace sampling policy mismatch')
            self.trace_stream.note(record)

    def bounded_trace_budget(self, metrics):
        """An extra stop well below existing preservation/rotation limits; no reclaim."""
        if getattr(self, 'trace_sampling', None) is None:
            return
        checks = (('storage_kib', metrics.get('trace_storage_kib'), 4096, 'collector_storage_rotation_risk'),
                  ('spans', len(self.trace_stream.spans), 20000, 'trace_stream_capacity'))
        for kind, actual, limit, reason in checks:
            if not env.runner.finite(actual) or actual >= limit:
                if self.sampling_sink:
                    self.sampling_sink(dict(event='bounded_trace_budget_exceeded', epoch_seconds=time.time(),
                        kind=kind, actual=actual if env.runner.finite(actual) else None, limit=limit))
                error = ValueError('Bounded trace budget exceeded')
                error.safe_reason, error.tracing_metrics = reason, metrics
                raise error

    def bounded_trace_failure(self, reason, code='trace_stream_schema', **numbers):
        if self.sampling_sink:
            self.sampling_sink(dict(event='bounded_trace_integrity_failed', epoch_seconds=time.time(),
                reason=reason, **{key: value if env.runner.finite(value) else None for key, value in numbers.items()}))
        error = ValueError('Bounded trace integrity failed')
        error.safe_reason = code
        raise error

    def bounded_trace_baseline(self, metrics):
        if getattr(self, 'trace_sampling', None) is None:
            return
        values = [metrics.get(name) for name in ('otelcol_receiver_accepted_spans', 'otelcol_exporter_sent_spans')]
        if any(not env.runner.finite(value) or value != int(value) for value in values):
            self.bounded_trace_failure('baseline_counter_unknown', accepted=values[0], sent=values[1])
        if values[0] != values[1]:
            self.bounded_trace_failure('baseline_counter_mismatch', accepted=values[0], sent=values[1])

    def bounded_trace_integrity(self, metrics):
        if getattr(self, 'trace_sampling', None) is None:
            return
        stream = self.trace_stream
        unknown = {span['request_id'] for span in stream.spans.values()} - set(stream.known)
        if unknown:
            self.bounded_trace_failure('unknown_trace_nonce', 'trace_stream_coverage', unknown_trace_nonces=len(unknown))
        # Match the independent preservation contract for every sampled nonce;
        # a role on another request cannot fill this request's missing evidence.
        required_roles = {'http.request', 'db.acquire', 'db.query', 'redis.command'}
        roles_by_nonce = {nonce: set() for nonce in stream.known}
        for span in stream.spans.values():
            roles_by_nonce[span['request_id']].add(span['role'])
        missing_roles = sum(not required_roles <= roles for roles in roles_by_nonce.values())
        if missing_roles:
            self.bounded_trace_failure('sampled_required_roles_missing', 'trace_stream_roles',
                missing_role_nonces=missing_roles)
        for field in ('duplicate_spans', 'partial_tail_bytes', 'remaining_bytes'):
            actual = metrics.get(field)
            if type(actual) is not int or actual != 0:
                self.bounded_trace_failure(field, actual=actual, limit=0)
        count = len(stream.spans)
        if (metrics.get('coverage_complete') is not True or metrics.get('required_roles_present') is not True
                or type(metrics.get('matched_spans')) is not int or metrics['matched_spans'] != count
                or type(metrics.get('expected_requests')) is not int or metrics['expected_requests'] != len(stream.known)):
            self.bounded_trace_failure('coverage_or_count_mismatch', 'trace_stream_coverage', unique_spans=count)
        deltas = metrics.get('collector_deltas')
        if not isinstance(deltas, dict):
            self.bounded_trace_failure('collector_delta_unknown', unique_spans=count)
        values = [deltas.get(name) for name in ('otelcol_receiver_accepted_spans', 'otelcol_exporter_sent_spans')]
        if any(not env.runner.finite(value) or value != int(value) for value in values):
            self.bounded_trace_failure('collector_delta_unknown', accepted=values[0], sent=values[1], unique_spans=count)
        if any(value != count for value in values):
            self.bounded_trace_failure('collector_delta_mismatch', 'trace_stream_coverage',
                accepted=values[0], sent=values[1], unique_spans=count)

    def finish_evidence(self):
        # Final request and trace outcomes are independent; neither masks the other.
        result, failure = {}, None
        if self.requests:
            try:
                result = observed_call('requests', lambda: self.requests(final=True), self.timings)
            except Exception as error:
                failure = error
        if self.trace_stream:
            current = None
            try:
                current = observed_call('tracing', self.tracing, self.timings) if self.tracing else None
            except Exception as error:
                failure = failure or error
                self.trace_stream.emit('evidence_component_failure', phase='final', component='tracing', code=str(error))
            try:
                result['trace_evidence'] = observed_call('tracing', lambda: self.trace_stream.poll(final=True, counters=current), self.timings)
                observed_call('tracing', lambda: self.bounded_trace_integrity(result['trace_evidence']), self.timings)
                if current is not None:
                    observed_call('tracing', lambda: self.bounded_trace_budget(current), self.timings)
            except Exception as error:
                failure = failure or error
        if getattr(self, 'numeric', None):
            if not self.numeric.sample(final=True):
                failure = failure or ValueError('observer_numeric_contract_failed')
            result['numeric_evidence'] = dict(sequence=self.numeric.evidence.sequence, preserved_sequence=self.numeric.evidence.preserved_sequence,
                failure=self.numeric.failure, exclusive_cause='UNKNOWN')
        if failure:
            failure.final_evidence = result
            raise failure
        return result

    def close(self):
        try:
            if self.requests:self.requests.close()
        finally:
            if self.numeric:self.numeric.close()

    def db_state(self):
        if (self.cloud is None or time.monotonic() - self.cloud_checked >= 30
                or time.time() - min(item['observed_at'] for item in self.cloud) > 210):
            token = env.command(['gcloud', 'auth', 'print-access-token']).strip()
            with ThreadPoolExecutor(max_workers=2) as pool:
                cpu = pool.submit(env.cloud_metric, token, 'database/cpu/utilization')
                connections = pool.submit(env.cloud_metric, token, 'database/postgresql/num_backends')
                self.cloud = (cpu.result(), connections.result())
            self.cloud_checked = time.monotonic()
        return self.cloud

    def fast_state(self):
        started = time.time()
        pod = observed_call('pod', lambda: env.pod_state(json.loads(env.kube('-n', env.NAMESPACE, 'get', 'pods', '-l', env.SELECTOR, '-o', 'json'))), self.timings)
        if pod['pod_uid'] != self.pod['pod_uid']:
            raise ValueError('Pod changed since environment freeze')
        resources = observed_call('cgroup', lambda: env.container_counters(pod['pod_name']), self.timings)
        if resources['observed_at'] == self.previous['observed_at']:
            rates = dict(self.previous_rates)
            rates['memory_bytes'] = resources['memory_bytes']
        else:
            rates = env.delta_rates(self.previous, resources, 1)
            self.previous, self.previous_rates = resources, rates
        started = min(started, resources['observed_at'])
        app = observed_call('app', lambda: env.app_snapshot(self.origin, self.concert), self.timings)
        residual, integrity = observed_call('redis', lambda: redis_state(pod['pod_name'], self.concert, self.users), self.timings)
        self.request_metrics = observed_call('requests', self.requests, self.timings) if self.requests else None
        self.redis_metrics = observed_call('redis_stats', self.redis_stats, self.timings) if self.redis_stats else None
        if self.redis_metrics:
            started = min(started, self.redis_metrics['observed_at'])
        return started, pod, rates, app, residual, integrity

    def __call__(self):
        self.timings = {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            fast_future = pool.submit(self.fast_state)
            db_future = pool.submit(observed_call, 'cloudsql', self.db_state, self.timings)
            generator_future = pool.submit(observed_call, 'generator', generator, self.timings)
            started, pod, rates, app, residual, integrity = fast_future.result()
            cpu, connections = db_future.result()
            generated = generator_future.result()
        # Lettuce interval mean comes from real command counters; no commands
        # in the interval means no observation, not zero latency.
        if self.previous_app is None:
            previous = self.baseline_report['app']
        else:
            previous = self.previous_app
        command_delta = app['redis_command_count'] - previous['redis_command_count']
        seconds_delta = app['redis_command_seconds_sum'] - previous['redis_command_seconds_sum']
        self.previous_app = app
        if command_delta <= 0 or seconds_delta < 0:
            raise ValueError('Redis latency interval unavailable or counters reset')
        base = self.baseline_report
        pool_checks = pool_recovery_checks(base, app, connections)
        cloud_recovered = (cpu['value'] <= max(.5, base['db_cpu']['value'] * 2)
                           and all(check['passed'] for check in pool_checks.values()))
        if self.recovery_started:
            cloud_recovered = cloud_recovered and min(cpu['observed_at'], connections['observed_at']) >= self.recovery_started
        recovered = (cloud_recovered and app['hikari_pending'] == 0
                     and app['hikari_active'] <= base['app']['hikari_active'] + 1
                     and app['hikari_timeouts'] == base['app']['hikari_timeouts']
                     and rates['cpu_cores'] <= max(.375, base['container']['cpu_cores'] * 2)
                     and rates['memory_bytes'] <= base['container']['memory_bytes'] + 768 * 1024 * 1024 * .1
                     and app['waiting'] == base['app']['waiting'] and app['active'] == base['app']['active'])
        checks = {
            'db_cpu': (cpu['value'], max(.5, base['db_cpu']['value'] * 2)),
            'hikari_pending': (app['hikari_pending'], 0),
            'hikari_active': (app['hikari_active'], base['app']['hikari_active'] + 1),
            'hikari_timeouts': (app['hikari_timeouts'], base['app']['hikari_timeouts']),
            'cpu_cores': (rates['cpu_cores'], max(.375, base['container']['cpu_cores'] * 2)),
            'memory_bytes': (rates['memory_bytes'], base['container']['memory_bytes'] + 768 * 1024 * 1024 * .1),
            'waiting': (app['waiting'], base['app']['waiting']),
            'active': (app['active'], base['app']['active']),
        }
        checks = {key: {'actual': actual, 'limit': limit, 'passed': actual <= limit} for key, (actual, limit) in checks.items()}
        checks.update(pool_checks)
        for key in ('waiting', 'active'):
            checks[key]['passed'] = checks[key]['actual'] == checks[key]['limit']
        checks['post_load_db_sample'] = {'actual': min(cpu['observed_at'], connections['observed_at']),
                                         'limit': self.recovery_started or 0,
                                         'passed': not self.recovery_started or min(cpu['observed_at'], connections['observed_at']) >= self.recovery_started}
        tracing_metrics = observed_call('tracing', self.tracing, self.timings) if self.tracing else None
        if self.trace_stream:
            observed_call('tracing', lambda: self.bounded_trace_budget(tracing_metrics), self.timings)
            observed_call('tracing', lambda: self.trace_stream.poll(counters=tracing_metrics), self.timings)
            observed_call('tracing', lambda: self.bounded_trace_budget(tracing_metrics), self.timings)
        if self.numeric and not self.numeric.sample():
            raise ValueError('observer_numeric_contract_failed')
        return dict(tracing_metrics=tracing_metrics, request_evidence=self.request_metrics,
                    redis_stats=self.redis_metrics, observed_at=min(started, app['observed_at']),
                    recovery_checks=checks,
                    component_seconds=dict(self.timings),
                    db_observed_at=min(cpu['observed_at'], connections['observed_at']),
                    pod_uid=pod['pod_uid'], restarts=pod['restarts'],
                    oom_events=int(pod['oom_last_termination']), ready=pod['ready'], health_up=app['health_up'],
                    integrity_ok=integrity, residual_sessions=residual, metrics_recovered=bool(recovered),
                    # HTTP error gate comes from runner's actual queue responses,
                    # injected by Runner.observe (no duplicate server histogram estimate).
                    error_rate=0, db_cpu_ratio=cpu['value'], db_connections=connections['value'],
                    db_application_connections=connections['by_database']['ticketing']['value'],
                    db_management_connections=connections['by_database']['cloudsqladmin']['value'],
                    **{key: app[key] for key in ('hikari_idle', 'hikari_total', 'hikari_max', 'hikari_min')},
                    redis_latency_ms=seconds_delta / command_delta * 1000,
                    hikari_active=app['hikari_active'], hikari_pending=app['hikari_pending'],
                    hikari_timeouts=int(app['hikari_timeouts']), waiting=int(app['waiting']), active=int(app['active']),
                    **rates, **generated)
