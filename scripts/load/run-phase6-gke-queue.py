#!/usr/bin/env python3
"""Seed and pre-authenticate dev users, then run a 5-VU gate and 100-VU queue burst.

Never creates bookings. Token CSV and the generated credential are temporary.
Accounts remain in the dev DB under the recorded run ID; see retention policy.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]+", args.run_id):
        parser.error("run-id must contain only letters, digits, and hyphens")
    root = Path(__file__).resolve().parents[2]
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=False)
    metadata = {"run_id": args.run_id, "base_url": args.base_url,
                "preparation_started_utc": now(), "user_count": 100,
                "account_pattern": f"queue-load-{args.run_id}-1..100@load.test",
                "runs": []}
    env = dict(os.environ, BASE_URL=args.base_url, RUN_ID=args.run_id, USER_COUNT="100",
               LOAD_TEST_CREDENTIAL=secrets.token_urlsafe(36), NO_PROXY="*", no_proxy="*")
    try:
        with tempfile.TemporaryDirectory(prefix="virtual-room-queue-tokens-") as private:
            token_file = str(Path(private) / "tokens.csv")
            env["OUTPUT_FILE"] = token_file
            subprocess.run(["bash", "scripts/load/seed-phase4-queue-users.sh"],
                           cwd=root, env=env, check=True)
            subprocess.run(["bash", "scripts/load/prepare-phase4-queue-tokens.sh"],
                           cwd=root, env=env, check=True)
            env.pop("LOAD_TEST_CREDENTIAL")
            env.update(TOKEN_FILE=token_file, VERIFY_EXIT="true", MAX_WAIT_SECONDS="120",
                       POLL_INTERVAL_SECONDS="2", ADMISSION_GRACE_SECONDS="1",
                       QUEUE_API_P95_MS="2000")
            for vus in (5, 100):
                env["VUS"] = str(vus)
                run = {"vus": vus, "started_utc": now()}
                print(f"START queue-only {vus} VU: {run['started_utc']}", flush=True)
                # k6's legacy summary export includes setup_data, including JWTs.
                # Keep raw summaries in the private directory, never in the repo.
                raw_summary = Path(private) / f"{vus}-vu-raw.json"
                result = subprocess.run(
                    ["k6", "run", "--quiet", "--summary-export", str(raw_summary),
                     "scripts/load/phase4-queue-admission-only.js"], cwd=root, env=env)
                if raw_summary.exists():
                    with raw_summary.open() as raw:
                        summary = json.load(raw)
                    safe = {key: summary[key] for key in ("metrics", "root_group")}
                    serialized = json.dumps(safe, indent=2)
                    if re.search(r"eyJ[A-Za-z0-9_-]+\.", serialized):
                        raise RuntimeError("JWT detected in metric summary; refusing to publish evidence")
                    with (output / f"{vus}-vu.json").open("w") as report:
                        report.write(serialized)
                run.update(finished_utc=now(), exit_code=result.returncode)
                metadata["runs"].append(run)
                if result.returncode:
                    raise RuntimeError(f"{vus}-VU gate failed; inspect summary before proceeding")
                if vus == 5:
                    time.sleep(10)
    finally:
        metadata["finished_utc"] = now()
        # Generated evidence only: never serialize environment, credentials, or tokens.
        with (output / "run.json").open("w") as report:
            json.dump(metadata, report, indent=2)
        print("Temporary JWT file removed; retain test accounts under the recorded run ID.", flush=True)


if __name__ == "__main__":
    main()
