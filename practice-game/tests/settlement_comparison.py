"""Local PostgreSQL failure drill. It prints only scenario names and aggregate counts."""

import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
JAR = ROOT / "practice-game/build/libs/practice-game.jar"
MIGRATION = ROOT / "backend/src/main/resources/db/migration/V11__point_ledger.sql"
BEFORE_MIDNIGHT = "2026-01-01T14:59:59Z"
AFTER_MIDNIGHT = "2026-01-01T15:00:01Z"
SUBMISSION = "6bb75dfb-4744-4764-980c-155bd2f59b58"
SOURCE = f"challenge:1:{SUBMISSION}"
PAYLOAD = {"mode": "challenge", "siteId": "basic", "reachedRound": 2,
           "totalMs": 1234, "submissionId": SUBMISSION}


def run(*args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, text=True, **kwargs).stdout.strip()


class Databases:
    def __init__(self, container):
        self.container = container

    def sql(self, database, body):
        return run("docker", "exec", "-i", self.container, "psql", "-U", "postgres",
                   "-d", database, "-XqAt", "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose",
                   input=body)

    def game(self, body):
        return self.sql("practice", body)

    def core(self, body):
        return self.sql("ticketing", body)


class GrantPeer:
    def __init__(self, databases):
        self.db = databases
        self.reset(False)

    def reset(self, use_receipt):
        self.use_receipt = use_receipt
        self.at = BEFORE_MIDNIGHT
        self.fail_next = None
        self.calls = 0

    def grant(self):
        self.calls += 1
        fault, self.fail_next = self.fail_next, None
        if fault == "unavailable":
            return 503, None

        receipt_lookup = ("(SELECT amount FROM experiment_receipt WHERE source_key = '" + SOURCE + "'),"
                          if self.use_receipt else "")
        receipt_write = (f"INSERT INTO experiment_receipt SELECT '{SOURCE}', value FROM decision "
                         "ON CONFLICT DO NOTHING;" if self.use_receipt else "")
        amount = int(self.db.core(f"""
            BEGIN;
            DO $$ BEGIN PERFORM pg_advisory_xact_lock(1::bigint); END $$;
            CREATE TEMP TABLE decision ON COMMIT DROP AS
            SELECT COALESCE({receipt_lookup}
                (SELECT amount FROM point_ledger WHERE source_key = '{SOURCE}'),
                (SELECT GREATEST(0, LEAST(20, 300 - COALESCE(SUM(amount), 0)))
                   FROM point_ledger
                  WHERE user_id = 1 AND source_type = 'CHALLENGE'
                    AND created_at >= date_trunc('day', '{self.at}'::timestamptz, 'Asia/Seoul')
                    AND created_at < date_trunc('day', '{self.at}'::timestamptz, 'Asia/Seoul') + interval '1 day')
            )::integer AS value;
            INSERT INTO point_ledger(user_id, amount, source_type, source_key, created_at)
            SELECT 1, value, 'CHALLENGE', '{SOURCE}', '{self.at}' FROM decision WHERE value > 0
            ON CONFLICT (source_key) DO NOTHING;
            {receipt_write}
            SELECT value FROM decision;
            COMMIT;
        """))
        if fault == "drop_after_commit":
            return None, None
        return 200, {"pointsGranted": amount}


def peer_handler(peer, secret):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if not secrets.compare_digest(self.headers.get("X-Practice-Service", ""), secret):
                self.reply(403, None)
            elif self.path == "/internal/practice/identity":
                self.reply(200, 1)
            elif self.path == "/internal/points/challenge":
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if (body["userId"], body["submissionId"], body["reachedRound"]) != (1, SUBMISSION, 2):
                    self.reply(400, None)
                    return
                status, result = peer.grant()
                if status is not None:
                    self.reply(status, result)
                else:
                    self.close_connection = True
            else:
                self.reply(404, None)

        def reply(self, status, value):
            body = json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def request(connection, path, body=None, headers=None):
    try:
        if body is None:
            connection.request("GET", path)
        else:
            connection.request("POST", path, json.dumps(body), headers or {})
        response = connection.getresponse()
        return response.status, json.load(response)
    finally:
        connection.close()


