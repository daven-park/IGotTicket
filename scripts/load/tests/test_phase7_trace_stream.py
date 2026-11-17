import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


def load(file):
    spec = importlib.util.spec_from_file_location(file, Path(__file__).resolve().parents[1] / file)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


s = load('phase7-trace-stream.py')
g = load('phase7-gke-observer.py')
r = load('phase7-remote-generator.py')
ID = 'a' * 32
UID = '12345678-1234-1234-1234-123456789abc'


def line(span='b' * 16, role='http.request', parent=None, nonce=ID, end=3):
    row = dict(traceId=nonce, spanId=span, name=role, startTimeUnixNano='1000000',
               endTimeUnixNano=str(end * 1000000), status={})
    if parent: row['parentSpanId'] = parent
    return (json.dumps({'resourceSpans': [{'resource': {}, 'scopeSpans': [
        {'scope': {'name': 'diagnostic'}, 'spans': [row]}]}]}) + '\n').encode()


def roles():
    return line() + b''.join(line(str(i) * 16, role, 'b' * 16)
        for i, role in enumerate(('db.acquire', 'db.query', 'redis.command'), 1))


class Files:
    def __init__(self):
        self.uid = UID
        self.data = {}
        self.clock = 0
        self.delay = 0
        self.reads = []
    def inventory(self, timeout):
        return self.uid, [dict(name='trace.jsonl', identity=i, size=len(v)) for i, v in self.data.items()]
    def read(self, file, offset, count, timeout):
        self.reads.append((offset, count, timeout))
        self.clock += self.delay
        return self.data[file['identity']][offset:offset + count]


def stream(source=None):
    source = source or Files()
    events = []
    obj = s.IncrementalTraces(source, events.append, clock=lambda: source.clock)
    obj.initialize({'otelcol_receiver_accepted_spans': 10, 'otelcol_exporter_sent_spans': 10})
    obj.note(dict(event='http_trace', operation='enter', transport_trace={'request_id': ID}))
    return obj, source, events


