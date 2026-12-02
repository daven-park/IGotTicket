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