class OutboxModel:
    """SQL and HTTP model of the proposed transaction boundaries."""

    def __init__(self, db, port, tls, secret):
        self.db, self.port, self.tls, self.secret = db, port, tls, secret

    def submit(self):
        return int(self.db.game(f"""
            BEGIN;
            DO $$ BEGIN PERFORM pg_advisory_xact_lock(1::bigint); END $$;
            WITH saved AS (
                INSERT INTO practice_result(user_id, mode, site_id, reached_round, total_ms, created_at)
                SELECT 1, 'challenge', 'basic', 2, 1234, CURRENT_TIMESTAMP
                WHERE NOT EXISTS (
                    SELECT 1 FROM experiment_outbox WHERE user_id = 1 AND submission_id = '{SUBMISSION}'
                )
                RETURNING id
            ), best AS (
                INSERT INTO practice_best(user_id, mode, site_id, reached_round, total_ms, updated_at)
                SELECT 1, 'challenge', 'basic', 2, 1234, CURRENT_TIMESTAMP FROM saved
                ON CONFLICT ON CONSTRAINT uk_practice_best_record DO NOTHING
            )
            INSERT INTO experiment_outbox(result_id, user_id, submission_id)
            SELECT id, 1, '{SUBMISSION}' FROM saved;
            SELECT result_id FROM experiment_outbox WHERE user_id = 1 AND submission_id = '{SUBMISSION}';
            COMMIT;
        """))

    def tick(self, stop_before_ack=False):
        token = secrets.token_hex(16)
        result_id = self.db.game(f"""
            WITH candidate AS (
                SELECT result_id FROM experiment_outbox
                WHERE amount IS NULL AND next_attempt_at <= now()
                  AND (lease_until IS NULL OR lease_until <= now())
                ORDER BY next_attempt_at, result_id LIMIT 1 FOR UPDATE SKIP LOCKED
            )
            UPDATE experiment_outbox target
            SET lease_token = '{token}', lease_until = now() + interval '1 minute'
            FROM candidate WHERE target.result_id = candidate.result_id
            RETURNING target.result_id;
        """)
        if not result_id:
            return None
        try:
            status, body = request(http.client.HTTPSConnection("localhost", self.port,
                                  context=self.tls, timeout=5), "/internal/points/challenge",
                                  {"userId": 1, "resultId": int(result_id), "reachedRound": 2,
                                   "submissionId": SUBMISSION},
                                  {"Content-Type": "application/json", "X-Practice-Service": self.secret})
        except http.client.RemoteDisconnected:
            return None
        if status != 200 or stop_before_ack:
            return None
        amount = int(body["pointsGranted"])
        assert self.db.game(f"""
            UPDATE experiment_outbox SET amount = {amount}
            WHERE result_id = {int(result_id)} AND lease_token = '{token}' AND lease_until > now()
            RETURNING result_id;
        """) == result_id
        return amount


def setup_tables(db):
    db.core("CREATE TABLE users(id bigint PRIMARY KEY); INSERT INTO users VALUES (1);"
            + MIGRATION.read_text()
            + "CREATE TABLE experiment_receipt(source_key text PRIMARY KEY, amount integer NOT NULL);")
    db.game("""
        CREATE TABLE experiment_outbox(
            result_id bigint PRIMARY KEY REFERENCES practice_result(id),
            user_id bigint NOT NULL, submission_id uuid NOT NULL,
            amount integer, lease_token text, lease_until timestamptz,
            next_attempt_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (user_id, submission_id)
        );
        CREATE TABLE experiment_reject_commit(enabled boolean NOT NULL);
        CREATE FUNCTION experiment_reject_result() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM experiment_reject_commit WHERE enabled) THEN
                RAISE EXCEPTION 'synthetic commit failure' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END $$;
        CREATE CONSTRAINT TRIGGER experiment_reject_result
        AFTER INSERT ON practice_result DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION experiment_reject_result();
    """)


def state(db):
    game = db.game("""
        SELECT (SELECT count(*) FROM practice_result),
               (SELECT count(*) FROM practice_best),
               (SELECT count(*) FROM experiment_outbox WHERE amount IS NULL),
               (SELECT count(*) FROM experiment_outbox WHERE amount IS NOT NULL);
    """)
    core = db.core(f"""
        SELECT count(*), COALESCE(SUM(amount), 0),
               COALESCE((SELECT amount::text FROM experiment_receipt WHERE source_key = '{SOURCE}'), '-')
        FROM point_ledger WHERE source_key = '{SOURCE}';
    """)
    results, bests, pending, completed, ledger, points, receipt = (game + "|" + core).split("|")
    return dict(results=int(results), bests=int(bests), pending=int(pending), completed=int(completed),
                ledger=int(ledger), points=int(points), receipt=None if receipt == "-" else int(receipt))


