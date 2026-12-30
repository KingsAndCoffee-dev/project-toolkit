"""MSI side. Reads one job as JSON on standard input, runs a registered capability, prints one JSON line."""
import json
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(APP), str(APP / "icm-actuator"), str(APP.parent / "icm-actuator")]

from dsm import caps  # noqa: E402


def main() -> None:
    root = Path(os.environ.get("DSM_ROOT") or Path.home() / "Documents" / "DSM Agentic Code")
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    cap = str(job.get("cap"))
    if caps.CAPS.get(cap, {}).get("approval"):  # those need the person's yes, which only the dashboard can check
        result = caps._done(False, error="This kind of job runs only on the first computer, after your OK.")
    else:
        result = caps.run(cap, job.get("args") or {}, root)
    sys.stdout.write("\n" + json.dumps(result) + "\n")  # ascii-only, so no code page can damage it


if __name__ == "__main__":
    main()
