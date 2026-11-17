#!/usr/bin/env python3
"""Correlate safe diagnostic request IDs; raw Cloud Logging entries never saved."""
import argparse
from collections import Counter
import datetime
import json
import math
from pathlib import Path
import re
import subprocess
import urllib.parse


SAFE_STATUS_DETAILS = frozenset({
    'failed_to_pick_backend', 'backend_connection_closed_before_data_sent_to_client',
    'backend_timeout', 'failed_to_connect_to_backend', 'response_sent_by_backend',
    'client_disconnected_before_any_response', 'client_disconnected_after_partial_response', 'client_timed_out',
    'backend_connection_closed_after_partial_response_sent', 'failed_to_negotiate_ssl_with_backend',
})


def correlate(events, entries, limit):
    if len(entries) >= limit:
        raise ValueError('Ingress result possibly truncated')
    requests = {}
    for event in events:
        trace = event.get('transport_trace') or {}
        key = trace.get('request_id')
        if event.get('operation') == 'enter' and isinstance(key, str) and re.fullmatch('[0-9a-f]{32}', key):
            requests[key] = event
    matches = {}
    statuses = Counter()
    details = Counter()
    for entry in entries:
        http = entry.get('httpRequest', {})
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(http.get('requestUrl', '')).query)
        keys = query.get('phase7Request', [])
        if len(keys) != 1 or keys[0] not in requests:
            continue
        status = http.get('status')
        if type(status) is not int:
            raise ValueError('Ingress status missing')
        latency = http.get('latency', '')
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?s', latency):
            raise ValueError('Ingress latency missing')
        detail = entry.get('jsonPayload', {}).get('statusDetails')
        detail = detail if isinstance(detail, str) and detail in SAFE_STATUS_DETAILS else 'unclassified_lb_detail'
        value = {'http_status': status, 'latency_seconds': float(latency[:-1]), 'status_detail': detail}
        details[detail] += 1
        matches.setdefault(keys[0], []).append(value)
        statuses[status] += 1
    failures = []
    for key, event in requests.items():
        if event.get('http_status', 0) == 0 or event.get('http_status', 0) >= 500:
            failures.append({'request_id': key, 'client_latency_ms': event['latency_ms'],
                             'transport_trace': {name: value for name, value in event['transport_trace'].items()
                                if (name == 'request_id' and value == key)
                                or (name == 'phase' and value in ('prepare', 'connect', 'send', 'response_headers', 'response_body'))
                                or (name in ('connect_ms', 'send_ms', 'response_headers_ms', 'response_body_ms')
                                    and type(value) in (int, float) and math.isfinite(value) and value >= 0)},
                             'ingress_matches': matches.get(key, [])})
    return {'request_count': len(requests), 'matched_request_count': len(matches),
            'unmatched_request_count': len(requests.keys() - matches.keys()),
            'matched_status_counts': dict(statuses), 'matched_status_detail_counts': dict(details),
            'request_matches': [{'request_id': key, 'ingress_matches': values} for key, values in sorted(matches.items())],
            'failure_correlations': failures,
            'latency_max_seconds': max((v['latency_seconds'] for values in matches.values() for v in values), default=None),
            'entry_count': len(entries), 'possibly_truncated': False, 'raw_entries_saved': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostics', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    events = [json.loads(line) for line in Path(args.diagnostics).read_text().splitlines()]
    times = [e['epoch_seconds'] for e in events]
    def utc(epoch):
        return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    query = ('resource.type="http_load_balancer" AND httpRequest.requestMethod="POST" '
             'AND httpRequest.requestUrl:"136.69.111.25/api/queue/enter?phase7Request=" '
             f'AND timestamp>="{utc(min(times)-10)}" AND timestamp<="{utc(max(times)+10)}"')
    limit = 10000
    result = subprocess.run(['gcloud', 'logging', 'read', query, '--project=virtual-room-504602',
                             '--limit='+str(limit), '--format=json'], capture_output=True, timeout=60, check=True)
    report = correlate(events, json.loads(result.stdout), limit)
    text = json.dumps(report, indent=2, allow_nan=False)
    if re.search(r'eyJ[A-Za-z0-9_-]+\.', text):
        raise ValueError('Unsafe evidence')
    Path(args.output).write_text(text+'\n')
    print(json.dumps({key: report[key] for key in ('request_count', 'matched_request_count', 'unmatched_request_count')}))


if __name__ == '__main__':
    main()
