#!/usr/bin/env python3
"""Compare raw line and branch counts without percentage rounding."""
import argparse
import json
from pathlib import Path
import sys
import subprocess
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
METRICS = ('lines', 'branches')


def validated(counts):
    if not isinstance(counts, dict) or set(counts) != set(METRICS):
        raise ValueError('COVERAGE_METRICS_REQUIRED')
    result = {}
    for metric in METRICS:
        entry = counts[metric]
        if not isinstance(entry, dict):
            raise ValueError('INVALID_COVERAGE_COUNTS')
        covered, total = entry.get('covered'), entry.get('total')
        if type(covered) is not int or type(total) is not int or not 0 <= covered <= total or total <= 0:
            raise ValueError('INVALID_COVERAGE_COUNTS')
        result[metric] = {'covered': covered, 'total': total}
    return result


def read_report(path, module):
    if module not in ('backend', 'frontend'):
        raise ValueError('UNKNOWN_COVERAGE_MODULE')
    if module == 'backend':
        root = ET.parse(path).getroot()
        counts = {}
        for metric, counter_type in (('lines', 'LINE'), ('branches', 'BRANCH')):
            counters = [value for value in root.findall('counter') if value.get('type') == counter_type]
            if len(counters) != 1:
                raise ValueError('JACOCO_ROOT_COUNTER_REQUIRED')
            covered, missed = int(counters[0].attrib['covered']), int(counters[0].attrib['missed'])
            if missed < 0:
                raise ValueError('INVALID_COVERAGE_COUNTS')
            counts[metric] = {'covered': covered, 'total': covered + missed}
    else:
        summary = json.loads(Path(path).read_text())['total']
        counts = {metric: {key: summary[metric][key] for key in ('covered', 'total')} for metric in METRICS}
    return validated(counts)


def compare(actual, baseline):
    actual, baseline = validated(actual), validated(baseline)
    metrics = {}
    for metric in METRICS:
        current, minimum = actual[metric], baseline[metric]
        metrics[metric] = {'actual': current, 'baseline': minimum,
                           'passed': current['covered'] * minimum['total'] >= minimum['covered'] * current['total']}
    return {'passed': all(value['passed'] for value in metrics.values()), 'metrics': metrics}



def load_baselines(path, module, base_revision, repository=ROOT):
    path = path.resolve()
    relative = path.relative_to(repository.resolve()).as_posix()
    floors = [validated(json.loads(path.read_text())['modules'][module]['counts'])]
    # The base commit is authoritative: lowering the PR's JSON cannot lower this floor.
    check = subprocess.run(['git', 'rev-parse', '--verify', f'{base_revision}^{{commit}}'], cwd=repository, capture_output=True)
    if check.returncode:
        raise ValueError('BASE_REVISION_REQUIRED')
    revision = check.stdout.decode().strip()
    listing = subprocess.run(['git', 'ls-tree', '--name-only', revision, '--', relative], cwd=repository, capture_output=True)
    if listing.returncode:
        raise ValueError('BASELINE_LOOKUP_FAILED')
    if listing.stdout.strip():
        previous = subprocess.run(['git', 'show', f'{revision}:{relative}'], cwd=repository, capture_output=True)
        if previous.returncode:
            raise ValueError('BASELINE_READ_FAILED')
        trusted = validated(json.loads(previous.stdout)['modules'][module]['counts'])
        if not compare(floors[0], trusted)['passed']:
            raise ValueError('BASELINE_MANIFEST_REGRESSION')
        floors.append(trusted)
    return floors



def production_file(path, module):
    if module == 'backend':
        return path.startswith('backend/src/main/java/') and path.endswith('.java')
    return (path.startswith('frontend/src/') and path.endswith(('.ts', '.tsx'))
            and path != 'frontend/src/main.tsx' and not path.startswith('frontend/src/types/')
            and not path.endswith(('.test.ts', '.test.tsx')))


def tracked_production(module, repository=ROOT):
    result = subprocess.run(['git', 'ls-files', '-z', '--', 'backend/src/main/java' if module == 'backend' else 'frontend/src'], cwd=repository, capture_output=True)
    if result.returncode:
        raise ValueError('SOURCE_INVENTORY_FAILED')
    return {path for path in result.stdout.decode().split('\0') if production_file(path, module)}


def source_path(value, module):
    value = value.replace('\\', '/')
    prefix = 'frontend/src/' if module == 'frontend' else 'backend/src/main/java/'
    if value.startswith(prefix):
        return value
    if module == 'frontend' and value.startswith('src/'):
        return 'frontend/' + value
    marker = '/' + prefix
    if marker in value:
        return prefix + value.rsplit(marker, 1)[1]
    raise ValueError('COVERAGE_SOURCE_PATH_INVALID')


