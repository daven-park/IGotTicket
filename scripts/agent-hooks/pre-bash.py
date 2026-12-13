#!/usr/bin/env python3
"""Check direct Git commit and push commands before Claude Code runs Bash."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys


SHELL_TOKEN = re.compile(
    r"""(?P<separator>\n|&&|\|\||[;|&])|(?P<heredoc><<-?(?!<))|<<<|"""
    r"""(?P<comment>\#[^\n]*)|(?P<open>\((?!\())|"""
    r"""(?P<word>(?:'[^']*'|"(?:\\.|[^"\\])*"|\\[^\n]|[^\s'";|&\\<])+)"""
)
WRAPPERS = {"{", "then", "do", "else", "time", "exec", "command", "env", "sudo", "nohup"}
SPEC = "scripts/ci/check-spec-test-names.py"
MIGRATIONS = "scripts/ci/check-migration-numbers.py"
VERIFY = "scripts/ci/verify-local.sh"


def shell_commands(command):
    """Keep quoted operators and heredoc text out of the command separators."""
    words = []
    heredocs = []
    heredoc = None
    offset = 0
    subshells = 0
    while match := SHELL_TOKEN.search(command, offset):
        offset = match.end()
        if match["heredoc"]:
            heredoc = match["heredoc"]
        elif match["open"] and not words and not heredoc:
            subshells += 1
            yield [], "("
        elif match["word"]:
            raw = match["word"]
            # In a subshell the closing parenthesis can touch the last argument.
            closing = re.search(r"(?<!\\)\)+$", raw) if subshells and not heredoc else None
            count = min(len(closing[0]), subshells) if closing else 0
            if count:
                raw = raw[:-count]
            decoded = shlex.split(raw)
            if heredoc:
                heredocs.append((decoded[0], heredoc == "<<-"))
                heredoc = None
            else:
                words.extend(decoded)
            if count:
                yield words, ")"
                words = []
                for _ in range(count - 1):
                    yield [], ")"
                subshells -= count
        elif match["separator"]:
            if words:
                yield words, match["separator"]
                words = []
            if match["separator"] == "\n":
                for delimiter, strip_tabs in heredocs:
                    while offset < len(command):
                        line, newline, _ = command[offset:].partition("\n")
                        offset += len(line) + len(newline)
                        if (line.lstrip("\t") if strip_tabs else line) == delimiter:
                            break
                heredocs.clear()
    if words:
        yield words, ""


def git_actions(command, cwd):
    outer_directories = []
    for words, separator in shell_commands(command.replace("\\\n", "")):
        if separator == "(":
            outer_directories.append(cwd)
        while words and (re.match(r"^[A-Za-z_]\w*=", words[0]) or words[0] in WRAPPERS):
            wrapper = words[0]
            words = words[1:]
            if wrapper == "env":
                while words and words[0] in {"-u", "-i"}:
                    words = words[2:] if words[0] == "-u" else words[1:]
                if words[:1] == ["--"]:
                    words = words[1:]
        if words[:1] == ["cd"] and len(words) == 2 and separator in {"&&", ";", "\n"}:
            cwd = cwd / os.path.expandvars(os.path.expanduser(words[1]))
        elif words:
            executable = Path(words[0]).name
            if executable in {"bash", "sh"} and len(words) >= 3 and words[1] == "-c":
                yield from git_actions(words[2], cwd)
            elif executable == "git":
                yield from git_command(words[1:], cwd)
        if separator == ")":
            cwd = outer_directories.pop()


def git_command(words, target):
    args = iter(words)
    for arg in args:
        if arg == "-C":
            directory = next(args, "")
            target = target / os.path.expandvars(os.path.expanduser(directory))
        elif arg in {"-c", "--config-env", "--work-tree", "--git-dir"}:
            next(args, None)
        elif not arg.startswith("-"):
            if arg in {"commit", "push"}:
                yield target, arg
            break


def run(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=30)


def git_output(cwd, *args):
    result = run(cwd, "git", *args)
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))


def check_commit(root):
    checks = (
        (("git", "diff", "--cached", "--check"), "Fix whitespace in the staged diff."),
        ((sys.executable, SPEC, "--staged"), "Document the new test names in docs/**/*.md."),
        ((sys.executable, MIGRATIONS, "--base", "origin/develop", "--staged"),
         "Check origin/develop and assign a unique version above the maximum for each Flyway location."),
    )
    for command, guidance in checks:
        result = run(root, *command)
        if result.returncode:
            # git diff --check can echo a staged line. Report the check name only.
            detail = result.stdout.strip() if command[0] == sys.executable else ""
            return f"{' '.join(command[1:])} failed. {guidance} {detail}".rstrip()
    return None


def check_push(root):
    git_dir = git_output(root, "rev-parse", "--absolute-git-dir")
    head = git_output(root, "rev-parse", "--verify", "HEAD")
    if git_dir and head:
        try:
            if (Path(git_dir) / "verify-local.ok").read_text(encoding="utf-8").strip() == head:
                return None
        except (OSError, UnicodeError):
            pass
    return f"Missing or stale verification for this HEAD. Run {VERIFY} in {root} before pushing."


def main():
    payload = json.load(sys.stdin)
    command = payload.get("tool_input", {}).get("command", "")
    cwd = Path(payload.get("cwd") or os.getcwd())
    messages = []
    commit_targets = set()
    for directory, action in git_actions(command, cwd):
        try:
            while directory != directory.parent and not directory.is_dir():
                directory = directory.parent
            top = git_output(directory, "rev-parse", "--show-toplevel")
            if not top:
                continue
            root = Path(top)
            required = (SPEC, MIGRATIONS) if action == "commit" else (VERIFY,)
            if any(not (root / script).is_file() for script in required):
                messages.append(f"Local Git checks for {action} are unavailable in {root}.")
                continue
            if action == "commit":
                commit_targets.add(root)
                reason = check_commit(root)
            elif root in commit_targets:
                reason = f"Run the commit separately, then run {VERIFY} before pushing the new HEAD."
            else:
                reason = check_push(root)
        except FileNotFoundError as error:
            if error.filename == str(directory):
                continue
            reason = f"A command required for Git {action} checks could not be started in {directory}."
        except (OSError, subprocess.TimeoutExpired):
            reason = f"A Git {action} check failed to run or timed out in {directory}."
        if reason:
            deny(reason)
            return
    if messages:
        print(json.dumps({"systemMessage": " ".join(messages)}))


if __name__ == "__main__":
    main()
