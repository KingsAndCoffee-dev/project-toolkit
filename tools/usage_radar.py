#!/usr/bin/env python3
"""USAGE RADAR: zero-token live quota & cooldown aggregator across AI providers.

CONTACTS: local agy/codex-usage CLIs and 127.0.0.1:9931 icm-actuator.

    python3 tools/usage_radar.py [--json]
    python3 tools/usage_radar.py --pick-chair [--sensitive] [--json]
    python3 tools/usage_radar.py --cooldown claude --minutes 30 --reason "429 limit"
    python3 tools/usage_radar.py --set claude --pct 40

Stdlib only. Never prints secrets or calls paid endpoints.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

HOME = Path.home()
STATE_PATH = HOME / ".config" / "project-toolkit" / "usage-state.json"
GROK_PATH = HOME / "Library" / "Application Support" / "AgentMonitor" / "grok-usage.json"
MAX_5H_PCT = 70.0
MAX_WEEK_PCT = 85.0
CHAIR_ORDER = ("agy", "codex", "claude", "gemini")


def _load_state() -> dict:
    try:
        if STATE_PATH.is_file():
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return {"cooldowns": {}, "manual": {}}


def _save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _active_cooldown(state: dict, provider: str) -> dict | None:
    cd = (state.get("cooldowns") or {}).get(provider)
    if not cd:
        return None
    if cd.get("until", 0) > time.time():
        return cd
    return None


def usage(p, field):
    """Each window is constrained by its busiest pool."""
    readings = [source.get(field) for source in (p, *p.get("pools", {}).values())]
    return max((n for n in readings if n is not None), default=None)


def probe_agy() -> dict:
    if not shutil.which("agy"):
        return {"provider": "agy", "installed": False, "status": "unavailable"}
    try:
        r = subprocess.run(["agy", "usage", "--json"], capture_output=True, text=True, timeout=15)
        data = json.loads(r.stdout)
        groups = (data.get("command") or {}).get("data", {}).get("groups", [])
        pools = {}
        for g in groups:
            gname = g.get("name", "")
            if "gemini" in gname.lower():
                key = "gemini"
            elif "claude" in gname.lower() or "gpt" in gname.lower():
                key = "claude_gpt"
            else:
                continue
            pool = pools.setdefault(key, {})
            for bucket in g.get("buckets", []):
                window = bucket.get("window")
                remaining = bucket.get("remaining_fraction")
                if window not in ("5h", "weekly") or remaining is None:
                    continue
                field = "five_hour_used_pct" if window == "5h" else "weekly_used_pct"
                used = round((1 - float(remaining)) * 100, 6)
                if used > pool.get(field, -1):
                    pool[field] = used
                    pool["reset_" + window] = bucket.get("reset_time")
        if r.returncode or not any(pools.values()):
            return {"provider": "agy", "installed": True, "status": "error"}
        return {
            "provider": "agy",
            "installed": True,
            "five_hour_used_pct": usage({"pools": pools}, "five_hour_used_pct"),
            "weekly_used_pct": usage({"pools": pools}, "weekly_used_pct"),
            "pools": pools,
            "status": "ok",
        }
    except Exception as e:
        return {"provider": "agy", "installed": True, "status": "error", "error": str(e)}


def probe_codex() -> dict:
    cmd = HOME / "bin" / "codex-usage"
    try:
        has_cmd = cmd.is_file()
    except OSError:
        has_cmd = False
    if not has_cmd or not shutil.which("codex"):
        return {"provider": "codex", "installed": False, "status": "unavailable"}
    try:
        r = subprocess.run(["python3", str(cmd), "--json"], capture_output=True, text=True, timeout=25)
        d = json.loads(r.stdout)
        return {
            "provider": "codex",
            "installed": True,
            "five_hour_used_pct": d.get("five_hour_pct"),
            "weekly_used_pct": d.get("weekly_pct"),
            "reset_5h": d.get("reset_at"),
            "status": d.get("status", "ok"),
        }
    except Exception as e:
        return {"provider": "codex", "installed": True, "status": "error", "error": str(e)}


def probe_grok() -> dict:
    try:
        if not GROK_PATH.is_file():
            return {"provider": "grok", "installed": False, "status": "unknown"}
        d = json.loads(GROK_PATH.read_text(encoding="utf-8"))
        age = time.time() - datetime.fromisoformat(d["fetchedAt"]).timestamp()
        if not 0 <= age <= 3600:
            return {"provider": "grok", "installed": True, "status": "stale"}
        return {"provider": "grok", "installed": True, "status": "ok",
                "weekly_used_pct": float(d["percentUsed"])}
    except OSError:
        return {"provider": "grok", "installed": False, "status": "unknown"}
    except Exception as e:
        return {"provider": "grok", "installed": True, "status": "error", "error": str(e)}


def probe_cli_with_state(name: str, state: dict) -> dict:
    installed = bool(shutil.which(name))
    manual = (state.get("manual") or {}).get(name, {})
    pct = manual.get("pct") if manual.get("expires_at", 0) > time.time() else None
    return {
        "provider": name,
        "installed": installed,
        "five_hour_used_pct": pct,
        "weekly_used_pct": None,
        "source": "manual" if pct is not None else "no-cli-quota (429-tracked)",
        "status": "ok" if installed else "unavailable",
    }


def probe_local() -> dict:
    try:
        with urllib.request.urlopen("http://127.0.0.1:9931/health", timeout=1.5) as resp:
            ok = resp.status == 200
    except Exception:
        ok = False
    try:
        installed = (HOME / "bin" / "icm-actuator").exists()
    except OSError:
        installed = False
    return {"provider": "local", "installed": installed, "status": "ok" if ok else "offline", "five_hour_used_pct": 0.0}


def collect_snapshot() -> dict:
    state = _load_state()
    providers = {
        "agy": probe_agy(),
        "codex": probe_codex(),
        "claude": probe_cli_with_state("claude", state),
        "gemini": {"provider": "gemini", "installed": False, "status": "use-agy"},
        "grok": probe_grok(),
        "local": probe_local(),
    }
    counts = recent_counts()
    for name, p in providers.items():
        p["recent_jobs"] = counts.get(name, 0)
        cd = _active_cooldown(state, name)
        if cd:
            p["cooldown"] = cd
            p["status"] = "cooldown"
        else:
            if pressure(p) >= 1:
                p["status"] = "throttled"
    return {"timestamp": int(time.time()), "thresholds": {"five_hour_pct": MAX_5H_PCT, "weekly_pct": MAX_WEEK_PCT}, "providers": providers}


def record_dispatch(name):
    """Append only provider and time. Cross-project counts smooth short bursts."""
    if name == "local":
        return
    try:
        folder = STATE_PATH.parent
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "dispatch-load.log").open("a") as stream:
            stream.write(f"{int(time.time())} {name}\n")
    except OSError:
        pass
def recent_counts():
    path = STATE_PATH.parent / "dispatch-load.log"
    counts = {}
    try:
        with path.open("rb") as stream:
            stream.seek(max(0, path.stat().st_size - 8192))
            for line in stream.read().decode(errors="ignore").splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[0].isdigit() and 0 <= time.time() - int(parts[0]) < 3600:
                    counts[parts[1]] = counts.get(parts[1], 0) + 1
    except OSError:
        pass
    return counts
def pressure(p):
    """Fraction of the tighter quota budget. Unknown meters start halfway."""
    short = usage(p, "five_hour_used_pct")
    week = usage(p, "weekly_used_pct")
    measured = [value / limit for value, limit in
                ((short, MAX_5H_PCT), (week, MAX_WEEK_PCT)) if value is not None]
    return max(measured, default=0.5)


def weighted_load(p):
    # Keep distinguishing busy workers after four launches.
    import math
    burst = 0.17 * math.sqrt(p.get("recent_jobs", 0))
    # Preserve the shared Google allowance as weekly use rises.
    reserve = 0
    if p.get("provider") == "agy":
        reserve = min(0.4, max(0, (p.get("weekly_used_pct") or 0) - 40) / 50)
    return pressure(p) + burst + reserve
def eligible(snap, name):
    p = snap.get("providers", {}).get(name, {})
    return p.get("installed") and p.get("status") in ("ok", "warn") and pressure(p) < 1


def pick_chair(snap: dict, sensitive: bool = False) -> dict:
    providers = snap["providers"]
    ranked = []
    for name in CHAIR_ORDER:
        p = providers.get(name, {})
        if not eligible(snap, name):
            continue
        if sensitive and name in ("gemini", "agy"):
            continue
        # Gemini CLI is a research worker, not a general coordinator.
        if name == "gemini":
            continue
        score = weighted_load(p) - (0.10 if name == "agy" else 0)
        ranked.append((score, name, p))
    ranked.sort(key=lambda x: x[0])
    chosen = ranked[0][1] if ranked else "local"
    return {
        "chair": chosen,
        "eligible": [x[1] for x in ranked],
        "sensitive": sensitive,
        "providers": providers,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="Output JSON")
    ap.add_argument("--pick-chair", action="store_true", help="Rank and pick best Orchestrator chair")
    ap.add_argument("--sensitive", action="store_true", help="Exclude free Gemini CLI for sensitive work")
    ap.add_argument("--cooldown", help="Record rate-limit cooldown for provider")
    ap.add_argument("--minutes", type=int, default=30, help="Cooldown duration in minutes")
    ap.add_argument("--reason", default="rate-limit", help="Cooldown reason")
    ap.add_argument("--set", dest="set_provider", help="Manually set 5h used %% for a provider")
    ap.add_argument("--pct", type=float, help="Used percentage (0-100) for --set")
    args = ap.parse_args(argv)

    if args.cooldown:
        st = _load_state()
        st.setdefault("cooldowns", {})[args.cooldown] = {
            "until": int(time.time()) + args.minutes * 60,
            "reason": args.reason,
        }
        _save_state(st)
        print(f"Cooldown set: {args.cooldown} for {args.minutes}m ({args.reason})")
        return 0

    if args.set_provider:
        if args.pct is None:
            ap.error("--set requires --pct")
        st = _load_state()
        st.setdefault("manual", {})[args.set_provider] = {
            "pct": float(args.pct),
            "expires_at": int(time.time()) + 5 * 3600,
        }
        _save_state(st)
        print(f"Manual usage set: {args.set_provider} = {args.pct}% (expires in 5h)")
        return 0

    snap = collect_snapshot()
    if args.pick_chair:
        res = pick_chair(snap, sensitive=args.sensitive)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"Recommended Chair : {res['chair']} (eligible: {', '.join(res['eligible']) or 'local-only'})")
            for k in ("agy", "codex", "claude", "gemini", "local"):
                p = snap["providers"][k]
                p5 = f"{p['five_hour_used_pct']}%" if p.get("five_hour_used_pct") is not None else "n/a"
                pw = f"{p['weekly_used_pct']}%" if p.get("weekly_used_pct") is not None else "n/a"
                print(f"  {k:7} status={p['status']:10} 5h={p5:6} week={pw:6}")
        return 0

    if args.json:
        print(json.dumps(snap, indent=2))
    else:
        print("=== USAGE RADAR ===")
        for k, p in snap["providers"].items():
            p5 = f"{p['five_hour_used_pct']}%" if p.get("five_hour_used_pct") is not None else "n/a"
            pw = f"{p['weekly_used_pct']}%" if p.get("weekly_used_pct") is not None else "n/a"
            print(f"  {k:7} status={p['status']:10} 5h={p5:6} week={pw:6}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