def compare(db, peer, game_port, model):
    def legacy_submit():
        code, body = request(http.client.HTTPConnection("127.0.0.1", game_port, timeout=8),
                             "/api/practice/results", PAYLOAD,
                             {"Content-Type": "application/json", "Authorization": "Bearer fixture"})
        return code, body["data"]["pointsGranted"] if code == 201 else None

    def expire():
        # Advance the lease without waiting a minute. The poller then sees a normally expired row.
        db.game("UPDATE experiment_outbox SET lease_until = now() - interval '1 second' "
                "WHERE amount IS NULL AND lease_until IS NOT NULL;")

    for scenario in ("normal", "core_unavailable", "core_response_lost", "game_commit_failure",
                     "browser_replay", "zero_at_midnight", "worker_stops_before_ack"):
        for candidate in (False, True):
            if scenario == "worker_stops_before_ack" and not candidate:
                continue
            db.game("TRUNCATE experiment_outbox, practice_result, practice_best, experiment_reject_commit;")
            db.core("TRUNCATE point_ledger, experiment_receipt;")
            peer.reset(candidate)
            if scenario == "game_commit_failure":
                db.game("INSERT INTO experiment_reject_commit VALUES (true);")
            if scenario == "zero_at_midnight":
                db.core(f"INSERT INTO point_ledger(user_id, amount, source_type, source_key, created_at) "
                        f"VALUES (1, 300, 'CHALLENGE', 'fixture:daily-cap', '{BEFORE_MIDNIGHT}');")
            peer.fail_next = {"core_unavailable": "unavailable", "core_response_lost": "drop_after_commit",
                              "zero_at_midnight": "drop_after_commit"}.get(scenario)
            retries = ticks = 0
            if candidate:
                if scenario == "game_commit_failure":
                    try:
                        model.submit()
                    except subprocess.CalledProcessError as failure:
                        assert "23514" in failure.stderr
                    else:
                        raise AssertionError("deferred commit failure did not fire")
                    first_code = None
                else:
                    result_id = model.submit()
                    first_code = None
                    if scenario == "browser_replay":
                        retries += 1
                        assert model.submit() == result_id
                after_submit = state(db)
                first_amount = model.tick(stop_before_ack=scenario == "worker_stops_before_ack")
                ticks += 1
            else:
                first_code, first_amount = legacy_submit()
                expected_code = {"normal": 201, "browser_replay": 201, "game_commit_failure": 500}
                assert first_code == expected_code.get(scenario, 503)
                after_submit = state(db)
                if scenario == "browser_replay":
                    retries += 1
                    assert legacy_submit() == (201, 20)

            after_fault = state(db)
            if scenario == "zero_at_midnight":
                peer.at = AFTER_MIDNIGHT
            if candidate and scenario in {"core_unavailable", "core_response_lost", "zero_at_midnight",
                                          "worker_stops_before_ack"}:
                expire()
                got = model.tick()
                ticks += 1
                assert got == (0 if scenario == "zero_at_midnight" else 20)
            if not candidate and scenario == "zero_at_midnight":
                retries += 1
                assert legacy_submit() == (201, 20)

            final = state(db)
            if candidate:
                assert (after_submit["results"], after_submit["pending"]) == (
                    (0, 0) if scenario == "game_commit_failure" else (1, 1))
            expected = {
                "normal": (1, 1, 20, 1),
                "core_unavailable": (1, 1, 20, 2),
                "core_response_lost": (1, 1, 20, 2),
                "game_commit_failure": (0, 0, 0, 0),
                "browser_replay": (1, 1, 20, 1),
                "zero_at_midnight": (1, 0, 0, 2),
                "worker_stops_before_ack": (1, 1, 20, 2),
            } if candidate else {
                "normal": (1, 1, 20, 1),
                "core_unavailable": (0, 0, 0, 1),
                "core_response_lost": (0, 1, 20, 1),
                "game_commit_failure": (0, 1, 20, 1),
                "browser_replay": (2, 1, 20, 2),
                "zero_at_midnight": (1, 1, 20, 2),
            }
            assert (final["results"], final["ledger"], final["points"], peer.calls) == expected[scenario]
            assert final["bests"] == int(final["results"] > 0)
            assert final["pending"] == 0
            if candidate and scenario != "game_commit_failure":
                assert (final["completed"], final["receipt"]) == (1, final["points"])
            if candidate and scenario in {"core_response_lost", "worker_stops_before_ack"}:
                assert (after_fault["pending"], after_fault["ledger"]) == (1, 1)
            if scenario == "zero_at_midnight":
                assert after_fault["ledger"] == 0
                assert after_fault["receipt"] == (0 if candidate else None)
            yield dict(scenario=scenario, mode="outbox_model" if candidate else "current_game",
                       first_http=first_code, first_amount=first_amount, after_submit=after_submit,
                       after_fault=after_fault, final=final, core_calls=peer.calls,
                       browser_retries=retries, worker_ticks=ticks)


