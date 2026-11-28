import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[3]
DASHBOARDS = "observability/grafana/dashboards"
AWS_DASHBOARDS = {
    "application-sli.json": "virtual-room-application-sli",
    "booking-queue.json": "virtual-room-booking-queue",
    "practice.json": "virtual-room-practice",
    "external-concerts.json": "virtual-room-external-concerts",
}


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
            {"hikaricp_connections_active", "hikaricp_connections_max", "hikaricp_connections_pending"},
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
            {f"/var/lib/grafana/dashboards/{filename}" for filename in AWS_DASHBOARDS},
            {volume.split(":")[1] for volume in grafana["volumes"] if ":/var/lib/grafana/dashboards" in volume},
        )

    def test_obs_06_07_overview_includes_new_api_groups(self):
        dashboard = self.read_json(f"{DASHBOARDS}/application-sli.json")
        expressions = [target["expr"] for panel in dashboard["panels"] for target in panel.get("targets", [])]
        for signal in ("/api/auth/", "/api/users/me", "/api/concerts", 'status="429"', 'up{job="backend"}'):
            with self.subTest(signal=signal):
                self.assertTrue(any(signal in expression for expression in expressions))
        self.assertEqual(
            {f"/d/{uid}" for uid in AWS_DASHBOARDS.values() if uid != dashboard["uid"]},
            {link["url"] for link in dashboard["links"]},
        )

    def test_obs_08_09_10_feature_dashboards_query_current_metrics(self):
        expected_signals = {
            "booking-queue.json": ("queue_entry_contention_total", "queue_token_issued_total", "queue_admission_total",
                                   "queue_session_expired_total", "booking_error_total", "booking_cancel_total"),
            "practice.json": ("/api/practice/results", "/api/practice/records/me", "/api/practice/ranking"),
            "external-concerts.json": ("/api/external-concerts", "http_server_requests_seconds_count",
                                       "http_server_requests_seconds_bucket"),
        }
        for filename, signals in expected_signals.items():
            with self.subTest(filename=filename):
                dashboard = self.read_json(f"{DASHBOARDS}/{filename}")
                self.assertEqual(AWS_DASHBOARDS[filename], dashboard["uid"])
                self.assertEqual("/d/virtual-room-application-sli", dashboard["links"][0]["url"])
                panels = [panel for panel in dashboard["panels"] if "targets" in panel]
                self.assertTrue(panels)
                queries = [query for panel in panels for query in panel["targets"]]
                for query in queries:
                    self.assertIn('job="backend"', query["expr"])
                    self.assertNotIn("vector(", query["expr"])
                for signal in signals:
                    self.assertTrue(any(signal in query["expr"] for query in queries), signal)

    def test_obs_13_overview_summary_types_and_boundaries(self):
        dashboard = self.read_json(f"{DASHBOARDS}/application-sli.json")
        panels = {panel["title"]: panel for panel in dashboard["panels"]}
        summary = {
            "백엔드 수집 상태 요약": ("stat", "up"),
            "API 2xx 응답률": ("gauge", 'status=~"2.."'),
            "API p95 요약": ("stat", 'uri!="/api/queue/status/{uuid}"'),
            "DB 연결 풀 사용률": ("gauge", "hikaricp_connections_max"),
            "예매 처리 결과": ("piechart", "booking_success_total"),
            "현재 대기열": ("stat", "queue_waiting_users"),
        }
        for title, (visualization, signal) in summary.items():
            with self.subTest(title=title):
                panel = panels[title]
                self.assertEqual(visualization, panel["type"])
                self.assertLess(panel["gridPos"]["y"], 12)
                self.assertTrue(any(signal in target["expr"] for target in panel["targets"]))
                self.assertTrue(all(target["instant"] for target in panel["targets"]))
        ratio = panels["API 2xx 응답률"]["targets"][0]["expr"]
        self.assertIn("$__range", ratio)
        self.assertIn("> 0", ratio)
        donut = panels["예매 처리 결과"]
        self.assertEqual("donut", donut["options"]["pieType"])
        self.assertEqual(
            {"booking_success_total", "booking_conflict_total", "booking_error_total"},
            {target["expr"].split("(")[1].split("{")[0] for target in donut["targets"]},
        )

    def test_obs_14_public_probe_is_opt_in(self):
        overlay = self.read_json("observability/aws/compose.public-probes.json")
        exporter = overlay["services"]["blackbox"]
        self.assertNotIn("ports", exporter)
        self.assertEqual({"default", "public_probe_egress"}, set(exporter["networks"]))
        self.assertNotIn("networks", overlay["services"]["prometheus"])
        self.assertIn(
            "./public-probes.yml:/etc/prometheus/scrape.d/public-probes.yml:ro",
            overlay["services"]["prometheus"]["volumes"],
        )
        config = (ROOT / "observability/aws/public-probes.yml").read_text(encoding="utf-8")
        host = self.read_json("deploy/aws-demo/site.json")["hostname"]
        self.assertIn(f"https://{host}/", config)
        self.assertIn(f"https://{host}/api/concerts?size=1", config)
        self.assertIn("scrape_interval: 60s", config)

    def test_obs_15_16_overview_operating_signals(self):
        dashboard = self.read_json(f"{DASHBOARDS}/application-sli.json")
        panels = {panel["title"]: panel for panel in dashboard["panels"]}
        required = {
            "공개 서비스 접속 상태": ("probe_success",),
            "API 요청 표본": ("http_server_requests_seconds_count", "$__range"),
            "예매 제출·결과 건수": ('uri="/api/bookings"', 'status=~"2.."', 'status=~"5.."'),
            "예매 API 시스템 실패율": ('status=~"5.."', "> 0"),
            "최근 5분 대기열 입장": ("queue_admit_total", "[5m]"),
            "HikariCP connection pool": ("hikaricp_connections_pending",),
        }
        for title, signals in required.items():
            with self.subTest(title=title):
                expressions = " ".join(target["expr"] for target in panels[title]["targets"])
                for signal in signals:
                    self.assertIn(signal, expressions)

    def test_obs_05_resource_limits(self):
        services = self.read_json("observability/aws/compose.json")["services"]
        for name, cpus, memory in [("prometheus", 0.30, "256m"), ("grafana", 0.20, "192m")]:
            with self.subTest(name=name):
                self.assertEqual(cpus, services[name]["cpus"])
                self.assertEqual(memory, services[name]["mem_limit"])
        self.assertIn("--storage.tsdb.retention.time=24h", services["prometheus"]["command"])
        self.assertIn("--storage.tsdb.retention.size=256MB", services["prometheus"]["command"])
