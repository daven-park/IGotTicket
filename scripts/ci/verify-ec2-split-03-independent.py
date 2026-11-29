"""Verify a clean backend run and write only aggregate evidence and fixed reason codes."""

from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET


TEMP = Path(os.environ['RUNNER_TEMP'])
BUILD = Path('backend/build')
PREFIX = 'backend/src/main/java/'
TASKS = {
    ':clean': False,
    ':compileJava': True,
    ':compileTestJava': True,
    ':test': True,
    ':jacocoTestReport': True,
    ':jacocoTestCoverageVerification': True,
    ':check': False,
}
TASK_FAILURE_CODES = {
    task: task.removeprefix(':').upper() + '_TASK_FAILED' for task in TASKS
}
EXPECTED_CASES = 485
# The previous pinned source has 22 and 13 cases in these suites respectively.
OWNER_CASE_BASELINES = {
    'com.ticketing.backend.domain.queue.QueueLifecycleIntegrationTest': (22, 1),
    'com.ticketing.backend.domain.queue.service.QueueReleaseCharacterizationTest': (13, 7),
}
CLOCK_RESOLUTION_MS = 1000


class VerificationFailure(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise VerificationFailure(reason)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL).decode()


def file_ms(path):
    return path.stat().st_mtime_ns // 1_000_000


def in_task_window(timestamp, tasks, task_name):
    task = tasks[task_name]
    return task['start_ms'] - CLOCK_RESOLUTION_MS <= timestamp <= task['finish_ms'] + CLOCK_RESOLUTION_MS


def task_states():
    state_path = TEMP / 'backend-task-states.jsonl'
    require(state_path.is_file(), 'TASK_STATE_FILE_MISSING')
    events = [json.loads(line) for line in state_path.read_text(encoding='utf-8').splitlines()]
    path_counts = Counter(row['path'] for row in events)
    require(set(path_counts).issubset(TASKS) and all(count == 1 for count in path_counts.values()),
            'TASK_STATE_INVENTORY_INVALID')
    tasks = {row['path']: row for row in events}
    start = int((TEMP / 'backend-start-ms').read_text())
    finish = int((TEMP / 'backend-finish-ms').read_text())
    for task, row in tasks.items():
        require(start <= row['start_ms'] <= row['finish_ms'] <= finish, 'TASK_STATE_TIMESTAMP_INVALID')
        require(row['failed'] is False, TASK_FAILURE_CODES[task])
    require(int((TEMP / 'backend-gradle.exit').read_text()) == 0, 'GRADLE_EXIT_NONZERO')
    require(set(tasks) == set(TASKS), 'TASK_STATE_INVENTORY_INCOMPLETE')
    for task, requires_work in TASKS.items():
        row = tasks[task]
        require(row['executed'] is True and row['no_source'] is False, 'TASK_NOT_EXECUTED')
        if requires_work:
            require(row['did_work'] is True and row['skipped'] is False and row['up_to_date'] is False
                    and row['skip_kind'] == 'NONE', 'TASK_NOT_FRESH_' + task.removeprefix(':').upper())
        else:
            require((row['skipped'] is False and row['up_to_date'] is False and row['skip_kind'] == 'NONE')
                    or (row['skipped'] is True and row['up_to_date'] is True and row['skip_kind'] == 'UP_TO_DATE'),
                    'LIFECYCLE_TASK_SKIPPED')
    require(tasks[':clean']['finish_ms'] <= tasks[':compileJava']['start_ms']
            <= tasks[':test']['start_ms'] <= tasks[':test']['finish_ms']
            <= tasks[':jacocoTestReport']['start_ms'] <= tasks[':jacocoTestCoverageVerification']['start_ms']
            <= tasks[':check']['start_ms'], 'TASK_ORDER_INVALID')
    # Select fields explicitly so the artifact schema cannot admit console text or failures.
    return {task: {field: row[field] for field in (
        'start_ms', 'finish_ms', 'executed', 'did_work', 'skipped', 'up_to_date', 'no_source', 'failed', 'skip_kind'
    )} for task, row in tasks.items()}


