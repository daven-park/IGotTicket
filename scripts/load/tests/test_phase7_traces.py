import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "traces", ROOT / "scripts/load/collect-phase7-traces.py"
)
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


def fixture():
    return {
        "resourceSpans": [
            {
                "resource": {},
                "scopeSpans": [
                    {
                        "scope": {"name": "diagnostic"},
                        "spans": [
                            dict(
                                traceId="a" * 32,
                                spanId="b" * 16,
                                name="http.request",
                                kind=2,
                                startTimeUnixNano="1000000",
                                endTimeUnixNano="3000000",
                                status={},
                            )
                        ],
                    }
                ],
            }
        ]
    }


class ReaderTests(unittest.TestCase):
    def read(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "safe.json"
            path.write_text(json.dumps(data) + "\n")
            return p.read_spans([path])

    def test_duration_and_missing_coverage(self):
        rows = self.read(fixture())
        self.assertEqual(rows[0]["duration_ms"], 2)
        self.assertTrue(p.report(rows, ["a" * 32])["coverage_complete"])
        self.assertFalse(p.report(rows, ["a" * 32, "c" * 32])["coverage_complete"])

    def test_rejects_sensitive_fields_before_report(self):
        for field, value in [
            ("attributes", [{"key": "unsafe"}]),
            ("events", [{}]),
            ("links", [{}]),
            ("traceState", "private"),
            ("name", "raw SQL"),
        ]:
            data = fixture()
            data["resourceSpans"][0]["scopeSpans"][0]["spans"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.read(data)

    def test_zero_identifiers_and_invalid_timestamps_are_rejected(self):
        for field, value in [('traceId', '0' * 32), ('spanId', '0' * 16),
                             ('startTimeUnixNano', True), ('endTimeUnixNano', 3.5),
                             ('endTimeUnixNano', str(2**64)), ('endTimeUnixNano', '-1')]:
            data = fixture()
            data['resourceSpans'][0]['scopeSpans'][0]['spans'][0][field] = value
            with self.assertRaises(ValueError): self.read(data)

    def test_orphan_child_fails_coverage(self):
        rows = self.read(fixture())
        rows.append(
            dict(rows[0], span_id="c" * 16, parent_span_id="d" * 16, role="db.query")
        )
        self.assertFalse(p.report(rows, ["a" * 32])["coverage_complete"])


@unittest.skipUnless(
    os.environ.get("PHASE7_COLLECTOR_BIN"), "explicit pinned Collector binary required"
)
class CollectorPrivacyTests(unittest.TestCase):
    def test_real_collector_strips_metadata_and_drops_linked_spans(self):
        marker = "SYNTHETIC_PRIVATE_VALUE"
        attrs = [{"key": "unsafe", "value": {"stringValue": marker}}]
        data = fixture()
        resource = data["resourceSpans"][0]
        resource["resource"]["attributes"] = attrs
        scope = resource["scopeSpans"][0]
        scope["scope"] = dict(
            name="io.opentelemetry.jdbc-datasource", version=marker, attributes=attrs
        )
        span = scope["spans"][0]
        span.update(
            name=marker,
            attributes=attrs,
            traceState=marker,
            status=dict(code=2, message=marker),
            events=[dict(name=marker, timeUnixNano="1000000", attributes=attrs)],
        )
        scope["spans"].append(dict(span, spanId="c" * 16))
        resource["scopeSpans"].append(
            {
                "scope": {"name": "io.opentelemetry.jdbc"},
                "spans": [
                    dict(
                        span,
                        spanId="1" * 16,
                        name="HikariDataSource.getConnection",
                        attributes=[
                            {"key": "db.system", "value": {"stringValue": "postgresql"}}
                        ],
                    )
                ],
            }
        )
        scope["spans"].append(
            dict(
                span,
                spanId="d" * 16,
                links=[
                    dict(
                        traceId="e" * 32,
                        spanId="f" * 16,
                        traceState=marker,
                        attributes=attrs,
                    )
                ],
            )
        )

        def port():
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                return s.getsockname()[1]

        otlp, health = port(), port()
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "safe.json"
            env = dict(
                os.environ,
                PHASE7_TRACE_OUTPUT=str(output),
                PHASE7_OTLP_ENDPOINT=f"127.0.0.1:{otlp}",
                PHASE7_HEALTH_ENDPOINT=f"127.0.0.1:{health}",
            )
            proc = subprocess.Popen(
                [
                    env["PHASE7_COLLECTOR_BIN"],
                    "--config",
                    str(ROOT / "deploy/helm/virtual-room/files/phase7-collector.yaml"),
                ],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            try:
                deadline = time.monotonic() + 15
                while True:
                    try:
                        with urllib.request.urlopen(
                            f"http://127.0.0.1:{health}", timeout=0.2
                        ):
                            break
                    except OSError:
                        if proc.poll() is not None or time.monotonic() > deadline:
                            self.fail(
                                "Collector did not become ready; raw logs suppressed"
                            )
                        time.sleep(0.1)
                req = urllib.request.Request(
                    f"http://127.0.0.1:{otlp}/v1/traces",
                    data=json.dumps(data).encode(),
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=5) as response:
                    self.assertEqual(response.status, 200)
                deadline = time.monotonic() + 5
                while not output.exists() or not output.stat().st_size:
                    if time.monotonic() > deadline:
                        self.fail("Collector export missing")
                    time.sleep(0.1)
            finally:
                proc.terminate()
                stdout, stderr = proc.communicate(timeout=10)
            self.assertFalse(
                marker.encode() in stdout + stderr, "private marker leaked into logs"
            )
            self.assertFalse(
                marker in output.read_text(), "private marker leaked into output"
            )
            rows = p.read_spans([output])
            self.assertEqual(len(rows), 3)
            self.assertEqual({r["role"] for r in rows}, {"db.acquire"})
            stream_spec = importlib.util.spec_from_file_location('collector_stream', ROOT / 'scripts/load/phase7-trace-stream.py')
            stream_module = importlib.util.module_from_spec(stream_spec)
            stream_spec.loader.exec_module(stream_module)
            class Export:
                visible = False
                def inventory(self, timeout):
                    return 'synthetic-pod', [dict(name='trace.jsonl', identity='1:1', size=output.stat().st_size)] if self.visible else []
                def read(self, file, offset, count, timeout):
                    with output.open('rb') as file:
                        file.seek(offset)
                        return file.read(count)
            source = Export()
            events = []
            incremental = stream_module.IncrementalTraces(source, events.append)
            incremental.initialize()
            incremental.note(dict(event='http_trace', operation='enter', transport_trace={'request_id': 'a' * 32}))
            source.visible = True
            result = incremental.poll()
            self.assertEqual(result['matched_spans'], 3)
            self.assertFalse(result['coverage_complete'])
            self.assertFalse(result['required_roles_present'])
            self.assertNotIn(marker, json.dumps(events))
            self.assertEqual(len([e for e in events if e['event'] == 'trace_span_evidence']), 3)
