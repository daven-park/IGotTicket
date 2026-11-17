"""Independent clean execution and report consistency verification, numeric output only."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

home = Path('/var/tmp/backend-coverage')
source = home / 'source'
backend = source / 'backend'
run_id, expected_source = sys.argv[1:3]
if not re.fullmatch(r'independent[0-9]+', run_id) or not re.fullmatch(r'[0-9a-f]{64}', expected_source):
    raise SystemExit('invalid_verification_arguments')

def source_digest():
    digest = hashlib.sha256()
    paths = sorted(p for p in backend.rglob('*') if p.is_file()
        and not any(part in ('build', '.gradle', 'bin') for part in p.relative_to(backend).parts))
    for path in paths:
        if path.is_symlink():
            raise ValueError('source_symlink')
        name = path.relative_to(source).as_posix()
        digest.update(name.encode() + b'\0' + path.read_bytes() + b'\0')
    return digest.hexdigest(), len(paths)

actual_source, source_files = source_digest()
result = {'verifier_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'source_digest': actual_source, 'source_files': source_files,
    'source_matches_expected': actual_source == expected_source, 'run': run_id,
    'gradle_exit': None, 'timed_out': False, 'verification_errors': [], 'task_statuses': {},
    'suite_counts': {'tests':0,'failures':0,'errors':0,'skipped':0},
    'case_counts': {'tests':0,'failures':0,'errors':0,'skipped':0}, 'classes': {},
    'failed_cases': [], 'coverage': {}}
if actual_source != expected_source:
    result['verification_errors'].append('source_digest_mismatch')
else:
    env = dict(os.environ)
    env['GRADLE_USER_HOME'] = str(home / 'independent-gradle-home')
    env['JWT_SECRET'] = secrets.token_urlsafe(48)
    started = time.time()
    process = subprocess.Popen(['./gradlew','--no-daemon','--console=plain','--max-workers=1',
        '--no-build-cache','--rerun-tasks','clean','check'], cwd=backend, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        raw = process.communicate(timeout=1200)[0]
    except subprocess.TimeoutExpired:
        result['timed_out'] = True
        os.killpg(process.pid, signal.SIGTERM)
        try:
            raw = process.communicate(timeout=15)[0]
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raw = process.communicate()[0]
    finished = time.time()
    result.update({'gradle_exit':process.returncode, 'started_epoch_ms':round(started*1000),
        'finished_epoch_ms':round(finished*1000), 'elapsed_seconds':round(finished-started,3), 'output_bytes':len(raw)})
    output = raw.decode(errors='replace')
    for task in ('clean','test','jacocoTestReport','jacocoTestCoverageVerification','check'):
        matches = re.findall(r'^> Task :' + task + r'(?: ([A-Z][A-Z -]*))?\s*$', output, re.M)
        result['task_statuses'][task] = matches[-1].strip() or 'EXECUTED' if matches else 'NOT_OBSERVED'
    for task in ('test','jacocoTestReport','jacocoTestCoverageVerification'):
        if result['task_statuses'][task] != 'EXECUTED':
            result['verification_errors'].append('task_not_freshly_executed:' + task)
    files = sorted((backend / 'build/test-results/test').glob('TEST-*.xml'))
    result['suite_files'] = len(files)
    identities = set()
    for path in files:
        suite = ET.parse(path).getroot()
        if suite.tag != 'testsuite':
            result['verification_errors'].append('unexpected_suite_root')
            continue
        reported = {key:int(suite.get(key,'0')) for key in result['suite_counts']}
        for key, number in reported.items():
            result['suite_counts'][key] += number
        observed = {key:0 for key in reported}
        for index, case in enumerate(suite.findall('testcase')):
            name = case.get('name','')
            classname = case.get('classname','')
            if not re.fullmatch(r'com\.ticketing\.backend\.[A-Za-z0-9_.$]+', classname):
                result['verification_errors'].append('unexpected_test_class')
                continue
            identity = (classname, name)
            if identity in identities:
                result['verification_errors'].append('duplicate_test_identity')
            identities.add(identity)
            observed['tests'] += 1
            result['classes'][classname] = result['classes'].get(classname,0) + 1
            failures = case.findall('failure')
            errors = case.findall('error')
            observed['failures'] += bool(failures)
            observed['errors'] += bool(errors)
            observed['skipped'] += case.find('skipped') is not None
            if failures or errors:
                method = re.match(r'[A-Za-z0-9_$]+',name)
                issue = (failures + errors)[0]
                frames = re.findall(r'at (com\.ticketing\.backend\.[\w.$]+)\((\w+\.java):(\d+)\)', issue.text or '')
                result['failed_cases'].append({'class':classname,'method':method.group() if method else 'UNKNOWN',
                    'case_ordinal':index+1,'source_frames':frames[:4]})
        if observed != reported:
            result['verification_errors'].append('suite_case_count_mismatch')
        for key, number in observed.items():
            result['case_counts'][key] += number
    if result['case_counts']['tests'] == 0:
        result['verification_errors'].append('no_executed_test_cases')
    if any(result['case_counts'][key] for key in ('failures','errors','skipped')):
        result['verification_errors'].append('nonpassing_or_skipped_cases')
    report = backend / 'build/reports/jacoco/test/jacocoTestReport.xml'
    def counters(element):
        return {c.get('type'):{'covered':int(c.get('covered')),'missed':int(c.get('missed'))}
            for c in element.findall('counter') if c.get('type') in ('LINE','BRANCH')}
    if not report.exists():
        result['verification_errors'].append('no_coverage_report')
    else:
        root = ET.parse(report).getroot()
        result['coverage']['ALL'] = counters(root)
        sums = {'LINE':{'covered':0,'missed':0},'BRANCH':{'covered':0,'missed':0}}
        reported_sources = set()
        for package in root.findall('package'):
            package_name = package.get('name','')
            segments = package_name.split('/')
            group = segments[4] if len(segments)>4 and segments[3]=='domain' else ('global' if '/global' in package_name else 'application')
            target = result['coverage'].setdefault(group,{})
            for kind, numbers in counters(package).items():
                row = target.setdefault(kind,{'covered':0,'missed':0})
                for key, number in numbers.items():
                    row[key] += number
                    sums[kind][key] += number
            for sf in package.findall('sourcefile'):
                reported_sources.add(package_name + '/' + sf.get('name',''))
        for kind, counts in sums.items():
            if counts != result['coverage']['ALL'].get(kind):
                result['verification_errors'].append('package_total_mismatch:' + kind)
        source_java = {p.relative_to(backend/'src/main/java').as_posix() for p in (backend/'src/main/java').rglob('*.java')}
        result['production_source_files'] = len(source_java)
        result['reported_source_files'] = len(reported_sources)
        result['missing_production_sources'] = sorted(source_java - reported_sources)
        if source_java != reported_sources:
            result['verification_errors'].append('production_source_denominator_mismatch')
        sessions = root.findall('sessioninfo')
        result['coverage_sessions'] = [{'start_epoch_ms':int(x.get('start')),'dump_epoch_ms':int(x.get('dump'))} for x in sessions]
        if not sessions or any(int(x.get('start')) < started*1000-3000 or int(x.get('dump')) > finished*1000+3000 for x in sessions):
            result['verification_errors'].append('coverage_session_not_from_this_execution')
        result['thresholds_passed'] = True
        for kind,minimum in (('LINE',.8),('BRANCH',.6)):
            count = result['coverage']['ALL'].get(kind,{'covered':0,'missed':0})
            total = sum(count.values())
            if total == 0 or count['covered']/total < minimum:
                result['thresholds_passed'] = False
                result['verification_errors'].append('coverage_threshold_missed:' + kind)
    shutil.rmtree(backend/'build/test-results',ignore_errors=True)
    shutil.rmtree(backend/'build/reports/tests',ignore_errors=True)
    for path in (home/'independent-gradle-home/daemon').rglob('*.out.log'):
        path.unlink()
result['verdict'] = 'PASS' if result['gradle_exit'] == 0 and not result['verification_errors'] else 'FAIL'
(home/(run_id+'.json')).write_text(json.dumps(result))
print(json.dumps(result))
