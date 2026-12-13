import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
SPEC = "scripts/ci/check-spec-test-names.py"
MIGRATION = "scripts/ci/check-migration-numbers.py"
VERIFY = "scripts/ci/verify-local.sh"
HOOK = ROOT / "scripts/agent-hooks/pre-bash.py"
MIGRATIONS = "backend/src/main/resources/db/migration"


class VerifyLocalTest(unittest.TestCase):
    """GH-01, GH-02 and GH-03 acceptance tests."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name) / "target worktree"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.write(f"{MIGRATIONS}/V10__base.sql", "SELECT 1;\n")
        self.write("frontend/example.test.ts", "it('existing name', () => {});\n")
        self.base = self.snapshot()
        self.git("update-ref", "refs/remotes/origin/develop", self.base)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def write(self, name, contents):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")

    def snapshot(self, parent=None):
        self.git("add", "--all")
        args = ["-p", parent] if parent else []
        sha = self.git("commit-tree", self.git("write-tree"), *args, "-m", "Fixture")
        self.git("update-ref", "HEAD", sha)
        return sha

    def run_script(self, script, *args, payload=None, cwd=None):
        return subprocess.run(
            [sys.executable, str(script), *args], cwd=cwd or self.repo,
            input=payload, capture_output=True, text=True, check=False,
        )

    def run_hook(self, command, cwd=None):
        for script in (SPEC, MIGRATION, VERIFY):
            if (ROOT / script).is_file():
                target = self.repo / script
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / script, target)
        result = self.run_script(HOOK, payload=json.dumps({
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "cwd": str(cwd or self.repo),
        }))
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def assert_denied(self, output, reason):
        self.assertIn("hookSpecificOutput", output or {})
        decision = output["hookSpecificOutput"]
        self.assertEqual(decision["hookEventName"], "PreToolUse")
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn(reason, decision["permissionDecisionReason"])

    def add_tests(self):
        self.write("backend/src/test/Example.java", '@DisplayName("새 Java 테스트")\n')
        self.write("frontend/example.test.ts", """it('existing name', () => {
  expect(true).toBe(true);
});
it("Vitest name", () => {});
it.each([[fixture(1)]])(
  'table row %s',
  () => {},
);
""")
        self.write("frontend/e2e/example.spec.ts", "test('browser name', async () => {});\n")
        self.write("frontend/node_modules/example.js", "test('dependency name', () => {});\n")
        self.write("frontend/build/example.js", "test('generated name', () => {});\n")
        self.git("add", "-f", "frontend/node_modules", "frontend/build")
        return ("새 Java 테스트", "Vitest name", "table row %s", "browser name")

    def test_spec_names_reports_added_test_names_missing_from_docs(self):
        expected_names = self.add_tests()
        self.snapshot(self.base)
        result = self.run_script(ROOT / SPEC, "--base", self.base)
        self.assertEqual(result.returncode, 1, result.stderr)
        for name in expected_names:
            self.assertIn(name, result.stdout)
        for name in ("existing name", "dependency name", "generated name"):
            self.assertNotIn(name, result.stdout)

    def test_spec_names_passes_when_every_added_name_is_documented(self):
        names = self.add_tests()
        self.git("add", "--all")
        self.git("add", "-f", "frontend/build", "frontend/node_modules")
        self.write("docs/nested/spec.md", "\n".join(names))
        self.write("frontend/e2e/example.spec.ts", "test('unstaged name', () => {});\n")
        result = self.run_script(ROOT / SPEC, "--staged")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_migration_numbers_reject_duplicate_versions(self):
        self.write(f"{MIGRATIONS}/V11__first.sql", "SELECT 1;\n")
        self.write(f"{MIGRATIONS}/V011__duplicate.sql", "SELECT 2;\n")
        result = self.run_script(ROOT / MIGRATION, "--base", self.base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("V11__first.sql", result.stdout)
        self.assertIn("V011__duplicate.sql", result.stdout)

    def test_migration_numbers_reject_a_new_version_not_above_the_base(self):
        self.write(f"{MIGRATIONS}/V9__too_low.sql", "SELECT 1;\n")
        self.snapshot(self.base)
        result = self.run_script(ROOT / MIGRATION, "--base", self.base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("V9__too_low.sql", result.stdout)
        self.assertIn("10", result.stdout)

    def test_hook_denies_commit_when_staged_checks_fail(self):
        self.write("frontend/new.test.ts", "test('undocumented staged name', () => {});\n")
        self.git("add", "frontend/new.test.ts")
        command = f'cd "{self.repo}" && git commit -m "fixture"'
        self.assert_denied(self.run_hook(command, cwd=self.repo.parent), "undocumented staged name")
        self.write("docs/spec.md", "undocumented staged name\n")
        self.assertIsNone(self.run_hook(command, cwd=self.repo.parent))
        self.write(f"{MIGRATIONS}/V9__staged.sql", "SELECT 1;\n")
        self.assertIsNone(self.run_hook(command, cwd=self.repo.parent))
        self.git("add", f"{MIGRATIONS}/V9__staged.sql")
        self.assert_denied(self.run_hook(command, cwd=self.repo.parent), "V9__staged.sql")

    def test_hook_denies_push_without_a_matching_stamp(self):
        command = f'git -C "{self.repo}" push origin HEAD'
        self.assert_denied(self.run_hook(command, cwd=self.repo.parent), "scripts/ci/verify-local.sh")
        self.write(".git/verify-local.ok", "stale\n")
        self.assert_denied(self.run_hook(command, cwd=self.repo.parent), "scripts/ci/verify-local.sh")
        self.write(".git/verify-local.ok", self.base + "\n")
        self.assert_denied(self.run_hook("git commit -m fixture && git push"), "scripts/ci/verify-local.sh")

    def test_hook_allows_push_with_a_matching_stamp(self):
        self.write(".git/verify-local.ok", self.base + "\n")
        self.assertIsNone(self.run_hook("git push"))

    def test_hook_ignores_non_git_commands(self):
        for command in ("ls", 'echo "git push"', "echo '&&' git push", "cat <<'EOF'\ngit push\nEOF\n"):
            with self.subTest(command=command):
                self.assertIsNone(self.run_hook(command))

    def test_verify_local_writes_stamp_only_on_full_pass(self):
        for script in (SPEC, MIGRATION, "scripts/ci/check-doc-links.py"):
            self.write(script, (ROOT / script).read_text(encoding="utf-8"))
        head = self.snapshot(self.base)
        stamp = self.repo / ".git/verify-local.ok"

        def verify():
            return subprocess.run(["bash", str(ROOT / VERIFY)], cwd=self.repo,
                                  capture_output=True, text=True, check=False)

        result = verify()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(stamp.read_text(encoding="utf-8").strip(), head)

        self.write("docs/dirty.md", "Uncommitted change\n")
        result = verify()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(stamp.exists())


if __name__ == "__main__":
    unittest.main()
