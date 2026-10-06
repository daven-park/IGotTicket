#!/usr/bin/env python3
"""Manual, LOCAL ONLY: disposable Docker DB/Redis; no GKE or cloud calls.
Requires prebuilt bootJar, verified PHASE7_TOOL_CACHE and PHASE7_JAVA_BIN.
Never exports JWT, credentials, raw backend logs or raw OTLP.
"""

import os, subprocess, tempfile, socket, time, json, urllib.request, uuid, secrets, threading
import re
from pathlib import Path

root = Path(__file__).resolve().parents[2]
cache = Path(os.environ["PHASE7_TOOL_CACHE"])
prefix = "phase7-local-" + uuid.uuid4().hex[:8]
owned = []
processes = []
buffers = []


def command(args, env=None):
    r = subprocess.run(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        raise RuntimeError("local command failed: " + args[0])
    return r.stdout.decode().strip()


def freeport():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def spawn(args, env):
    p = subprocess.Popen(
        args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    processes.append(p)
    buffer = bytearray()
    buffers.append(buffer)

    def drain():
        while True:
            row = p.stdout.read1(1024)
            if not row:
                break
            buffer.extend(row)
            if len(buffer) > 65536:
                del buffer[:-65536]

    threading.Thread(target=drain, daemon=True).start()
    return p


import hashlib

lock = json.loads(
    (root / "deploy/helm/virtual-room/files/phase7-tools.lock.json").read_text()
)
assert (
    hashlib.sha256(
        (cache / "opentelemetry-javaagent-2.31.1.jar").read_bytes()
    ).hexdigest()
    == lock["java_agent"]["sha256"]
), "agent checksum mismatch"
with tempfile.TemporaryDirectory(prefix="phase7-real-agent-") as d:
    try:
        password = secrets.token_urlsafe(24)
        sqlname = prefix + "-sql"
        redisname = prefix + "-redis"
        for name, image, port, envargs in [
            (
                sqlname,
                "postgres:16",
                "5432",
                [
                    "-e",
                    "POSTGRES_PASSWORD",
                    "-e",
                    "POSTGRES_USER=ticketing",
                    "-e",
                    "POSTGRES_DB=ticketing",
                ],
            ),
            (redisname, "redis:7-alpine", "6379", []),
        ]:
            command(
                ["docker", "run", "-d", "--name", name, "-p", "127.0.0.1::" + port]
                + envargs
                + [image],
                dict(os.environ, POSTGRES_PASSWORD=password),
            )
            owned.append(name)
        sqlport = command(["docker", "port", sqlname, "5432"]).rsplit(":", 1)[1]
        redisport = command(["docker", "port", redisname, "6379"]).rsplit(":", 1)[1]
        deadline = time.monotonic() + 30
        while subprocess.run(
            [
                "docker",
                "exec",
                sqlname,
                "psql",
                "-U",
                "ticketing",
                "-d",
                "ticketing",
                "-Atc",
                "SELECT 1",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode:
            if time.monotonic() > deadline:
                raise RuntimeError("local SQL not ready")
            time.sleep(0.2)
        assert (
            command(
                [
                    "docker",
                    "exec",
                    sqlname,
                    "psql",
                    "-U",
                    "ticketing",
                    "-d",
                    "ticketing",
                    "-Atc",
                    "SELECT current_database()",
                ]
            )
            == "ticketing"
        )
        otlp, health, appport = freeport(), freeport(), freeport()
        out = Path(d) / "safe.json"
        spawn(
            [
                str(cache / "otelcol-contrib-0.159.0"),
                "--config",
                str(root / "deploy/helm/virtual-room/files/phase7-collector.yaml"),
            ],
            dict(
                os.environ,
                PHASE7_TRACE_OUTPUT=str(out),
                PHASE7_OTLP_ENDPOINT=f"127.0.0.1:{otlp}",
                PHASE7_HEALTH_ENDPOINT=f"127.0.0.1:{health}",
            ),
        )
        env = dict(
            os.environ,
            DB_HOST="127.0.0.1",
            DB_PORT=sqlport,
            DB_USERNAME="ticketing",
            DB_PASSWORD=password,
            REDIS_HOST="127.0.0.1",
            REDIS_PORT=redisport,
            REDIS_PASSWORD="",
            JWT_SECRET=secrets.token_urlsafe(48),
            SPRING_PROFILES_ACTIVE="production",
            SERVER_PORT=str(appport),
            SPRING_DATASOURCE_HIKARI_MAXIMUM_POOL_SIZE="2",
            SPRING_DATASOURCE_HIKARI_MINIMUM_IDLE="2",
            OTEL_JAVAAGENT_CONFIGURATION_FILE=str(
                root / "deploy/helm/virtual-room/files/phase7-agent.properties"
            ),
            OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=f"http://127.0.0.1:{otlp}/v1/traces",
            PHASE7_REQUEST_DIAGNOSTICS_ENABLED="true",
        )
        java = os.environ["PHASE7_JAVA_BIN"]
        app_command = [
                java,
                "-javaagent:" + str(cache / "opentelemetry-javaagent-2.31.1.jar"),
                "-jar",
                str(next((root / "backend/build/libs").glob("*.jar"))),
            ]
        image = os.environ.get("PHASE7_APP_IMAGE")
        if image:
            assert re.fullmatch(r"phase7-local:[0-9a-f]{12}", image), "local diagnostic image required"
            appname = prefix + "-app"
            owned.append(appname)
            env['JAVA_TOOL_OPTIONS'] = '-javaagent:/opt/phase7/opentelemetry-javaagent.jar'
            env['OTEL_JAVAAGENT_CONFIGURATION_FILE'] = '/opt/phase7/config/agent.properties'
            app_command = ['docker', 'run', '--rm', '--name', appname, '--network=host',
                           '--mount', 'type=bind,source=' + str(root / 'deploy/helm/virtual-room/files/phase7-agent.properties') + ',target=/opt/phase7/config/agent.properties,readonly']
            for name in ('DB_HOST', 'DB_PORT', 'DB_USERNAME', 'DB_PASSWORD', 'REDIS_HOST', 'REDIS_PORT', 'REDIS_PASSWORD',
                         'JWT_SECRET', 'SPRING_PROFILES_ACTIVE', 'SERVER_PORT', 'SPRING_DATASOURCE_HIKARI_MAXIMUM_POOL_SIZE',
                         'SPRING_DATASOURCE_HIKARI_MINIMUM_IDLE', 'JAVA_TOOL_OPTIONS', 'OTEL_JAVAAGENT_CONFIGURATION_FILE',
                         'OTEL_EXPORTER_OTLP_TRACES_ENDPOINT', 'PHASE7_REQUEST_DIAGNOSTICS_ENABLED'):
                app_command += ['--env', name]
            app_command += [image]
        app = spawn(app_command, env)

        def request(path, data=None, token=None, trace=None):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            if trace:
                headers["traceparent"] = (
                    "00-" + trace + "-" + uuid.uuid4().hex[:16] + "-01"
                )
                path += "?phase7Request=" + trace
            req = urllib.request.Request(
                f"http://127.0.0.1:{appport}" + path,
                data=json.dumps(data).encode() if data is not None else None,
                headers=headers,
            )
            with urllib.request.urlopen(req, timeout=8) as r:
                return json.load(r) if r.status != 204 else {}

        deadline = time.monotonic() + 100
        while True:
            try:
                if request("/actuator/health")["status"] == "UP":
                    break
            except Exception:
                if app.poll() is not None or time.monotonic() > deadline:
                    classes = sorted(
                        set(
                            __import__("re").findall(
                                rb"[A-Za-z0-9_.]+(?:Exception|Error)",
                                bytes(buffers[-1]),
                            )
                        )
                    )
                    indicators = {
                        label: needle in bytes(buffers[-1])
                        for label, needle in [
                            ("refused", b"Connection refused"),
                            ("auth", b"password authentication failed"),
                            ("no-db", b"does not exist"),
                            ("pool-wait", b"Connection is not available"),
                            ("jdbc-missing", b"jdbcUrl"),
                        ]
                    }
                    raise RuntimeError(
                        "local backend not ready; classes="
                        + str(classes)
                        + "; indicators="
                        + str(indicators)
                    )
                time.sleep(0.5)
        tokens = []
        import importlib.util
        numeric_spec = importlib.util.spec_from_file_location('fixture_redis_numeric', root / 'scripts/load/collect-phase7-redis-stats.py')
        numeric_reader = importlib.util.module_from_spec(numeric_spec)
        numeric_spec.loader.exec_module(numeric_reader)
        def redis_numbers():
            body = command(['docker', 'exec', redisname, 'redis-cli', '--raw', 'INFO', 'server', 'clients', 'stats', 'cpu', 'commandstats', 'latencystats', 'errorstats']).encode()
            return numeric_reader.parse_info(b'+OK\r\n$' + str(len(body)).encode() + b'\r\n' + body + b'\r\n+OK\r\n')
        redis_before = redis_numbers()
        for i in range(3):
            email = f"{prefix}-{i}@example.invalid"
            creds = {"email": email, "password": secrets.token_urlsafe(18)}
            request("/api/auth/signup", dict(creds, name="local diagnostic"))
            tokens.append(request("/api/auth/login", creds)["data"]["accessToken"])
        traces = [uuid.uuid4().hex for _ in range(4)]
        sessions = []
        errors = []
        lock = subprocess.Popen(
            [
                "docker",
                "exec",
                sqlname,
                "psql",
                "-U",
                "ticketing",
                "-d",
                "ticketing",
                "-c",
                "BEGIN; LOCK TABLE concerts IN ACCESS EXCLUSIVE MODE; SELECT pg_sleep(1.5); COMMIT;",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        # Check the actual lock, not a timing assumption.
        for _ in range(50):
            n = command(
                [
                    "docker",
                    "exec",
                    sqlname,
                    "psql",
                    "-U",
                    "ticketing",
                    "-d",
                    "ticketing",
                    "-Atc",
                    "SELECT count(*) FROM pg_locks WHERE relation='concerts'::regclass AND mode='AccessExclusiveLock' AND granted",
                ]
            )
            if n == "1":
                break
            time.sleep(0.02)
        else:
            raise RuntimeError("local lock fixture not established")

        def enter(i):
            try:
                sessions.append(
                    (
                        i,
                        request(
                            "/api/queue/enter",
                            {"concertId": 1, "clientId": "local-" + str(i)},
                            tokens[i],
                            traces[i],
                        ),
                    )
                )
            except Exception:
                errors.append("local enter failed")

        ts = [threading.Thread(target=enter, args=(i,)) for i in range(3)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        lock.communicate(timeout=5)
        if errors:
            raise RuntimeError(errors[0])
        for i, result in sessions:
            request("/api/queue/exit", {"uuid": result["data"]["uuid"]}, tokens[i])
        command(
            ["docker", "exec", redisname, "redis-cli", "CLIENT", "PAUSE", "400", "ALL"]
        )
        result = request(
            "/api/queue/enter",
            {"concertId": 1, "clientId": "local-redis"},
            tokens[0],
            traces[3],
        )
        request("/api/queue/exit", {"uuid": result["data"]["uuid"]}, tokens[0])
        time.sleep(2)
        raw = out.read_text()
        data = [json.loads(x) for x in raw.splitlines()]
        spans = [
            s
            for x in data
            for r in x.get("resourceSpans", [])
            for q in r.get("scopeSpans", [])
            for s in q.get("spans", [])
        ]
        roles = {}
        schemas = set()
        for x in data:
            for r in x["resourceSpans"]:
                if r.get("schemaUrl"):
                    schemas.add(r["schemaUrl"])
                for q in r["scopeSpans"]:
                    if q.get("schemaUrl"):
                        schemas.add(q["schemaUrl"])
        for s in spans:
            if s["traceId"] in traces:
                roles.setdefault(s["name"], []).append(
                    (int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / 1e6
                )

        assert all(
            role in roles
            for role in ("http.request", "db.acquire", "db.query", "redis.command")
        ), "required role missing"
        assert (
            max(roles["db.acquire"]) > 500
            and max(roles["db.query"]) > 500
            and max(roles["redis.command"]) > 200
        ), "delay attribution failed"
        summary = {
            "local_only": True,
            "required_roles": sorted(roles),
            "role_max_ms": {k: round(max(v), 3) for k, v in roles.items()},
            "known_request_ids": len(traces),
            "schemas": sorted(schemas),
            "agent_logs_mention_error": any(b"ERROR" in b for b in buffers),
        }
        import importlib.util, io

        spec = importlib.util.spec_from_file_location(
            "trace_reader", root / "scripts/load/collect-phase7-traces.py"
        )
        reader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reader)
        report = reader.report(reader.read_spans([io.StringIO(raw)]), traces)
        assert report["coverage_complete"], "request coverage incomplete"
        summary["coverage_complete"] = report["coverage_complete"]
        event_spec = importlib.util.spec_from_file_location('fixture_request_events', root / 'scripts/load/collect-phase7-request-diagnostics.py')
        event_reader = importlib.util.module_from_spec(event_spec)
        event_spec.loader.exec_module(event_reader)
        event_report = event_reader.report(bytes(buffers[-1]), traces)
        assert event_report['coverage_complete'], 'server event coverage incomplete'
        assert all(row.get('status') == 201 for row in event_report['requests']), 'server event status unexpected'
        summary['request_event_coverage_complete'] = True
        summary['request_event_count'] = event_report['expected_requests']
        redis_after = redis_numbers()
        summary['redis_numeric_interval'] = numeric_reader.interval_stats(redis_before, redis_after)
        summary['container_image_smoke'] = bool(image)
    finally:
        for p in reversed(processes):
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        for name in reversed(owned):
            if name.endswith('-app'):
                subprocess.run(["docker", "rm", "-fv", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            else:
                command(["docker", "rm", "-fv", name])
print(json.dumps(dict(summary, cleanup_complete=True)))
