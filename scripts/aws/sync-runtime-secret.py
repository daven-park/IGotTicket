#!/usr/bin/env python3
"""One-shot, opt-in SSM -> fixed AWS dev Secret. Never print/write secret values."""
import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

REGION = "ap-northeast-2"
CLUSTER = "virtual-room-aws-dev"
NAMESPACE = "virtual-room-aws-dev"
SECRET = "virtual-room-aws-runtime"
PARAMETER = "/virtual-room/aws-dev/runtime"
KEYS = {"DB_PASSWORD": 20, "REDIS_PASSWORD": 32, "JWT_SECRET": 32}


class Refused(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused("INVALID_ARGUMENT")


def command(args, input_bytes=None, json_output=True):
    try:
        result = subprocess.run(args, input=input_bytes, capture_output=True, timeout=25)
    except subprocess.TimeoutExpired:
        raise Refused("COMMAND_TIMEOUT") from None
    except OSError:
        raise Refused("COMMAND_UNAVAILABLE") from None
    if result.returncode:
        # No arbitrary stderr/exception text, command arguments, or bodies in reports.
        text = result.stderr.decode(errors="replace")
        for code in ("AccessDenied", "AccessDeniedException", "ParameterNotFound", "ParameterVersionNotFound",
                     "ExpiredToken", "InvalidClientTokenId", "AlreadyExists", "Conflict", "Forbidden", "NotFound"):
            if "(" + code + ")" in text:
                raise Refused(code)
        if "aws login" in text:
            raise Refused("LOGIN_REQUIRED")
        raise Refused("COMMAND_REJECTED")
    if len(result.stdout) > 128 * 1024:
        raise Refused("RESPONSE_TOO_LARGE")
    try:
        return json.loads(result.stdout) if json_output else result.stdout.decode().strip()
    except (ValueError, UnicodeError):
        raise Refused("INVALID_RESPONSE") from None


def values_from_parameter(body, expected_version):
    if not isinstance(body, dict) or not isinstance(body.get("Parameter"), dict):
        raise Refused("INVALID_PARAMETER_RESPONSE")
    parameter = body["Parameter"]
    if parameter.get("Name") != PARAMETER or parameter.get("Type") != "SecureString" or type(parameter.get("Version")) is not int or parameter.get("Version") != expected_version:
        raise Refused("PARAMETER_IDENTITY_OR_VERSION_MISMATCH")
    raw = parameter.get("Value")
    if not isinstance(raw, str) or len(raw.encode()) > 4096:
        raise Refused("INVALID_PARAMETER_SIZE")
    try:
        pairs = json.loads(raw, object_pairs_hook=lambda p: p)
    except ValueError:
        raise Refused("INVALID_PARAMETER_JSON") from None
    # object_pairs_hook preserves duplicates instead of silently overwriting them.
    if not isinstance(pairs, list) or len(pairs) != len(KEYS) or any(not isinstance(p, tuple) or len(p) != 2 for p in pairs):
        raise Refused("INVALID_PARAMETER_KEYS")
    values = dict(pairs)
    if set(values) != set(KEYS) or len(values) != len(pairs):
        raise Refused("INVALID_PARAMETER_KEYS")
    for key, minimum in KEYS.items():
        value = values[key]
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{%d,128}" % minimum, value):
            raise Refused("INVALID_SECRET_VALUE_FORMAT")
    return values


def sync(args, report, run=command):
    aws = ["aws", "--profile", "buschanny", "--region", REGION, "--output", "json", "--no-cli-pager",
           "--cli-connect-timeout", "5", "--cli-read-timeout", "10"]
    report["phase"] = "identity"
    identity = run(aws + ["sts", "get-caller-identity"])
    if not isinstance(identity, dict) or identity.get("Account") != args.expected_account_id:
        raise Refused("AWS_ACCOUNT_MISMATCH")
    arn = identity.get("Arn", "")
    if not isinstance(arn, str) or not re.fullmatch(r"arn:aws:(?:iam::%s:user/.+|sts::%s:assumed-role/.+/.+)" % (args.expected_account_id, args.expected_account_id), arn):
        raise Refused("ROOT_OR_UNKNOWN_IDENTITY")
    report["phase"] = "cluster"
    body = run(aws + ["eks", "describe-cluster", "--name", CLUSTER])
    cluster = body.get("cluster", {}) if isinstance(body, dict) else {}
    expected_arn = "arn:aws:eks:%s:%s:cluster/%s" % (REGION, args.expected_account_id, CLUSTER)
    endpoint = cluster.get("endpoint", "")
    parsed = urlsplit(endpoint) if isinstance(endpoint, str) else urlsplit("")
    if cluster.get("arn") != expected_arn or cluster.get("status") != "ACTIVE" or parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise Refused("CLUSTER_IDENTITY_OR_ENDPOINT_MISMATCH")
    try:
        ca = base64.b64decode(cluster["certificateAuthority"]["data"], validate=True)
    except (KeyError, TypeError, ValueError):
        raise Refused("INVALID_CLUSTER_CA") from None
    if not ca.startswith(b"-----BEGIN CERTIFICATE-----") or len(ca) > 32768:
        raise Refused("INVALID_CLUSTER_CA")
    # Only the public CA goes to a private temporary file, never a password/token.
    with tempfile.TemporaryDirectory(prefix="virtual-room-aws-ca-") as directory:
        ca_path = os.path.join(directory, "ca.pem")
        descriptor = os.open(ca_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(ca)
        kube = ["kubectl", "--context", args.context, "--server", endpoint,
                "--certificate-authority", ca_path, "--insecure-skip-tls-verify=false",
                "--tls-server-name", parsed.hostname, "--request-timeout=15s", "--namespace", NAMESPACE]
        report["phase"] = "namespace"
        namespace = run(kube + ["get", "namespace", NAMESPACE, "-o", "json"])
        meta = namespace.get("metadata", {}) if isinstance(namespace, dict) else {}
        if meta.get("name") != NAMESPACE or meta.get("deletionTimestamp") or meta.get("labels", {}).get("virtual-room/environment") != "aws-dev":
            raise Refused("NAMESPACE_MARKER_MISMATCH")
        report["phase"] = "existing_secret_metadata"
        version = run(kube + ["get", "secret", SECRET, "--ignore-not-found", "-o", "jsonpath={.metadata.resourceVersion}"], json_output=False)
        if version and not re.fullmatch(r"[0-9]{1,32}", version):
            raise Refused("INVALID_SECRET_RESOURCE_VERSION")
        if version and not args.replace_existing:
            raise Refused("SECRET_EXISTS_REQUIRES_EXPLICIT_REPLACE")
        if args.replace_existing and not version:
            raise Refused("SECRET_TO_REPLACE_NOT_FOUND")
        report["secret_exists"] = bool(version)
        if not args.apply:
            report["phase"] = "check_complete_no_secret_read"
            return
        report["phase"] = "parameter_read"
        parameter = run(aws + ["ssm", "get-parameter", "--name", "%s:%d" % (PARAMETER, args.parameter_version), "--with-decryption"])
        values = values_from_parameter(parameter, args.parameter_version)
        metadata = {"name": SECRET, "namespace": NAMESPACE,
                    "labels": {"virtual-room/environment": "aws-dev"},
                    "annotations": {"virtual-room/parameter-version": str(args.parameter_version)}}
        if version:
            metadata["resourceVersion"] = version
        secret = {"apiVersion": "v1", "kind": "Secret", "type": "Opaque", "metadata": metadata,
                  "data": {key: base64.b64encode(value.encode()).decode() for key, value in values.items()}}
        report["phase"] = "secret_write"
        # A lost response may follow a committed API write. Never report it as absent.
        report["secret_written"] = None
        report["write_outcome"] = "UNKNOWN"
        try:
            run(kube + ["replace" if version else "create", "-f", "-", "-o", "name"],
                input_bytes=json.dumps(secret).encode(), json_output=False)
            report["secret_written"] = True
            report["write_outcome"] = "CONFIRMED"
        finally:
            values.clear()
            secret.clear()
            parameter.clear()
        report["phase"] = "complete"


def main(argv=None):
    report = {"schema": 1, "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "phase": "arguments", "passed": False, "secret_written": False, "secret_values_logged": False}
    code = 2
    try:
        parser = Parser(description=__doc__)
        parser.add_argument("--expected-account-id", required=True)
        parser.add_argument("--context", required=True)
        parser.add_argument("--parameter-version", type=int, required=True)
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--replace-existing", action="store_true")
        args = parser.parse_args(argv)
        if not re.fullmatch(r"[0-9]{12}", args.expected_account_id) or not args.context or len(args.context) > 256 or any(c in args.context for c in "\r\n\x00") or args.parameter_version < 1 or (args.replace_existing and not args.apply):
            raise Refused("INVALID_ARGUMENT")
        report["mode"] = "apply" if args.apply else "check"
        report["parameter_version"] = args.parameter_version
        sync(args, report)
        report["passed"] = True
        code = 0
    except Refused as error:
        report["failure"] = str(error)
    except KeyboardInterrupt:
        report["failure"] = "INTERRUPTED"
        code = 130
    except Exception:
        report["failure"] = "UNEXPECTED_LOCAL_FAILURE"
    finally:
        report["exit_code"] = code
        print(json.dumps(report, allow_nan=False, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
