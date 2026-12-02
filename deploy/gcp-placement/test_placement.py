import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def render(ref, role):
    return subprocess.run([sys.executable, str(HERE / "render.py"), ref, role],
                          capture_output=True, text=True)


class Placement(unittest.TestCase):
    def test_PLACE_01_reject_other_sources(self):
        for ref, role in [("refs/heads/dev", "core"), ("refs/tags/main", "core"),
                          ("refs/heads/main", "../test")]:
            self.assertNotEqual(render(ref, role).returncode, 0)

    def test_PLACE_02_state_and_module_binding(self):
        for env in ("test", "production"):
            root = ROOT / "infra/gcp-placement" / env / "main.tf.json"
            config = json.loads(root.read_text(encoding="utf-8-sig"))
            self.assertEqual(config["terraform"]["backend"]["gcs"]["bucket"],
                             f"igotticket-516502-{env}-tfstate")
            self.assertEqual(config["module"]["placement"]["environment"], env)
            self.assertEqual(config["module"]["placement"]["source"], "../module")

    def test_PLACE_03_role_composition_and_routing(self):
        for branch, env, other in [("develop", "test", "production"), ("main", "production", "test")]:
            for role in ("core", "catalog", "game"):
                result = render("refs/heads/" + branch, role)
                self.assertEqual(result.returncode, 0)
                candidate = json.loads(result.stdout)
                self.assertEqual(candidate["host"], f"vr-{env}-{role}")
                self.assertEqual(candidate["root"], "infra/gcp-placement/" + env)
                self.assertNotIn(f"/{other}/", result.stdout)
                services = candidate["compose"]["services"]
                self.assertEqual(set(services), {role, "edge", "frontend"} if role == "core" else {role})
                self.assertEqual(services[role]["env_file"], [f"/etc/virtual-room/{env}/{role}/runtime.env"])
                self.assertIn(f"/vr-{env}/{role}@sha256:", services[role]["image"])
                if role == "core":
                    edge = candidate["caddyfile"]
                    for peer in ("catalog", "game"):
                        self.assertIn(f"https://{peer}.{env}.vr.internal:8080", edge)
                    self.assertIn("@private path /internal/practice", edge)
                    self.assertNotIn("tls_insecure_skip_verify", edge)


if __name__ == "__main__":
    unittest.main()
