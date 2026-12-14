import json
import os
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
CATALOG_MIGRATIONS = "backend/external-concert-catalog/src/main/resources/db/catalog-migration"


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

    def test_spec_names_accept_a_requirement_id_prefix_linked_as_a_label(self):
        name = "uses the system clock when practice runs standalone"
        self.write("backend/src/test/TimeControllerTest.java",
                   f'@DisplayName("UIR-CLOCK-01 {name}")\n')
        self.write("docs/UI_RESTRUCTURE_PLAN.md",
                   f"`TimeControllerTest` ‘UIR-CLOCK-01’: `{name}`\n")
        self.snapshot(self.base)
        result = self.run_script(ROOT / SPEC, "--base", self.base)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_spec_names_reject_a_prefixed_name_when_the_id_is_not_in_that_doc(self):
        name = "uses the system clock when practice runs standalone"
        title = f"UIR-CLOCK-01 {name}"
        self.write("backend/src/test/TimeControllerTest.java", f'@DisplayName("{title}")\n')
        self.write("docs/UI_RESTRUCTURE_PLAN.md", f"‘UIR-CLOCK-010’: `{name}`\n")
        self.write("docs/requirements.md", "‘UIR-CLOCK-01’\n")
        self.snapshot(self.base)
        result = self.run_script(ROOT / SPEC, "--base", self.base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"Missing from docs/**/*.md: {title}"])

    def test_spec_names_require_all_prefixed_ids_in_the_same_doc(self):
        missing = "UIR-PT-04 UIR-CLOCK-01 keeps the screen available"
        self.write("frontend/new.test.ts", f"""it('UIR-PT-04 AGG-19 shows both results', () => {{}});
it('{missing}', () => {{}});
""")
        self.write("docs/nested/spec.md",
                   "‘UIR-PT-04’, ‘AGG-19’: `shows both results`, `keeps the screen available`\n")
        self.write("docs/requirements.md", "‘UIR-CLOCK-01’: `Keeps the screen available`\n")
        self.snapshot(self.base)
        result = self.run_script(ROOT / SPEC, "--base", self.base)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"Missing from docs/**/*.md: {missing}"])

    def test_spec_names_reports_static_template_and_modified_titles(self):
        self.write("frontend/new.test.ts", """it(`static title`, () => {});
it.only("focused it", () => {});
test.skip('skipped test', () => {});
test.only('focused test', () => {});
test(`dynamic ${value}`, () => {});
""")
        self.git("add", "frontend/new.test.ts")
        result = self.run_script(ROOT / SPEC, "--staged")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(set(result.stdout.splitlines()), {
            f"Missing from docs/**/*.md: {title}"
            for title in ("static title", "focused it", "skipped test", "focused test")
        })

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

    def test_migration_numbers_check_each_location_separately(self):
        self.write(f"{CATALOG_MIGRATIONS}/V1__catalog_base.sql", "SELECT 1;\n")
        base = self.snapshot(self.base)
        self.write(f"{CATALOG_MIGRATIONS}/V2__catalog_next.sql", "SELECT 1;\n")
        self.write(f"{CATALOG_MIGRATIONS}/V10__catalog_later.sql", "SELECT 1;\n")
        self.write("practice-game/src/main/resources/db/migration/V1__practice.sql", "SELECT 1;\n")
        self.git("add", "--all")
        for options in ((), ("--staged",)):
            with self.subTest(options=options):
                result = self.run_script(ROOT / MIGRATION, "--base", base, *options)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_migration_numbers_reject_duplicates_in_the_catalog_location(self):
        self.write(f"{CATALOG_MIGRATIONS}/V1__first.sql", "SELECT 1;\n")
        self.write(f"{CATALOG_MIGRATIONS}/V01__duplicate.sql", "SELECT 1;\n")
        result = self.run_script(ROOT / MIGRATION, "--base", self.base)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Duplicate migration version 1", result.stdout)
        self.assertIn("V1__first.sql", result.stdout)
        self.assertIn("V01__duplicate.sql", result.stdout)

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

    def test_hook_allows_git_in_a_directory_that_does_not_exist_yet(self):
        target = self.repo.parent / "future repo"
        for command in (
            f'mkdir -p "{target}" && cd "{target}" && git init && git commit -m fixture',
            f'git -C "{target}" commit -m fixture',
        ):
            with self.subTest(command=command):
                self.assertIsNone(self.run_hook(command))
        target.mkdir()
        self.assertIsNone(self.run_hook("git commit -m fixture", cwd=target))

    def test_hook_denies_push_in_shell_wrappers(self):
        for command in (
            f'(cd "{self.repo}" && git push)',
            f'cd "{self.repo}"; git push',
            f'{{ cd "{self.repo}" && git push; }}',
            f'if true; then cd "{self.repo}" && git push; fi',
            f'if false; then true; else cd "{self.repo}" && git push; fi',
            f'for value in 1; do cd "{self.repo}" && git push; done',
            f'time git -C "{self.repo}" push',
            f'exec git -C "{self.repo}" push',
            f"""bash -c 'cd "{self.repo}" && git push'""",
            f"""sh -c 'git -C "{self.repo}" push'""",
        ):
            with self.subTest(command=command):
                self.assert_denied(self.run_hook(command, cwd=self.repo.parent), VERIFY)

    def test_hook_gates_push_behind_sudo_nohup_and_env_options(self):
        for command in (
            "sudo git push",
            "nohup git push",
            "env -u FIXTURE git push",
            "env -i git push",
            "env FIXTURE=value git push",
            "sudo nohup env -u FIXTURE -i FIXTURE=value git push",
            "git --work-tree . push",
            "git --git-dir .git push",
            "git --git-dir .git --work-tree . push",
        ):
            with self.subTest(command=command):
                self.assert_denied(self.run_hook(command), VERIFY)

    def test_hook_gates_push_into_a_new_subdirectory_of_a_repository(self):
        for command in (
            'mkdir -p "future/subdir" && cd "future/subdir" && git push',
            'git -C "future/subdir" push',
        ):
            with self.subTest(command=command):
                self.assert_denied(self.run_hook(command), VERIFY)

    def verify(self, env=None, cwd=None):
        return subprocess.run(["bash", str(ROOT / VERIFY)], cwd=cwd or self.repo, env=env,
                              capture_output=True, text=True, check=False)

    def stub_verify_commands(self):
        bin_dir = self.repo.parent / "bin"
        bin_dir.mkdir()
        log = bin_dir / "commands"
        python = bin_dir / "python3"
        python.write_text(r"""#!/bin/bash
printf '%s\n' "$*" >> "$COMMAND_LOG"
if [[ $1 == -c ]]; then
    printf 'fixture\n'
elif [[ $1 == -m && $2 == venv ]]; then
    mkdir -p "$3/bin"
    ln -s "$0" "$3/bin/python"
    ln -s "$0" "$3/bin/diff-cover"
elif [[ $1 == practice-game/tests/evidence.py && $2 == practice-game ]]; then
    printf '{}\n' > "$2/evidence.json"
    printf '{}\n' > "$2/inventory.json"
fi
""", encoding="utf-8")
        python.chmod(0o755)
        for tool in ("gitleaks", "docker", "java", "openssl", "curl", "keytool",
                     "helm", "terraform"):
            (bin_dir / tool).symlink_to(python)
        uname = bin_dir / "uname"
        uname.write_text(r"""#!/bin/bash
case "$1" in
    -s) printf '%s\n' "$FAKE_UNAME_S" ;;
    -m) printf '%s\n' "$FAKE_UNAME_M" ;;
    *) exit 2 ;;
esac
""", encoding="utf-8")
        uname.chmod(0o755)
        env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                   COMMAND_LOG=str(log), FAKE_UNAME_S="Linux", FAKE_UNAME_M="x86_64")
        env.pop("VERIFY_LOCAL_PLATFORM", None)
        return env, log

    def test_verify_local_backend_runs_the_ci_gradle_check(self):
        env, log = self.stub_verify_commands()
        self.write("scripts/ci/requirements-coverage.txt", "")
        self.write("backend/gradlew", '#!/bin/bash\nprintf "gradle %s\\n" "$*" >> "$COMMAND_LOG"\n')
        (self.repo / "backend/gradlew").chmod(0o755)
        base = self.snapshot(self.base)
        self.write("backend/example.txt", "backend change\n")
        self.snapshot(base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        result = self.verify(env)
        commands = log.read_text(encoding="utf-8").splitlines()
        self.assertIn("gradle check", commands)
        self.assertTrue(any("coverage-gate.py --module backend " in command for command in commands))
        self.assertTrue(any("--fail-under 95" in command for command in commands))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_verify_local_runs_ci_helper_tests_when_scripts_ci_changes(self):
        env, log = self.stub_verify_commands()
        self.write("scripts/ci/requirements-rollout.txt", "")
        self.snapshot(self.base)
        result = self.verify(env)
        self.assertIn("PASS CI helper tests", result.stdout)
        commands = log.read_text(encoding="utf-8").splitlines()
        helper_calls = [command for command in commands if
                        "run-safe-unit-tests.py --start-directory scripts/ci/tests --pattern test_*.py" in command]
        self.assertEqual(len(helper_calls), 1, commands)
        report = Path(helper_calls[0].rsplit(" --output ", 1)[1])
        self.assertTrue(report.is_absolute())
        self.assertFalse(report.resolve().is_relative_to(self.repo.resolve()))
        self.assertFalse(report.exists())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_verify_local_runs_only_queue_pin_tests_off_linux(self):
        env, log = self.stub_verify_commands()
        self.write("scripts/ci/requirements-rollout.txt", "")
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        self.write("scripts/load/example.txt", "queue change\n")
        self.snapshot(base)
        prefix = "run-safe-unit-tests.py --start-directory scripts/load/tests --pattern "
        for system, machine, patterns in (
                ("Linux", "x86_64", ["test_*.py"]),
                ("Darwin", "arm64", ["test_phase7_redis_*.py", "test_phase7_bounded_capacity_local.py"])):
            log.write_text("", encoding="utf-8")
            result = self.verify(dict(env, FAKE_UNAME_S=system, FAKE_UNAME_M=machine))
            commands = log.read_text(encoding="utf-8").splitlines()
            ran = [c.split(prefix, 1)[1].split(" ", 1)[0] for c in commands if prefix in c]
            self.assertEqual(ran, patterns, (system, machine, commands))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SKIP Other Phase 7 runner tests", result.stdout)

    def test_verify_local_runs_the_rollout_guard_only_on_linux(self):
        env, log = self.stub_verify_commands()
        self.write("scripts/ci/requirements-rollout.txt", "")
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        self.write("deploy/example.txt", "deploy change\n")
        self.snapshot(base)
        guard = "--pattern test_phase7_rollout_guard.py"
        for system, machine, runs in (("Linux", "x86_64", True), ("Darwin", "arm64", False)):
            log.write_text("", encoding="utf-8")
            result = self.verify(dict(env, FAKE_UNAME_S=system, FAKE_UNAME_M=machine))
            commands = log.read_text(encoding="utf-8")
            self.assertEqual(guard in commands, runs, (system, commands))
            self.assertIn("--pattern test_phase7_tracing_helm.py", commands)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("SKIP Phase 7 rollout guard tests", result.stdout)

    def test_verify_local_runs_ci_helper_tests_when_their_inputs_change(self):
        env, log = self.stub_verify_commands()
        self.write("backend/gradlew", "#!/bin/bash\nexit 0\n")
        (self.repo / "backend/gradlew").chmod(0o755)
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        for path in (
            "scripts/aws/nested/example.sh",
            "observability/aws/nested/example.yml",
            "infra/aws/nested/example.tf",
            ".github/workflows/aws-images.yml",
            "backend/src/main/resources/application.yml",
        ):
            with self.subTest(path=path):
                log.write_text("", encoding="utf-8")
                self.write(path, "# fixture\n")
                self.snapshot(base)
                result = self.verify(env)
                (self.repo / path).unlink()
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(
                    "run-safe-unit-tests.py --start-directory scripts/ci/tests --pattern ",
                    log.read_text(encoding="utf-8"),
                )

    def test_verify_local_reuses_the_local_docker_tag(self):
        env, log = self.stub_verify_commands()
        self.write("backend/gradlew", "#!/bin/bash\nexit 0\n")
        (self.repo / "backend/gradlew").chmod(0o755)
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        builds = []
        for contents in ("first change\n", "second change\n"):
            self.write("backend/example.txt", contents)
            base = self.snapshot(base)
            log.write_text("", encoding="utf-8")
            result = self.verify(env)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("PASS Backend Docker image build", result.stdout)
            builds.append([
                command for command in log.read_text(encoding="utf-8").splitlines()
                if command.startswith("build ") and command.endswith(" ./backend")
            ])
        self.assertEqual(len(builds[0]), 1)
        self.assertEqual(builds[0], builds[1])

    def test_verify_local_writes_the_stamp_after_practice_evidence_runs(self):
        env, _ = self.stub_verify_commands()
        shutil.copyfile(ROOT / ".gitignore", self.repo / ".gitignore")
        self.write("backend/gradlew", "exit 0\n")
        self.write("practice-game/tests/verify.sh", "exit 0\n")
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        self.write("practice-game/example.txt", "practice change\n")
        head = self.snapshot(base)

        result = self.verify(env)

        self.assertIn("PASS Practice-game evidence", result.stdout)
        for name in ("evidence.json", "inventory.json"):
            self.assertTrue((self.repo / "practice-game" / name).is_file())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS summary", result.stdout)
        self.assertEqual((self.repo / ".git/verify-local.ok").read_text(encoding="utf-8").strip(), head)

    def test_verify_local_skips_practice_host_network_fixtures_off_linux(self):
        env, log = self.stub_verify_commands()
        shutil.copyfile(ROOT / ".gitignore", self.repo / ".gitignore")
        self.write("backend/gradlew", "exit 0\n")
        self.write("practice-game/tests/verify.sh", "exit 1\n")
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        self.write("practice-game/example.txt", "practice change\n")
        head = self.snapshot(base)

        result = self.verify(dict(env, FAKE_UNAME_S="Darwin", FAKE_UNAME_M="arm64"))

        self.assertIn("PASS Practice-game tests and bootJar", result.stdout)
        self.assertIn("SKIP Practice-game HTTP and image fixtures", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.repo / ".git/verify-local.ok").read_text(encoding="utf-8").strip(), head)

    def test_verify_local_selects_practice_for_shared_build_inputs(self):
        env, _ = self.stub_verify_commands()
        shutil.copyfile(ROOT / ".gitignore", self.repo / ".gitignore")
        wrapper = "#!/bin/bash\nexit 0\n"
        self.write("backend/gradlew", wrapper)
        (self.repo / "backend/gradlew").chmod(0o755)
        self.write("practice-game/tests/verify.sh", "exit 0\n")
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)

        for path, contents in (
            (f"{MIGRATIONS}/V5__practiceExtra.sql", "SELECT 1;\n"),
            (".dockerignore", "ignored-fixture\n"),
            ("backend/gradlew", wrapper + "# wrapper changed\n"),
            ("backend/gradle/wrapper/gradle-wrapper.properties", "# wrapper changed\n"),
        ):
            with self.subTest(path=path):
                self.write(path, contents)
                self.snapshot(base)
                result = self.verify(env)
                if path == "backend/gradlew":
                    self.write(path, wrapper)
                else:
                    (self.repo / path).unlink()
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("PASS Practice-game HTTP and image fixtures", result.stdout)
                if path.startswith("backend/gradle"):
                    self.assertIn("PASS External concert catalog", result.stdout)

    def test_verify_local_ignores_a_platform_override_env(self):
        env, log = self.stub_verify_commands()
        shutil.copyfile(ROOT / ".gitignore", self.repo / ".gitignore")
        self.write("backend/gradlew", "exit 0\n")
        self.write("scripts/ci/requirements-rollout.txt", "")
        base = self.snapshot(self.base)
        self.git("update-ref", "refs/remotes/origin/develop", base)
        self.write("practice-game/tests/verify.sh", "exit 0\n")
        self.write("scripts/ci/helper.py", "# helper change\n")
        self.write("scripts/load/example.txt", "queue change\n")
        head = self.snapshot(base)

        result = self.verify(dict(env, VERIFY_LOCAL_PLATFORM="Darwin-arm64"))

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with self.subTest(check="practice"):
            self.assertIn("PASS Practice-game HTTP and image fixtures", result.stdout)
            self.assertIn("PASS Practice-game evidence", result.stdout)
        commands = log.read_text(encoding="utf-8").splitlines()
        for directory in ("scripts/ci/tests", "scripts/load/tests"):
            with self.subTest(directory=directory):
                prefix = f"run-safe-unit-tests.py --start-directory {directory} --pattern test_*.py "
                self.assertTrue(any(prefix in command for command in commands), commands)
        self.assertEqual((self.repo / ".git/verify-local.ok").read_text(encoding="utf-8").strip(), head)

    def test_verify_local_writes_stamp_only_on_full_pass(self):
        head = self.snapshot(self.base)
        stamp = self.repo / ".git/verify-local.ok"
        result = self.verify(cwd=self.repo / "frontend")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(stamp.read_text(encoding="utf-8").strip(), head)

        self.write("docs/dirty.md", "Uncommitted change\n")
        result = self.verify()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(stamp.exists())


if __name__ == "__main__":
    unittest.main()