def junit_evidence(tasks):
    suites = sorted((BUILD / 'test-results/test').glob('TEST-*.xml'))
    require(suites, 'JUNIT_RESULTS_MISSING')
    totals, owner_suites = Counter(), Counter()
    for path in suites:
        require(in_task_window(file_ms(path), tasks, ':test'), 'JUNIT_FILE_TIMESTAMP_INVALID')
        suite = ET.parse(path).getroot()
        require(suite.tag == 'testsuite', 'JUNIT_UNEXPECTED_ROOT')
        timestamp = datetime.fromisoformat(suite.attrib['timestamp'])
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        require(in_task_window(int(timestamp.timestamp() * 1000), tasks, ':test'), 'JUNIT_SUITE_TIMESTAMP_INVALID')
        cases = suite.findall('testcase')
        counts = {'tests': len(cases), 'failures': sum(c.find('failure') is not None for c in cases),
                  'errors': sum(c.find('error') is not None for c in cases),
                  'skipped': sum(c.find('skipped') is not None for c in cases)}
        require(all(int(suite.attrib[key]) == count for key, count in counts.items()), 'JUNIT_SUITE_COUNT_MISMATCH')
        totals.update(counts)
        name = suite.attrib.get('name')
        if name in OWNER_CASE_BASELINES:
            owner_suites[name] += counts['tests']
    require(totals['tests'] == EXPECTED_CASES, 'JUNIT_TOTAL_COUNT_MISMATCH')
    require(not any(totals[key] for key in ('failures', 'errors', 'skipped')), 'JUNIT_NOT_GREEN')
    require(all(owner_suites[name] == old + added
                for name, (old, added) in OWNER_CASE_BASELINES.items()), 'OWNER_CASE_COUNT_MISMATCH')
    return {'suites': len(suites), **totals,
            'owner_cases': {name.rsplit('.', 1)[-1]: owner_suites[name] - old
                            for name, (old, _) in OWNER_CASE_BASELINES.items()}}


def summarize(rows):
    rows = list(rows)
    return {
        'line': [sum(ci > 0 for ci, mi, cb, mb in rows), sum(ci + mi > 0 for ci, mi, cb, mb in rows)],
        'branch': [sum(cb for ci, mi, cb, mb in rows), sum(cb + mb for ci, mi, cb, mb in rows)],
    }


def xml_counters(node):
    counters = {
        c.attrib['type'].lower(): [int(c.attrib['covered']), int(c.attrib['covered']) + int(c.attrib['missed'])]
        for c in node.findall('counter')
    }
    return {key: counters.get(key, [0, 0]) for key in ('line', 'branch')}


