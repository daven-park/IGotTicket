#!/usr/bin/env python3
"""Run only on the approved Linux VM/CI. No backend, real plan, apply, or AWS auth."""
import datetime as dt
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]


def run(name, args, cwd, env, timeout=600):
    start = time.monotonic()
    try:
        result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=timeout)
        record = {"check": name, "exit_code": result.returncode,
                  "elapsed_seconds": round(time.monotonic() - start, 3),
                  "stdout_bytes": len(result.stdout), "stderr_bytes": len(result.stderr)}
        if result.returncode:
            raw = result.stdout + b"\n" + result.stderr
            categories = {
                "UNSUPPORTED_ARGUMENT": b"Unsupported argument",
                "UNSUPPORTED_ATTRIBUTE": b"Unsupported attribute",
                "UNDECLARED_REFERENCE": b"Reference to undeclared",
                "INVALID_INPUT": b"Invalid value for input variable",
                "MISSING_ARGUMENT": b"Missing required argument",
                "PROVIDER_INSTALL_FAILED": b"Failed to install provider",
                "PROVIDER_LOOKUP_FAILED": b"Failed to query available provider packages",
                "ASSERTION_FAILED": b"Test assertion failed",
                "PLAN_VALUE_UNKNOWN": b"Unknown condition value",
                "YAML_PARSE_FAILED": b"YAML parsing failed",
                "ANSIBLE_MODULE_UNAVAILABLE": b"couldn't resolve module/action",
            }
            record["failure_categories"] = [key for key, marker in categories.items() if marker in raw] or ["UNCLASSIFIED"]
            locations = []
            for file, line in re.findall(rb"on ([a-zA-Z0-9_./-]+\.tf(?:test\.hcl)?) line ([0-9]+)", raw):
                path = pathlib.PurePosixPath(file.decode())
                if not path.is_absolute() and ".." not in path.parts:
                    locations.append({"file": str(path), "line": int(line)})
            record["source_locations"] = locations[:20]
        # No arbitrary stdout/stderr, argv, environment, or exception messages in evidence.
        if name == "terraform_mock":
            counts = re.search(rb"(?:Success|Failure)!\s+(\d+) passed, (\d+) failed", result.stdout)
            record["tests_passed"] = int(counts[1]) if counts else None
            record["tests_failed"] = int(counts[2]) if counts else None
            if counts is None or int(counts[1]) != 5 or int(counts[2]) != 0:
                record["exit_code"] = record["exit_code"] or 2
        return record
    except subprocess.TimeoutExpired:
        return {"check": name, "exit_code": 2, "failure": "TIMEOUT"}
    except OSError:
        return {"check": name, "exit_code": 2, "failure": "EXECUTION_UNAVAILABLE"}


def main():
    report = {"schema": 1, "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "checks": [], "passed": False, "cloud_mutations": 0}
    code = 2
    try:
        if platform.system() != "Linux":
            report["failure"] = "LINUX_RUNNER_REQUIRED"
            return code
        required = ["terraform", "helm", "ansible-playbook"]
        missing = [tool for tool in required if shutil.which(tool) is None]
        if missing:
            report["missing_tools"] = missing
            return code
        env = dict(os.environ)
        # Remove process-local credential sources, never edit host credentials.
        for key in list(env):
            if key.startswith("AWS_") or key.startswith("TF_VAR_"):
                env.pop(key)
        env.update(AWS_EC2_METADATA_DISABLED="true", TF_IN_AUTOMATION="true", TF_INPUT="0")
        with tempfile.TemporaryDirectory(prefix="virtual-room-aws-validate-") as temp:
            work = pathlib.Path(temp)
            shutil.copytree(ROOT / "infra/aws", work / "aws",
                            ignore=shutil.ignore_patterns(".terraform", "*.tfstate*", "*.tfvars", "*.tfplan", "backend.hcl"))
            jobs = [("terraform_fmt", ["terraform", "fmt", "-check", "-recursive", str(work / "aws")], ROOT)]
            for label, path in [("bootstrap", work / "aws/bootstrap"), ("dev", work / "aws/envs/dev")]:
                jobs += [(f"{label}_init", ["terraform", "init", "-backend=false", "-input=false", "-no-color"], path),
                         (f"{label}_validate", ["terraform", "validate", "-no-color"], path)]
            jobs += [("terraform_mock", ["terraform", "test", "-no-color"], work / "aws/envs/dev")]
            jobs += [("ansible_syntax", ["ansible-playbook", "--syntax-check", "-i", str(ROOT / "infra/ansible/inventory.example.yml"),
                                          str(ROOT / "infra/ansible/aws-runner.yml")], ROOT)]
            for name, args, cwd in jobs:
                result = run(name, args, cwd, env)
                report["checks"].append(result)
                if result["exit_code"]:
                    return code
            for pattern, directory, expected in [("test_aws_preflight.py", "scripts/ci/tests", 6),
                                                 ("test_aws_validation.py", "scripts/ci/tests", 1),
                                                 ("test_aws_secret_sync.py", "scripts/ci/tests", 13),
                                                 ("test_aws_helm.py", "scripts/load/tests", 6),
                                                 ("test_aws_controller.py", "scripts/load/tests", 3)]:
                target = work / (pattern + ".json")
                result = run(pattern, [sys.executable, "scripts/ci/run-safe-unit-tests.py", "--start-directory", directory,
                                       "--pattern", pattern, "--fail-on-skip", "--output", str(target)], ROOT, env)
                report["checks"].append(result)
                if not target.is_file():
                    report["failure"] = "UNIT_REPORT_MISSING"
                    return code
                safe = json.loads(target.read_text())
                # Keep failed/partial safe evidence before the temporary directory is removed.
                report.setdefault("unit_reports", []).append(safe)
                if result["exit_code"]:
                    report["failure"] = "UNIT_SUITE_FAILED"
                    return code
                counts = safe.get("counts", {})
                if not safe.get("passed") or counts.get("tests_run") != expected or counts.get("passed") != expected or counts.get("skipped") != 0:
                    report["failure"] = "UNIT_COUNT_OR_OUTCOME_MISMATCH"
                    return code
                # The helper rejects zero discovery; suite counts are checked by the reviewer.
                report.setdefault("expected_suite_counts", {})[pattern] = expected
            report["passed"] = True
            code = 0
            return code
    except KeyboardInterrupt:
        code = 130
        report["failure"] = "INTERRUPTED"
        return code
    except (OSError, ValueError):
        report["failure"] = "VALIDATION_INFRASTRUCTURE_FAILURE"
        return code
    finally:
        report["exit_code"] = code
        print(json.dumps(report, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    sys.exit(main())
