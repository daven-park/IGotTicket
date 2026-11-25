"""Allowlisted reporter identities and fixed error classes, never raw diagnostics."""
import json
import math
from pathlib import Path, PurePosixPath
import re

SECRET = re.compile(r'eyJ[A-Za-z0-9_-]+\.|BEGIN (?:[A-Z]+ )*PRIVATE KEY|'
                    r'"private_key"\s*:|Authorization:\s*Bearer|setup_data', re.IGNORECASE)
CLASSES = {'AssertionError': 'ASSERTION', 'ModuleNotFoundError': 'MODULE_NOT_FOUND',
           'MODULE_NOT_FOUND': 'MODULE_NOT_FOUND', 'ERR_MODULE_NOT_FOUND': 'MODULE_NOT_FOUND',
           'TypeError': 'TYPE_ERROR', 'TimeoutError': 'TIMEOUT'}
STATUSES = {'passed': 'passed', 'failed': 'failed', 'skipped': 'skipped', 'todo': 'todo',
            'pending': 'skipped', 'disabled': 'skipped', 'timedOut': 'failed', 'interrupted': 'failed'}


def empty(runner, error=None):
    return dict(schema_version=1, runner=runner, tests=[], redacted_fields=0,
                redacted_titles=0, error=error)


def array(value):
    if not isinstance(value, list):
        raise ValueError('INVALID_ARRAY')
    return value


def metadata(item):
    meta = item.get('meta')
    value = meta.get('ciEvidence') if isinstance(meta, dict) else None
    return value if isinstance(value, dict) else {}


def failure_class(item):
    if item.get('status') == 'timedOut':
        return 'TIMEOUT'
    names = metadata(item).get('errorNames', [])
    for name in array(names):
        if isinstance(name, str) and name in CLASSES:
            return CLASSES[name]
    errors = item.get('errors', [])
    if isinstance(item.get('error'), dict):
        errors = [item['error'], *array(errors)]
    for error in array(errors):
        if isinstance(error, dict):
            for field in ('name', 'type', 'code'):
                name = error.get(field)
                if isinstance(name, str) and name in CLASSES:
                    return CLASSES[name]
    return 'OTHER'


def collect(raw, runner, root):
    result = empty(runner)
    root = Path(root).resolve()

    def redact(title=False):
        result['redacted_fields'] += 1
        result['redacted_titles'] += int(title)
        return '[REDACTED]'

    def text(value, title=False):
        if not isinstance(value, str):
            raise ValueError('INVALID_TEXT')
        if SECRET.search(value) or len(value) > 512 or any(ord(c) < 32 for c in value):
            return redact(title)
        return value

    def path(value, base):
        value = text(value)
        if value == '[REDACTED]':
            return value
        value = value.replace('\\', '/')
        if not value or '..' in PurePosixPath(value).parts:
            return redact()
        # A drive path from another OS must not become a relative repository path.
        if re.match(r'^[A-Za-z]:', value) and not Path(value).is_absolute():
            return redact()
        try:
            candidate = (base / value).resolve()
            relative = candidate.relative_to(root).as_posix()
        except (ValueError, OSError):
            return redact()
        if relative == '.' or not re.fullmatch(r'[A-Za-z0-9_./-]+', relative):
            return redact()
        return relative

    def record(file, titles, item, base, **extra):
        status = item['status']
        if not isinstance(status, str) or status not in STATUSES:
            raise ValueError('INVALID_STATUS')
        duration = item.get('duration')
        if duration is not None:
            if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
                raise ValueError('INVALID_DURATION')
            duration = round(duration)
        row = dict(file=path(file, base), title_path=[text(t, title=True) for t in array(titles)],
                   status=STATUSES[status], duration_ms=duration, **extra)
        if row['status'] == 'failed':
            row['failure_class'] = failure_class(item)
        result['tests'].append(row)

    if runner == 'vitest':
        for suite in array(raw['testResults']):
            for index, test in enumerate(array(suite['assertionResults'])):
                titles = array(metadata(test).get('titlePath', [*array(test['ancestorTitles']), test['title']]))
                replaced = titles.count('[PARAMETERIZED_TEST]')
                result['redacted_fields'] += replaced
                result['redacted_titles'] += replaced
                record(suite['name'], titles, test, root, **({'case_index': index} if replaced else {}))
    elif runner == 'playwright':
        # JSON file locations are relative to Playwright config.rootDir (testDir).
        base_value = raw['config']['rootDir']
        safe_base = path(base_value, root)
        base = root / safe_base if safe_base != '[REDACTED]' else None

        def visit(suite, titles):
            for spec in array(suite.get('specs', [])):
                for test in array(spec['tests']):
                    attempts = array(test['results'])
                    if not attempts:
                        if test.get('status') != 'skipped':
                            raise ValueError('MISSING_ATTEMPTS')
                        attempts = [{'status': 'skipped'}]
                    for attempt, item in enumerate(attempts):
                        record(spec['file'] if base is not None else '[REDACTED]',
                               [*titles, spec['title']], item, base or root,
                               project=text(test['projectName']), attempt=attempt)
            for child in array(suite.get('suites', [])):
                visit(child, [*titles, child['title']])

        for suite in array(raw['suites']):
            visit(suite, [])  # The outer file suite is already identified by file.
    else:
        raise ValueError('INVALID_RUNNER')
    return result


def write(raw, runner, root, output):
    """Evidence failure is explicit but does not replace the original test verdict."""
    try:
        result = collect(raw, runner, root) if raw is not None else empty(runner, 'EVIDENCE_UNAVAILABLE')
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
        result = empty(runner, 'EVIDENCE_INVALID')
    try:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2) + '\n', encoding='utf-8')
    except OSError:
        print(json.dumps({'evidence_error': 'EVIDENCE_WRITE_FAILED'}))
        return False
    return result['error'] is None
