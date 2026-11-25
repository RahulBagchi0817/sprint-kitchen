"""House rules for the repo itself."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".py", ".md", ".html", ".css", ".toml", ".yml", ".yaml", ".json", ".txt"}


def repo_files():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return [ROOT / p for p in out.splitlines() if (ROOT / p).suffix in TEXT and (ROOT / p).is_file()]


def test_no_em_dashes_anywhere():
    offenders = [p.name for p in repo_files() if chr(0x2014) in p.read_text()]
    assert offenders == []


def test_no_api_keys_committed():
    result = subprocess.run(["python", "scripts/check_secrets.py"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout
