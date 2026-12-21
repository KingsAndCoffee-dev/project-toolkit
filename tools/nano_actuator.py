#!/usr/bin/env python3
"""NANO ACTUATOR: bridges Project Toolkit to the local ICM Nano Actuator for 0-cloud-token tasks.

    python3 toolkit/tools/nano_actuator.py status
    python3 toolkit/tools/nano_actuator.py preflight
    python3 toolkit/tools/nano_actuator.py run "list files in ."

Called automatically at SessionStart when enabled via enable_hooks.py; never blocks if absent.
CONTACTS: the local ICM actuator on 127.0.0.1:9931 only. Stdlib only.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

DEFAULT_URL = os.environ.get("ICM_ACTUATOR_SERVER_URL", "http://127.0.0.1:9931")


def find_actuator_bin() -> str | None:
    found = shutil.which("icm-actuator")
    if found:
        return found
    for cand in (
        Path.home() / "bin" / "icm-actuator",
        Path.home() / "my-tools" / "icm-actuator" / "bin" / "icm-actuator",
        Path.home() / ".gemini" / "antigravity" / "scratch" / "icm-actuator" / "bin" / "icm-actuator",
    ):
        if cand.is_file():
            return str(cand)
    return None


def server_alive(url: str = DEFAULT_URL) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url.rstrip("/") + "/health", timeout=0.25) as resp:
            return resp.status == 200
    except Exception:
        return False


def cmd_status() -> int:
    bin_path = find_actuator_bin()
    alive = server_alive()
    if bin_path and alive:
        print(f"Status: pass: icm-actuator ready ({DEFAULT_URL})")
        return 0
    if bin_path:
        print("Status: pass: icm-actuator found (cold mode; run 'icm-actuator daemon install' for warm server)")
        return 0
    print("Status: warn: icm-actuator not installed on PATH (optional local nano offloading)")
    return 0


def cmd_preflight(install_daemon: bool) -> int:
    bin_path = find_actuator_bin()
    if not bin_path:
        print("Status: fail: icm-actuator binary not found")
        return 1
    if install_daemon and sys.platform == "darwin":
        rc = subprocess.run([bin_path, "daemon", "install"], check=False).returncode
        if rc != 0:
            return rc
    return subprocess.run([bin_path, "preflight"], check=False).returncode


def cmd_run(task: str, approve: bool, as_json: bool) -> int:
    bin_path = find_actuator_bin()
    if not bin_path:
        print("Status: fail: icm-actuator binary not found")
        return 1
    cmd = [bin_path, "run", task]
    if approve:
        cmd.append("--approve")
    if as_json:
        cmd.append("--json")
    return subprocess.run(cmd, check=False).returncode


def cmd_loop(task: str, max_steps: int, approve: bool, as_json: bool) -> int:
    bin_path = find_actuator_bin()
    if not bin_path:
        print("Status: fail: icm-actuator binary not found")
        return 1
    cmd = [bin_path, "loop", task, "--max-steps", str(max_steps)]
    if approve:
        cmd.append("--approve")
    if as_json:
        cmd.append("--json")
    return subprocess.run(cmd, check=False).returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bridge Project Toolkit to local icm-actuator.")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("status", help="Check icm-actuator binary and warm server health")

    p_pre = sub.add_parser("preflight", help="Trigger one-time OS permissions and warm check")
    p_pre.add_argument("--install-daemon", action="store_true")

    p_run = sub.add_parser("run", help="Run a local task through icm-actuator")
    p_run.add_argument("task")
    p_run.add_argument("--approve", action="store_true")
    p_run.add_argument("--json", action="store_true")

    p_loop = sub.add_parser("loop", help="Run bounded ICM loop reasoning across local tools")
    p_loop.add_argument("task")
    p_loop.add_argument("--max-steps", type=int, default=4)
    p_loop.add_argument("--approve", action="store_true")
    p_loop.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd in (None, "status"):
        return cmd_status()
    if args.cmd == "preflight":
        return cmd_preflight(args.install_daemon)
    if args.cmd == "run":
        return cmd_run(args.task, args.approve, args.json)
    if args.cmd == "loop":
        return cmd_loop(args.task, args.max_steps, args.approve, args.json)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
