"""Exercise the offline catalog checks without starting any release images."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, call

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rollout"))
try:
    from rehearse import Rehearsal
finally:
    sys.path.pop(0)


class CatalogContract(unittest.TestCase):
    def setUp(self):
        self.fixture = Mock()
        self.rehearsal = Rehearsal(self.fixture)
        self.pages = []
        self.requests = []
        for page, size in ((2147483647, 1), (1073741824, 2)):
            for suffix, count in (("", 3), ("&source=yes24", 2)):
                url = f"/api/external-concerts?page={page}&size={size}{suffix}"
                self.requests.append(call("GET", url))
                self.pages.append({
                    "content": [], "page": page, "size": size, "totalElements": count,
                    "totalPages": 1 + (count - 1) // size,
                    "lastSeenBySource": {
                        "MELON_TICKET": "2026-12-01T12:30:45", "YES24": "2026-12-01T12:30:45",
                        "NOL_TICKET": None, "INTERPARK": None,
                    },
                })
        self.fixture.request.side_effect = [(200, {"data": data}, {}) for data in self.pages]

    def test_ROLL_01_catalog_metadata(self):
        self.rehearsal.catalog()
        self.assertEqual(self.fixture.request.call_args_list, self.requests)

    def test_ROLL_01_rejects_incomplete_metadata(self):
        for key in ("lastSeenBySource", "totalPages", "totalElements", "content", "page", "size", "MELON_TICKET"):
            with self.subTest(field=key):
                response = self.pages[-1].copy()
                if key == "MELON_TICKET":
                    response["lastSeenBySource"] = dict(response["lastSeenBySource"], MELON_TICKET=None)
                else:
                    del response[key]
                self.fixture.request.reset_mock()
                self.fixture.request.side_effect = [
                    (200, {"data": data}, {}) for data in [*self.pages[:-1], response]
                ]
                with self.assertRaises(AssertionError):
                    self.rehearsal.catalog()
                self.assertEqual(self.fixture.request.call_args_list, self.requests)
