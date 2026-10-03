#!/usr/bin/env python3
"""Interactive isolated Redis fault probe; credentials stay in process memory.

Forward ONLY redis-fault-backend in virtual-room-redis-fault to localhost:18081.
At each prompt, apply the documented fault/revert through GitOps first.
"""
import json
import argparse
import secrets
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:18081"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
TOKEN = None


def request(label, path, data=None, expected=None):
    headers = {"Content-Type": "application/json"}
    # Kubelet and load-balancer probes are anonymous: do not measure JWT Redis
    # revocation lookup when testing the Actuator dependency health itself.
    if TOKEN and path.startswith("/api/"):
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(BASE + path, headers=headers,
                                 data=None if data is None else json.dumps(data).encode())
    started = time.monotonic()
    try:
        response = OPENER.open(req, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        status = response.code
        raw = response.read()
        body = json.loads(raw) if raw else None
        retry_after = response.headers.get("Retry-After")
    print(json.dumps({"step": label, "http": status,
                      "elapsed_ms": round((time.monotonic() - started) * 1000, 2),
                      "retry_after": retry_after}), flush=True)
    if expected is not None:
        assert status == expected, f"{label}: expected {expected}, got {status}"
    return status, body


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-probes", action="store_true",
                        help="Verify anonymous liveness stays UP during an 80-second Redis fault")
    args = parser.parse_args()
    request("baseline-health", "/actuator/health", expected=200)
    if args.verify_probes:
        request("baseline-liveness", "/actuator/health/liveness", expected=200)
        request("baseline-readiness", "/actuator/health/readiness", expected=200)
    credential = secrets.token_urlsafe(32)
    email = "redis-fault-" + secrets.token_hex(8) + "@example.test"
    request("signup", "/api/auth/signup",
            {"email": email, "password": credential, "name": "Redis fault sandbox"}, 201)
    _, login = request("login", "/api/auth/login",
                       {"email": email, "password": credential}, 200)
    TOKEN = login["data"]["accessToken"]
    _, entered = request("queue-enter", "/api/queue/enter",
                         {"concertId": 1, "clientId": "isolated-redis-fault"}, 201)
    session = entered["data"]["uuid"]
    path = "/api/queue/status/" + session + "/snapshot"
    request("baseline-snapshot", path, expected=200)
    input("BASELINE_READY: apply GitOps Redis deny policy, then press Enter.\n")
    # Capture both outcomes before asserting so the operator can always revert.
    health, _ = request("fault-health", "/actuator/health")
    snapshot, _ = request("fault-snapshot", path)
    if args.verify_probes:
        request("fault-readiness", "/actuator/health/readiness", expected=503)
        for sample in range(8):
            request(f"fault-liveness-{sample + 1}", "/actuator/health/liveness", expected=200)
            time.sleep(10)
    input("FAULT_OBSERVED: revert GitOps policy and wait for sync, then press Enter.\n")
    request("recovery-health", "/actuator/health", expected=200)
    if args.verify_probes:
        request("recovery-liveness", "/actuator/health/liveness", expected=200)
        request("recovery-readiness", "/actuator/health/readiness", expected=200)
    request("recovery-snapshot", path, expected=200)
    request("queue-exit", "/api/queue/exit", {"concertId": 1, "uuid": session}, 204)
    request("deleted-session", path, expected=404)
    assert health == 503 and snapshot == 503, (health, snapshot)
    print("PASS: Redis timeout, recovery, and session cleanup", flush=True)
