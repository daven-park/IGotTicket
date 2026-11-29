"""Publish independent host health metrics and configure scoped CloudWatch alarms."""
import argparse
import json
import re
import shutil
import subprocess
from urllib.request import urlopen

NAMESPACE = "Ticketing/Observability"
REGION = "ap-northeast-2"


def health_snapshot(ready, disk):
    return {"StackReady": int(ready), "RootDiskUsedPercent": round(100 * disk.used / disk.total, 2)}


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, check=True, timeout=8, text=True)


def stack_is_ready():
    try:
        with urlopen("http://127.0.0.1:3000/api/health", timeout=4) as response:
            if json.load(response).get("database") != "ok":
                return False
        for service, port in (("prometheus", 9090), ("alertmanager", 9093)):
            container = docker("ps", "-q", "--filter", "label=com.docker.compose.project=ticketing-observability",
                               "--filter", f"label=com.docker.compose.service={service}").stdout.strip()
            if not re.fullmatch("[0-9a-f]{12,64}", container):
                return False
            docker("exec", container, "wget", "-T", "3", "-qO", "/dev/null", f"http://127.0.0.1:{port}/-/ready")
        return True
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def dimensions(instance):
    if not re.fullmatch(r"i-[a-f0-9]{17}", instance):
        raise ValueError("invalid EC2 instance ID")
    return [{"Name": "InstanceId", "Value": instance}]


def alarms(instance, topic):
    if not re.fullmatch(
        r"arn:aws:sns:ap-northeast-2:762108242355:ticketing-observability-(alerts|verify-[a-z0-9]+)", topic
    ):
        raise ValueError("unreviewed notification topic")
    conditions = (
        ("EC2Status", "AWS/EC2", "StatusCheckFailed", "GreaterThanOrEqualToThreshold", 1, "missing"),
        ("Stack", NAMESPACE, "StackReady", "LessThanThreshold", 1, "breaching"),
        ("Disk", NAMESPACE, "RootDiskUsedPercent", "GreaterThanThreshold", 85, "notBreaching"),
    )
    return [{
        "AlarmName": f"ticketing-observability-{instance}-{suffix}", "Namespace": namespace,
        "MetricName": metric, "Dimensions": dimensions(instance), "Period": 60,
        "Statistic": "Maximum" if suffix != "Stack" else "Minimum",
        "EvaluationPeriods": 3, "DatapointsToAlarm": 2,
        "ComparisonOperator": operator, "Threshold": threshold, "TreatMissingData": gaps,
        "AlarmActions": [topic], "OKActions": [topic],
    } for suffix, namespace, metric, operator, threshold, gaps in conditions]


def aws(operation, *args, profile=None):
    command = ["aws", "--region", REGION, "--no-cli-pager"]
    if profile:
        command.extend(["--profile", profile])
    subprocess.run([*command, "cloudwatch", operation, *args], check=True, capture_output=True, timeout=25)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instance", required=True)
    parser.add_argument("--alarm-topic", help="Install the three alarm declarations from the operator account")
    parser.add_argument("--profile")
    args = parser.parse_args()
    try:
        if args.alarm_topic:
            for alarm in alarms(args.instance, args.alarm_topic):
                aws("put-metric-alarm", "--cli-input-json", json.dumps(alarm), profile=args.profile)
        else:
            labels = dimensions(args.instance)
            metrics = [
                {"MetricName": key, "Value": val, "Dimensions": labels}
                for key, val in health_snapshot(stack_is_ready(), shutil.disk_usage("/")).items()
            ]
            aws("put-metric-data", "--namespace", NAMESPACE, "--metric-data", json.dumps(metrics))
    except (OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("OBSERVABILITY_HEALTH_COMMAND_FAILED") from None


if __name__ == "__main__":
    main()
