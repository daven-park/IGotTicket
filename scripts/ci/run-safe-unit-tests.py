#!/usr/bin/env python3
"""Run reviewed unittest directories; publish safe identities/locations, never raw output."""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import stat
import sys
import threading
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[2]
MAX_REPORT = 128 * 1024
MAX_FAILURES = 100
RECORD_BUDGET = MAX_REPORT - 8192
ALLOWED_START = {'scripts/load/tests', 'scripts/ci/tests'}
EXCEPTIONS = frozenset(('AssertionError', 'ImportError', 'ModuleNotFoundError', 'SyntaxError',
    'IndentationError', 'TabError', 'ValueError', 'TypeError', 'KeyError', 'AttributeError',
    'NameError', 'UnboundLocalError', 'IndexError', 'ZeroDivisionError', 'RuntimeError',
    'TimeoutError', 'FileNotFoundError', 'PermissionError', 'OSError', 'ConnectionError',
    'BrokenPipeError', 'CalledProcessError', 'TimeoutExpired', 'JSONDecodeError',
    'UnicodeDecodeError', 'StopIteration', 'KeyboardInterrupt', 'SystemExit',
    'NotImplementedError', 'ExceptionGroup', 'BaseExceptionGroup'))
IDENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*')


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def encoded(value):
    return (json.dumps(value, allow_nan=False, separators=(',', ':')) + '\n').encode()


def exception_class(error_type):
    name = getattr(error_type, '__name__', '')
    return name if name in EXCEPTIONS else 'Other'


def identifier(test):
    # _SubTest.id() contains arbitrary parameter repr: use its parent TestCase instead.
    parent = getattr(test, 'test_case', test)
    parts = (type(parent).__module__, type(parent).__qualname__,
             getattr(parent, '_testMethodName', 'UNKNOWN'))
    value = '.'.join(str(p) for p in parts)
    return value if len(value) <= 256 and IDENT.fullmatch(value) else 'unittest.UNKNOWN'


def locations(error):
    result = []
    for frame in traceback.extract_tb(error[2]):
        try:
            path = Path(frame.filename).resolve().relative_to(ROOT).as_posix()
        except (ValueError, OSError):
            continue
        if not re.fullmatch(r'[A-Za-z0-9_./-]{1,240}', path) or '..' in Path(path).parts:
            continue
        function = frame.name
        if not (len(function) <= 128 and (IDENT.fullmatch(function) or
                function in ('<module>', '<lambda>', '<listcomp>', '<dictcomp>', '<genexpr>'))):
            function = 'UNKNOWN'
        result.append(dict(path=path, line=max(0, min(frame.lineno, 2**31 - 1)), function=function))
    return result[-8:]


class Capture:
    """Drain FD1/FD2 into byte counts, including os.write and inherited subprocess output."""
    def __init__(self):
        self.counts = [0, 0]
        self.failed = False
        self.saved = []
        self.readers = []
        self.threads = []
        self.done = threading.Event()
        self.streams = (sys.stdout, sys.stderr)

    def drain(self, descriptor, index):
        try:
            while True:
                ready, _, _ = select.select([descriptor], [], [], .05)
                if ready:
                    chunk = os.read(descriptor, 65536)
                    if not chunk:
                        break
                    self.counts[index] += len(chunk)
                    # Raw bytes are deliberately discarded at each iteration.
                    chunk = b''
                elif self.done.is_set():
                    break
        except OSError:
            self.failed = True
        finally:
            os.close(descriptor)

    def __enter__(self):
        for stream in self.streams:
            with contextlib.suppress(Exception):
                stream.flush()
        try:
            for index, target in enumerate((1, 2)):
                self.saved.append(os.dup(target))
                read_fd, write_fd = os.pipe()
                self.readers.append(read_fd)
                os.dup2(write_fd, target)
                os.close(write_fd)
                thread = threading.Thread(target=self.drain, args=(read_fd, index), daemon=True)
                self.threads.append(thread)
                thread.start()
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *_):
        for stream in (sys.stdout, sys.stderr, *self.streams):
            with contextlib.suppress(Exception):
                stream.flush()
        sys.stdout, sys.stderr = self.streams
        for target, original in zip((1, 2), self.saved):
            os.dup2(original, target)
            os.close(original)
        self.saved.clear()
        self.done.set()
        for thread in self.threads:
            thread.join(timeout=1)
            if thread.is_alive():
                self.failed = True


