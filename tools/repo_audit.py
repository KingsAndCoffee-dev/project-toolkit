#!/usr/bin/env python3
"""Cross-platform (macOS, Windows, Linux) Guided Autonomy portfolio auditor.

Zero cloud tokens, Python stdlib only. Part of Shepherd Protocol.

Quickstart (New Users — PC or Mac):
  python3 tools/repo_audit.py --root ~/Developer

Guided Autonomy Watcher (30-min OS schedule):
  python3 tools/repo_audit.py --root ~/Developer --watch
  python3 tools/repo_audit.py --root ~/Developer --install-schedule --interval 30
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import platform
import subprocess
import sys

HOME = pathlib.Path.home()
IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"

SKIP_PREFIXES = ()  # Extra folder prefixes to skip; add yours in tools/repo_audit.local.json
SKIP_SUFFIXES = ("-shots", ".patch")
DEFAULT_SHARED_ORGS = ("Snooji/", "akujibuilds-hub/")
UPSTREAM_TOOLS = ("llama.cpp", "f-ck_data_brokers")
LOCAL_CONFIG = pathlib.Path(__file__).resolve().parent / "repo_audit.local.json"


def local_skip_prefixes() -> tuple[str, ...]:
    """Optional uncommitted list of folder prefixes to skip (kept out of the public repo)."""
    try:
        data = json.loads(LOCAL_CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    items = data.get("skip_prefixes", []) if isinstance(data, dict) else []
    return tuple(str(x) for x in items if isinstance(x, str) and x)


def default_root() -> pathlib.Path:
    for candidate in (HOME / "Developer", HOME / "Projects", pathlib.Path.cwd()):
        if candidate.is_dir():
            return candidate
    return pathlib.Path.cwd()


def state_dir() -> pathlib.Path:
    if IS_WIN:
        base = pathlib.Path(os.environ.get("LOCALAPPDATA", HOME / "AppData" / "Local"))
        return base / "shepherd-repo-audit"
    return HOME / ".local" / "state" / "repo-audit"


def run(cmd: list[str], cwd: pathlib.Path | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=10,
        )
        return r.returncode, r.stdout.strip()
    except Exception:
        return 1, ""


def audit_repos(root: pathlib.Path, shared_orgs: tuple[str, ...]) -> list[dict]:
    rows: list[dict] = []
    if not root.is_dir():
        return rows
    for p in sorted(root.iterdir()):
        if not p.is_dir() or p.name.startswith("."):
            continue
        if any(p.name.startswith(s) for s in SKIP_PREFIXES + local_skip_prefixes()) or any(p.name.endswith(s) for s in SKIP_SUFFIXES):
            continue
        if not (p / ".git").exists():
            continue

        _, branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], p)
        _, origin = run(["git", "remote", "get-url", "origin"], p)
        _, status = run(["git", "status", "--porcelain"], p)
        dirty = len([l for l in status.splitlines() if l.strip()])
        _, ahead_s = run(["git", "rev-list", "--count", "@{u}..HEAD"], p)
        ahead = int(ahead_s) if ahead_s.isdigit() else -1

        issues: list[str] = []
        if dirty:
            issues.append(f"{dirty} dirty")
        if ahead > 0:
            issues.append(f"+{ahead} unpushed")
        if not origin:
            issues.append("no remote")
        elif "origin.cursor.com" in origin:
            issues.append("cursor origin")
        if not (p / "AGENTS.md").exists():
            issues.append("no AGENTS.md")
        if not (p / "CONTEXT.md").exists() and p.name not in UPSTREAM_TOOLS:
            issues.append("no CONTEXT.md")
        wf_dir = p / ".github" / "workflows"
        has_ci = wf_dir.is_dir() and any(wf_dir.glob("*.y*ml"))
        if not has_ci and p.name not in UPSTREAM_TOOLS:
            issues.append("no CI")
        is_shared = any(org in origin for org in shared_orgs)
        has_co = (p / ".github" / "CODEOWNERS").exists() or (p / "CODEOWNERS").exists()
        if is_shared and not has_co:
            issues.append("no CODEOWNERS")

        rows.append({
            "name": p.name,
            "branch": branch,
            "dirty": dirty,
            "ahead": ahead,
            "shared": is_shared,
            "issues": issues,
        })
    return rows


def sync_folder_map(root: pathlib.Path, map_file: pathlib.Path) -> None:
    sync_script = pathlib.Path(__file__).resolve().parent / "folder_map_sync.py"
    if sync_script.exists() and map_file.exists():
        subprocess.run([
            sys.executable, str(sync_script),
            "--map", str(map_file),
            "--root", str(root),
            *[arg for name in SKIP_PREFIXES + local_skip_prefixes() for arg in ("--skip", name)],
            "--write",
        ], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def notify_os(title: str, message: str) -> None:
    safe_msg = message.replace('"', "'")
    safe_title = title.replace('"', "'")
    if IS_MAC:
        subprocess.run(
            ["osascript", "-e", f'display notification "{safe_msg}" with title "{safe_title}"'],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    elif IS_WIN:
        ps = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
            f"$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent(0);"
            f"$t.GetElementsByTagName('text').Item(0).AppendChild($t.CreateTextNode('{safe_title}: {safe_msg}')) | Out-Null;"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def write_watch_state(rows: list[dict]) -> tuple[bool, list[str]]:
    sdir = state_dir()
    sdir.mkdir(parents=True, exist_ok=True)
    sfile = sdir / "state.json"
    afile = sdir / "NEXT-ACTIONS.md"

    current_map = {r["name"]: r["issues"] for r in rows if r["issues"]}
    prev_map: dict[str, list[str]] = {}
    if sfile.exists():
        try:
            prev_map = json.loads(sfile.read_text(encoding="utf-8")).get("gaps", {})
        except Exception:
            prev_map = {}

    changed_repos = [name for name, issues in current_map.items() if prev_map.get(name) != issues]
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sfile.write_text(json.dumps({"updated": now, "gaps": current_map}, indent=2), encoding="utf-8")

    lines = [
        f"# Guided Autonomy Queue (auto-updated {now})",
        "",
        "Zero-token snapshot from `Shepherd Protocol / repo_audit.py --watch`. Read this first to act without re-scanning.",
        "",
        "| Repo | Branch | Tier | Ready-to-Fix Gaps |",
        "| --- | --- | --- | --- |",
    ]
    for r in rows:
        if r["issues"]:
            tier = "Shared (PR-only)" if r["shared"] else "Solo"
            lines.append(f"| `{r['name']}` | `{r['branch']}` | {tier} | {', '.join(r['issues'])} |")
    if not current_map:
        lines.append("| _All clean_ | — | — | None |")
    lines.append("")
    afile.write_text("\n".join(lines), encoding="utf-8")
    return bool(changed_repos), changed_repos


def install_schedule(root: pathlib.Path, interval_min: int) -> int:
    script = pathlib.Path(__file__).resolve()
    if IS_MAC:
        plist_path = HOME / "Library" / "LaunchAgents" / "com.kingsandcoffee.repo-audit.plist"
        sdir = state_dir()
        sdir.mkdir(parents=True, exist_ok=True)
        plist_path.parent.mkdir(parents=True, exist_ok=True)
        plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.kingsandcoffee.repo-audit</string>
  <key>ProgramArguments</key>
  <array>
    <string>{sys.executable}</string>
    <string>{script}</string>
    <string>--root</string><string>{root}</string>
    <string>--watch</string>
  </array>
  <key>StartInterval</key><integer>{interval_min * 60}</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>{sdir / 'launchd.out.log'}</string>
  <key>StandardErrorPath</key><string>{sdir / 'launchd.err.log'}</string>
</dict>
</plist>
"""
        plist_path.write_text(plist, encoding="utf-8")
        uid = os.getuid()
        subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(plist_path)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(plist_path)], check=True)
        print(f"Installed macOS launchd watcher (every {interval_min} min): {plist_path}")
        return 0
    if IS_WIN:
        cmd = [
            "schtasks", "/Create", "/F",
            "/SC", "MINUTE", "/MO", str(interval_min),
            "/TN", "ShepherdRepoAudit",
            "/TR", f'"{sys.executable}" "{script}" --root "{root}" --watch',
        ]
        subprocess.run(cmd, check=True)
        print(f"Installed Windows Task Scheduler job 'ShepherdRepoAudit' (every {interval_min} min).")
        return 0
    print(f"Linux cron line (add via `crontab -e`):\n*/{interval_min} * * * * {sys.executable} {script} --root {root} --watch")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Shepherd Protocol cross-platform repo auditor (0 cloud tokens).")
    ap.add_argument("--root", type=pathlib.Path, default=default_root(), help="Workspace root containing git repos")
    ap.add_argument("--map", type=pathlib.Path, default=HOME / "FOLDER-MAP.md", help="Path to FOLDER-MAP.md")
    ap.add_argument("--shared-org", action="append", default=[], help="Extra shared GitHub org prefix (e.g. MyOrg/)")
    ap.add_argument("--sync", action="store_true", help="Refresh FOLDER-MAP.md")
    ap.add_argument("--watch", action="store_true", help="Update Guided Autonomy queue and notify on change")
    ap.add_argument("--install-schedule", action="store_true", help="Install native OS schedule (macOS launchd / Windows Task Scheduler)")
    ap.add_argument("--interval", type=int, default=30, help="Schedule interval in minutes (default: 30)")
    ap.add_argument("--json", action="store_true", help="Output JSON")
    args = ap.parse_args()

    if args.install_schedule:
        return install_schedule(args.root.resolve(), max(5, args.interval))

    if args.sync or args.watch:
        sync_folder_map(args.root, args.map)

    shared_orgs = tuple(DEFAULT_SHARED_ORGS) + tuple(args.shared_org)
    rows = audit_repos(args.root, shared_orgs)

    if args.watch:
        changed, changed_repos = write_watch_state(rows)
        if changed:
            preview = ", ".join(changed_repos[:4])
            extra = f" (+{len(changed_repos) - 4} more)" if len(changed_repos) > 4 else ""
            notify_os("Shepherd Audit: Queue Updated", f"Changed: {preview}{extra}")
        return 0

    if args.json:
        print(json.dumps(rows, indent=2))
        return 0

    clean = sum(1 for r in rows if not r["issues"])
    print(f"Shepherd Audit ({args.root}): {len(rows)} repos ({clean} clean, {len(rows) - clean} with gaps)\n")
    print(f"{'Repo':<26} {'Branch':<26} {'Gaps'}")
    print("-" * 82)
    for r in rows:
        gaps = ", ".join(r["issues"]) if r["issues"] else "OK"
        print(f"{r['name']:<26} {r['branch']:<26} {gaps}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
