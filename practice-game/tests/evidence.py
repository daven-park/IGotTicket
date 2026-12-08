"""Publish aggregate counts and Java test identifiers only."""
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

root = Path(sys.argv[1])
totals = dict.fromkeys(("tests", "failures", "errors", "skipped"), 0)
suites = []
failed = []
for report in (root / "build/test-results/test").glob("TEST-*.xml"):
    suite = ET.parse(report).getroot()
    cases = suite.findall("testcase")
    suites.append(dict(name=suite.get("name"), reported={k:int(suite.get(k,0)) for k in totals},
                       observed=dict(tests=len(cases), failures=len(suite.findall("testcase/failure")),
                                     errors=len(suite.findall("testcase/error")), skipped=len(suite.findall("testcase/skipped")))))
    for field in totals:
        totals[field] += int(suite.get(field, 0))
    for case in suite.findall("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            failed.append(re.sub(r"[^A-Za-z0-9_.].*$", "", case.get("name", "")))

lines = [0, 0]
branches = [0, 0]
unmeasured = []
report = root / "build/reports/jacoco/test/jacocoTestReport.xml"
if report.exists():
    tree = ET.parse(report)
    sources = {package.get("name") + "/" + source.get("name"): source
               for package in tree.findall("package") for source in package.findall("sourcefile")}
    base = "83d63a48aad7bf07a37230cc9cc55e379af0fa98"
    prefix = str(root / "src/main/java") + "/"
    paths = subprocess.check_output(["git", "diff", "--name-only", base, "HEAD", "--", prefix], text=True)
    for path in paths.splitlines():
        if not path.endswith(".java") or not Path(path).exists():
            continue
        diff = subprocess.check_output(["git", "diff", "-U0", base, "HEAD", "--", path], text=True)
        changed = set()
        for first, count in re.findall(r"^@@ -[\d,]+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
            changed.update(range(int(first), int(first) + int(count or 1)))
        source = sources.get(path.removeprefix(prefix))
        if source is None:
            unmeasured.append(path)
            continue
        for line in source.findall("line"):
            if int(line.get("nr")) in changed:
                lines[0] += int(int(line.get("ci")) > 0)
                lines[1] += 1
                branches[0] += int(line.get("cb"))
                branches[1] += int(line.get("cb")) + int(line.get("mb"))
passed = report.exists() and not unmeasured and all(t == 0 or c / t >= .95 for c, t in (lines, branches))
result = dict(junit=totals, failed=failed, changedLines=lines, changedBranches=branches,
              coverageAvailable=report.exists(), missingSources=unmeasured, coveragePassed=passed)
(root / "evidence.json").write_text(json.dumps(result))
print(json.dumps(result))
compiled = root / "build/classes/java/main"
inventory = dict(commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
                 tree=subprocess.check_output(["git","rev-parse","HEAD:"+str(root)],text=True).strip(),
                 classes=sorted(p.relative_to(compiled).as_posix() for p in compiled.rglob("*.class")),
                 suites=suites)
(root / "inventory.json").write_text(json.dumps(inventory))
sys.exit(0 if passed else 1)