class Records:
    def __init__(self):
        self.values = []
        self.bytes = self.failure_records = 0
        self.overflow = False

    def add(self, value):
        failure = value.get('status') in ('FAIL', 'ERROR', 'UNEXPECTED_SUCCESS') or value.get('phase') != 'test'
        size = len(encoded(value))
        if ((failure and self.failure_records >= MAX_FAILURES) or
                self.bytes + size > RECORD_BUDGET):
            self.overflow = True
            return
        self.failure_records += int(failure)
        self.bytes += size
        self.values.append(value)

    def preparation(self, phase, error):
        self.add(dict(phase=phase, status='ERROR', exception_class=exception_class(error[0]),
            locations=locations(error)))


class SafeResult(unittest.TestResult):
    def __init__(self, records):
        super().__init__()
        self.records = records
        self.successes = 0
        self.discarded_skip_reason_bytes = 0

    def record(self, test, status, error=None):
        value = dict(phase='test', test_id=identifier(test), status=status)
        if getattr(test, 'test_case', test) is not test:
            value['subtest'] = True
        if error is not None:
            value.update(exception_class=exception_class(error[0]), locations=locations(error))
        self.records.add(value)

    def addSuccess(self, test):
        self.successes += 1
        self.record(test, 'PASS')

    def addFailure(self, test, err):
        self.failures.append((None, ''))
        self.record(test, 'FAIL', err)

    def addError(self, test, err):
        self.errors.append((None, ''))
        self.record(test, 'ERROR', err)

    def addSkip(self, test, reason):
        self.skipped.append((None, ''))
        if isinstance(reason, str):
            self.discarded_skip_reason_bytes += len(reason.encode(errors='replace'))
        self.record(test, 'SKIP')

    def addExpectedFailure(self, test, err):
        self.expectedFailures.append((None, ''))
        self.record(test, 'EXPECTED_FAILURE', err)

    def addUnexpectedSuccess(self, test):
        self.unexpectedSuccesses.append(None)
        self.record(test, 'UNEXPECTED_SUCCESS')

    def addSubTest(self, test, subtest, err):
        if err is not None:
            if issubclass(err[0], test.failureException):
                self.addFailure(subtest, err)
            else:
                self.addError(subtest, err)


class SafeLoader(unittest.TestLoader):
    def __init__(self, records):
        super().__init__()
        self.records = records

    def _get_module_from_name(self, name):
        try:
            return super()._get_module_from_name(name)
        except BaseException:
            self.records.preparation('import', sys.exc_info())
            raise

    def loadTestsFromModule(self, module, *, pattern=None):
        callback = getattr(module, 'load_tests', None)
        if not callable(callback):
            return super().loadTestsFromModule(module, pattern=pattern)
        def observed(*args, **kwargs):
            try:
                return callback(*args, **kwargs)
            except BaseException:
                self.records.preparation('load_tests', sys.exc_info())
                raise
        module.load_tests = observed
        try:
            return super().loadTestsFromModule(module, pattern=pattern)
        finally:
            module.load_tests = callback


class InputError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, _message):
        raise InputError()


def output_directory(value):
    path = Path(value)
    if not path.is_absolute() or path.name in ('', '.', '..'):
        raise InputError()
    for candidate in (path.absolute(), path.resolve()):
        try:
            candidate.relative_to(ROOT)
        except ValueError:
            pass
        else:
            raise InputError()
    parent = path.parent.resolve(strict=True)
    descriptor = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            os.stat(path.name, dir_fd=descriptor, follow_symlinks=False)
        except FileNotFoundError:
            return descriptor, path.name
        raise InputError()
    except BaseException:
        os.close(descriptor)
        raise


