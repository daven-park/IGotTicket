"""Synthetic-only release-image rehearsal. Emit fixed scenario names and numeric statuses."""
import os
from pathlib import Path
import secrets
import tempfile

from fixture import Fixture, CORE, CAT, GAME, DBS, TABLES, command, docker, sql, until

RANK = "/api/practice/ranking?mode=challenge&siteId="
RECORDS = "/api/practice/records/me"
RESULTS = "/api/practice/results"
SOURCE, TARGET = "core_writer", "game_writer"


def rows(role, table):
    return sql(role, f"select row_to_json(t) from {table} t order by id").splitlines()


def compare():
    for table in TABLES:
        a, b = rows(SOURCE, table), rows(TARGET, table)
        assert a and b and len(a) == len(b)
        assert not (set(a) - set(b)) and not (set(b) - set(a))


def copy_frozen(source, target):
    # Both writers are stopped. Delete and copy rows atomically without truncating an outbox reference.
    # ALTER SEQUENCE RESTART remains in the same transaction as the table copies.
    statements = ["BEGIN;"]
    for table in TABLES:
        values = sql(source, f"COPY (select * from {table} order by id) TO STDOUT;")
        maximum = int(sql(source, f"select max(id) from {table}"))
        statements += [f"DELETE FROM {table};", f"COPY {table} FROM STDIN;",
                       values, r"\.", f"ALTER SEQUENCE {table}_id_seq RESTART WITH {maximum + 1};"]
    sql(target, "\n".join(statements + ["COMMIT;"]))
    compare()


def allow_writes(role, allow):
    op, direction = ("grant", "to") if allow else ("revoke", "from")
    sql(role, f"{op} insert, update, delete, truncate on practice_result, practice_best {direction} {role};")
    for table in TABLES:
        assert sql(role, f"select has_table_privilege(current_user,'{table}','INSERT')") == ("t" if allow else "f")


