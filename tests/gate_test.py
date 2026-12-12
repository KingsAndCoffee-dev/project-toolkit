"""gate.py must run a local program through its symlink, not the resolved target.

A venv's bin/python is a symlink; resolving it skips the venv and loses its packages.
Run: python3 tests/gate_test.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / "tools" / "gate.py"


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        target = root / "real.sh"
        target.write_text('#!/bin/sh\necho "$0"\n', encoding="utf-8")
        target.chmod(0o755)
        (root / "bin").mkdir()
        (root / "bin" / "link.sh").symlink_to(target)
        (root / "gate.json").write_text(json.dumps(
            {"steps": [{"name": "link", "run": ["bin/link.sh"]}]}), encoding="utf-8")
        done = subprocess.run([sys.executable, str(GATE)], cwd=root, capture_output=True, text=True)
        log = (root / ".toolkit/logs/link.log").read_text(encoding="utf-8").strip()
        ok = done.returncode == 0 and log.endswith("bin/link.sh")
        print("pass" if ok else f"FAIL: rc={done.returncode} ran={log!r}")
        return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
