#!/usr/bin/env python3
"""Run a PowerShell command on the other computer (MSI) over the existing SSH link and show the output.

    python3 msi_run.py "Get-Process ollama" [ssh_host]

Plain ssh with the command on standard input: no hidden window, no scheduled task, nothing encoded.
"""
import subprocess
import sys


def run(command: str, host: str = "msi-direct") -> tuple[int, str]:
    done = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, "powershell", "-NoProfile", "-Command", "-"],
                          input=command + "\n\n", capture_output=True, text=True, errors="replace", timeout=240)
    return done.returncode, (done.stdout + done.stderr).strip()


if __name__ == "__main__":
    if sys.argv[1:2] in (["-h"], ["--help"]):
        print(__doc__)
        sys.exit(0)
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    code, out = run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "msi-direct")
    print(out)
    sys.exit(code)
