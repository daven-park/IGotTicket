"""Test the opt-in before starting the costly integrated fixture."""
import runpy
import unittest

render = runpy.run_path("scripts/aws/demo/edge-config.py")["configuration"]


class EdgeContract(unittest.TestCase):
    def test_ROLL_02_split_is_opt_in(self):
        args = ("offline.test", "caddy@sha256:" + "a" * 64)
        default = render(*args)["caddyfile"]
        self.assertNotIn("practice-game:8080", default)
        self.assertIn("reverse_proxy ticketing-backend:8080", default)
        split = render(*args, split_services=True)["caddyfile"]
        self.assertIn("@catalog path /api/external-concerts\n", split)
        self.assertIn("@game path /api/practice/results /api/practice/records/me /api/practice/ranking\n", split)
        self.assertIn("/internal/practice /internal/practice/*", split)
        self.assertIn("https://ticketing-backend:8080", split)


class FrozenCopyContract(unittest.TestCase):
    def test_copy_does_not_truncate_referenced_results(self):
        from unittest.mock import patch

        from rehearse import SOURCE, TARGET, copy_frozen

        def fixture_sql(role, query):
            if query.startswith("COPY"):
                return "7\tfixture"
            if query.startswith("select max"):
                return "7"
            return ""

        with patch("rehearse.sql", side_effect=fixture_sql) as sql, patch("rehearse.compare"):
            copy_frozen(SOURCE, TARGET)

        role, migration = sql.call_args.args
        self.assertEqual(role, TARGET)
        self.assertIn("DELETE FROM practice_result;", migration)
        self.assertNotIn("TRUNCATE", migration)
        self.assertIn("ALTER SEQUENCE practice_result_id_seq RESTART WITH 8;", migration)
        self.assertTrue(migration.startswith("BEGIN;\n"))
        self.assertTrue(migration.endswith("\nCOMMIT;"))
