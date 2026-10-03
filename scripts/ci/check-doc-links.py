#!/usr/bin/env python3
"""Check relative Markdown file links against Git's index, not local-only files.

Inline links only; external URLs, reference-style links and heading anchors are not checked.
"""
import re
import subprocess
import sys
import posixpath
from urllib.parse import unquote


def check(files):
    errors = []
    count = 0
    for path, body in files.items():
        if not path.endswith('.md'):
            continue
        # Ignore examples in fenced blocks.
        body = re.sub(r'(?ms)^```.*?^```[^\n]*', '', body)
        for dest in re.findall(r'\[[^\]]*\]\(([^)]+)\)', body):
            dest = unquote(dest.split('#', 1)[0].strip('<>'))
            if not dest or re.match(r'^[a-zA-Z][\w+.-]*:', dest):
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), dest))
            count += 1
            if target not in files and not any(p.startswith(target.rstrip('/') + '/') for p in files):
                errors.append(f'{path}: missing tracked target {target}')
    return count, errors


def main():
    paths = subprocess.check_output(['git', 'ls-files', '-z']).decode().split('\0')
    files = {}
    for p in filter(None, paths):
        files[p] = subprocess.check_output(['git', 'show', ':' + p]).decode(errors='replace') if p.endswith('.md') else ''
    count, errors = check(files)
    print(f'Document file links: {count}; failures: {len(errors)}')
    print('\n'.join(errors)) if errors else None
    return bool(errors)


if __name__ == '__main__':
    sys.exit(main())
