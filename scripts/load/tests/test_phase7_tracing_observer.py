import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "observer", Path(__file__).parents[1] / "phase7-tracing-observer.py"
)
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


class TracingObserverTests(unittest.TestCase):
    def test_numeric_allowlist_discards_labels(self):
        values = p.metrics(
            'otelcol_process_uptime 4\notelcol_receiver_accepted_spans_total{unsafe="private"} 2\nother_secret_metric 99'
        )
        self.assertEqual(
            values, {"otelcol_process_uptime": 4, "otelcol_receiver_accepted_spans": 2}
        )
        self.assertNotIn("private", str(values))

    def test_absent_metrics_and_negative_rejected(self):
        for raw in ("secret", "otelcol_process_uptime -1"):
            with self.assertRaises(ValueError):
                p.metrics(raw)

    def test_failure_and_storage_risk_abort(self):
        for raw, size in [
            (
                "otelcol_process_uptime 4\notelcol_exporter_send_failed_spans_total 1",
                "0",
            ),
            ("otelcol_process_uptime 4", "20480"),
        ]:
            observer = p.TracingObserver("context", "dev", "pod")
            with (
                patch.object(observer, "container_state"),
                patch.object(observer, "command", side_effect=[raw, size]),
                self.assertRaises(ValueError),
            ):
                observer()

    def test_memory_gauge_decrease_is_not_a_counter_reset(self):
        observer = p.TracingObserver("context", "dev", "pod")
        with (
            patch.object(observer, "container_state"),
            patch.object(observer, "command", side_effect=[
                "otelcol_process_uptime 4\notelcol_process_memory_rss 300\notelcol_receiver_accepted_spans_total 100", "0",
                "otelcol_process_uptime 5\notelcol_process_memory_rss 200\notelcol_receiver_accepted_spans_total 120", "0",
                "otelcol_process_uptime 6\notelcol_process_memory_rss 100\notelcol_receiver_accepted_spans_total 110",
            ]),
        ):
            observer()
            self.assertEqual(observer()["otelcol_process_memory_rss"], 200)
            with self.assertRaises(p.TracingFailure) as caught:
                observer()
            self.assertEqual(caught.exception.safe_reason, "collector_counter_reset")

    def test_counter_reset_detected(self):
        observer = p.TracingObserver("context", "dev", "pod")
        with (
            patch.object(observer, "container_state"),
            patch.object(
                observer,
                "command",
                side_effect=[
                    "otelcol_process_uptime 4",
                    "0",
                    "otelcol_process_uptime 1",
                ],
            ),
        ):
            observer()
            with self.assertRaises(ValueError):
                observer()
