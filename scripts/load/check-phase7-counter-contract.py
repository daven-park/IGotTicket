#!/usr/bin/env python3
"""VM-only synthetic Collector experiment. No cloud calls or inherited credentials."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request

IMAGE = 'otel/opentelemetry-collector-contrib:0.159.0@sha256:1f2c54a30e713fac6b3ae77a1ec84010c2007e29ced8ec666214fc2f6739c1cc'
BINARY_SHA = '977816fd6c999ba93db76c66fca458d0434175edb1bc220a2c920df418fc8aa0'
ROOT = Path(__file__).resolve().parents[2]
module_spec = importlib.util.spec_from_file_location('counter_contract', Path(__file__).with_name('phase7-collector-counters.py'))
contract = importlib.util.module_from_spec(module_spec); module_spec.loader.exec_module(contract)
NAMES = {'accepted': 'otelcol_receiver_accepted_spans', 'sent': 'otelcol_exporter_sent_spans',
         'failed': 'otelcol_exporter_send_failed_spans', 'refused': 'otelcol_receiver_refused_spans',
         'receiver_failed': 'otelcol_receiver_failed_spans', 'filtered': 'otelcol_processor_filter_spans_filtered'}


def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def read_metrics():
    with urllib.request.urlopen('http://127.0.0.1:8888/metrics', timeout=2) as response:
        raw = response.read(1024*1024+1).decode()
    if len(raw.encode()) > 1024*1024:
        raise RuntimeError('metrics_size')
    values = {}
    for line in raw.splitlines():
        match = re.fullmatch(r'(otelcol_[a-z_]+)(?:\{([^\n]*)\})?\s+([0-9.eE+\-]+)', line)
        if match:
            name = match[1].removesuffix('_total')
            if name in NAMES.values() or name == 'otelcol_process_uptime':
                value = float(match[3])
                values[name] = values.get(name, 0) + value
    if 'otelcol_process_uptime' not in values:
        raise RuntimeError('metrics_uptime_missing')
    counters = {key: values.get(name) for key, name in NAMES.items()}
    if contract.strict_counters(raw) != counters:
        raise RuntimeError('strict_counter_parser_disagreement')
    return counters


def fixture():
    scopes = []
    for index, role in enumerate(('http.request', 'db.acquire', 'db.query', 'redis.command'), 1):
        span = dict(traceId='a'*32, spanId=str(index)*16, name=role,
                    kind=2 if index == 1 else 3, startTimeUnixNano='1000000', endTimeUnixNano='3000000')
        if index > 1:
            span['parentSpanId'] = '1'*16
            span['attributes'] = [dict(key='db.system.name', value=dict(stringValue='redis' if index == 4 else 'postgresql'))]
        scopes.append(dict(scope=dict(name='io.opentelemetry.jdbc-datasource' if index == 2 else 'fixture'), spans=[span]))
    return dict(resourceSpans=[dict(resource={}, scopeSpans=scopes)])


def experiment(binary, config, root, mode):
    otlp, health = port(), port()
    output = root/(mode+'.jsonl')
    env = dict(PATH=os.defpath, PHASE7_OTLP_ENDPOINT=f'127.0.0.1:{otlp}',
               PHASE7_HEALTH_ENDPOINT=f'127.0.0.1:{health}',
               PHASE7_TRACE_OUTPUT='/dev/full' if mode == 'write_failure' else str(output))
    # Exact tracked YAML; only documented environment values vary. Rotation disables buffering.
    proc = subprocess.Popen([str(binary), '--config='+str(config)], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    diagnostic = {'bytes': 0, 'tail': bytearray()}
    def drain():
        while True:
            block = proc.stderr.read(4096)
            if not block:
                break
            diagnostic['bytes'] += len(block)
            diagnostic['tail'].extend(block)
            del diagnostic['tail'][:-65536]
    thread = threading.Thread(target=drain, daemon=True); thread.start()
    result = {'mode': mode, 'pid': proc.pid, 'config_sha256': hashlib.sha256(config.read_bytes()).hexdigest()}
    try:
        deadline = time.monotonic()+12
        while True:
            if proc.poll() is not None:
                raise RuntimeError('collector_exited_before_ready')
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{health}/', timeout=.5):
                    break
            except (OSError, urllib.error.URLError):
                if time.monotonic() >= deadline:
                    raise RuntimeError('collector_readiness_timeout')
                time.sleep(.1)
        result['before'] = read_metrics()
        request = urllib.request.Request(f'http://127.0.0.1:{otlp}/v1/traces',
                  data=json.dumps(fixture()).encode(), headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=3) as response:
            result['otlp_http_status'] = response.status
            # Synthetic response is discarded; it cannot be used as evidence of export success.
            response.read(4096)
        deadline = time.monotonic()+12
        while True:
            sample = read_metrics()
            reached = (sample['failed'] or 0) >= 4 if mode == 'write_failure' else (sample['sent'] or 0) >= 4
            if reached:
                break
            if time.monotonic() >= deadline:
                result['last_sample'] = sample
                raise RuntimeError('counter_transition_timeout')
            time.sleep(.15)
        result['after'] = sample
        result['exported_file_bytes'] = output.stat().st_size if output.exists() else 0
        result['passed'] = (sample['accepted'] == 4 and
                           ((sample['failed'] == 4 and sample['sent'] == 0) if mode == 'write_failure'
                            else (sample['sent'] == 4 and sample['failed'] is None and result['exported_file_bytes'] > 0)))
    except Exception as error:
        result.update(passed=False, failure={'code': error.safe_code if isinstance(error, contract.CounterMetricsError) else (str(error) if isinstance(error, RuntimeError) else 'fixture_io'),
                                            'class': type(error).__name__})
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait(timeout=3)
        result['owned_process_reaped'] = proc.poll() is not None
        result['collector_exit_code'] = proc.returncode
        thread.join(timeout=3)
        result['stderr_bytes'] = diagnostic['bytes']
        result['stderr_fixed_indicators'] = [label for label, needle in
            (('configuration', b'configuration'), ('permission_denied', b'permission denied'), ('no_space', b'no space left'))
            if needle in bytes(diagnostic['tail']).lower()]
        proc.stderr.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collector-bin', required=True, type=Path)
    args = parser.parse_args()
    result = dict(passed=False, image=IMAGE, raw_output_stored=False, cloud_load=False, experiments=[])
    root = None
    try:
        binary = args.collector_bin.resolve()
        result['binary_sha256'] = hashlib.sha256(binary.read_bytes()).hexdigest()
        if result['binary_sha256'] != BINARY_SHA:
            raise RuntimeError('binary_digest_mismatch')
        with socket.socket() as s:
            s.bind(('127.0.0.1', 8888))
        config = ROOT/'deploy/helm/virtual-room/files/phase7-collector.yaml'
        with tempfile.TemporaryDirectory(prefix='phase7-counter-fixture-') as directory:
            root = Path(directory)
            for mode in ('success', 'write_failure', 'restart_success'):
                report = experiment(binary, config, root, mode)
                result['experiments'].append(report)
                if not report['passed']:
                    raise RuntimeError('counter_experiment_failed')
        result['fixture_directory_removed'] = not root.exists()
        try:
            read_metrics()
        except (OSError, urllib.error.URLError):
            result['metrics_unavailable_after_shutdown'] = True
        else:
            raise RuntimeError('metrics_listener_remains')
        result['passed'] = result['fixture_directory_removed'] and all(r['owned_process_reaped'] for r in result['experiments'])
    except Exception as error:
        result['failure'] = {'code': str(error) if isinstance(error, RuntimeError) else 'counter_probe_failed',
                             'class': type(error).__name__}
    finally:
        result['fixture_directory_removed'] = root is None or not root.exists()
    print(json.dumps(result, allow_nan=False))
    return 0 if result['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