class Rehearsal:
    def __init__(self, fixture):
        self.f = fixture
        self.count = 0

    def passed(self, name):
        self.count += 1
        print("PASS", self.count, name, flush=True)

    def http(self, method, path, expected, **kwargs):
        status, body, _ = self.f.request(method, path, **kwargs)
        if status != expected:
            raise AssertionError(f"{method} {path.split('?')[0]} expected {expected} received {status}")
        return body.get("data")

    def user(self, name):
        data = {"email": name + "@example.test", "password": secrets.token_hex(20)}
        self.http("POST", "/api/auth/signup", 201, data={**data, "name": name})
        return self.http("POST", "/api/auth/login", 200, data=data)

    def score(self, token, site, ms, expected=201):
        return self.http("POST", RESULTS, expected, token=token, data={
            "mode": "challenge", "siteId": site, "reachedRound": 2, "totalMs": ms})

    def catalog(self):
        # catalog-fixture.sql seeds both sources, including on filtered empty pages.
        last_seen = {
            "MELON_TICKET": "2026-12-01T12:30:45", "YES24": "2026-12-01T12:30:45",
            "NOL_TICKET": None, "INTERPARK": None,
        }
        for page, size in ((2147483647, 1), (1073741824, 2)):
            for suffix, total in (("", 3), ("&source=yes24", 2)):
                data = self.http("GET", f"/api/external-concerts?page={page}&size={size}{suffix}", 200)
                assert data == dict(content=[], page=page, size=size, totalElements=total,
                                    totalPages=(total + size - 1) // size, lastSeenBySource=last_seen)

    def run(self):
        pids = [docker("inspect", "-f", "{{.State.Pid}}", n) for n in (CORE, GAME, CAT)]
        assert len(set(pids)) == 3 and all(int(pid) > 0 for pid in pids)
        def networks(name):
            return set(docker("inspect", "-f", "{{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}",
                              name).split())
        assert networks(CAT).isdisjoint(networks(CORE) | networks(GAME))
        assert networks(CORE) & networks(GAME)
        for role, db in DBS.items():
            until(lambda: sql(role, "select to_regclass('flyway_schema_history') is not null") == "t")
            assert sql(role, "select not (rolsuper or rolcreaterole or rolcreatedb or rolreplication or rolbypassrls) "
                             "from pg_roles where rolname=current_user") == "t"
            for other in set(DBS.values()) - {db}:
                assert sql(role, f"select has_database_privilege(current_user,'{other}','connect')") == "f"
                denied = command("docker", "exec", "rollout-db", "psql", "-U", role, "-d", other, "-c", "select 1", check=False)
                assert denied.returncode and "permission denied for database" in denied.stderr
        self.passed("three processes and six cross-database denials")
        fixture_sql = Path("backend/external-concert-catalog/src/test/resources/catalog-fixture.sql").read_text()
        for role in (SOURCE, "catalog_writer"):
            sql(role, fixture_sql)
        self.catalog()
        self.passed("legacy image four offset and metadata cases")
        a, b = self.user("First"), self.user("Second")
        one, two = a["accessToken"], b["accessToken"]
        self.score(one, "basic", 1000)
        self.score(two, "basic", 1200)
        self.score(one, "melon", 900)
        self.score(two, "melon", 900)
        # Set tied legacy records on either side of the runner's UTC week boundary.
        sql(SOURCE, "update practice_best set updated_at=date_trunc('week',current_timestamp at time zone 'UTC') "
                    "+ case when user_id=(select min(user_id) from practice_best where site_id='melon') "
                    "then interval '0 second' else interval '-1 second' end where site_id='melon';")
        self.passed("legacy writer seed and two core logins")
        docker("stop", CORE, GAME)
        copy_frozen(SOURCE, TARGET)
        for role in (SOURCE, TARGET):
            for table in TABLES:
                owners = sql(role, f"select pg_get_userbyid(relowner) from pg_class where oid in "
                                   f"('{table}'::regclass,pg_get_serial_sequence('{table}','id')::regclass)")
                assert owners.splitlines() == [role, role]
        maxima = [int(sql(SOURCE, f"select max(id) from {t}")) for t in TABLES]
        allow_writes(SOURCE, False)
        docker("start", CORE, GAME)
        self.f.edge(True)
        until(lambda: self.f.request("GET", RECORDS, token=one)[0] == 200)
        self.passed("frozen restore, bidirectional equality and table/sequence ownership")
        self.catalog()
        self.passed("catalog image four offset and metadata cases")
        for path, method in (("/api/external-concerts", "GET"), (RESULTS, "POST")):
            status, _, headers = self.f.request("OPTIONS", path, headers={"Origin": "http://localhost:5173",
                "Access-Control-Request-Method": method, "Access-Control-Request-Headers": "Authorization"})
            assert status == 200 and headers["access-control-allow-origin"] == "http://localhost:5173"
            assert headers["access-control-allow-credentials"] == "true"
        for path in ("/internal/practice", "/internal/practice/identity", "/internal/practice/names",
                     "/internal/practice/challenge-grants"):
            for method in ("POST", "OPTIONS"):
                status, _, headers = self.f.request(method, path, headers={"Origin": "http://localhost:5173",
                    "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Authorization"})
                assert status == 404 and "access-control-allow-origin" not in headers
        self.passed("private edge denial including credentialed preflight")
        for tok, ms in ((one, 101), (two, 202)):
            self.score(tok, "nol", ms)
        self.score(one, "interpark", 303)
        until(lambda: sql(TARGET, "SELECT count(*) FROM challenge_grant_outbox WHERE completed_at IS NOT NULL") == "3")
        assert sql(TARGET, "SELECT count(*),sum(amount) FROM challenge_grant_outbox") == "3|60"
        assert sql(SOURCE, "SELECT count(*),sum(amount) FROM challenge_grant_receipt") == "3|60"
        self.passed("three accepted game results settled once before freezing the writer")
        for tok, ms, basic in ((one, 101, 1000), (two, 202, 1200)):
            records = self.http("GET", RECORDS, 200, token=tok)
            expected = {"nol": ms, "basic": basic, "melon": 900}
            if tok == one:
                expected["interpark"] = 303
            assert records == {"challenge:" + site + ":all": {"round": 2, "totalMs": value}
                               for site, value in expected.items()}
        for t, old in zip(TABLES, maxima):
            assert int(sql(TARGET, f"select min(id) from {t} where site_id='nol'")) > old
        self.passed("TLS identity, distinct owner writes and reads, both new sequence IDs")
        def names(site, period):
            data = self.http("GET", RANK + site + "&period=" + period, 200)
            return [(r["nickname"], r["rank"], r["totalMs"]) for r in data["items"]]
        assert names("nol", "ALL") == [("First", 1, 101), ("Second", 2, 202)]
        assert names("melon", "ALL") == [("First", 1, 900), ("Second", 2, 900)]
        assert names("melon", "WEEKLY") == [("First", 1, 900)]
        self.passed("populated ranking, tie order and restored weekly boundary")
        self.http("POST", "/api/auth/logout", 200, token=one, data={"refreshToken": a["refreshToken"]})
        self.http("GET", RECORDS, 401, token=one)
        self.score(one, "nol", 1, 401)
        self.passed("same-token logout revocation on both protected routes")
        docker("stop", CAT)
        self.http("GET", "/api/external-concerts", 502)
        self.http("GET", RECORDS, 200, token=two)
        assert self.http("GET", "/api/bookings/me", 200, token=two) == []
        seat = sql(SOURCE, "select s.concert_id,s.id from seats s join concerts c on c.id=s.concert_id "
                           "where s.status='AVAILABLE' and c.status='AVAILABLE' order by s.id limit 1")
        concert_id, seat_id = map(int, seat.split("|"))
        booking = self.http("POST", "/api/bookings", 201, token=two, data={"concertId": concert_id, "seatId": seat_id})
        assert booking["status"] == "CONFIRMED" and booking["userId"] == b["user"]["id"]
        self.http("DELETE", "/api/bookings/" + str(booking["id"]), 204, token=two)
        entry = self.http("POST", "/api/queue/enter", 201, token=two,
                          data={"concertId": concert_id, "clientId": "offline-browser"})
        assert entry["owner"] and entry["ownerClientId"] == "offline-browser"
        snapshot = self.http("GET", "/api/queue/status/" + entry["uuid"] + "/snapshot", 200, token=two)
        assert snapshot["uuid"] == entry["uuid"] and snapshot["status"] in ("WAITING", "READY")
        self.http("POST", "/api/queue/exit", 204, token=two, data={"uuid": entry["uuid"]})
        self.http("GET", "/api/practice/ranking-extra", 401)
        self.http("GET", "/api/external-concerts-extra", 401)
        docker("start", CAT)
        until(lambda: self.f.request("GET", "/api/external-concerts")[0] == 200)
        self.passed("catalog outage preserves game, booking, queue and unrelated routing")
        before = rows(TARGET, "practice_result")
        docker("stop", CORE)
        self.score(two, "nol", 1, 503)
        self.http("GET", RANK + "nol", 503)
        self.http("GET", "/api/external-concerts", 200)
        assert before == rows(TARGET, "practice_result")
        self.passed("unreachable core fails closed while catalog serves")
        docker("stop", GAME)
        allow_writes(SOURCE, True)
        copy_frozen(TARGET, SOURCE)
        allow_writes(TARGET, False)
        docker("start", CORE)
        self.f.edge(False)
        records = self.http("GET", RECORDS, 200, token=two)
        assert records["challenge:nol:all"]["totalMs"] == 202
        self.score(two, "yes24", 404)
        assert len(rows(SOURCE, "practice_result")) == len(rows(TARGET, "practice_result")) + 1
        self.passed("reconcile accepted rows, switch writer back and resume core writes")
        print("Completed scenario groups:", self.count)


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ARCH") != "X64":
        raise SystemExit("GitHub-hosted amd64 fixture required")
    with tempfile.TemporaryDirectory() as directory:
        fixture = Fixture(directory)
        try:
            fixture.setup()
            Rehearsal(fixture).run()
        finally:
            fixture.close()
