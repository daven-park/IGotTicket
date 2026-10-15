#!/usr/bin/env python3
"""Manual, LOCAL ONLY: disposable Docker DB/Redis; no GKE or cloud calls.
Requires prebuilt bootJar, verified PHASE7_TOOL_CACHE and PHASE7_JAVA_BIN.
Never exports JWT, credentials, raw backend logs or raw OTLP.
"""

import os, subprocess, tempfile, socket, time, json, urllib.request, uuid, secrets, threading
import re
import importlib.util
import urllib.error
from pathlib import Path

root = Path(__file__).resolve().parents[2]
cache = Path(os.environ["PHASE7_TOOL_CACHE"])
prefix = os.environ.get("PHASE7_FIXTURE_PREFIX", "phase7-local-" + uuid.uuid4().hex[:8])
if not re.fullmatch(r"phase7-local-[0-9a-f]{8}", prefix):
    raise ValueError("isolated_fixture_prefix_rejected")
numeric_enabled = os.environ.get('PHASE7_FIXTURE_NUMERIC_ENABLED', '0') == '1'

owned = []
processes = []
buffers = []
numeric_observer = None
numeric_thread = None
numeric_finished = threading.Event()
numeric_events = []
numeric_stops = []


def command(args, env=None):
    r = subprocess.run(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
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
        stream_spec = importlib.util.spec_from_file_location('fixture_trace_stream', root / 'scripts/load/phase7-trace-stream.py')
        stream_module = importlib.util.module_from_spec(stream_spec)
        stream_spec.loader.exec_module(stream_module)
        class FixtureFiles:
            def inventory(self, timeout):
                if not out.exists(): return 'isolated-vm-fixture', []
                state = out.stat()
                return 'isolated-vm-fixture', [dict(name='trace.jsonl', identity=f'{state.st_dev}:{state.st_ino}', size=state.st_size)]
            def read(self, file, offset, count, timeout):
                with out.open('rb') as stream:
                    stream.seek(offset)
                    return stream.read(count)
        safe_stream_events = []
        incremental = stream_module.IncrementalTraces(FixtureFiles(), safe_stream_events.append)
        incremental.initialize()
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
        if numeric_enabled:
            repository = Path(d) / 'jfr'
            repository.mkdir(mode=0o700)
            env.update(SPRING_PROFILES_ACTIVE='phase7-fixture', PHASE7_NUMERIC_ENABLED='true',
                       PHASE7_NUMERIC_REPOSITORY=str(repository))
        java = os.environ["PHASE7_JAVA_BIN"]
        app_command = [
                java,
                "-javaagent:" + str(cache / "opentelemetry-javaagent-2.31.1.jar"),
                "-jar",
                str(next((root / "backend/build/libs").glob("*.jar"))),
            ]
        if numeric_enabled:
            app_command.insert(1, '-XX:FlightRecorderOptions=repository=' + str(repository) + ',maxchunksize=1m')
        image = os.environ.get("PHASE7_APP_IMAGE")
        if image:
            assert re.fullmatch(r"phase7-local:[0-9a-f]{12}", image), "local diagnostic image required"
            appname = prefix + "-app"
            owned.append(appname)
            env['JAVA_TOOL_OPTIONS'] = '-javaagent:/opt/phase7/opentelemetry-javaagent.jar'
            if numeric_enabled:
                env.update(SPRING_PROFILES_ACTIVE='dev', PHASE7_NUMERIC_REPOSITORY='/var/lib/phase7-jfr/repository',
                    JAVA_TOOL_OPTIONS='-javaagent:/opt/phase7/opentelemetry-javaagent.jar -XX:FlightRecorderOptions=repository=/var/lib/phase7-jfr/repository,maxchunksize=1m')
            env['OTEL_JAVAAGENT_CONFIGURATION_FILE'] = '/opt/phase7/config/agent.properties'
            app_command = ['docker', 'run', '--rm', '--name', appname, '--network=host', '--cpus=.75', '--memory=768m',
                           '--mount', 'type=bind,source=' + str(root / 'deploy/helm/virtual-room/files/phase7-agent.properties') + ',target=/opt/phase7/config/agent.properties,readonly']
            if numeric_enabled:
                app_command += ['--volume', '/var/lib/phase7-jfr',
                    '--env', 'PHASE7_NUMERIC_ENABLED', '--env', 'PHASE7_NUMERIC_REPOSITORY']
            for name in ('DB_HOST', 'DB_PORT', 'DB_USERNAME', 'DB_PASSWORD', 'REDIS_HOST', 'REDIS_PORT', 'REDIS_PASSWORD',
                         'JWT_SECRET', 'SPRING_PROFILES_ACTIVE', 'SERVER_PORT', 'SPRING_DATASOURCE_HIKARI_MAXIMUM_POOL_SIZE',
                         'SPRING_DATASOURCE_HIKARI_MINIMUM_IDLE', 'JAVA_TOOL_OPTIONS', 'OTEL_JAVAAGENT_CONFIGURATION_FILE',
                         'OTEL_EXPORTER_OTLP_TRACES_ENDPOINT', 'PHASE7_REQUEST_DIAGNOSTICS_ENABLED'):
                app_command += ['--env', name]
            app_command += [image]
        app = spawn(app_command, env)

        def request(path, data=None, token=None, trace=None, expected_status=None):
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
            try:
                with urllib.request.urlopen(req, timeout=8) as response:
                    status = response.status
                    result = json.load(response) if status != 204 else {}
            except urllib.error.HTTPError as error:
                try:
                    if error.code != expected_status: raise
                    status = error.code
                    result = dict(http_status=status, retry_after=error.headers.get('Retry-After'))
                finally:
                    error.close()
            if trace:
                incremental.note(dict(event='http_trace' if status < 400 else 'http_failure',
                    operation='enter', http_status=status, transport_trace={'request_id': trace}))
            return result

        deadline = time.monotonic() + 300
        while True:
            try:
                if request("/actuator/health")["status"] == "UP":
                    break
            except Exception:
                if app.poll() is not None or time.monotonic() > deadline:
                    failure=dict(event='fixture_failure',code='fixture_startup_failed',
                        process_exit=app.poll(), startup_deadline_seconds=300,
                        indicators={label:needle in bytes(buffers[-1]) for label,needle in [
                            ('refused',b'Connection refused'),('auth',b'password authentication failed'),
                            ('no_db',b'does not exist'),('pool_wait',b'Connection is not available'),('jdbc_missing',b'jdbcUrl')]})
                    if image:
                        state=json.loads(command(['docker','inspect',appname]))[0]
                        failure['container']=dict(running=state['State']['Running'],oom=state['State']['OOMKilled'],
                            restarts=state['RestartCount'],exit=state['State']['ExitCode'])
                    print(json.dumps(failure),flush=True)
                    raise RuntimeError('fixture_startup_failed')
                time.sleep(0.5)
        if numeric_enabled and image:
            numeric_spec = importlib.util.spec_from_file_location('fixture_numeric_observer', root / 'scripts/load/phase7-numeric-observer.py')
            numeric_module = importlib.util.module_from_spec(numeric_spec); numeric_spec.loader.exec_module(numeric_module)
            class DockerLogSource(numeric_module.source_module.PodLogSource):
                # Same snapshot/follow/replay/seq/clock logic; owned container replaces kubectl transport only.
                def fence(self):
                    value=json.loads(command(['docker','inspect',appname]))[0]
                    state=value['State'];identity=(value['Id'],value['Image'],state['StartedAt'],value['RestartCount'])
                    if not state['Running'] or value['RestartCount']:raise numeric_module.reader.NumericFailure('numeric_source')
                    if self.identity is None:self.identity=identity
                    if identity!=self.identity:raise numeric_module.reader.NumericFailure('numeric_identity_changed')
                def follow_command(self,since):
                    return ['docker','logs','--follow','--since='+since,appname]
                def command(self,args):
                    since=next((v.split('=',1)[1] for v in args if v.startswith('--since-time=')),None)
                    result=subprocess.run(['docker','logs','--since='+since,appname],capture_output=True,check=True,timeout=3)
                    raw=result.stdout+result.stderr
                    if len(raw)>numeric_module.source_module.MAX_RAW:raise numeric_module.reader.NumericFailure('numeric_batch')
                    return raw
                def server_upper_epoch_ms(self):
                    before=time.monotonic();raw=command(['docker','exec',appname,'/bin/date','+%s'])
                    return int(raw)*1000+1000+int((time.monotonic()-before)*1000)
            numeric_module.source_module.PodLogSource=DockerLogSource
            numeric_observer=numeric_module.NumericObserver.connect('fixture','virtual-room-dev',appname,numeric_events.append,numeric_stops.append)
            def numeric_poll():
                while not numeric_finished.wait(.5):
                    if not numeric_observer.sample():return
            numeric_thread=threading.Thread(target=numeric_poll,daemon=True);numeric_thread.start()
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
        traces = [uuid.uuid4().hex for _ in range(6)]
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
        time.sleep(2)
        incremental.poll()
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
        diagnostic_spec = importlib.util.spec_from_file_location('fixture_safe_diagnostics', root / 'scripts/load/phase7-diagnostics.py')
        diagnostic_module = importlib.util.module_from_spec(diagnostic_spec)
        diagnostic_spec.loader.exec_module(diagnostic_module)
        error_before_pause = diagnostic_module.safe_runtime_log_markers(bytes(buffers[-1]))
        # Only the disposable VM Redis is paused. Auth lookup should fail closed.
        command(["docker", "exec", redisname, "redis-cli", "CLIENT", "PAUSE", "3500", "ALL"])
        failed = request('/api/queue/enter', {'concertId': 1, 'clientId': 'isolated-jwt-timeout'},
                         tokens[0], traces[4], expected_status=503)
        assert failed.get('http_status') == 503 and failed.get('retry_after') == '1', 'JWT timeout response mismatch'
        time.sleep(1)
        recovered = request('/api/queue/enter', {'concertId': 1, 'clientId': 'isolated-recovery'}, tokens[0], traces[5])
        request('/api/queue/exit', {'uuid': recovered['data']['uuid']}, tokens[0])
        gone = request('/api/queue/status/' + recovered['data']['uuid'] + '/snapshot', token=tokens[0], expected_status=404)
        assert gone.get('http_status') == 404, 'isolated cleanup not verified'
        time.sleep(2)
        stream_metrics = incremental.poll(final=True)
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
            "runtime_log_error_marker_present": any(b"ERROR" in b for b in buffers),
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
        assert all(row.get('status') == (503 if row['request_id'] == traces[4] else 201)
                   for row in event_report['requests']), 'server event status unexpected'
        failure_row = next(row for row in event_report['requests'] if row['request_id'] == traces[4])
        assert failure_row.get('failure') == dict(source='JWT_REVOCATION', code='REDIS_TIMEOUT', status=503), 'fixed failure code mismatch'
        evidence_spec = importlib.util.spec_from_file_location('fixture_stop_link', root / 'scripts/load/phase7-evidence-observer.py')
        evidence_module = importlib.util.module_from_spec(evidence_spec)
        evidence_spec.loader.exec_module(evidence_module)
        link = evidence_module.StopCauseLink()
        link.note(dict(event='stop_requested', reason='cleanup_failed', trigger=dict(operation='enter', http_status=503, request_id=traces[4])))
        corroboration = link.note(dict(event='request_server_evidence', **failure_row))
        assert corroboration and corroboration['evidence_present'], 'first stop corroboration missing'
        error_after_pause = diagnostic_module.safe_runtime_log_markers(bytes(buffers[-1]))
        tool_error_markers = [diagnostic_module.safe_runtime_log_markers(bytes(b)) for b in buffers[:-1]]
        summary['runtime_error_evidence'] = dict(before_pause=error_before_pause, after_pause=error_after_pause, tool_tails=tool_error_markers,
            limitation='Bounded log tails and fixed type/logger markers; scheduled error timing alone is not exclusive cause proof.')
        assert error_after_pause.get('unknown_error_headers') == 0 and error_after_pause.get('agent_error_headers') == 0, 'unclassified runtime error'
        assert not any(row.get('error_marker_present') for row in tool_error_markers), 'tool runtime error'
        summary['fixed_failure'] = failure_row['failure']
        summary['stop_cause_corroborated'] = True
        summary['incremental_trace'] = stream_metrics
        summary['incremental_samples'] = sum(row['event'] == 'trace_stream_sample' for row in safe_stream_events)
        summary['recovery_session_deleted'] = True
        summary['request_event_coverage_complete'] = True
        summary['request_event_count'] = event_report['expected_requests']
        redis_after = redis_numbers()
        summary['redis_numeric_interval'] = numeric_reader.interval_stats(redis_before, redis_after)
        summary['container_image_smoke'] = bool(image)
        summary['backend_limits'] = {'cpu_cores':.75, 'memory_bytes':768*1024*1024} if image else None
        if image:
            jre_spec=importlib.util.spec_from_file_location('fixture_jre_runtime',root/'scripts/load/phase7-jre-runtime.py')
            jre=importlib.util.module_from_spec(jre_spec);jre_spec.loader.exec_module(jre)
            summary['jre_runtime']=jre.runtime_metadata(appname,command)
        if numeric_observer:
            numeric_finished.set();numeric_thread.join(timeout=6)
            numeric_observer.note(dict(event='request_server_evidence',**failure_row))
            assert numeric_observer.sample(final=True) and not numeric_stops, 'numeric live source failed'
            correlated=[e for e in numeric_events if e['event']=='numeric_failure_correlation']
            assert len(correlated)==1 and correlated[0]['exclusive_cause']=='UNKNOWN', 'numeric correlation missing'
            summary['numeric_live_source'] = dict(baseline_sequence=numeric_observer.evidence.baseline_sequence,
                last_sequence=numeric_observer.evidence.sequence, samples=sum(e['event']=='numeric_observation_sample' for e in numeric_events),
                source_clock_consistency_ms=numeric_observer.evidence.clock_error_ms,
                full_sequence_after_baseline=True, coverage='UNKNOWN', exclusive_cause='UNKNOWN', failure_correlation_count=len(correlated))
            identity=json.loads(command(['docker','inspect',appname]))[0]
            summary['numeric_repository_mode'] = int(command(['docker','exec',appname,'stat','-c','%a','/var/lib/phase7-jfr/repository']),8)
            assert summary['numeric_repository_mode']==0o700, 'repository mode not private'
            assert identity['HostConfig']['NanoCpus']==750000000 and identity['HostConfig']['Memory']==768*1024*1024 and not identity['State']['OOMKilled'] and not identity['RestartCount'], 'JRE container limits or restart changed'
            summary['numeric_jre'] = dict(uid=int(command(['docker','exec',appname,'id','-u'])), gid=int(command(['docker','exec',appname,'id','-g'])),
                jfr_module_present=summary['jre_runtime']['jfr_module_present'], restarts=0, oom=False, entrypoint_verified=identity['Config']['Entrypoint']==['/opt/phase7/entrypoint.sh'])
        numeric_spec = importlib.util.spec_from_file_location('fixture_numeric_reader', root / 'scripts/load/collect-phase7-numeric.py')
        numeric_module = importlib.util.module_from_spec(numeric_spec); numeric_spec.loader.exec_module(numeric_module)
        numeric_rows = [numeric_module.read(match[1]) for row in bytes(buffers[-1]).decode(errors='replace').splitlines()
                        if (match := re.search(r'phase7_numeric (\{.*\})$', row))]
        if numeric_enabled:
            heartbeats = [row for row in numeric_rows if row['kind'] == 'heartbeat']
            assert heartbeats and heartbeats[-1]['loop_count'] > 0 and heartbeats[-1]['jfr_flush_epoch_ms'] > 0, 'numeric runtime not ready'
            assert any(row['kind'] == 'redis_client_window' for row in numeric_rows), 'numeric native latency missing'
        else:
            assert not numeric_rows, 'numeric off emitted records'
        summary['numeric_runtime'] = dict(enabled=numeric_enabled, validated_tail_records=len(numeric_rows),
            heartbeat_count=sum(row['kind'] == 'heartbeat' for row in numeric_rows),
            gc_pause_count=sum(row['kind'] == 'gc_pause' for row in numeric_rows),
            redis_window_count=sum(row['kind'] == 'redis_client_window' for row in numeric_rows),
            loop_lag_count=sum(row['kind'] == 'event_loop_lag' for row in numeric_rows),
            failure_codes_present=False, full_sequence_coverage=False,
            limitation='Only the bounded tail is validated; live numeric sequence/fetch readiness is a separate gate.')
    finally:
        numeric_finished.set()
        if numeric_thread:numeric_thread.join(timeout=6)
        if numeric_observer:numeric_observer.close()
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
