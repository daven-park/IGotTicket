"""Black-box package and HTTP contracts. Run only on the private synthetic runner."""
import http.client
import json
import os
import unittest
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
        self.assertEqual(migrations, {p.name: p.read_bytes() for p in expected.glob("V[56]__practice*.sql")})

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
        for caller in ("first", "deleted"):
            status, result = self.request("POST", "results", caller, self.score())
            self.assertEqual(status, 201)
            self.assertTrue(result["data"]["bestUpdated"])
        status, result = self.request("GET", "records/me", "first")
        self.assertEqual(status, 200)
        self.assertIn("challenge:basic:all", result["data"])
        status, result = self.request("GET", "ranking?mode=challenge&siteId=basic")
        self.assertEqual(status, 200)
        self.assertEqual([item["nickname"] for item in result["data"]["items"]],
                         ["Synthetic player", "탈퇴한 사용자"])
        self.assertEqual([item["rank"] for item in result["data"]["items"]], [1, 2])
