#!/usr/bin/env python3
"""Print numeric JaCoCo totals by domain without copying test output or exception messages."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET


def counters(element):
    values = {"LINE": [0, 0], "BRANCH": [0, 0]}
    for item in element.findall("counter"):
        kind = item.get("type")
        if kind in values:
            values[kind] = [int(item.get("covered")), int(item.get("missed"))]
            if min(values[kind]) < 0:
                raise ValueError("negative_counter")
    return values


def percentage(value):
    covered, missed = value
    total = covered + missed
    return f"{covered}/{total} ({100 * covered / total:.1f}%)" if total else "N/A (0/0)"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    if args.report.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("report_too_large")
    root = ET.parse(args.report).getroot()
    if root.tag != "report":
        raise ValueError("not_jacoco_report")
    domains = ("auth", "user", "concert", "booking", "queue", "inquiry", "global")
    values = {name: {"LINE": [0, 0], "BRANCH": [0, 0]} for name in domains}
    present = set()
    prefix = "com/ticketing/backend/"
    for package in root.findall("package"):
        name = package.get("name", "")
        for domain in domains:
            target = prefix + ("global" if domain == "global" else "domain/" + domain)
            if name == target or name.startswith(target + "/"):
                present.add(domain)
                for kind, counts in counters(package).items():
                    values[domain][kind] = [a + b for a, b in zip(values[domain][kind], counts)]
                break
    print("| Domain | Lines covered/total | Branches covered/total |")
    print("| --- | ---: | ---: |")
    for domain in domains:
        if domain in present:
            print(f"| {domain} | {percentage(values[domain]['LINE'])} | {percentage(values[domain]['BRANCH'])} |")
    total = counters(root)
    if sum(total["LINE"]) == 0:
        raise ValueError("empty_line_denominator")
    print(f"| ALL production classes | {percentage(total['LINE'])} | {percentage(total['BRANCH'])} |")


if __name__ == "__main__":
    main()
