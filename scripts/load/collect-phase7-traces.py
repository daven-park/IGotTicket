#!/usr/bin/env python3
"""Read only Collector-sanitized OTLP JSON; reject unexpected data before output."""

import argparse
from contextlib import nullcontext
import io
import subprocess
import json
import re
from pathlib import Path

ROLES = {"http.request", "db.acquire", "db.query", "redis.command", "internal"}


def checked(obj, allowed):
    if not isinstance(obj, dict) or set(obj) - set(allowed):
        raise ValueError("trace schema rejected")


def empty_metadata(obj):
    checked(obj, ("attributes", "droppedAttributesCount"))
    if obj.get("attributes") or obj.get("droppedAttributesCount", 0):
        raise ValueError("trace metadata rejected")


def identifier(value, length):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{%d}" % length, value) or value == "0" * length:
        raise ValueError("trace identifier rejected")
    return value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise ValueError("duplicate trace field rejected")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError("trace constant rejected")


def read_spans(paths):
    result = []
    for path in paths:
        with (
            nullcontext(path) if hasattr(path, "read") else Path(path).open()
        ) as stream:
            for line in stream:
                checked_data = json.loads(line, object_pairs_hook=unique_object, parse_constant=invalid_constant)
                checked(checked_data, ("resourceSpans",))
                for resource in checked_data.get("resourceSpans", []):
                    checked(resource, ("resource", "scopeSpans", "schemaUrl"))
                    if resource.get("schemaUrl") and not re.fullmatch(
                        r"https://opentelemetry\.io/schemas/[0-9]+\.[0-9]+\.[0-9]+",
                        resource["schemaUrl"],
                    ):
                        raise ValueError("resource schema rejected")
                    empty_metadata(resource.get("resource", {}))
                    for scope in resource.get("scopeSpans", []):
                        checked(scope, ("scope", "spans", "schemaUrl"))
                        if scope.get("schemaUrl") and not re.fullmatch(
                            r"https://opentelemetry\.io/schemas/[0-9]+\.[0-9]+\.[0-9]+",
                            scope["schemaUrl"],
                        ):
                            raise ValueError("scope schema rejected")
                        meta = scope.get("scope", {})
                        checked(
                            meta,
                            ("name", "version", "attributes", "droppedAttributesCount"),
                        )
                        if (
                            meta.get("name")
                            not in ("diagnostic", "io.opentelemetry.jdbc-datasource")
                            or meta.get("version")
                            or meta.get("attributes")
                            or meta.get("droppedAttributesCount", 0)
                        ):
                            raise ValueError("scope metadata rejected")
                        for span in scope.get("spans", []):
                            checked(
                                span,
                                (
                                    "traceId",
                                    "spanId",
                                    "parentSpanId",
                                    "name",
                                    "kind",
                                    "startTimeUnixNano",
                                    "endTimeUnixNano",
                                    "status",
                                    "flags",
                                    "attributes",
                                    "events",
                                    "links",
                                    "traceState",
                                    "droppedAttributesCount",
                                    "droppedEventsCount",
                                    "droppedLinksCount",
                                ),
                            )
                            if span.get("name") not in ROLES or any(
                                span.get(k)
                                for k in ("attributes", "events", "links", "traceState")
                            ):
                                raise ValueError("span metadata rejected")
                            status = span.get("status", {})
                            checked(status, ("code", "message"))
                            if status.get("message") or status.get("code", 0) not in (
                                0,
                                1,
                                2,
                            ):
                                raise ValueError("span status rejected")
                            times = [span["startTimeUnixNano"], span["endTimeUnixNano"]]
                            if any(not (type(v) is int or isinstance(v, str) and re.fullmatch(r"[0-9]{1,20}", v)) for v in times):
                                raise ValueError("span time rejected")
                            start, end = map(int, times)
                            if start < 0 or end < start or end > 2**64 - 1:
                                raise ValueError("span time rejected")
                            result.append(
                                dict(
                                    request_id=identifier(span["traceId"], 32),
                                    span_id=identifier(span["spanId"], 16),
                                    parent_span_id=identifier(span["parentSpanId"], 16)
                                    if span.get("parentSpanId")
                                    else None,
                                    role=span["name"],
                                    start_unix_ns=start, end_unix_ns=end,
                                    duration_ms=(end - start) / 1e6,
                                    error=status.get("code", 0) == 2,
                                )
                            )
    return result


def report(spans, expected_ids):
    by_id = {identifier(value, 32): [] for value in expected_ids}
    for span in spans:
        if span["request_id"] in by_id:
            by_id[span["request_id"]].append(span)
    requests = []
    for request_id, rows in sorted(by_id.items()):
        ids = {r["span_id"] for r in rows}
        roles = {r["role"] for r in rows}
        requests.append(
            dict(
                request_id=request_id,
                spans=rows,
                server_span_present="http.request" in roles,
                orphan_spans=sum(
                    r["parent_span_id"] is not None
                    and r["parent_span_id"] not in ids
                    and r["role"] != "http.request"
                    for r in rows
                ),
            )
        )
    return dict(
        expected_requests=len(by_id),
        server_traces=sum(r["server_span_present"] for r in requests),
        coverage_complete=bool(by_id)
        and all(r["server_span_present"] and not r["orphan_spans"] for r in requests),
        requests=requests,
        limitation="Nested durations are not additive; coverage alone does not prove DB/Redis instrumentation or Collector loss absence.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--traces", nargs="+")
    source.add_argument(
        "--pod", help="Read sanitized bounded files from a dev backend Pod"
    )
    parser.add_argument(
        "--context", help="Explicit kubectl context required with --pod"
    )
    parser.add_argument(
        "--request-ids", required=True, help="JSON array of known safe enter nonces"
    )
    args = parser.parse_args()
    try:
        sources = args.traces
        if args.pod:
            if not args.context or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", args.pod):
                raise ValueError("invalid pod selection")
            response = subprocess.run(
                [
                    "kubectl",
                    "--context",
                    args.context,
                    "--request-timeout=10s",
                    "-n",
                    "virtual-room-dev",
                    "exec",
                    args.pod,
                    "-c",
                    "backend",
                    "--",
                    "/bin/sh",
                    "-c",
                    "cat /var/lib/phase7-traces/trace*.jsonl",
                ],
                capture_output=True,
                timeout=15,
                check=True,
            )
            sources = [io.StringIO(response.stdout.decode())]
        result = report(
            read_spans(sources), json.loads(Path(args.request_ids).read_text())
        )
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        parser.exit(2, "Trace input rejected; no raw input displayed.\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["coverage_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
