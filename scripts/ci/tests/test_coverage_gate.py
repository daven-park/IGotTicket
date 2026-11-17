import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('coverage_gate', ROOT / 'scripts/ci/coverage-gate.py')
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


class CoverageGateTests(unittest.TestCase):
    def test_TOOL_03_exact_ratio_does_not_accept_rounded_regression(self):
        baseline = {'lines': {'covered': 1501, 'total': 1625}, 'branches': {'covered': 380, 'total': 463}}
        self.assertFalse(GATE.compare({'lines': {'covered': 1500, 'total': 1624}, 'branches': baseline['branches']}, baseline)['passed'])

    def test_TOOL_03_equal_ratio_with_changed_denominator_passes(self):
        first = {'lines': {'covered': 9, 'total': 10}, 'branches': {'covered': 3, 'total': 4}}
        second = {'lines': {'covered': 18, 'total': 20}, 'branches': {'covered': 6, 'total': 8}}
        self.assertTrue(GATE.compare(second, first)['passed'])

    def test_TOOL_03_branch_regression_fails_even_when_lines_improve(self):
        base = {'lines': {'covered': 8, 'total': 10}, 'branches': {'covered': 3, 'total': 4}}
        actual = {'lines': {'covered': 9, 'total': 10}, 'branches': {'covered': 2, 'total': 4}}
        self.assertFalse(GATE.compare(actual, base)['passed'])

    def test_TOOL_03_malformed_counts_fail_closed(self):
        valid = {'lines': {'covered': 1, 'total': 2}, 'branches': {'covered': 1, 'total': 2}}
        for invalid in ({'covered': -1, 'total': 2}, {'covered': 3, 'total': 2}, {'covered': 0, 'total': 0}, {'covered': True, 'total': 2}, {'covered': 1.5, 'total': 2}):
            with self.subTest(case=list(invalid.values())):
                with self.assertRaises(ValueError):
                    GATE.compare(valid | {'lines': invalid}, valid)

    def test_TOOL_03_missing_metric_fails_closed(self):
        with self.assertRaises(ValueError):
            GATE.compare({'lines': {'covered': 1, 'total': 2}}, {})

    def test_TOOL_03_jacoco_uses_only_root_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.xml'
            path.write_text('<report><package name="sample"><counter type="LINE" covered="999" missed="0"/></package><counter type="LINE" covered="7" missed="3"/><counter type="BRANCH" covered="2" missed="1"/></report>')
            self.assertEqual(GATE.read_report(path, 'backend'), {'lines': {'covered': 7, 'total': 10}, 'branches': {'covered': 2, 'total': 3}})

    def test_TOOL_03_frontend_ignores_rounded_percentage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'summary.json'
            path.write_text(json.dumps({'total': {'lines': {'covered': 2, 'total': 3, 'pct': 100}, 'branches': {'covered': 1, 'total': 2, 'pct': 100}}}))
            self.assertEqual(GATE.read_report(path, 'frontend')['lines'], {'covered': 2, 'total': 3})

    def test_TOOL_03_unknown_module_is_rejected(self):
        with self.assertRaises(ValueError):
            GATE.read_report(Path('unused'), 'other')

    def test_TOOL_05_cannot_lower_baseline_in_same_change(self):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(['git', 'init', '-q', directory], check=True)
            baseline = repository / 'scripts/test/coverage-baseline.json'
            baseline.parent.mkdir(parents=True)
            old = {'lines': {'covered': 9, 'total': 10}, 'branches': {'covered': 3, 'total': 4}}
            baseline.write_text(json.dumps({'modules': {'frontend': {'counts': old}}}))
            subprocess.run(['git', 'add', '.'], cwd=repository, check=True)
            subprocess.run(['git', '-c', 'user.name=fixture', '-c', 'user.email=fixture@example.test', 'commit', '-qm', 'baseline'], cwd=repository, check=True)
            lowered = {'lines': {'covered': 8, 'total': 10}, 'branches': {'covered': 2, 'total': 4}}
            baseline.write_text(json.dumps({'modules': {'frontend': {'counts': lowered}}}))
            # Refuse the lowered manifest itself, even if this PR's actual run remains high.
            self.assertTrue(GATE.compare(old, old)['passed'])
            with self.assertRaises(ValueError):
                GATE.load_baselines(baseline, 'frontend', 'HEAD', repository)

    def test_TOOL_05_missing_baseline_at_valid_bootstrap_base_is_allowed(self):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(['git', 'init', '-q', directory], check=True)
            subprocess.run(['git', '-c', 'user.name=fixture', '-c', 'user.email=fixture@example.test', 'commit', '--allow-empty', '-qm', 'initial'], cwd=repository, check=True)
            baseline = repository / 'scripts/test/coverage-baseline.json'
            baseline.parent.mkdir(parents=True)
            counts = {'lines': {'covered': 1, 'total': 2}, 'branches': {'covered': 1, 'total': 2}}
            baseline.write_text(json.dumps({'modules': {'frontend': {'counts': counts}}}))
            self.assertEqual(GATE.load_baselines(baseline, 'frontend', 'HEAD', repository), [counts])

    def test_TOOL_05_invalid_base_revision_does_not_enable_bootstrap(self):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(['git', 'init', '-q', directory], check=True)
            baseline = repository / 'baseline.json'
            baseline.write_text(json.dumps({'modules': {'frontend': {'counts': {'lines': {'covered': 1, 'total': 2}, 'branches': {'covered': 1, 'total': 2}}}}}))
            with self.assertRaises(ValueError):
                GATE.load_baselines(baseline, 'frontend', 'missing-revision', repository)

    def test_TOOL_04_changed_backend_branch_requires_95_percent(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'jacoco.xml'
            report.write_text('<report><package name="com/example"><sourcefile name="Example.java"><line nr="10" cb="1" mb="1"/><line nr="20" cb="0" mb="2"/></sourcefile></package></report>')
            changed = {'backend/src/main/java/com/example/Example.java': {10}}
            counts = GATE.read_changed_branches(report, 'backend', changed)
            self.assertEqual(counts, {'covered': 1, 'total': 2})
            self.assertFalse(GATE.branch_result(counts)['passed'])

    def test_TOOL_04_frontend_lcov_uses_changed_lines_and_branch_hits(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'lcov.info'
            report.write_text('SF:frontend/src/auth.ts\nBRDA:10,0,0,5\nBRDA:10,0,1,-\nBRDA:20,1,0,0\nend_of_record\n')
            counts = GATE.read_changed_branches(report, 'frontend', {'frontend/src/auth.ts': {10}})
            self.assertEqual(counts, {'covered': 1, 'total': 2})
            self.assertFalse(GATE.branch_result(counts)['passed'])

    def test_TOOL_04_all_changed_branch_arms_pass_and_no_points_is_explicit(self):
        self.assertTrue(GATE.branch_result({'covered': 19, 'total': 20})['passed'])
        self.assertFalse(GATE.branch_result({'covered': 18, 'total': 20})['passed'])
        self.assertEqual(GATE.branch_result({'covered': 0, 'total': 0}), {'covered': 0, 'total': 0, 'passed': True, 'applicable': False})

    def test_TOOL_04_invalid_lcov_branch_counts_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'lcov.info'
            report.write_text('SF:frontend/src/auth.ts\nBRDA:10,0,0,-1\nend_of_record\n')
            with self.assertRaises(ValueError):
                GATE.read_changed_branches(report, 'frontend', {'frontend/src/auth.ts': {10}})

    def test_TOOL_04_diff_hunks_only_count_added_and_modified_lines(self):
        diff = '@@ -2,2 +2,3 @@\n-old\n+new\n+new\n@@ -9,2 +10,0 @@\n-removed\n'
        self.assertEqual(GATE.hunk_lines(diff), {2, 3, 4})

    def test_TOOL_02_missing_production_file_cannot_be_hidden_by_high_totals(self):
        expected = {'frontend/src/a.ts', 'frontend/src/b.ts'}
        with self.assertRaises(ValueError):
            GATE.require_inventory(expected, {'frontend/src/a.ts'}, expected)
        with self.assertRaises(ValueError):
            GATE.require_inventory(expected, expected, {'src/a.ts', 'src/b.ts'})
        self.assertEqual(GATE.require_inventory(expected, expected, expected), 2)

    def test_TOOL_02_unexpected_and_empty_inventory_fail_closed(self):
        with self.assertRaises(ValueError):
            GATE.require_inventory({'frontend/src/a.ts'}, {'frontend/src/a.ts', 'frontend/src/test.ts'}, {'frontend/src/a.ts'})
        with self.assertRaises(ValueError):
            GATE.require_inventory(set(), set(), set())

    def test_TOOL_02_branch_record_omission_is_not_no_changed_branches(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / 'summary.json'
            lcov = Path(directory) / 'lcov.info'
            counts = {'lines': {'covered': 1, 'total': 1}, 'branches': {'covered': 1, 'total': 2}}
            summary.write_text(json.dumps({'total': counts, 'frontend/src/a.ts': counts}))
            lcov.write_text('SF:frontend/src/a.ts\nDA:1,1\nend_of_record\n')
            with self.assertRaises(ValueError):
                GATE.verify_consistency(summary, lcov, 'frontend')
            lcov.write_text('SF:frontend/src/a.ts\nDA:1,1\nBRDA:1,0,0,1\nBRDA:1,0,1,0\nend_of_record\n')
            GATE.verify_consistency(summary, lcov, 'frontend')

    def test_TOOL_02_empty_frontend_record_does_not_match_nonempty_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / 'summary.json'
            lcov = Path(directory) / 'lcov.info'
            counts = {'lines': {'covered': 1, 'total': 1}, 'branches': {'covered': 1, 'total': 2}}
            summary.write_text(json.dumps({'total': counts, 'frontend/src/a.ts': counts}))
            lcov.write_text('SF:frontend/src/a.ts\nend_of_record\n')
            with self.assertRaises(ValueError):
                GATE.verify_consistency(summary, lcov, 'frontend')

    def test_TOOL_02_jacoco_root_branch_counter_does_not_hide_missing_line_records(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'report.xml'
            root = '<counter type="LINE" covered="1" missed="0"/><counter type="BRANCH" covered="1" missed="1"/>'
            prefix = '<report><package name="sample"><sourcefile name="Example.java">'
            suffix = root + '</sourcefile></package>' + root + '</report>'
            report.write_text(prefix + '<line nr="1" ci="1" mi="0"/>' + suffix)
            with self.assertRaises(ValueError):
                GATE.verify_consistency(report, report, 'backend')
            report.write_text(prefix + '<line nr="1" ci="1" mi="0" cb="1" mb="1"/>' + suffix)
            GATE.verify_consistency(report, report, 'backend')