def publish(directory, name, report):
    raw = encoded(report)
    if len(raw) > MAX_REPORT:
        raise InputError()
    temporary = '.safe-unit-' + secrets.token_hex(12) + '.json'
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600, dir_fd=directory)
    linked = False
    try:
        with os.fdopen(descriptor, 'wb') as out:
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        check = os.open(temporary, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
        try:
            verified = os.read(check, MAX_REPORT + 1)
            info = os.fstat(check)
            if verified != raw or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise InputError()
        finally:
            os.close(check)
        # link is an atomic no-replace publication; an existing path always fails.
        os.link(temporary, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
        linked = True
        os.fsync(directory)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary, dir_fd=directory)
        os.fsync(directory)
    if linked:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
        try:
            saved = os.read(descriptor, MAX_REPORT + 1)
            after = os.fstat(descriptor)
            if (saved != raw or json.loads(saved) != report or after.st_nlink != 1
                    or (after.st_dev, after.st_ino) != (info.st_dev, info.st_ino)):
                raise InputError()
        finally:
            os.close(descriptor)


def main(argv=None):
    parser = Parser(description=__doc__)
    parser.add_argument('--start-directory', required=True, choices=sorted(ALLOWED_START))
    parser.add_argument('--pattern', default='test_*.py')
    parser.add_argument('--output', required=True)
    parser.add_argument('--fail-on-skip', action='store_true')
    directory = None
    try:
        args = parser.parse_args(argv)
        if len(args.pattern) > 128 or not re.fullmatch(r'test_[A-Za-z0-9_*]*\.py', args.pattern):
            raise InputError()
        directory, name = output_directory(args.output)
    except Exception:
        print(json.dumps(dict(schema=1, passed=False, code='input_or_output_preflight_failed',
            tests_started=False, raw_output_stored=False)))
        return 2
    report = dict(schema=1, started_at_utc=utc(), exception_messages_stored=False, start_directory=args.start_directory,
        pattern=args.pattern, passed=False, raw_output_stored=False, fail_on_skip=args.fail_on_skip,
        discovery_completed=False, execution_completed=False)
    records = Records()
    result = SafeResult(records)
    capture = Capture()
    infrastructure_failed = False
    loader = None
    try:
        with capture:
            try:
                loader = SafeLoader(records)
                suite = loader.discover(str(ROOT / args.start_directory), pattern=args.pattern)
                report['discovery_completed'] = True
                result.startTestRun()
                try:
                    suite(result)
                    report['execution_completed'] = True
                finally:
                    result.stopTestRun()
            except BaseException:
                phase = 'execution' if report['discovery_completed'] else 'discovery'
                records.preparation(phase, sys.exc_info())
                infrastructure_failed = True
    except BaseException:
        records.preparation('capture', sys.exc_info())
        infrastructure_failed = True
    discarded_discovery_bytes = sum(len(x.encode(errors='replace')) for x in loader.errors) if loader else 0
    if loader:
        loader.errors.clear()
    no_tests = result.testsRun == 0
    infrastructure_failed = infrastructure_failed or no_tests
    test_exit = 0 if result.wasSuccessful() and not (args.fail_on_skip and result.skipped) else 1
    exit_code = 2 if infrastructure_failed or capture.failed or records.overflow else test_exit
    report.update(completed_at_utc=utc(), passed=exit_code == 0, test_exit_code=test_exit,
        exit_code=exit_code, infrastructure_failed=infrastructure_failed,
        capture_failed=capture.failed, report_overflow=records.overflow,
        code='no_tests_discovered' if no_tests else None,
        counts=dict(tests_run=result.testsRun, passed=result.successes, failures=len(result.failures),
            errors=len(result.errors), skipped=len(result.skipped), expected_failures=len(result.expectedFailures),
            unexpected_successes=len(result.unexpectedSuccesses)), outcomes=records.values,
        discarded_stdout_bytes=capture.counts[0], discarded_stderr_bytes=capture.counts[1],
        discarded_discovery_error_bytes=discarded_discovery_bytes,
        discarded_skip_reason_bytes=result.discarded_skip_reason_bytes)
    try:
        publish(directory, name, report)
        saved = True
    except BaseException:
        saved = False
        exit_code = 2
    finally:
        os.close(directory)
    print(json.dumps(dict(schema=1, passed=exit_code == 0, exit_code=exit_code,
        test_exit_code=test_exit, report_saved=saved, code=report['code'] if saved else 'report_write_failed',
        counts=report['counts'], report_overflow=records.overflow, raw_output_stored=False)))
    return exit_code


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as error:
        print(json.dumps(dict(schema=1, passed=False, code='safe_runner_internal_failure',
            exception_class=exception_class(type(error)), raw_output_stored=False)))
        raise SystemExit(2)
