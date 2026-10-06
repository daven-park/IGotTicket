#!/usr/bin/env python3
"""Read Redis INFO numeric aggregates only; no keys, raw INFO or credential output."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import re
import subprocess
import time

SPEC = importlib.util.spec_from_file_location("redis_observation", Path(__file__).with_name("phase7-gke-observer.py"))
observer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(observer)
COMMANDS = {"get", "hget", "hgetall", "hset", "zrank", "eval", "evalsha", "eval_ro", "evalsha_ro"}
INTEGERS = {"uptime_in_seconds", "connected_clients", "blocked_clients", "total_commands_processed", "total_error_replies"}
ERROR_PREFIXES = {"ERR", "NOSCRIPT", "WRONGTYPE", "NOAUTH", "WRONGPASS", "NOPERM", "OOM", "BUSY", "READONLY", "MISCONF", "LOADING"}
CPU = {"used_cpu_sys", "used_cpu_user", "used_cpu_sys_main_thread", "used_cpu_user_main_thread"}
REQUIRED = {"uptime_in_seconds", "connected_clients", "blocked_clients", "total_commands_processed",
            "used_cpu_sys", "used_cpu_user"}
LIMIT = 128 * 1024


def number(value, integer=False):
    if len(value) > 40 or not re.fullmatch(r"[0-9]+" if integer else r"[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("Redis numeric field rejected")
    result = int(value) if integer else float(value)
    if not math.isfinite(result):
        raise ValueError("Redis numeric field rejected")
    return result


def fields(value):
    pairs = [part.split("=", 1) for part in value.split(",")]
    if any(len(pair) != 2 for pair in pairs) or len({pair[0] for pair in pairs}) != len(pairs):
        raise ValueError("Redis command statistics rejected")
    return dict(pairs)


def parse_info(raw):
    if not isinstance(raw, bytes) or len(raw) > LIMIT:
        raise ValueError("Redis reply rejected")
    framing = re.fullmatch(rb"\+OK\r\n\$(\d+)\r\n(.*)\r\n\+OK\r\n", raw, re.S)
    if not framing or len(framing[2]) != int(framing[1]):
        raise ValueError("Redis reply rejected")
    result = {"commands": {}, "latency_percentiles_usec": {}, "error_prefix_counts": {}}
    for line in framing[2].decode("utf-8").splitlines():
        key, _, value = line.partition(":")
        if key == 'errorstat_ERRORSTATS_DISABLED':
            raise ValueError('Redis errorstats disabled')
        if key in INTEGERS | CPU:
            if key in result:
                raise ValueError("Redis duplicate field rejected")
            result[key] = number(value, key in INTEGERS)
        elif key.startswith("cmdstat_") and key[8:] in COMMANDS:
            command = key[8:]
            if command in result["commands"]:
                raise ValueError("Redis duplicate command rejected")
            values = fields(value)
            if not {"calls", "usec"} <= values.keys():
                raise ValueError("Redis command fields missing")
            result["commands"][command] = {
                k: number(v, True) for k, v in values.items()
                if k in {"calls", "usec", "rejected_calls", "failed_calls"}}
        elif key.startswith("latency_percentiles_usec_") and key[25:] in COMMANDS:
            command = key[25:]
            if command in result["latency_percentiles_usec"]:
                raise ValueError("Redis duplicate latency rejected")
            values = fields(value)
            result["latency_percentiles_usec"][command] = {
                k: number(v) for k, v in values.items() if k in {"p50", "p99", "p999"}}
        elif key.startswith('errorstat_') and key[10:] in ERROR_PREFIXES:
            prefix = key[10:]
            if prefix in result['error_prefix_counts']:
                raise ValueError('Redis duplicate error prefix rejected')
            values = fields(value)
            if 'count' not in values:
                raise ValueError('Redis error prefix count missing')
            result['error_prefix_counts'][prefix] = number(values['count'], True)
    if not REQUIRED <= result.keys():
        raise ValueError("Redis numeric observation incomplete")
    return result


def interval_stats(previous, current):
    if current["uptime_in_seconds"] < previous["uptime_in_seconds"]:
        raise ValueError("Redis uptime reset")
    result = {"commands": {}, "error_prefix_counts": {}}
    for name in (CPU | {"total_commands_processed", "total_error_replies"}) & previous.keys() & current.keys():
        value = current[name] - previous[name]
        if value < 0:
            raise ValueError("Redis counter reset")
        result[name + "_delta"] = value
    for prefix, count in current.get('error_prefix_counts', {}).items():
        before = previous.get('error_prefix_counts', {}).get(prefix)
        # Only a measured zero total proves a zero baseline for an unseen prefix.
        if before is None and previous.get('total_error_replies') == 0:
            before = 0
        if before is not None:
            if count < before:
                raise ValueError('Redis error prefix counter reset')
            result['error_prefix_counts'][prefix] = count - before
    if previous.get('error_prefix_counts', {}).keys() - current.get('error_prefix_counts', {}).keys():
        raise ValueError('Redis error prefix counters disappeared')
    for command, now in current["commands"].items():
        # Unseen counters are not assumed zero: mark unavailable until a baseline exists.
        before = previous["commands"].get(command)
        if before is None:
            continue
        delta = {key: now[key] - before[key] for key in before.keys() & now.keys()}
        if any(value < 0 for value in delta.values()):
            raise ValueError("Redis command counter reset")
        delta["mean_cpu_usec_per_call"] = delta["usec"] / delta["calls"] if delta["calls"] else None
        result["commands"][command] = delta
    if previous["commands"].keys() - current["commands"].keys():
        raise ValueError("Redis command counters disappeared")
    return result


def collect(context, pod):
    began = time.monotonic()
    response = subprocess.run(["kubectl", "--context", context, "--request-timeout=4s",
                               "-n", "virtual-room-dev", "exec", "-i", pod, "-c", "backend",
                               "--", "/bin/sh", "-c", observer.REDIS_SHELL],
                              input=observer.resp(["INFO", "server", "clients", "stats", "cpu", "commandstats", "latencystats", "errorstats"]),
                              capture_output=True, check=True, timeout=5)
    return {"observed_at": time.time(), "collection_seconds": round(time.monotonic() - began, 4),
            "server": parse_info(response.stdout)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--pod", required=True)
    parser.add_argument("--interval", type=float, default=5)
    args = parser.parse_args()
    try:
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", args.pod) or not 1 <= args.interval <= 30:
            raise ValueError("Redis collection selection rejected")
        first = collect(args.context, args.pod)
        time.sleep(args.interval)
        second = collect(args.context, args.pod)
        delta = interval_stats(first["server"], second["server"])
    except (ValueError, TypeError, OSError, subprocess.SubprocessError):
        parser.exit(2, "Redis numeric observation failed; no raw input displayed.\n")
    print(json.dumps({"samples": [first, second], "interval": delta,
                      "limitation": "Server aggregates are not per-request latency. Command CPU counters and lifetime "
                                    "percentiles exclude client/network/queue diagnosis; nested Lua commands are not additive. "
                                    "collection_seconds includes kubectl exec overhead. Missing percentile fields are unknown."}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
