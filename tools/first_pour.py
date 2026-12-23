#!/usr/bin/env python3
"""FIRST POUR: run once after copying the toolkit, to confirm it works on this computer.

    python3 path/to/tools/first_pour.py     (on Windows: py path\\to\\tools\\first_pour.py)

Needs only Python 3.9+ and git. Node, gh, Electron, Playwright and the AI CLIs are optional: each is reported as
"optional, missing" with what it unlocks, and never fails the run. Then it runs the virtual test and every unit test
in temporary folders, and fails if a test file runs no tests at all. Installs and changes nothing.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

if {"-h", "--help"} & set(sys.argv[1:]):
    print(__doc__)
    raise SystemExit(0)

OPTIONAL = [
    ("node", "SPILL CHECK, ROAST RENDER, BUTTON MAP, and the optional design CLIs"),
    ("npm", "LAST CALL steps that run npm test"),
    ("gh", "CALLED IT and HOUSE RULES"),
    ("claude", "THE COURT reviewer"),
    ("agy", "THE COURT second reviewer"),
    ("electron", "BUTTON MAP"),
]

missing = [] if sys.version_info >= (3, 9) else ["Python 3.9 or newer"]
missing += [name for name in ("git",) if not shutil.which(name)]
if missing:
    print(f"Status: fail: install {', '.join(missing)}, then run this again")
    raise SystemExit(1)
for name, unlocks in OPTIONAL:
    print(f"- {'found' if shutil.which(name) else 'optional, missing'}: {name} ({unlocks})")
if shutil.which("node"):
    has_pw = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0
    print(f"- {'found' if has_pw else 'optional, missing'}: playwright (ROAST RENDER)")

test = Path(__file__).resolve().parent.parent / "tests" / "virtual_test.py"
if not test.is_file():
    print("Status: fail: tests/virtual_test.py is missing; copy the whole toolkit folder")
    raise SystemExit(1)
code = subprocess.run([sys.executable, str(test)], stdin=subprocess.DEVNULL).returncode
total = 0
if code == 0:
    for unit in sorted(test.parent.glob("*_test.py")):
        if unit.name == "virtual_test.py":
            continue
        done = subprocess.run([sys.executable, "-m", "unittest", str(unit)], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        ran = re.search(r"Ran (\d+) tests?", done.stderr + done.stdout)
        count = int(ran[1]) if ran else 0
        total += count
        missing_tool = re.search(r"No module named '(\w+)'", done.stderr + done.stdout)
        if done.returncode != 0 and missing_tool and not (test.parent.parent / "tools" / f"{missing_tool[1]}.py").exists():
            print(f"- skip {unit.name} (needs {missing_tool[1]}.py, which is not in this copy of the toolkit)")
            continue
        if done.returncode != 0 or count == 0:
            print(done.stdout + done.stderr)
            print(f"Status: fail: {unit.name} {'ran no tests' if count == 0 and done.returncode == 0 else 'failed'}")
            code = done.returncode or 1
            break
    else:
        print(f"- pass {total} unit tests")
if code == 0:
    print(f"Next: open {test.parent.parent / 'START-HERE.md'}")
raise SystemExit(code)
