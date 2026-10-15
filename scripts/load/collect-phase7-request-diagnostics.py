#!/usr/bin/env python3
"""Allowlist diagnostic events from in-memory server logs; never output raw lines."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024
MARKER = "phase7_request "
NONCE = r"[0-9a-f]{32}"
BEGIN = re.compile(rf"event=BEGIN request_id=({NONCE}) epoch_ms=([0-9]{{1,13}})")
END = re.compile(rf"event=END request_id=({NONCE}) status=([0-9]{{1,3}}) "
                 r"elapsed_us=([0-9]{1,11}) completion=(RETURNED|THREW)")
EVENTS = {"CREATED", "REUSED", "MISSING_RESULT", "UNEXPECTED_RESULT", "CORRUPT_INDEX",
          "SESSION_UNAVAILABLE", "SESSION_INVALID", "SESSION_EXPIRED", "WAITING_MEMBER_MISSING",
          "STATUS_SNAPSHOT_MISSING", "RETRY_EXHAUSTED"}
ATTEMPT = re.compile(rf"event=([A-Z_]+) request_id=({NONCE}) attempt=([1-3])")


FAILURE = re.compile(rf"event=FAILURE request_id=({NONCE}) source=([A-Z_]+) code=([A-Z_]+) status=503")
FAILURE_CODES = {"JWT_REVOCATION": {"REDIS_TIMEOUT", "REDIS_UNAVAILABLE", "UNKNOWN"},
                 "CONTROLLER": {"REDIS_TIMEOUT", "DB_TIMEOUT", "DATASTORE_TIMEOUT", "UNKNOWN"}}


def parse_line(line):
    """Discard arbitrary prefix; return only validated fixed fields, or None."""
    if MARKER not in line:
        return None
    # Prefix (timestamp/logger/thread) is deliberately discarded, not serialized.
    message = line.split(MARKER, 1)[1]
    match = BEGIN.fullmatch(message)
    kind = "begin"
    if not match:
        match, kind = END.fullmatch(message), "end"
    if not match:
        match, kind = ATTEMPT.fullmatch(message), "attempt"
    if not match:
        match, kind = FAILURE.fullmatch(message), "failure"
    if kind == "failure" and match and match[3] not in FAILURE_CODES.get(match[2], set()):
        raise ValueError("diagnostic failure code rejected")
    if not match or (kind == "attempt" and match[1] not in EVENTS):
        raise ValueError("diagnostic schema rejected")
    nonce = match[2] if kind == "attempt" else match[1]
    if nonce == "0" * 32:
        raise ValueError("request identifier rejected")
    if kind == "end":
        status, elapsed, completion = int(match[2]), int(match[3]), match[4]
        if (elapsed > 86400000000 or (completion == "RETURNED" and not 100 <= status <= 599)
                or (completion == "THREW" and status != 0)):
            raise ValueError("diagnostic numbers rejected")
    return nonce, kind, tuple(match.groups())


def apply_event(row, event):
    nonce, kind, fields = event
    match = (None, *fields)
    if kind == "end":
        status, elapsed, completion = int(match[2]), int(match[3]), match[4]
    if kind == "begin":
        if "start_epoch_ms" in row or "completion" in row or row["events"]:
            raise ValueError("diagnostic ordering rejected")
        row["start_epoch_ms"] = int(match[2])
    elif kind == "end":
        if "completion" in row:
            raise ValueError("duplicate completion rejected")
        if "failure" in row and completion == "RETURNED" and status != 503:
            raise ValueError("diagnostic failure completion rejected")
        row.update(status=status, elapsed_us=elapsed, completion=completion)
    elif kind == "failure":
        if "start_epoch_ms" not in row or "completion" in row or "failure" in row:
            raise ValueError("diagnostic failure ordering rejected")
        row["failure"] = dict(source=match[2], code=match[3], status=503)
    else:
        if "completion" in row or len(row["events"]) >= 16:
            raise ValueError("diagnostic ordering rejected")
        row["events"].append({"event": match[1], "attempt": int(match[3])})


def report(raw, known_ids):
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError("diagnostic input rejected")
    if (not isinstance(known_ids, list) or not 0 < len(known_ids) <= 100000
            or any(not isinstance(v, str) or not re.fullmatch(NONCE, v)
                   or v == "0" * 32 for v in known_ids) or len(set(known_ids)) != len(known_ids)):
        raise ValueError("request identifiers rejected")
    rows = {v: {"request_id": v, "events": []} for v in known_ids}
    for line in raw.decode("utf-8").splitlines():
        event = parse_line(line)
        if event is not None and event[0] in rows:
            apply_event(rows[event[0]], event)
    requests = list(rows.values())
    for row in requests:
        row["arrival_present"] = "start_epoch_ms" in row
        row["completion_present"] = "completion" in row
    return {"expected_requests": len(rows),
            "arrivals": sum(r["arrival_present"] for r in requests),
            "completions": sum(r["completion_present"] for r in requests),
            "coverage_complete": all(r["arrival_present"] and r["completion_present"] for r in requests),
            "requests": requests,
            "limitation": "Missing events do not prove missing server arrival; check LB rejection, log truncation, "
                          "rotation and feature enablement. Filter timing excludes connector wait. "
                          "RETURNED does not prove client receipt; THREW has unknown HTTP status."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--stdin", action="store_true", help="Pipe logs directly; do not save raw logs")
    source.add_argument("--pod")
    parser.add_argument("--context")
    parser.add_argument("--since-time", help="Required with --pod, UTC YYYY-MM-DDTHH:MM:SSZ")
    parser.add_argument("--request-ids", required=True)
    args = parser.parse_args()
    try:
        if args.pod:
            if (not args.context or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", args.pod)
                    or not args.since_time or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", args.since_time)):
                raise ValueError("pod selection rejected")
            response = subprocess.run(["kubectl", "--context", args.context, "--request-timeout=10s",
                                       "-n", "virtual-room-dev", "logs", args.pod, "-c", "backend",
                                       "--since-time=" + args.since_time, "--limit-bytes=" + str(MAX_BYTES + 1)],
                                      capture_output=True, check=True, timeout=15)
            raw = response.stdout
        else:
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        result = report(raw, json.loads(Path(args.request_ids).read_text()))
    except (ValueError, TypeError, OSError, subprocess.SubprocessError):
        parser.exit(2, "Request diagnostic input rejected; no raw input displayed.\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["coverage_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
