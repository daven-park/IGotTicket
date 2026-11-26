import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[3]


class AwsObservabilityTests(unittest.TestCase):
    def read_json(self, path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    def test_obs_01_minimal_compose(self):
        services = self.read_json("observability/aws/compose.json")["services"]
        self.assertEqual({"prometheus", "grafana"}, set(services))
        for service in services.values():
            self.assertFalse(service.get("privileged", False))
            self.assertNotIn("network_mode", service)
        self.assertEqual(
            ["service_started"],
            [dependency["condition"] for dependency in services["grafana"]["depends_on"].values()],
        )

    def test_obs_02_application_dashboard(self):
        dashboard = self.read_json("observability/grafana/dashboards/application-sli.json")
        panels = {panel["title"]: panel for panel in dashboard["panels"]}
        self.assertIn("http_server_requests_seconds_bucket", panels["HTTP p95 latency"]["targets"][0]["expr"])
        self.assertIn("ticketing:http_5xx_ratio:rate5m", panels["HTTP 5xx rate"]["targets"][0]["expr"])
        pool = panels["HikariCP connection pool"]
        self.assertEqual(
            {"hikaricp_connections_active", "hikaricp_connections_max"},
            {target["expr"] for target in pool["targets"]},
        )

    def test_obs_04_private_defaults(self):
        compose = self.read_json("observability/aws/compose.json")
        self.assertTrue(compose["networks"]["default"]["internal"])
        grafana = compose["services"]["grafana"]
        self.assertEqual({"default", "grafana_access"}, set(grafana["networks"]))
        self.assertEqual(["127.0.0.1:3000:3000"], grafana["ports"])
        self.assertEqual("false", grafana["environment"]["GF_AUTH_ANONYMOUS_ENABLED"])
        self.assertEqual("false", grafana["environment"]["GF_USERS_ALLOW_SIGN_UP"])
        self.assertTrue(grafana["environment"]["GF_SECURITY_ADMIN_PASSWORD"].startswith("${GRAFANA_ADMIN_PASSWORD:?"))
        self.assertNotIn("ports", compose["services"]["prometheus"])
        self.assertNotIn("--web.enable-remote-write-receiver", compose["services"]["prometheus"]["command"])
        self.assertEqual(
            ["/var/lib/grafana/dashboards/application-sli.json"],
            [volume.split(":")[1] for volume in grafana["volumes"] if ":/var/lib/grafana/dashboards" in volume],
        )

    def test_obs_05_resource_limits(self):
        services = self.read_json("observability/aws/compose.json")["services"]
        for name, cpus, memory in [("prometheus", 0.30, "256m"), ("grafana", 0.20, "192m")]:
            with self.subTest(name=name):
                self.assertEqual(cpus, services[name]["cpus"])
                self.assertEqual(memory, services[name]["mem_limit"])
        self.assertIn("--storage.tsdb.retention.time=24h", services["prometheus"]["command"])
        self.assertIn("--storage.tsdb.retention.size=256MB", services["prometheus"]["command"])
