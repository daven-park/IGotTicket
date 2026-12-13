#!/usr/bin/env python3
"""Check for duplicate or out-of-order Flyway migration versions."""
import argparse
from collections import defaultdict
from pathlib import Path, PurePosixPath
import re
import subprocess


DIRECTORIES = (
    "backend/src/main/resources/db/migration",
    "practice-game/src/main/resources/db/migration",
    "backend/external-concert-catalog/src/main/resources/db/catalog-migration",
)
VERSION = re.compile(r"V([0-9]+(?:[._][0-9]+)*)__.+\.sql")


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8", errors="replace")


def versions(paths):
    for path in paths:
        match = VERSION.fullmatch(PurePosixPath(path).name)
        if match:
            numbers = [int(number) for number in re.split(r"[._]", match[1])]
            while len(numbers) > 1 and numbers[-1] == 0:
                numbers.pop()
            yield path, tuple(numbers)


def location_errors(current, added, base):
    highest = max((version for _, version in versions(base)), default=None)
    by_version = defaultdict(set)
    for path, version in versions(current):
        by_version[version].add(path)
    for path, version in versions(added):
        if highest is not None and version <= highest:
            maximum = ".".join(map(str, highest))
            yield f"{path}: new migration version must be above base maximum {maximum}"
    for version, paths in by_version.items():
        if len(paths) > 1:
            number = ".".join(map(str, version))
            yield f"Duplicate migration version {number}: {', '.join(sorted(paths))}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--staged", action="store_true", help="inspect the index for pre-commit checks")
    args = parser.parse_args()

    root = git("rev-parse", "--show-toplevel").rstrip("\n")
    base = git("rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}").strip()
    fork = git("merge-base", base, "HEAD").strip()

    def tree_paths(revision, directory):
        return set(filter(None, git("-C", root, "ls-tree", "-r", "--name-only", "-z",
                                    revision, "--", directory).split("\0")))

    errors = []
    for directory in DIRECTORIES:
        index_options = ["--cached"]
        if not args.staged and (Path(root) / directory).is_dir():
            index_options.extend(("--others", "--exclude-standard"))
        current = set(filter(None, git("-C", root, "ls-files", "-z", *index_options,
                                       "--", f":(top){directory}/").split("\0")))
        if not args.staged:
            current = {path for path in current if (Path(root) / path).is_file()}
        candidates = current if args.staged else current | tree_paths("HEAD", directory)
        added = candidates - tree_paths(fork, directory)
        errors.extend(location_errors(current, added, tree_paths(base, directory)))

    for error in sorted(errors):
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
