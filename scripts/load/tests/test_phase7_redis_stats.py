import importlib.util
import json
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "collect-phase7-redis-stats.py"
SPEC = importlib.util.spec_from_file_location("redis_numeric_stats", SCRIPT)
p = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(p)


def reply(extra="", calls=10, usec=200, clients=4, uptime=100):
    body = (f"uptime_in_seconds:{uptime}\r\nconnected_clients:{clients}\r\nblocked_clients:0\r\n"
            "total_commands_processed:500\r\nused_cpu_sys:2.1\r\nused_cpu_user:4.2\r\n"
            f"cmdstat_get:calls={calls},usec={usec},usec_per_call=20.0,rejected_calls=0,failed_calls=0\r\n"
            "latency_percentiles_usec_get:p50=1.2,p99=3.4,p999=8.0\r\n" + extra).encode()
    return b"+OK\r\n$" + str(len(body)).encode() + b"\r\n" + body + b"\r\n+OK\r\n"


class RedisNumericStatsTests(unittest.TestCase):
    def test_error_prefix_allowlist_zero_baseline_missing_reset_and_disabled(self):
        first = p.parse_info(reply('total_error_replies:0\r\n'))
        second = p.parse_info(reply('total_error_replies:3\r\nerrorstat_NOSCRIPT:count=3\r\nerrorstat_PRIVATE:count=99\r\n'))
        delta = p.interval_stats(first, second)
        self.assertEqual(delta['error_prefix_counts'], {'NOSCRIPT': 3})
        self.assertEqual(delta['total_error_replies_delta'], 3)
        self.assertNotIn('PRIVATE', json.dumps(second))
        self.assertEqual(p.interval_stats(p.parse_info(reply()), second)['error_prefix_counts'], {})
        with self.assertRaises(ValueError): p.interval_stats(second, first)
        with self.assertRaisesRegex(ValueError, 'errorstats disabled'): p.parse_info(reply('errorstat_ERRORSTATS_DISABLED:count=1\r\n'))
    def test_extracts_only_allowlisted_numeric_fields(self):
        result = p.parse_info(reply("executable:private-path\r\nrun_id:private-value\r\n"
                                    "cmdstat_custom:calls=1,usec=2\r\n"))
        self.assertEqual(result["commands"]["get"]["calls"], 10)
        self.assertEqual(result["latency_percentiles_usec"]["get"]["p99"], 3.4)
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("custom", result["commands"])

    def test_interval_uses_counters_and_allows_gauge_decrease(self):
        result = p.interval_stats(p.parse_info(reply()), p.parse_info(reply(calls=20, usec=600, clients=2)))
        self.assertEqual(result["commands"]["get"]["mean_cpu_usec_per_call"], 40)
        self.assertNotIn("connected_clients_delta", result)

    def test_no_calls_is_unknown_mean_not_zero(self):
        result = p.interval_stats(p.parse_info(reply()), p.parse_info(reply()))
        self.assertIsNone(result["commands"]["get"]["mean_cpu_usec_per_call"])

    def test_counter_and_uptime_reset_are_rejected(self):
        first = p.parse_info(reply())
        for second in (reply(calls=9), reply(usec=199), reply(uptime=99)):
            with self.assertRaises(ValueError):
                p.interval_stats(first, p.parse_info(second))

    def test_missing_or_unseen_counters_are_not_assumed_zero(self):
        first = p.parse_info(reply())
        new = p.parse_info(reply("cmdstat_eval:calls=1,usec=400\r\n"))
        self.assertNotIn("eval", p.interval_stats(first, new)["commands"])
        with self.assertRaises(ValueError):
            p.interval_stats(new, first)

    def test_wrong_framing_unknown_numeric_values_and_duplicates_fail(self):
        for value in (reply().replace(b"+OK", b"-ERR private-value", 1),
                      reply().replace(b"used_cpu_sys:2.1", b"used_cpu_sys:nan"),
                      reply("connected_clients:4\r\n"),
                      reply("cmdstat_get:calls=2,usec=3\r\n"),
                      reply().replace(b"total_commands_processed:500", b"unknown:500"),
                      reply().replace(b"connected_clients:4", b"connected_clients:" + b"9" * 1000),
                      b"x" * (p.LIMIT + 1)):
            with self.assertRaises(ValueError):
                p.parse_info(value)


if __name__ == "__main__":
    unittest.main()
