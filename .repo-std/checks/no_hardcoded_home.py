#!/usr/bin/env python3
"""A tracked file must not hardcode a user's home directory.

Paths into a home directory are written with `$HOME`, `~`, or the language's
equivalent so the repository works for any user name. Placeholder names such as
`/home/someone` in test fixtures are allowed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _lib import owned_files, report, repo_root  # noqa: E402

HOME_PATH = re.compile(r"(?<![A-Za-z0-9._-])/(?:Users|home)/([A-Za-z0-9._-]+)(?:/|$)")
PLACEHOLDERS = {"user", "username", "someone", "example", "foo", "bar", "test", "you"}


def main() -> int:
    root = repo_root(sys.argv[1:])
    violations = []
    for name in owned_files(root):
        try:
            text = (root / name).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for match in HOME_PATH.finditer(line):
                if match.group(1) in PLACEHOLDERS:
                    continue
                violations.append(f"{name}:{lineno}: hardcoded home path {match.group(0)}; use $HOME")
    return report(violations, "tracked files use $HOME instead of literal home paths")


if __name__ == "__main__":
    raise SystemExit(main())
