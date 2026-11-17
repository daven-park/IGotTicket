#!/usr/bin/env python3
"""Approved interactive Phase 7 stages with one private, reusable account pool.

No automatic progression: after each stage the operator reviews its evidence and
selects the next stage on stdin. Credentials stay in memory; CSV is in a repo-outside
TemporaryDirectory removed in finally. Accounts follow the seven-day retention policy.
"""
import argparse
import base64
import importlib.util
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import signal
import tempfile
import threading
import time
import traceback
import urllib.request


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


r = module('phase7', 'run-phase7-queue.py')
g = module('phase7_gke', 'phase7-gke-observer.py')


def auth(base, path, payload):
    request = urllib.request.Request(base + path, data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), r.NoRedirect()).open(request, timeout=10) as response:
        return response.status, json.loads(response.read(65536))


def write_safe(path, value):
    text = json.dumps(value, indent=2, allow_nan=False)
    if re.search(r'eyJ[A-Za-z0-9_-]+\.', text):
        raise ValueError('Refusing credential-bearing evidence')
    temporary = path.with_suffix('.writing')
    with temporary.open('w') as file:
        file.write(text + '\n')
    temporary.replace(path)


def heartbeat(stage, finished):
    while not finished.wait(30):
        with stage.lock:
            value = {'stage_vus': len(stage.tokens), 'elapsed_seconds': round(time.monotonic() - stage.started),
                     'counts': dict(stage.counts), 'stop_reason': stage.reason}
        if stage.window_samples:
            value['last_window'] = stage.window_samples[-1]
        print(json.dumps(value), flush=True)


def write_event(file, value):
    text = json.dumps(value, allow_nan=False)
    if re.search(r'eyJ[A-Za-z0-9_-]+\.', text):
        raise ValueError('Refusing credential-bearing diagnostic')
    file.write(text + '\n')
    file.flush()


def write_durable_event(file, value):
    """Explicit ACK boundary: flush alone never authorizes retention."""
    write_event(file, value)
    os.fsync(file.fileno())


def next_stage(current, target):
    if current not in r.STAGES or target not in r.STAGES or current > target:
        raise ValueError('Invalid approved stage target')
    return None if current == target else r.STAGES[r.STAGES.index(current) + 1]


def observer_configuration(origin, baseline, tracing_enabled=False, request_diagnostics_enabled=False, redis_stats_enabled=False, numeric_enabled=False, trace_sampling=None):
    if baseline['pod'].get('approved_tracing_configuration') and not tracing_enabled:
        raise ValueError('Approved tracing profile requires tracing observation')
    if tracing_enabled and not baseline['pod'].get('approved_tracing_configuration'):
        raise ValueError('Tracing requires the approved diagnostic image and agent configuration')
    if bool(baseline['pod'].get('request_diagnostics_enabled')) != request_diagnostics_enabled or (request_diagnostics_enabled and not tracing_enabled):
        raise ValueError('Request diagnostics observation must match approved profile')
    if bool(baseline['pod'].get('numeric_enabled')) != numeric_enabled or (numeric_enabled and not request_diagnostics_enabled):
        raise ValueError('Numeric observation must match approved profile and request diagnostics')
    trace_sampling = r.checked_trace_sampling(trace_sampling)
    if trace_sampling is not None:
        if not all((tracing_enabled, request_diagnostics_enabled, numeric_enabled, redis_stats_enabled)):
            raise ValueError('Bounded tracing requires all diagnostic observers')
        g.require_bounded_trace_profile(baseline['pod'])
    return dict(internal_origin=origin, baseline=baseline, tracing_enabled=tracing_enabled,
                request_diagnostics_enabled=request_diagnostics_enabled, redis_stats_enabled=redis_stats_enabled, numeric_enabled=numeric_enabled,
                trace_sampling=trace_sampling)