def wait_until(probe, label, process=None):
    for _ in range(120):
        if process is not None and process.poll() is not None:
            break
        if probe():
            return
        time.sleep(.25)
    raise RuntimeError(f"{label} was not ready")


def main(baseline_jar, repeat):
    if not baseline_jar.is_file():
        raise RuntimeError("Build the current practice-game bootJar first")
    secret, password, store_password = (secrets.token_hex(24) for _ in range(3))
    env = dict(os.environ, POSTGRES_PASSWORD=password)
    container = run("docker", "run", "--rm", "-d", "-e", "POSTGRES_PASSWORD", "-p",
                    "127.0.0.1::5432", "postgres:16", env=env)
    try:
        return run_comparison(container, password, store_password, secret, baseline_jar, repeat)
    finally:
        run("docker", "stop", "-t", "3", container)


def run_comparison(container, password, store_password, secret, baseline_jar, repeat):
    wait_until(lambda: subprocess.run(["docker", "exec", container, "pg_isready", "-h", "127.0.0.1"],
               capture_output=True).returncode == 0, "PostgreSQL")
    for database in ("practice", "ticketing"):
        run("docker", "exec", container, "createdb", "-U", "postgres", database)
    db = Databases(container)
    db_port = run("docker", "port", container, "5432/tcp").rsplit(":", 1)[1]
    peer = GrantPeer(db)
    with tempfile.TemporaryDirectory(prefix="settlement-comparison-") as directory:
        temp = Path(directory)
        cert, key, trust = (temp / name for name in ("certificate", "key", "trust.p12"))
        run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
            "-keyout", str(key), "-out", str(cert))
        run("keytool", "-importcert", "-noprompt", "-alias", "fixture", "-file", str(cert),
            "-keystore", str(trust), "-storepass", store_password)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        with ThreadingHTTPServer(("127.0.0.1", 0), peer_handler(peer, secret)) as server:
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                return run_game(db, db_port, password, server.server_port, secret, trust,
                                store_password, cert, peer, baseline_jar, repeat)
            finally:
                server.shutdown()
                thread.join()


def run_game(db, db_port, password, peer_port, secret, trust, store_password, cert, peer, baseline_jar, repeat):
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        game_port = reservation.getsockname()[1]
    env = dict(os.environ, PRACTICE_DB_USER="postgres", PRACTICE_DB_PASSWORD=password,
               PRACTICE_DB_URL=f"jdbc:postgresql://127.0.0.1:{db_port}/practice",
               PRACTICE_CORE_ORIGIN=f"https://localhost:{peer_port}", PRACTICE_BRIDGE_SECRET=secret)
    game = subprocess.Popen(["java", f"-Djavax.net.ssl.trustStore={trust}",
                             f"-Djavax.net.ssl.trustStorePassword={store_password}",
                             "-jar", str(baseline_jar), "--server.address=127.0.0.1", f"--server.port={game_port}"],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ready():
        try:
            conn = http.client.HTTPConnection("127.0.0.1", game_port, timeout=1)
            return request(conn, "/api/practice/ranking?mode=challenge&siteId=basic")[0] == 200
        except (OSError, http.client.HTTPException):
            return False

    try:
        wait_until(ready, "current game", game)
        setup_tables(db)
        model = OutboxModel(db, peer_port, ssl.create_default_context(cafile=str(cert)), secret)
        cases = []
        for iteration in range(1, repeat + 1):
            cases.extend(dict(iteration=iteration, **case) for case in compare(db, peer, game_port, model))
        return {"postgres_version": db.core("SHOW server_version;"), "cases": cases}
    finally:
        game.terminate()
        try:
            game.wait(timeout=10)
        except subprocess.TimeoutExpired:
            game.kill()
            game.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-jar", type=Path, default=JAR)
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    try:
        print(json.dumps(main(args.baseline_jar, args.repeat), indent=2))
    except subprocess.CalledProcessError as failure:
        sys.exit(f"Comparison command failed: {failure.cmd[0]} (exit {failure.returncode})")
