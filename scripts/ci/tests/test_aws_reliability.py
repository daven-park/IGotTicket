import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[3]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts/aws/observability" / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReliabilityTests(unittest.TestCase):
    def test_obs_22_seat_check_setting_is_explicit_and_aws_only(self):
        app = (ROOT / "backend/src/main/resources/application.yml").read_text(encoding="utf-8")
        self.assertIn("enabled: ${TICKETING_MONITORING_SEAT_CONSISTENCY_ENABLED:false}", app)
        deploy = (ROOT / "scripts/aws/deploy-ec2-release.py").read_text(encoding="utf-8")
        self.assertIn("'TICKETING_MONITORING_SEAT_CONSISTENCY_ENABLED': 'true'", deploy)

    def test_obs_20_sns_delivers_firing_and_recovery(self):
        release = load("release.py")
        arn = "arn:aws:sns:ap-northeast-2:762108242355:ticketing-observability-alerts"
        configured = release.alertmanager_config(arn)
        integration = configured["receivers"][0]["sns_configs"][0]
        self.assertEqual(arn, integration["topic_arn"])
        self.assertTrue(integration["send_resolved"])
        self.assertEqual({"region": "ap-northeast-2"}, integration["sigv4"])
        self.assertNotIn("sns_configs", release.alertmanager_config(None)["receivers"][0])
        with self.assertRaises(ValueError):
            release.alertmanager_config(arn.replace("ap-northeast-2", "us-west-1"))
        services = json.loads((ROOT / "observability/aws/compose.live.json").read_text())["services"]
        self.assertNotIn("ports", services["alertmanager"])

    def test_obs_20_only_alertmanager_bridge_can_reach_instance_metadata(self):
        compose = json.loads((ROOT / "observability/aws/compose.live.json").read_text())
        egress = compose["networks"]["notification_egress"]
        self.assertEqual("br-ticket-am", egress["driver_opts"]["com.docker.network.bridge.name"])
        self.assertEqual("172.29.211.2", compose["services"]["alertmanager"]["networks"]
                         ["notification_egress"]["ipv4_address"])
        guard = (ROOT / "observability/aws/alertmanager-imds.sh").read_text()
        self.assertIn("-i br-ticket-am -s 172.29.211.2/32 -d 169.254.169.254/32", guard)
        self.assertIn("-d 169.254.169.254/32 -j DROP", guard)
        unit = (ROOT / "observability/aws/alertmanager-imds.service").read_text()
        self.assertIn("Before=docker.service", unit)

    def test_obs_23_reports_unhealthy_services_and_root_disk(self):
        watchdog = load("cloudwatch-health.py")
        disk = SimpleNamespace(total=100, used=86)
        for ready, expected in ((True, 1), (False, 0)):
            with self.subTest(ready=ready):
                self.assertEqual({"StackReady": expected, "RootDiskUsedPercent": 86.0},
                                 watchdog.health_snapshot(ready, disk))

    def test_obs_23_gaps_alarm_and_recovery_use_same_topic(self):
        watchdog = load("cloudwatch-health.py")
        arn = "arn:aws:sns:ap-northeast-2:762108242355:ticketing-observability-alerts"
        alarms = {a["MetricName"]: a for a in watchdog.alarms("i-0123456789abcdef0", arn)}
        self.assertEqual({"StatusCheckFailed", "StackReady", "RootDiskUsedPercent"}, set(alarms))
        self.assertEqual("breaching", alarms["StackReady"]["TreatMissingData"])
        self.assertEqual(85, alarms["RootDiskUsedPercent"]["Threshold"])
        for alarm in alarms.values():
            self.assertEqual([arn], alarm["AlarmActions"])
            self.assertEqual([arn], alarm["OKActions"])