def finalize_evidence(observer, sink):
    """Never mask execution/cleanup failure with a final collector failure."""
    try:
        result = dict(passed=True, request_evidence=observer.finish_evidence())
        sink(dict(event='evidence_collection_finished', epoch_seconds=time.time(), **result))
        return result
    except Exception as error:
        result = dict(passed=False, code=r.diagnostics.safe_observer_code(str(error)) or 'observer_requests_contract_failed',
                      diagnostic=r.diagnostics.safe_diagnostic(getattr(error, 'diagnostic', r.diagnostics.exception_diagnostic(error))),
                      request_evidence=r.diagnostics.safe_request_metrics(getattr(error, 'evidence_metrics', None)))
        final=getattr(error,'final_evidence',{})
        if not isinstance(final,dict):final={}
        result['request_evidence'] = r.diagnostics.safe_request_metrics(final) or result['request_evidence']
        result['trace_evidence'] = r.diagnostics.safe_trace_stream_metrics(final.get('trace_evidence'))
        result['numeric_evidence'] = r.diagnostics.safe_numeric_metrics(final.get('numeric_evidence'))
        try:
            sink(dict(event='evidence_collection_failed', epoch_seconds=time.time(), **result))
        except Exception:
            result['diagnostic_logging_failed'] = True
        return result


PREPARATION_REASONS = {
    'Diagnostic artifact checksum mismatch': 'diagnostic_artifact_mismatch',
    'Request diagnostics observation must match approved profile': 'request_diagnostics_profile_mismatch',
    'Approved tracing profile requires tracing observation': 'tracing_observation_required',
    'Port-forward failed': 'port_forward_failed',
    'Port-forward not ready': 'port_forward_not_ready',
    'Pre-stage baseline/image gate failed': 'baseline_mismatch',
    'Backend changed during preflight': 'backend_changed',
    'Exactly one backend Pod required': 'backend_count_invalid',
    'Backend Pod is terminating': 'backend_terminating',
    'Missing or ambiguous Cloud SQL metric': 'cloudsql_metric_ambiguous',
    'Metric missing or invalid': 'app_metric_missing',
    'Container cgroup counters missing': 'cgroup_counters_missing',
    'Dedicated account preparation failed': 'account_preparation_failed',
    'Pre-authentication failed': 'authentication_failed',
    'Tracing requires the approved diagnostic image and agent configuration': 'tracing_profile_unapproved',
    'Numeric observation must match approved profile and request diagnostics': 'numeric_profile_mismatch',
    'Bounded tracing requires reviewed unsampled diagnostic support': 'bounded_trace_profile_unapproved',
    'Bounded tracing requires all diagnostic observers': 'bounded_trace_observers_required',
    'Bounded tracing requires an evidence sink': 'bounded_trace_sink_required',
    'Invalid bounded trace sampling policy': 'bounded_trace_policy_invalid',
}


