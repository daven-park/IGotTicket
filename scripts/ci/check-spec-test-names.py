#!/usr/bin/env python3
"""Require newly added test titles to appear in a Markdown spec."""
import argparse
from collections import Counter
from pathlib import Path
import re
import subprocess


IGNORED = {"node_modules", "build", "dist", "out", "target", "coverage",
           ".next", ".gradle", "test-results", "playwright-report"}
JAVASCRIPT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}
TOKENS = re.compile(
    r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`"""
    r"""|[\w$]+|[^\s]"""
)
REQUIREMENT_ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+"
REQUIREMENT_PREFIX = re.compile(rf"(?:{REQUIREMENT_ID}(?: +|\Z))+")
DOCUMENT_ID = re.compile(rf"(?<![\w-]){REQUIREMENT_ID}(?![\w-])")


def git(*args):
    return subprocess.check_output(["git", *args])


def close_parenthesis(tokens, opening):
    depth = 1
    for index in range(opening + 1, len(tokens)):
        if tokens[index] == "(":
            depth += 1
        elif tokens[index] == ")":
            depth -= 1
            if depth == 0:
                return index
    return len(tokens)


def test_names(path, source):
    suffix = Path(path).suffix
    if suffix not in JAVASCRIPT and suffix != ".java":
        return
    tokens = [token for token in TOKENS.findall(source)
              if not token.startswith(("//", "/*"))]
    for index, token in enumerate(tokens):
        if suffix == ".java":
            if token != "DisplayName" or tokens[index - 1:index] != ["@"]:
                continue
        elif token not in {"it", "test"} or tokens[index - 1:index] == ["."]:
            continue

        opening = index + 1
        if suffix != ".java":
            if tokens[opening:opening + 2] in ([".", "only"], [".", "skip"]):
                opening += 2
            if tokens[opening:opening + 3] == [".", "each", "("]:
                opening = close_parenthesis(tokens, opening + 2) + 1
        if tokens[opening:opening + 1] != ["("] or opening + 1 >= len(tokens):
            continue
        title = tokens[opening + 1]
        quotes = ('"',) if suffix == ".java" else ('"', "'", "`")
        end = tokens[opening + 2:opening + 3]
        if title.startswith("`") and re.search(r"(?<!\\)(?:\\\\)*\$\{", title):
            continue
        if len(title) > 2 and title.startswith(quotes) and end in ([","], [")"]):
            yield re.sub(r"""\\([\\'"`$])""", r"\1", title[1:-1])


def added_names(before, after, staged):
    diff = ["--cached"] if staged else [before, after]
    fields = git("diff", "--name-status", "-z", "--no-relative", "--find-renames",
                 "--diff-filter=AMRT", *diff, "--").split(b"\0")
    names = set()
    entries = iter(fields[:-1])
    for status in entries:
        old_path = path = next(entries).decode("utf-8", errors="surrogateescape")
        if status.startswith(b"R"):
            path = next(entries).decode("utf-8", errors="surrogateescape")
        parts = Path(path)
        if IGNORED.intersection(parts.parts) or parts.suffix not in JAVASCRIPT | {".java"}:
            continue
        new_source = git("cat-file", "blob", f"{after}:{path}").decode("utf-8", errors="replace")
        previous = Counter()
        if status != b"A":
            old_source = git("cat-file", "blob", f"{before}:{old_path}").decode("utf-8", errors="replace")
            previous.update(test_names(old_path, old_source))
        names.update(Counter(test_names(path, new_source)) - previous)
    return names


def is_documented(name, document, document_ids):
    if name in document:
        return True
    prefix = REQUIREMENT_PREFIX.match(name)
    if not prefix or prefix.end() == len(name):
        return False
    return name[prefix.end():] in document and document_ids.issuperset(prefix[0].split())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--base")
    mode.add_argument("--staged", action="store_true")
    args = parser.parse_args()

    root = Path(git("rev-parse", "--show-toplevel").decode().rstrip("\n"))
    before = "HEAD" if args.staged else git("merge-base", args.base, "HEAD").decode().strip()
    missing = added_names(before, "" if args.staged else "HEAD", args.staged)
    for path in (root / "docs").rglob("*.md"):
        if not missing:
            break
        if path.is_file():
            document = path.read_text(encoding="utf-8", errors="replace")
            document_ids = set(DOCUMENT_ID.findall(document))
            missing = {name for name in missing if not is_documented(name, document, document_ids)}
    for name in sorted(missing):
        print(f"Missing from docs/**/*.md: {name}")
    return int(bool(missing))


if __name__ == "__main__":
    raise SystemExit(main())
