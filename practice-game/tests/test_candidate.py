"""Black-box package and HTTP contracts. Run only on the private synthetic runner."""
import http.client
import json
import os
import time
from contextlib import contextmanager
import unittest
import uuid
import zipfile
from pathlib import Path


class StandaloneContract(unittest.TestCase):
    def test_package(self):
        jar = Path("practice-game/build/libs/practice-game.jar")
        self.assertTrue(jar.is_file(), "GAME-01 standalone boot jar missing")
        with zipfile.ZipFile(jar) as archive:
            names = archive.namelist()
        self.assertIn("BOOT-INF/classes/com/ticketing/game/GameApplication.class", names)
        for forbidden in ("/domain/auth/", "/domain/booking/", "/domain/queue/", "/domain/user/",
                          "/domain/concert/", "/domain/aggregator/", "/lib/lettuce-", "/lib/jjwt-"):
            self.assertFalse(any(forbidden in name for name in names), forbidden)

    def test_migrations(self):
        jar = Path("practice-game/build/libs/practice-game.jar")
        self.assertTrue(jar.is_file(), "GAME-02 standalone migrations missing")
        with zipfile.ZipFile(jar) as archive:
            migrations = {Path(n).name: archive.read(n) for n in archive.namelist()
                          if n.startswith("BOOT-INF/classes/db/migration/") and n.endswith(".sql")}
        expected = Path("backend/src/main/resources/db/migration")
        expected_files = list(expected.glob("V[56]__practice*.sql"))
        expected_files.append(Path("practice-game/src/main/resources/db/migration/V7__challenge_grant_outbox.sql"))
        self.assertEqual(migrations, {p.name: p.read_bytes() for p in expected_files})

    def request(self, method, path, token=None, data=None):
        conn = http.client.HTTPConnection("localhost", 18080, timeout=5)
        headers = {"Content-Type": "application/json", "X-User-Id": "999"}
        if token:
            headers["Authorization"] = "Bearer " + token
        conn.request(method, "/api/practice/" + path, json.dumps(data) if data else None, headers)
        response = conn.getresponse()
        payload = json.load(response)
        conn.close()
        return response.status, payload

    def test_protected_routes(self):
        for token in (None, "invalid", "revoked"):
            for method, path in (("GET", "records/me"), ("POST", "results")):
                status, body = self.request(method, path, token, self.score())
                self.assertEqual(status, 401)
                self.assertIs(body["success"], False)

    def score(self):
        return {"mode": "challenge", "siteId": "basic", "venueId": None,
                "reachedRound": 2, "totalMs": 1234}

    def test_public_ranking_and_records(self):
        # Check the weekly query before inserting scores. A KST Monday rollover
        # cannot change an empty board. Fixed-clock JUnit cases check inclusion.
        path = "ranking?mode=challenge&siteId=basic"
        status, weekly = self.request("GET", path + "&period=WEEK_KST", "first")
        self.assertEqual(status, 200)
        self.assertEqual(weekly["data"]["period"], "WEEK_KST")
        self.assertEqual(weekly["data"]["items"], [])
        self.assertIsNone(weekly["data"]["me"])

        for caller in ("first", "deleted"):
            status, result = self.request("POST", "results", caller, self.score())
            self.assertEqual(status, 201)
            self.assertTrue(result["data"]["bestUpdated"])
            self.assertEqual(self.wait_for_grant(result["data"]["id"], caller), 20)
        status, result = self.request("GET", "records/me", "first")
        self.assertEqual(status, 200)
        self.assertIn("challenge:basic:all", result["data"])
        status, result = self.request("GET", "ranking?mode=challenge&siteId=basic")
        self.assertEqual(status, 200)
        self.assertEqual([item["nickname"] for item in result["data"]["items"]],
                         ["Synthetic player", "탈퇴한 사용자"])
        self.assertEqual([item["rank"] for item in result["data"]["items"]], [1, 2])

        # UIR-MK-21: compare identities on a board that never resets.
        status, guest = self.request("GET", path)
        self.assertEqual(status, 200)
        self.assertEqual(guest["data"]["period"], "ALL")
        self.assertEqual(guest["data"]["items"], result["data"]["items"])
        self.assertIsNone(guest["data"]["me"])

        status, member = self.request("GET", path, "first")
        self.assertEqual(status, 200)
        self.assertEqual(member["data"]["items"], guest["data"]["items"])
        self.assertEqual(member["data"]["me"], guest["data"]["items"][0])

        status, rejected = self.request("GET", path, "revoked")
        self.assertEqual(status, 200)
        self.assertEqual(rejected["data"]["items"], guest["data"]["items"])
        self.assertIsNone(rejected["data"]["me"])

    def test_gctx_keeps_committed_result_during_grant_failure(self):
        score = dict(self.score(), siteId="melon")
        with self.peer_reply(503, None, operation="/internal/practice/challenge-grants"):
            code, body = self.request("POST", "results", "first", score)
            self.assertEqual(code, 201)
            self.assertEqual(body["data"]["pointsStatus"], "PENDING")
            code, records = self.request("GET", "records/me", "first")
            self.assertEqual(code, 200)
            self.assertIn("challenge:melon:all", records["data"])
        self.assertEqual(self.wait_for_grant(body["data"]["id"], "first"), 20)

    def test_challenge_submission_id_reaches_core_over_http(self):
        score = dict(self.score(), siteId="yes24", submissionId="a45c2a3f-e338-4708-afa7-75e695b294fc")
        status, result = self.request("POST", "results", "first", score)
        self.assertEqual(status, 201)
        self.assertEqual(self.wait_for_grant(result["data"]["id"], "first"), 20)

    @contextmanager
    def peer_reply(self, status, value, operation=None):
        control = Path(os.environ["FIXTURE_CONTROL"])
        attempt = control.with_suffix(".attempted")
        attempt.unlink(missing_ok=True)
        control.write_text("timeout" if status is None else json.dumps([status, value, operation]))
        try:
            yield
        finally:
            control.unlink()
            attempt.unlink(missing_ok=True)

    def test_gctx_replays_submission_and_exposes_only_owners_status(self):
        score = dict(self.score(), siteId="interpark", submissionId=str(uuid.uuid4()))
        with self.peer_reply(503, None, operation="/internal/practice/challenge-grants"):
            status, first = self.request("POST", "results", "first", score)
            self.assertEqual(status, 201)
            self.assertEqual(first["data"]["pointsStatus"], "PENDING")
            self.assertNotIn("pointsGranted", first["data"])
            result_id = first["data"]["id"]
            status, repeated = self.request("POST", "results", "first", score)
            self.assertEqual((status, repeated["data"]), (201, first["data"]))
            for change in ({"totalMs": 9}, {"siteId": "nol"}, {"reachedRound": 3}):
                status, _ = self.request("POST", "results", "first", dict(score, **change))
                self.assertEqual(status, 409)
            self.assertEqual(self.request("GET", f"results?resultId={result_id}", "deleted")[0], 404)
            status, status_body = self.request("GET", f"results?resultId={result_id}", "first")
            self.assertEqual((status, status_body["data"]), (200, {"pointsStatus": "PENDING"}))
        self.assertEqual(self.wait_for_grant(result_id, "first"), 20)

    def test_gctx_invalid_core_response_is_retried(self):
        for value in (-1, "20", 2**65):
            with self.subTest(value=value), self.peer_reply(
                    200, {"pointsGranted": value}, operation="/internal/practice/challenge-grants"):
                code, result = self.request("POST", "results", "deleted", dict(self.score(), siteId="melon"))
                self.assertEqual(code, 201)
                self.assertEqual(result["data"]["pointsStatus"], "PENDING")
                self.wait_for_grant_attempt()
                result_id = result["data"]["id"]
                self.assertEqual(self.request("GET", f"results?resultId={result_id}", "deleted")[1]["data"]["pointsStatus"],
                                 "PENDING")
            self.assertEqual(self.wait_for_grant(result_id, "deleted"), 20)

    def test_gctx_contract_error_remains_pending(self):
        for status in (400, 409):
            with self.peer_reply(status, None, operation="/internal/practice/challenge-grants"):
                code, result = self.request("POST", "results", "first", dict(self.score(), siteId="interpark"))
                self.assertEqual(code, 201)
                self.wait_for_grant_attempt()
                result_id = result["data"]["id"]
            self.assertEqual(self.request("GET", f"results?resultId={result_id}", "first")[1]["data"]["pointsStatus"],
                             "PENDING")

    def wait_for_grant_attempt(self):
        attempt = Path(os.environ["FIXTURE_CONTROL"]).with_suffix(".attempted")
        deadline = time.monotonic() + 5
        while not attempt.exists() and time.monotonic() < deadline:
            time.sleep(.05)
        self.assertTrue(attempt.exists(), "GCTX-04 fixture was not contacted")

    def wait_for_grant(self, result_id, token):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            status, response = self.request("GET", f"results?resultId={result_id}", token)
            self.assertEqual(status, 200)
            if response["data"]["pointsStatus"] == "SETTLED":
                return response["data"]["pointsGranted"]
            time.sleep(.1)
        self.fail("GCTX-04 grant did not settle")

    def test_untrusted_identity_responses(self):
        for status, value in ((403, None), (302, None), (503, None), (200, "1"), (200, 2**65),
                              (200, 0), (200, "x" * 33000), (None, None)):
            with self.peer_reply(status, value):
                code, body = self.request("GET", "records/me", "first")
                self.assertEqual(code, 503)
                self.assertFalse(body["success"])

    def test_untrusted_names(self):
        # Seed this test's own ranking group.
        score = dict(self.score(), siteId="nol")
        self.assertEqual(self.request("POST", "results", "first", score)[0], 201)
        for valid in (" x ", "x" * 50, "😀" * 25):
            with self.peer_reply(200, {"1": valid}):
                code, body = self.request("GET", "ranking?mode=challenge&siteId=nol")
                self.assertEqual(code, 200)
                self.assertEqual(body["data"]["items"][0]["nickname"], valid)
        for invalid in ("", "  ", "x" * 51, "😀" * 26):
            with self.subTest(length=len(invalid)), self.peer_reply(200, {"1": invalid}):
                self.assertEqual(self.request("GET", "ranking?mode=challenge&siteId=nol")[0], 503)
        for status, value in ((401, None), (200, []), (200, {"unknown": "name"}),
                              (200, {"99": "unknown"}), (200, {"1": 6}), (200, {"1": "x"*101})):
            with self.peer_reply(status, value):
                code, body = self.request("GET", "ranking?mode=challenge&siteId=nol")
                self.assertEqual(code, 503)
                self.assertFalse(body["success"])

    def test_validation_envelopes(self):
        status, body = self.request("GET", "ranking?mode=unknown&siteId=basic")
        self.assertEqual(status, 400)
        self.assertFalse(body["success"])
        status, body = self.request("POST", "results", "first", dict(self.score(), totalMs=-1))
        self.assertEqual(status, 400)
        self.assertIn("totalMs", body["message"])

    def test_cross_origin_preflight(self):
        for origin, expected in (("http://localhost:5173", 200), ("https://unlisted.invalid", 403)):
            conn = http.client.HTTPConnection("localhost", 18080, timeout=5)
            conn.request("OPTIONS", "/api/practice/results", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization,Content-Type"})
            response = conn.getresponse()
            self.assertEqual(response.status, expected)
            if expected == 200:
                self.assertEqual(response.getheader("Access-Control-Allow-Origin"), origin)
                self.assertEqual(response.getheader("Access-Control-Allow-Credentials"), "true")
            conn.close()