def failure_context(error, step):
    # Source location, fixed reason and numeric diagnostics only; no exception text.
    numeric_reader = module('session_numeric_reader', 'collect-phase7-numeric.py')
    numeric_code = str(error) if str(error) in numeric_reader.CODES else None
    result = {'preparation_step': step,
              'failure_code': numeric_code or r.diagnostics.safe_observer_code(str(error)) or PREPARATION_REASONS.get(str(error), 'unclassified_failure'),
              'diagnostic': r.diagnostics.safe_diagnostic(getattr(error, 'diagnostic', r.diagnostics.exception_diagnostic(error))),
              'exception_class': type(error).__name__ if type(error).__name__ in
                  {'ValueError', 'KeyError', 'TypeError', 'AttributeError', 'TimeoutExpired',
                   'CalledProcessError', 'HTTPError', 'URLError', 'TimeoutError', 'OSError'} else 'Other'}
    allowed = {Path(__file__).resolve(), Path(g.env.__file__).resolve(), Path(r.__file__).resolve()}
    for frame in traceback.extract_tb(error.__traceback__):
        if Path(frame.filename).resolve() in allowed and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', frame.name):
            result['failure_location'] = {'file': Path(frame.filename).name,
                                          'function': frame.name, 'line': frame.lineno}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--internal-origin', default='http://127.0.0.1:18082')
    parser.add_argument('--resume-reviewed', action='store_true', help='Resume one reviewed stage with passing predecessor evidence and a new account pool')
    parser.add_argument('--tracing-enabled', action='store_true', help='Require approved tracing profile and monitor Collector state/loss/storage')
    parser.add_argument('--request-diagnostics-enabled', action='store_true', help='Require reviewed request diagnostics profile and bounded server event coverage')
    parser.add_argument('--numeric-enabled', action='store_true', help='Require reviewed dev JFR profile and continuous identity-fenced numeric logs')
    parser.add_argument('--bounded-tracing', action='store_true', help='Explicitly use the manifest bounded sampling policy; every enter retains request diagnostics')
    parser.add_argument('--redis-stats-enabled', action='store_true', help='Collect allowlisted Redis INFO numbers and interval counters')
    parser.add_argument('--remote-generator', action='store_true', help='Use the approved existing load VM; GKE observation remains local')
    parser.add_argument('--target-vus', type=int, choices=r.STAGES, default=1000,
                        help='Explicit session ceiling; default remains 1000')
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text())
    r.validate_manifest(manifest, False)  # Before any signup/login request.
    trace_sampling = r.checked_trace_sampling(manifest.get('trace_sampling'))
    if args.bounded_tracing != (trace_sampling is not None):
        raise ValueError('Bounded tracing opt-in and manifest policy must match')
    if trace_sampling is not None and not all((args.tracing_enabled, args.request_diagnostics_enabled,
                                               args.numeric_enabled, args.redis_stats_enabled)):
        raise ValueError('Bounded tracing requires all diagnostic observers')
    next_stage(manifest['vus'], args.target_vus)
    runner_class = r.Runner
    if args.remote_generator:
        if manifest['generator_location'].get('instance') != 'ticketing-k6-load':
            raise ValueError('Remote generator approval/manifest mismatch')
        runner_class = module('phase7_remote', 'phase7-remote-generator.py').RemoteRunner
    if manifest['vus'] != 5 and not args.resume_reviewed:
        raise ValueError('New account session starts with the 5-VU probe')
    origin = g.env.validate_origin(args.internal_origin)
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    group = manifest['account_run_id']
    if not re.fullmatch(r'[A-Za-z0-9-]{1,60}', group):
        raise ValueError('Invalid dedicated account run ID')
    credential = secrets.token_urlsafe(36)
    created = 0
    expected = manifest['vus']
    previous = Path(manifest['previous_recovery_evidence']) if expected != 5 else None
    active_stage = None
    diagnostic_file = None
    observer = None
    interrupted = threading.Event()
    ledger = {'account_run_id': group, 'accounts_created': 0, 'runs': [],
              'account_pattern': 'queue-load-' + group + '-{1..N}@load.test',
              'started_at': time.time(), 'accounts_deleted': 0,
              'cost_policy': manifest.get('cost_policy'), 'target_vus': args.target_vus,
              'recovery_policy_version': g.GkeObserver.recovery_policy_version,
              'cleanup_policy': dict(r.DEFAULT_CLEANUP_POLICY),
              'trace_sampling_policy': trace_sampling,
              'runner_sources_sha256': {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                  for name in ('run-phase7-session.py', 'run-phase7-queue.py', 'phase7-gke-observer.py', 'prepare-phase7-environment.py', 'phase7-diagnostics.py', 'phase7-remote-generator.py', 'phase7-burst-observer.py', 'phase7-evidence-observer.py', 'collect-phase7-request-diagnostics.py', 'collect-phase7-redis-stats.py', 'phase7-tracing-observer.py', 'phase7-trace-stream.py', 'collect-phase7-traces.py', 'collect-phase7-numeric.py', 'phase7-numeric-observer.py', 'phase7-numeric-source.py', 'phase7-numeric-contract.py', 'phase7-trace-retention.py')}}
    diagnostic_lock = threading.Lock()
    cause_link = module('phase7_stop_link', 'phase7-evidence-observer.py').StopCauseLink()
    def event_sink(record):
        value = dict(run_id=f'{group}-{expected}vu', vus=expected, **record)
        with diagnostic_lock:
            write_event(diagnostic_file, value)
        linked = cause_link.note(record)
        if linked:
            with diagnostic_lock:
                write_event(diagnostic_file, dict(run_id=f'{group}-{expected}vu', vus=expected, **linked))
        if record['event'] in ('stop_requested', 'observation_failure', 'recovery_failed', 'session_exception', 'session_interrupted'):
            print(json.dumps(value), flush=True)
    def interrupt(*_):
        interrupted.set()
        if active_stage:
            active_stage.abort('interrupted')
        else:
            raise KeyboardInterrupt()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, interrupt)
    preparation_step = 'stage_setup'
    try:
        with tempfile.TemporaryDirectory(prefix='virtual-room-phase7-private-') as private:
            while expected is not None and not interrupted.is_set():
                cause_link = module('phase7_stage_stop_link', 'phase7-evidence-observer.py').StopCauseLink()
                diagnostic_file = (output / f'{expected}-diagnostics.jsonl').open('x')
                os.chmod(diagnostic_file.name, 0o600)
                event_sink(dict(epoch_seconds=time.time(), phase='preparation', event='stage_preparation_started'))
                # Fresh fixed conditions before preparation and again after it.
                preparation_step = 'preflight_port_forward'
                with g.env.port_forward(origin, True):
                    preparation_step = 'preflight_collect'
                    preflight = g.env.collect(origin, manifest['concert_id'])
                preparation_step = 'preflight_fixed_conditions'
                if (not preflight['fast_observation_ready'] or preflight['app']['waiting']
                        or preflight['app']['active'] or preflight['pod']['image_id'] != manifest['image']
                        or preflight['pod']['pod_resources'] != manifest['pod_resources']
                        or preflight['admission_policy'] != manifest['admission_policy']
                        or any(a['target'] != 'develop' or a['revision'] != manifest['revision']
                               or a['sync'] != 'Synced' or a['health'] != 'Healthy' for a in preflight['argo'])):
                    raise ValueError('Pre-stage baseline/image gate failed')
                preparation_step = 'tracing_profile'
                observer_configuration(origin, preflight, args.tracing_enabled, args.request_diagnostics_enabled, args.redis_stats_enabled, args.numeric_enabled, trace_sampling)
                if args.numeric_enabled:
                    preparation_step = 'numeric_readiness'
                    module('numeric_preparation', 'phase7-numeric-observer.py').prepare(
                        g.env.CONTEXT, g.env.NAMESPACE, preflight['pod']['pod_name'], event_sink, expected=preflight['pod'])
                preparation_step = 'signup'
                while created < expected:
                    if interrupted.is_set():
                        return 1
                    index = created + 1
                    status, _ = auth(manifest['base_url'], '/api/auth/signup', {
                        'email': f'queue-load-{group}-{index}@load.test', 'password': credential,
                        'name': f'Phase7 Load {index}'})
                    if status != 201:
                        raise ValueError('Dedicated account preparation failed')
                    created += 1
                    ledger['accounts_created'] = created
                    write_safe(output / 'session.json', ledger)
                    if created % 25 == 0 or created == expected:
                        print(json.dumps({'stage_vus': expected, 'accounts_created': created}), flush=True)
                    time.sleep(.1)
                preparation_step = 'login'
                tokens = []
                for index in range(1, expected + 1):
                    if interrupted.is_set():
                        return 1
                    status, body = auth(manifest['base_url'], '/api/auth/login', {
                        'email': f'queue-load-{group}-{index}@load.test', 'password': credential})
                    if status != 200:
                        raise ValueError('Pre-authentication failed')
                    tokens.append(body['data']['accessToken'])
                    time.sleep(.1)
                preparation_step = 'token_validation'
                token_file = Path(private) / 'tokens.csv'
                token_file.write_text('accessToken\n' + '\n'.join(tokens) + '\n')
                token_file.chmod(0o600)
                tokens = r.load_tokens(token_file, expected, 720)
                preparation_step = 'baseline_port_forward'
                with g.env.port_forward(origin, True):
                    preparation_step = 'baseline_collect'
                    baseline = g.env.collect(origin, manifest['concert_id'])
                    stage_manifest = dict(manifest, vus=expected, run_id=f'{group}-{expected}vu',
                        recovery_policy_version=g.GkeObserver.recovery_policy_version, tracing_enabled=args.tracing_enabled,
                        previous_recovery_evidence=str(previous) if previous else None)
                    r.validate_manifest(stage_manifest, False)
                    preparation_step = 'observer_setup'
                    observer = g.GkeObserver(observer_configuration(origin, baseline, args.tracing_enabled, args.request_diagnostics_enabled, args.redis_stats_enabled, args.numeric_enabled, trace_sampling),
                        [json.loads(base64.urlsafe_b64decode(token.split('.')[1] + '=' * (-len(token.split('.')[1]) % 4)))['sub'] for token in tokens],
                        manifest['concert_id'], numeric_sink=event_sink)
                    if observer.requests:
                        observer.requests.sink = lambda record: (observer.numeric.note(record) if observer.numeric else None, event_sink(record))
                    if observer.trace_stream:
                        observer.trace_stream.sink = event_sink
                    active_stage = runner_class(tokens, r.Transport(manifest['base_url'], trace_sampling=trace_sampling), observer,
                        concert_id=manifest['concert_id'], max_wait=max(120, math.ceil(expected / manifest['admission_policy']['admit-rate-per-second']) + 60), event_sink=event_sink)
                    finished = threading.Event()
                    progress = threading.Thread(target=heartbeat, args=(active_stage, finished), daemon=True)
                    active_stage.started = time.monotonic()
                    progress.start()
                    print(json.dumps({'stage_started': expected, 'warmup_seconds': 60, 'measurement_seconds': 300,
                                      'max_wait_seconds': active_stage.max_wait}), flush=True)
                    burst = module('phase7_burst', 'phase7-burst-observer.py')
                    sampler = burst.Sampler(lambda: burst.server_values(g.env.prometheus(
                        g.env.http(origin + '/actuator/prometheus'))),
                        lambda kind, **fields: event_sink(dict(epoch_seconds=time.time(), event=kind, **fields)),
                        active_stage.abort, 'server_burst_sample')
                    try:
                        if observer.numeric:observer.numeric.start(active_stage.abort)
                        sampler.start()
                        preparation_step = 'stage_execution'
                        summary = active_stage.run()
                    finally:
                        try:
                            sampler.close()
                        finally:
                            finished.set()
                            progress.join(timeout=1)
                            try:
                                evidence_result = finalize_evidence(observer, event_sink)
                            finally:
                                observer.close()
                            linked = cause_link.note({}, final=True)
                            if linked:
                                event_sink(linked)
                    summary['evidence_collection'] = evidence_result
                    if not evidence_result['passed']:
                        summary['stage_passed'] = False
                        summary['stop_reason'] = summary['stop_reason'] or 'observation_failed'
                    summary['run_id'] = stage_manifest['run_id']
                    summary['account_run_id'] = group
                    summary['cost_policy'] = stage_manifest.get('cost_policy')
                    summary['max_wait_seconds'] = active_stage.max_wait
                    write_safe(output / f'{expected}-manifest.json', stage_manifest)
                    write_safe(output / f'{expected}-baseline.json', baseline)
                    report = output / f'{expected}-summary.json'
                    write_safe(report, summary)
                    ledger['runs'].append({'vus': expected, 'stage_passed': summary['stage_passed'],
                                          'recovery_passed': summary['recovery_passed'], 'stop_reason': summary['stop_reason']})
                    ledger['last_stage_finished_at'] = time.time()
                    write_safe(output / 'session.json', ledger)
                    print(json.dumps({'stage_finished': expected, 'stage_passed': summary['stage_passed'],
                                      'recovery_passed': summary['recovery_passed'], 'stop_reason': summary['stop_reason'],
                                      'counts': summary['counts'], 'measurement_p95_ms': summary['measurement_p95_ms'],
                                      'measurement_rps': summary['measurement_rps']}), flush=True)
                token_file.unlink(missing_ok=True)
                tokens.clear()
                active_stage = None
                diagnostic_file.close()
                diagnostic_file = None
                if not summary['stage_passed']:
                    print('STOPPED_AT_FAILED_GATE; no increase or automatic retry', flush=True)
                    return 1
                previous = report
                expected = next_stage(expected, args.target_vus)
                if expected is None:
                    print(f'TARGET_{args.target_vus}_VU_PASSED', flush=True)
                    return 0
                print(f'REVIEW_REQUIRED: type {expected} to run that single stage, or stop', flush=True)
                selected = input().strip()
                if selected != str(expected):
                    return 0
    except KeyboardInterrupt:
        if diagnostic_file:
            event_sink(dict(epoch_seconds=time.time(), phase='execution' if active_stage else 'preparation',
                            event='session_interrupted'))
        raise
    except Exception as error:
        if diagnostic_file:
            event_sink(dict(epoch_seconds=time.time(), phase='execution' if active_stage else 'preparation',
                            event='session_exception', diagnostic=r.diagnostics.exception_diagnostic(error),
                            **failure_context(error, preparation_step)))
        raise
    finally:
        if observer:observer.close()
        if diagnostic_file:
            diagnostic_file.close()
        ledger.update(finished_at=time.time(), temporary_jwt_files_removed=True)
        write_safe(output / 'session.json', ledger)
        print('SESSION_CLOSED: temporary JWT files removed; run accounts retained', flush=True)
    return 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('Session interrupted; temporary JWT cleanup completed', flush=True)
        raise SystemExit(130)
    except Exception:
        print('Session preparation/execution failed; credentials and response bodies suppressed', flush=True)
        raise SystemExit(2)
