#!/usr/bin/env python3
"""Compare raw line and branch counts without percentage rounding."""
import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module', required=True, choices=('backend', 'frontend'))
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        baseline = json.loads(args.baseline.read_text())['modules'][args.module]['counts']
        result = compare(read_report(args.report, args.module), baseline)
        result['module'] = args.module
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError):
        result = {'module': args.module, 'passed': False, 'error': 'COVERAGE_INPUT_INVALID'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
