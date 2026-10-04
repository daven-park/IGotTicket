#!/usr/bin/env python3
"""Read-only Collector numeric health; never persist raw Prometheus labels/logs."""

import importlib.util
from pathlib import Path
import json
import math
import re
import subprocess

SPEC = importlib.util.spec_from_file_location(
    "phase7_trace_diagnostics", Path(__file__).with_name("phase7-diagnostics.py")
)
diagnostics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(diagnostics)
PREFIXES = diagnostics.SAFE_TRACING_METRICS
# Memory RSS is a gauge and can decrease after GC. Only cumulative counters and
# uptime are monotonic; treating gauges as counters creates a false reset gate.
MONOTONIC_METRICS = frozenset({
    'otelcol_receiver_accepted_spans', 'otelcol_receiver_refused_spans',
    'otelcol_receiver_failed_spans', 'otelcol_exporter_sent_spans',
    'otelcol_exporter_send_failed_spans', 'otelcol_processor_filter_spans_filtered',
    'otelcol_process_uptime',
})


class TracingFailure(ValueError):
    def __init__(self, reason, metrics=None):
        self.safe_reason = (
            reason
            if reason in diagnostics.SAFE_TRACING_REASONS
            else "collector_metrics_missing"
        )
        self.tracing_metrics = diagnostics.safe_tracing_metrics(metrics)
        super().__init__(self.safe_reason)


def metrics(raw):
    result = {}
    for line in raw.splitlines():
        match = re.fullmatch(
            r"(otelcol_[a-z_]+)(?:\{[^\n]*\})?\s+([0-9.eE+\-]+)(?:\s+\d+)?", line
        )
        if not match:
            continue
        name = match[1].removesuffix("_total")
        if name not in PREFIXES:
            continue
        value = float(match[2])
        if not math.isfinite(value) or value < 0:
            raise TracingFailure("collector_metric_invalid")
        result[name] = result.get(name, 0) + value
    if "otelcol_process_uptime" not in result:
        raise TracingFailure("collector_metrics_missing")
    # OTel counters are lazy: absent counters before the first trace are unknown,
    # rather than a fabricated zero. After probe require accepted/sent presence.
    return result


class TracingObserver:
    def __init__(self, context, namespace, pod):
        self.context, self.namespace, self.pod = context, namespace, pod
        self.previous = None

    def command(self, script):
        result = subprocess.run(
            [
                "kubectl",
                "--context",
                self.context,
                "--request-timeout=4s",
                "-n",
                self.namespace,
                "exec",
                self.pod,
                "-c",
                "backend",
                "--",
                "/bin/sh",
                "-c",
                script,
            ],
            capture_output=True,
            timeout=5,
            check=True,
        )
        return result.stdout.decode()

    def container_state(self):
        result = subprocess.run(
            [
                "kubectl",
                "--context",
                self.context,
                "--request-timeout=4s",
                "-n",
                self.namespace,
                "get",
                "pod",
                self.pod,
                "-o",
                "json",
            ],
            capture_output=True,
            timeout=5,
            check=True,
        )
        statuses = (
            json.loads(result.stdout).get("status", {}).get("containerStatuses", [])
        )
        collector = [row for row in statuses if row.get("name") == "phase7-collector"]
        if (
            len(collector) != 1
            or not collector[0].get("ready")
            or collector[0].get("restartCount") != 0
            or collector[0].get("lastState", {}).get("terminated", {}).get("reason")
            == "OOMKilled"
        ):
            raise TracingFailure(
                "collector_container_unhealthy",
                {
                    "collector_restarts": collector[0].get("restartCount", 0)
                    if collector
                    else 0,
                    "collector_ready": int(
                        bool(collector and collector[0].get("ready"))
                    ),
                    "collector_oom_events": int(
                        bool(
                            collector
                            and collector[0]
                            .get("lastState", {})
                            .get("terminated", {})
                            .get("reason")
                            == "OOMKilled"
                        )
                    ),
                },
            )

    def __call__(self):
        self.container_state()
        current = metrics(self.command("wget -q -O - http://127.0.0.1:8888/metrics"))
        for name, reason in {
            "otelcol_receiver_refused_spans": "collector_receiver_refused",
            "otelcol_receiver_failed_spans": "collector_receiver_failed",
            "otelcol_exporter_send_failed_spans": "collector_export_failed",
            "otelcol_processor_filter_spans_filtered": "collector_filtered_spans",
        }.items():
            if current.get(name, 0) > 0:
                raise TracingFailure(reason, current)
        if self.previous:
            for name, value in self.previous.items():
                if name in MONOTONIC_METRICS and name in current and current[name] < value:
                    raise TracingFailure("collector_counter_reset", current)
        self.previous = current
        size = self.command("du -sk /var/lib/phase7-traces").split()[0]
        if not re.fullmatch(r"\d+", size):
            raise TracingFailure("collector_storage_unavailable")
        # Stop before bounded backups can evict the oldest file; collect first.
        if int(size) >= 20 * 1024:
            raise TracingFailure(
                "collector_storage_rotation_risk",
                dict(current, trace_storage_kib=int(size)),
            )
        return dict(current, trace_storage_kib=int(size))
