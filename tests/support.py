"""Shared helpers for the unit tests. Not a test file."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
# The search cache and catalogue are shared by the whole PC: tests get their own.
os.environ.setdefault("TOOLKIT_SHARED_DIR", tempfile.mkdtemp(prefix="toolkit-test-shared-"))
os.environ.setdefault("TOOLKIT_JUDGE", "0")  # no local model in tests
GIT = ["-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]


def run(script: str, *args: str, cwd: Path, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    path = script if Path(script).is_absolute() else str(TOOLS / script)
    cmd = ["node", path, *args] if path.endswith((".cjs", ".mjs")) else [sys.executable, path, *args]
    kwargs = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *GIT, *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise RuntimeError(done.stderr)
    return done.stdout


def make_repo(repo: Path, files: dict[str, str] | None = None, branch: str = "main") -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", branch)
    for name, text in (files or {"README.md": "hi\n"}).items():
        write(repo, name, text)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "start")
    return repo


def write(root: Path, name: str, text: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path