class StreamTests(unittest.TestCase):
    def test_child_before_parent_partial_tail_and_complete_roles(self):
        obj, source, events = stream()
        source.data['1:1'] = line('c' * 16, 'db.query', 'b' * 16) + line()[:80]
        first = obj.poll()
        self.assertFalse(first['coverage_complete'])
        self.assertEqual(first['partial_tail_bytes'], 80)
        self.assertEqual(len([e for e in events if e['event'] == 'trace_span_evidence']), 1)
        source.data['1:1'] += line()[80:] + line('1' * 16, 'db.acquire', 'b' * 16) + line('2' * 16, 'redis.command', 'b' * 16)
        final = obj.poll(final=True, counters={'otelcol_receiver_accepted_spans': 14, 'otelcol_exporter_sent_spans': 14})
        self.assertTrue(final['coverage_complete'])
        self.assertTrue(final['required_roles_present'])
        self.assertEqual(final['orphan_spans'], 0)
        self.assertEqual(final['collector_deltas']['otelcol_exporter_sent_spans'], 4)
        self.assertEqual(final['sdk_loss'], 'UNKNOWN')

    def test_identical_duplicate_dedup_and_conflict_stops_with_prior_flush(self):
        obj, source, events = stream()
        source.data['1:1'] = roles() + line()
        result = obj.poll(final=True)
        self.assertEqual(result['duplicate_spans'], 1)
        self.assertEqual(result['matched_spans'], 4)
        source.data['1:1'] += line(end=4)
        with self.assertRaisesRegex(s.TraceStreamFailure, 'duplicate_conflict'):
            obj.poll()
        self.assertEqual(len([e for e in events if e['event'] == 'trace_span_evidence']), 4)
        self.assertTrue(events[-1]['source_locations'])
        self.assertNotIn('traceId', json.dumps(events))

    def test_old_run_baseline_and_partial_old_line_are_excluded(self):
        source = Files()
        old = line(nonce='d' * 32)
        source.data['1:1'] = old[:-40]
        obj, source, events = stream(source)
        readiness = obj.retention_readiness()
        self.assertFalse(readiness['durable_ack'])
        self.assertEqual(readiness['baseline_skipped_bytes'], len(old)-40)
        source.data['1:1'] += old[-40:] + roles()
        result = obj.poll(final=True)
        self.assertEqual(result['spans'], 4)
        self.assertNotIn('d' * 32, json.dumps(events))

    def test_arrival_after_trace_poll_is_flushed_once_when_known(self):
        obj, source, events = stream()
        other = 'e' * 32
        source.data['1:1'] = line(nonce=other)
        obj.poll()
        self.assertFalse(any(e['event'] == 'trace_span_evidence' for e in events))
        obj.note(dict(event='http_failure', operation='enter', transport_trace={'request_id': other}))
        obj.poll()
        obj.poll()
        self.assertEqual(len([e for e in events if e['event'] == 'trace_span_evidence']), 1)

    def test_rotation_drained_is_recorded_truncate_pod_change_fail(self):
        obj, source, events = stream()
        source.data['1:1'] = roles()
        obj.poll()
        source.data = {'1:2': b''}
        self.assertEqual(obj.poll()['matched_spans'], 4)
        self.assertTrue(any(e['event'] == 'trace_stream_rotation' for e in events))
        source.data['1:2'] = line()
        obj.poll()
        source.data['1:2'] = b''
        with self.assertRaisesRegex(s.TraceStreamFailure, 'truncated'): obj.poll()
        obj, source, events = stream()
        source.uid = 'different-pod'
        with self.assertRaisesRegex(s.TraceStreamFailure, 'identity_changed'): obj.poll()

    def test_rotation_with_unread_or_partial_tail_fails(self):
        for raw in (line()[:50], roles() * 4000):
            obj, source, events = stream()
            source.data['1:1'] = raw
            obj.poll()
            source.data = {'1:2': b''}
            with self.assertRaisesRegex(s.TraceStreamFailure, 'evicted_unread'): obj.poll()

    def test_complete_invalid_line_vs_partial_final_tail(self):
        for raw, code in ((b'PRIVATE-SENTINEL\n', 'schema'), (line()[:50], 'partial_tail')):
            obj, source, events = stream()
            source.data['1:1'] = raw
            with self.assertRaisesRegex(s.TraceStreamFailure, code): obj.poll(final=True)
            self.assertNotIn('PRIVATE-SENTINEL', json.dumps(events))
            self.assertEqual(events[-1]['phase'], 'final')

    def test_missing_coverage_or_required_role_is_not_success(self):
        for raw, code in ((b'', 'coverage'), (line(), 'roles')):
            obj, source, events = stream()
            source.data['1:1'] = raw
            with self.assertRaisesRegex(s.TraceStreamFailure, code): obj.poll(final=True)

    def test_size_limits_and_time_budget(self):
        obj, source, events = stream()
        obj.cursors['1:1'] = dict(offset=0, tail=b'', discard=False)
        with self.assertRaisesRegex(s.TraceStreamFailure, 'chunk_limit'):
            obj.feed('1:1', b'x' * (s.CHUNK_BYTES + 1))
        obj.feed('1:1', b'x' * s.CHUNK_BYTES)
        with self.assertRaisesRegex(s.TraceStreamFailure, 'line_limit'): obj.feed('1:1', b'x')
        obj, source, events = stream()
        source.data['1:1'] = roles()
        source.delay = 5
        with self.assertRaisesRegex(s.TraceStreamFailure, 'budget'): obj.poll()
        self.assertTrue(any(e['event'] == 'trace_span_evidence' for e in events))

    def test_report_and_logging_time_are_in_read_budget(self):
        for step in ('report', 'sink'):
            obj, source, events = stream()
            source.data['1:1'] = roles()
            original = s.reader.report
            def slow_report(*args):
                source.clock += 5
                return original(*args)
            def slow_sink(event):
                events.append(event)
                if event['event'] == 'trace_stream_sample': source.clock += 5
            if step == 'sink': obj.sink = slow_sink
            with patch.object(s.reader, 'report', side_effect=slow_report if step == 'report' else original):
                with self.assertRaisesRegex(s.TraceStreamFailure, 'budget'): obj.poll()
            self.assertTrue(any(e['event'] == 'trace_span_evidence' for e in events))

    def test_counter_reset_and_bridge_code(self):
        obj, source, events = stream()
        with self.assertRaisesRegex(s.TraceStreamFailure, 'counter_reset'):
            obj.poll(counters={'otelcol_receiver_accepted_spans': 9})
        with self.assertRaises(g.ObservationFailure) as caught:
            g.observed_call('tracing', lambda: (_ for _ in ()).throw(s.TraceStreamFailure('trace_stream_duplicate_conflict')))
        self.assertEqual(r.safe_error(caught.exception)['code'], 'observer_tracing_trace_stream_duplicate_conflict')

    def test_sink_failure_and_memory_limit_are_fixed_failures(self):
        obj, source, events = stream()
        source.data['1:1'] = line()
        with patch.object(s, 'MAX_SPANS', 0):
            with self.assertRaisesRegex(s.TraceStreamFailure, 'capacity'): obj.poll()
        obj, source, events = stream()
        source.data['1:1'] = line()
        obj.sink = lambda event: (_ for _ in ()).throw(OSError('PRIVATE-SENTINEL'))
        with self.assertRaisesRegex(s.TraceStreamFailure, 'logging'): obj.poll()

    def test_pinned_timberjack_size_name_and_unknown_reason_rejection(self):
        adapter = s.PodFiles('context', 'virtual-room-dev', 'backend')
        name = 'trace-2026-10-14T03-00-00.000-size.jsonl'
        pod = json.dumps({'metadata': {'uid': UID}}).encode()
        with patch.object(adapter, 'command', side_effect=[pod, ('/var/lib/phase7-traces/'+name+' 1:2 4\n').encode()]):
            uid, files = adapter.inventory(4)
        self.assertEqual(files[0]['name'], name)
        self.assertEqual(uid, UID)
        self.assertIsNone(s.TRACE_NAME.fullmatch(name.replace('-size', '-PRIVATE')))

    def test_pod_adapter_bounded_aligned_read_and_identity_race(self):
        adapter = s.PodFiles('context', 'virtual-room-dev', 'backend')
        file = dict(name='trace.jsonl', identity='1:2', size=10000)
        payload = b'x' * 3 + line() + b'z' * 10
        outputs = [b'1:2 10000\n' + payload + b'\n1:2 10000\n',
                   b'1:2 10000\n' + payload + b'\n1:3 10000\n']
        with patch.object(adapter, 'command', side_effect=outputs) as command:
            self.assertEqual(adapter.read(file, 3, len(line()), 3), line())
            self.assertIn('bs=4096', command.call_args.args[0][-1])
            with self.assertRaisesRegex(s.TraceStreamFailure, 'identity_changed'):
                adapter.read(file, 3, len(line()), 3)

    def test_real_vm_shell_protocol_at_unaligned_offsets(self):
        # Test subprocess/stat/dd framing on the VM, without kubectl or live Pods.
        import tempfile
        import os
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'trace.jsonl'
            data = roles() * 700
            path.write_bytes(data)
            stat = path.stat()
            file = dict(name='trace.jsonl', identity=f'{stat.st_dev}:{stat.st_ino}', size=len(data))
            adapter = s.PodFiles('context', 'virtual-room-dev', 'backend')
            def command(args, timeout):
                script = args[-1].replace('/var/lib/phase7-traces/trace.jsonl', str(path))
                return subprocess.run(['/bin/sh', '-c', script], check=True, capture_output=True, timeout=timeout).stdout
            with patch.object(adapter, 'command', side_effect=command):
                for offset, count in ((0, 1), (4095, 2048), (12345, s.CHUNK_BYTES), (len(data)-17, 17)):
                    self.assertEqual(adapter.read(file, offset, count, 4), data[offset:offset + count])

    def test_json_duplicate_fields_and_nonfinite_constant_are_rejected(self):
        for raw in (b'{"resourceSpans":[],"resourceSpans":[]}\n', b'{"resourceSpans":NaN}\n'):
            obj, source, events = stream()
            source.data['1:1'] = raw
            with self.assertRaisesRegex(s.TraceStreamFailure, 'schema'): obj.poll()

    def test_pod_adapter_inventory_rejects_paths_metadata_and_count(self):
        adapter = s.PodFiles('context', 'virtual-room-dev', 'backend')
        pod = json.dumps({'metadata': {'uid': UID}}).encode()
        for inventory in (b'/private-path 1:2 4\n', b'/var/lib/phase7-traces/trace.jsonl PRIVATE 4\n',
                          b'/var/lib/phase7-traces/trace.jsonl 1:2 4\n' * 2):
            with patch.object(adapter, 'command', side_effect=[pod, inventory]):
                with self.assertRaises(s.TraceStreamFailure): adapter.inventory(3)

    def test_final_summary_metrics_allowlist_rejects_sensitive_or_nonfinite_fields(self):
        d = load('phase7-diagnostics.py')
        raw = dict(matched_spans=4, sdk_loss='UNKNOWN', elapsed_seconds=float('nan'),
            private='PRIVATE-SENTINEL', collector_deltas={'otelcol_exporter_sent_spans': 4, 'private': 'PRIVATE-SENTINEL'})
        safe = d.safe_trace_stream_metrics(raw)
        self.assertEqual(safe['matched_spans'], 4)
        self.assertNotIn('PRIVATE', json.dumps(safe))
        self.assertNotIn('elapsed_seconds', safe)

    def test_final_collector_failure_still_flushes_trace_and_is_preserved(self):
        observer = g.GkeObserver.__new__(g.GkeObserver)
        observer.timings, observer.requests = {}, None
        def fail(): raise ValueError('PRIVATE-SENTINEL')
        observer.tracing = fail
        calls = []
        events = []
        observer.trace_stream = type('T', (), {
            'poll': lambda self, final, counters=None: calls.append(final) or {'matched_spans': 4},
            'emit': lambda self, event, **fields: events.append(dict(event=event, **fields))})()
        with self.assertRaises(g.ObservationFailure) as error: observer.finish_evidence()
        self.assertEqual(calls, [True])
        self.assertEqual(error.exception.final_evidence['trace_evidence']['matched_spans'], 4)
        self.assertEqual(events[0]['code'], 'observer_tracing_contract_failed')
        self.assertNotIn('PRIVATE', json.dumps(events))

    def test_final_request_failure_does_not_skip_trace_flush_or_mask_stop(self):
        observer = g.GkeObserver.__new__(g.GkeObserver)
        observer.timings = {}
        observer.tracing = None
        observer.requests = lambda final: (_ for _ in ()).throw(ValueError('PRIVATE-SENTINEL'))
        calls = []
        observer.trace_stream = type('T', (), {'poll': lambda self, final, counters=None: calls.append(final) or {}})()
        with self.assertRaises(g.ObservationFailure): observer.finish_evidence()
        self.assertEqual(calls, [True])
