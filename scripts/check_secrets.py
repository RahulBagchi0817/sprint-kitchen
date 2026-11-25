"""Fail if any file looks like it contains an API key.

Run with file names (pre-commit passes the staged files) or with none to scan the repo.
"""

import re
import subprocess
import sys
from pathlib import Path

PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),  # Anthropic
    re.compile(r"sk-[A-Za-z0-9]{32,}"),  # OpenAI-style
    re.compile(r"sk_(live|test)_[A-Za-z0-9]{16,}"),  # Stripe
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),  # GitHub
]


def files_to_check(args: list[str]) -> list[Path]:
    if args:
        return [Path(a) for a in args]
    out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=False).stdout
    return [Path(p) for p in out.splitlines()]


def main() -> int:
    found = []
    for path in files_to_check(sys.argv[1:]):
        if not path.is_file() or path.suffix in {".woff2", ".png", ".jpg", ".gz"}:
            continue
        text = path.read_text(errors="ignore")
        for pattern in PATTERNS:
            if pattern.search(text):
                found.append(path)
                break
    for path in found:
        print(f"Looks like an API key in {path}. Remove it before committing.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