def report_inventory(path, module, lcov=False):
    if module == 'backend':
        root = ET.parse(path).getroot()
        sources = ['backend/src/main/java/' + package.attrib['name'] + '/' + source.attrib['name']
                   for package in root.findall('package') for source in package.findall('sourcefile')]
    elif lcov:
        sources = [source_path(line[3:], module) for line in path.read_text().splitlines() if line.startswith('SF:')]
    else:
        sources = [source_path(key, module) for key in json.loads(path.read_text()) if key != 'total']
    if len(sources) != len(set(sources)):
        raise ValueError('DUPLICATE_COVERAGE_SOURCE')
    return set(sources)


def require_inventory(expected, primary, branches):
    if not expected or primary != expected or branches != expected:
        raise ValueError('COVERAGE_SOURCE_INVENTORY_MISMATCH')
    return len(expected)


def hunk_lines(diff):
    changed = set()
    for start, count in re.findall(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@', diff, re.MULTILINE):
        first, length = int(start), int(count) if count else 1
        changed.update(range(first, first + length))
    return changed


def changed_production(base_revision, module, repository=ROOT):
    revision = subprocess.run(['git', 'rev-parse', '--verify', f'{base_revision}^{{commit}}'], cwd=repository, capture_output=True)
    if revision.returncode:
        raise ValueError('BASE_REVISION_REQUIRED')
    base = revision.stdout.decode().strip()
    names = subprocess.run(['git', 'diff', '--name-only', '-z', '--diff-filter=ACMR', f'{base}...HEAD', '--'], cwd=repository, capture_output=True)
    if names.returncode:
        raise ValueError('CHANGED_SOURCE_LOOKUP_FAILED')
    result = {}
    for path in names.stdout.decode().split('\0'):
        if not production_file(path, module):
            continue
        diff = subprocess.run(['git', 'diff', '--unified=0', '--no-ext-diff', f'{base}...HEAD', '--', path], cwd=repository, capture_output=True)
        if diff.returncode:
            raise ValueError('CHANGED_SOURCE_LOOKUP_FAILED')
        result[path] = hunk_lines(diff.stdout.decode())
    return result


def read_changed_branches(path, module, changed):
    covered, total = 0, 0
    if module == 'backend':
        root = ET.parse(path).getroot()
        for package in root.findall('package'):
            for source in package.findall('sourcefile'):
                key = 'backend/src/main/java/' + package.attrib['name'] + '/' + source.attrib['name']
                for line in source.findall('line'):
                    if int(line.attrib['nr']) in changed.get(key, set()):
                        hit, missed = int(line.get('cb', '0')), int(line.get('mb', '0'))
                        if hit < 0 or missed < 0:
                            raise ValueError('INVALID_BRANCH_COUNTS')
                        covered += hit
                        total += hit + missed
    elif module == 'frontend':
        current, seen = None, set()
        for line in path.read_text().splitlines():
            if line.startswith('SF:'):
                current = source_path(line[3:], module)
            elif line.startswith('BRDA:'):
                number, block, branch, taken = line[5:].split(',')
                point = (current, int(number), block, branch)
                if point in seen or current is None:
                    raise ValueError('INVALID_BRANCH_RECORD')
                seen.add(point)
                hits = 0 if taken == '-' else int(taken)
                if hits < 0:
                    raise ValueError('INVALID_BRANCH_COUNTS')
                if int(number) in changed.get(current, set()):
                    total += 1
                    covered += int(hits > 0)
            elif line == 'end_of_record':
                current = None
    else:
        raise ValueError('UNKNOWN_COVERAGE_MODULE')
    return {'covered': covered, 'total': total}


def branch_result(counts):
    covered, total = counts['covered'], counts['total']
    if type(covered) is not int or type(total) is not int or not 0 <= covered <= total:
        raise ValueError('INVALID_BRANCH_COUNTS')
    return counts | {'passed': total == 0 or covered * 100 >= total * 95, 'applicable': total > 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', required=True, choices=('backend', 'frontend'))
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-revision', required=True)
    parser.add_argument('--branch-report', type=Path, required=True)
    args = parser.parse_args()
    try:
        floors = load_baselines(args.baseline, args.module, args.base_revision)
        actual = read_report(args.report, args.module)
        comparisons = [compare(actual, floor) for floor in floors]
        source_count = require_inventory(tracked_production(args.module), report_inventory(args.report, args.module), report_inventory(args.branch_report, args.module, lcov=args.module == 'frontend'))
        changed = changed_production(args.base_revision, args.module)
        branches = branch_result(read_changed_branches(args.branch_report, args.module, changed))
        result = {'module': args.module, 'passed': all(item['passed'] for item in comparisons) and branches['passed'], 'comparisons': comparisons, 'source_files': source_count, 'changed_production_files': len(changed), 'changed_branches': branches}
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError):
        result = {'module': args.module, 'passed': False, 'error': 'COVERAGE_INPUT_INVALID'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