def production_evidence(tasks, base, candidate):
    report = BUILD / 'reports/jacoco/test/jacocoTestReport.xml'
    require(report.is_file(), 'JACOCO_REPORT_MISSING')
    require(in_task_window(file_ms(report), tasks, ':jacocoTestReport'), 'JACOCO_REPORT_TIMESTAMP_INVALID')
    root = ET.parse(report).getroot()
    require(root.tag == 'report', 'JACOCO_UNEXPECTED_ROOT')
    sessions = root.findall('sessioninfo')
    require(sessions and all(
        int(s.attrib['start']) <= int(s.attrib['dump'])
        and all(in_task_window(int(s.attrib[key]), tasks, ':test') for key in ('start', 'dump'))
        for s in sessions
    ), 'JACOCO_SESSION_TIMESTAMP_INVALID')
    source = {name for name in git('ls-tree', '-r', '--name-only', candidate, '--', PREFIX).splitlines()
              if name.endswith('.java')}
    classes_dir = BUILD / 'classes/java/main'
    classes = {}
    for path in classes_dir.rglob('*.class'):
        require(in_task_window(file_ms(path), tasks, ':compileJava'), 'CLASS_TIMESTAMP_INVALID')
        classes[path.relative_to(classes_dir).as_posix()[:-6]] = sha256(path.read_bytes()).hexdigest()
    xml_classes = [c.attrib['name'] for package in root.findall('package') for c in package.findall('class')]
    require(classes and len(xml_classes) == len(classes) and set(xml_classes) == set(classes),
            'CLASS_INVENTORY_MISMATCH')
    xml_lines = {}
    for package in root.findall('package'):
        for file in package.findall('sourcefile'):
            name = PREFIX + package.attrib['name'] + '/' + file.attrib['name']
            require(name not in xml_lines, 'JACOCO_DUPLICATE_SOURCE')
            lines = file.findall('line')
            rows = {int(row.attrib['nr']): tuple(int(row.attrib[key]) for key in ('ci', 'mi', 'cb', 'mb'))
                    for row in lines}
            require(len(rows) == len(lines) and all(n > 0 and min(fields) >= 0 for n, fields in rows.items()),
                    'JACOCO_LINE_INVALID')
            require(summarize(rows.values()) == xml_counters(file), 'JACOCO_SOURCE_COUNTER_MISMATCH')
            xml_lines[name] = rows
    require(set(xml_lines) == source, 'SOURCE_INVENTORY_MISMATCH')
    overall = summarize(fields for rows in xml_lines.values() for fields in rows.values())
    require(overall == xml_counters(root), 'JACOCO_ROOT_COUNTER_MISMATCH')

    changed = {}
    for name in git('diff', '--name-only', '--diff-filter=ACMR', base, candidate, '--', PREFIX).splitlines():
        if name in source:
            patch = git('diff', '--no-ext-diff', '-U0', base, candidate, '--', name)
            spans = re.findall(r'^@@ -[0-9]+(?:,[0-9]+)? \+([0-9]+)(?:,([0-9]+))? @@', patch, re.M)
            changed[name] = {n for start, size in spans
                             for n in range(int(start), int(start) + (int(size) if size else 1))}
    diff = summarize(fields for name, lines in changed.items()
                     for number, fields in xml_lines[name].items() if number in lines)
    manifest = json.loads(git('show', candidate + ':scripts/test/coverage-baseline.json'))
    floors = manifest['modules']['backend']['counts']
    require(manifest['target_percent'] == 95, 'DIFF_THRESHOLD_CHANGED')
    for key, floor in (('line', floors['lines']), ('branch', floors['branches'])):
        covered, total = overall[key]
        require(total > 0 and covered * floor['total'] >= floor['covered'] * total, 'BASELINE_FAILED')
        covered, total = diff[key]
        require(total > 0 and covered * 100 >= total * manifest['target_percent'], 'DIFF_THRESHOLD_FAILED')
    return {
        'jacoco_sessions': len(sessions), 'java_sources': len(source),
        'compiled_and_reported_classes': len(classes),
        'class_inventory_sha256': sha256(json.dumps(classes, sort_keys=True).encode()).hexdigest(),
        'changed_production_files': len(changed), 'changed_text_lines': sum(map(len, changed.values())),
        'overall': overall, 'changed': diff,
    }


def main():
    stage = 'task_state'
    try:
        tasks = task_states()
        stage = 'junit'
        junit = junit_evidence(tasks)
        stage = 'coverage'
        base, candidate = os.environ['BASE'], os.environ['CANDIDATE']
        production = production_evidence(tasks, base, candidate)
        stage = 'evidence'
        write_json(TEMP / 'independent-evidence/coverage.json', {
            'source': os.environ['SOURCE'], 'candidate': candidate, 'base': base,
            'backend_archive_sha256': (TEMP / 'backend-archive.sha256').read_text().strip(),
            'gradle_exit': 0, 'tasks': tasks, 'junit': junit, **production,
        })
        reason = 'PASS'
    except VerificationFailure as error:
        reason = str(error)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, ET.ParseError):
        reason = 'EVIDENCE_INPUT_INVALID'
    write_json(TEMP / 'independent-diagnostics/verification.json', {'stage': stage, 'reason': reason})
    return 0 if reason == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
