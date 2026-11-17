#!/usr/bin/env python3
"""One-shot AWS reads and EC2 DryRun. Emits allowlisted metadata, never raw errors."""
import datetime as dt
import json
import re
import subprocess
import sys
import time

OPTIONS = ["--profile", "buschanny", "--region", "ap-northeast-2", "--output", "json",
           "--no-cli-pager", "--cli-connect-timeout", "5", "--cli-read-timeout", "10"]


def error_code(stderr):
    # Match only fixed codes; arbitrary AWS message text never crosses the boundary.
    for code in ("DryRunOperation", "UnauthorizedOperation", "AccessDeniedException", "AccessDenied",
                 "ExpiredToken", "InvalidClientTokenId", "OptInRequired", "SubscriptionRequiredException"):
        if re.search(r"\(" + code + r"\)", stderr):
            return code
    if "aws login" in stderr:
        return "LOGIN_REQUIRED"
    return "REQUEST_FAILED"


def query(arguments):
    started = time.monotonic()
    try:
        result = subprocess.run(["aws", *arguments, *OPTIONS], capture_output=True, timeout=25)
        elapsed = round(time.monotonic() - started, 3)
        if result.returncode:
            return {"code": error_code(result.stderr.decode(errors="replace")), "elapsed_seconds": elapsed}, None
        if len(result.stdout) > 2 * 1024 * 1024:
            return {"code": "RESPONSE_TOO_LARGE", "elapsed_seconds": elapsed}, None
        body = json.loads(result.stdout)
        if not isinstance(body, dict):
            raise ValueError
        return {"code": "PASS", "elapsed_seconds": elapsed}, body
    except subprocess.TimeoutExpired:
        return {"code": "TIMEOUT", "elapsed_seconds": round(time.monotonic() - started, 3)}, None
    except (ValueError, UnicodeError):
        return {"code": "INVALID_RESPONSE", "elapsed_seconds": round(time.monotonic() - started, 3)}, None
    except OSError:
        return {"code": "CLI_UNAVAILABLE", "elapsed_seconds": round(time.monotonic() - started, 3)}, None


def identity_kind(body):
    arn = body.get("Arn") if isinstance(body, dict) else None
    if not isinstance(arn, str):
        return "UNKNOWN"
    if re.fullmatch(r"arn:aws:iam::[0-9]{12}:root", arn):
        return "ROOT"
    if re.fullmatch(r"arn:aws:iam::[0-9]{12}:user/.+", arn):
        return "IAM_USER"
    if re.fullmatch(r"arn:aws:sts::[0-9]{12}:assumed-role/.+/.+", arn):
        return "ASSUMED_ROLE"
    return "UNKNOWN"


def plan_metadata(body):
    result = {"plan": "UNKNOWN", "status": "UNKNOWN", "remaining_usd": None,
              "expiration_utc": None}
    if not isinstance(body, dict):
        return result
    if body.get("accountPlanType") in {"FREE", "PAID"}:
        result["plan"] = body["accountPlanType"]
    if body.get("accountPlanStatus") in {"ACTIVE", "EXPIRED", "NOT_STARTED"}:
        result["status"] = body["accountPlanStatus"]
    credit = body.get("accountPlanRemainingCredits")
    if isinstance(credit, dict) and credit.get("unit") == "USD":
        amount = credit.get("amount")
        if type(amount) in {int, float} and 0 <= amount < 1e9:
            result["remaining_usd"] = amount
    expiration = body.get("accountPlanExpirationDate")
    if isinstance(expiration, str):
        try:
            parsed = dt.datetime.fromisoformat(expiration.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                result["expiration_utc"] = parsed.astimezone(dt.timezone.utc).isoformat()
        except ValueError:
            pass
    return result


def main():
    report = {"schema": 1, "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "region": "ap-northeast-2", "resource_mutations": 0,
              "apply_ready": False, "queries": {}, "credit_eks_eligibility": "UNKNOWN",
              "free_plan_eks_create_eligibility": "UNKNOWN"}
    code = 0
    try:
        status, body = query(["sts", "get-caller-identity"])
        report["queries"]["identity"] = status
        report["identity_kind"] = identity_kind(body)
        if report["identity_kind"] not in {"IAM_USER", "ASSUMED_ROLE"}:
            code = 2
            return code
        status, body = query(["freetier", "get-account-plan-state"])
        report["queries"]["account_plan"] = status
        report["account_plan"] = plan_metadata(body)
        status, _ = query(["ec2", "create-vpc", "--cidr-block", "10.72.0.0/16", "--dry-run"])
        report["queries"]["create_vpc_dry_run"] = status
        if status["code"] != "DryRunOperation":
            code = 2
        # No creation attempts against EKS: successful list/read never proves creation eligibility.
        return code
    except KeyboardInterrupt:
        report["interrupted"] = True
        code = 130
        return code
    finally:
        report["exit_code"] = code
        print(json.dumps(report, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    sys.exit(main())
