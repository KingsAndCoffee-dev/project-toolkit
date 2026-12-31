#!/usr/bin/env python3
"""IDLE-CONVO-AUDIT: Zero-token detector for dropped Antigravity conversations.

CONTACTS: local Antigravity ConversationService on $ANTIGRAVITY_LS_ADDRESS (localhost only, optional); falls back to offline disk scan.

Scans Antigravity transcripts (using ConversationService when available, or
direct disk scan of ~/.gemini/antigravity/brain/*/transcript.jsonl when run
headless from auto-audit-pulse / LaunchAgent).

Flags idle conversations missing a final non-empty DONE PLANNER_RESPONSE and
optionally syncs them into ~/AI-TODO.md under `## Dropped Chats (Auto-Detected)`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()
BRAIN_DIR = HOME / ".gemini" / "antigravity" / "brain"
TODO_FILE = HOME / "AI-TODO.md"
CACHE_DIR = HOME / ".cache" / "agent-monitor"
DISMISSED_FILE = CACHE_DIR / "dismissed-convos.json"
SECTION_HEADER = "## Dropped Chats (Auto-Detected)"

USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)


def load_dismissed() -> set[str]:
    if not DISMISSED_FILE.is_file():
        return set()
    try:
        data = json.loads(DISMISSED_FILE.read_text(encoding="utf-8"))
        return set(data if isinstance(data, list) else [])
    except (OSError, ValueError):
        return set()


def save_dismissed(ids: set[str]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    DISMISSED_FILE.write_text(json.dumps(sorted(ids), indent=2) + "\n", encoding="utf-8")


def extract_user_text(raw: str) -> str:
    m = USER_REQ_RE.search(raw or "")
    text = m.group(1) if m else (raw or "")
    return " ".join(text.split())


def list_via_api() -> dict[str, dict] | None:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN")
    if not addr or not csrf:
        return None
    convs: dict[str, dict] = {}
    page_token: str | None = None
    try:
        while True:
            body: dict = {"pageSize": 100, "includeArchived": False}
            if page_token:
                body["pageToken"] = page_token
            req = urllib.request.Request(
                f"http://{addr}/product.v1.ConversationService/ListConversations",
                data=json.dumps(body).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                    "x-antigravity-csrf-token": csrf,
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for c in data.get("conversations", []):
                convs[c["id"]] = c
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return convs
    except (OSError, ValueError, urllib.error.URLError):
        return None


def inspect_transcript(tpath: Path) -> dict | None:
    try:
        lines = [ln.strip() for ln in tpath.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    except OSError:
        return None
    if not lines:
        return None

    entries: list[dict] = []
    for ln in lines:
        try:
            obj = json.loads(ln)
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            entries.append(obj)
    if not entries:
        return None

    has_user_request_tag = any(
        e.get("type") == "USER_INPUT" and "<USER_REQUEST>" in (e.get("content") or "")
        for e in entries
    )
    if not has_user_request_tag:
        return None

    last_user_idx = -1
    last_reply_idx = -1
    first_user_text = ""
    for i, e in enumerate(entries):
        if e.get("type") == "USER_INPUT":
            last_user_idx = i
            if not first_user_text:
                first_user_text = extract_user_text(e.get("content") or "")
        if e.get("type") == "PLANNER_RESPONSE" and e.get("status") == "DONE" and (e.get("content") or "").strip():
            last_reply_idx = i

    last = entries[-1]
    ltype = last.get("type", "")
    lstatus = last.get("status", "")
    lcontent = (last.get("content") or "").strip()

    reason: str | None = None
    if last_user_idx > last_reply_idx:
        reason = "missing_reply_after_user"
    elif ltype != "PLANNER_RESPONSE":
        reason = f"ended_on_{ltype.lower()}"
    elif lstatus != "DONE":
        reason = f"status_{lstatus.lower()}"
    elif not lcontent:
        reason = "empty_reply"

    if not reason:
        return None

    last_user_txt = extract_user_text(entries[last_user_idx].get("content") or "") if last_user_idx >= 0 else ""
    return {
        "reason": reason,
        "last_type": ltype,
        "last_status": lstatus,
        "last_user": last_user_txt[:100],
        "fallback_title": first_user_text[:60] or "(untitled)",
        "updated_at": last.get("created_at") or "",
    }


def scan_dropped(min_idle_min: float, max_age_days: float) -> list[dict]:
    now = time.time()
    min_idle_sec = min_idle_min * 60.0
    max_age_sec = max_age_days * 86400.0
    cur_id = os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")
    dismissed = load_dismissed()
    api_convs = list_via_api()

    results: list[dict] = []
    if not BRAIN_DIR.is_dir():
        return results

    candidates: list[tuple[str, Path, str]] = []
    if api_convs is not None:
        for cid, c in api_convs.items():
            if cid == cur_id or c.get("state", {}).get("runState") != "RUN_STATE_IDLE":
                continue
            title = c.get("annotations", {}).get("title") or c.get("state", {}).get("summary") or ""
            if title.lower().startswith("close me"):
                continue
            tpath = BRAIN_DIR / cid / ".system_generated" / "logs" / "transcript.jsonl"
            if tpath.is_file():
                candidates.append((cid, tpath, title))
    else:
        for d in BRAIN_DIR.iterdir():
            if not d.is_dir() or d.name == cur_id:
                continue
            tpath = d / ".system_generated" / "logs" / "transcript.jsonl"
            if tpath.is_file():
                candidates.append((d.name, tpath, ""))

    for cid, tpath, title in candidates:
        if cid in dismissed or cid[:8] in dismissed:
            continue
        try:
            mtime = tpath.stat().st_mtime
        except OSError:
            continue
        age = now - mtime
        if age < min_idle_sec or age > max_age_sec:
            continue
        info = inspect_transcript(tpath)
        if not info:
            continue
        if info["last_status"] == "CANCELED" and info["reason"] == "ended_on_generic":
            continue
        final_title = title or info["fallback_title"]
        if final_title.lower().startswith("close me"):
            continue
        updated_date = dt.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d")
        results.append({
            "id": cid,
            "short_id": cid[:8],
            "title": final_title,
            "date": updated_date,
            "mtime": mtime,
            "reason": info["reason"],
            "last_user": info["last_user"],
        })

    results.sort(key=lambda r: r["mtime"], reverse=True)
    return results


def sync_todo(dropped: list[dict], todo_path: Path) -> tuple[int, int]:
    if not todo_path.is_file():
        return 0, 0
    text = todo_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    sec_start = -1
    sec_end = len(lines)
    for i, ln in enumerate(lines):
        if ln.strip() == SECTION_HEADER:
            sec_start = i
            for j in range(i + 1, len(lines)):
                if lines[j].startswith("## "):
                    sec_end = j
                    break
            break

    existing_ids: set[str] = set()
    if sec_start >= 0:
        for ln in lines[sec_start + 1 : sec_end]:
            m = re.search(r"\(conv:([0-9a-f]{8})\)", ln)
            if m:
                existing_ids.add(m.group(1))

    new_items = [
        f"- [ ] Dropped chat ({d['date']}): [{d['title']}](conversation://{d['id']}) — {d['reason']} (conv:{d['short_id']})"
        for d in dropped
    ]
    new_ids = {d["short_id"] for d in dropped}
    added = len(new_ids - existing_ids)
    removed = len(existing_ids - new_ids)

    if sec_start >= 0:
        before = lines[:sec_start]
        after = lines[sec_end:]
        if new_items:
            updated = before + [SECTION_HEADER] + new_items + [""] + [ln for ln in after if ln or after.index(ln) > 0]
        else:
            updated = before + after
    else:
        if not new_items:
            return 0, 0
        insert_at = len(lines)
        for i, ln in enumerate(lines):
            if ln.strip() == "## Now":
                insert_at = i
                break
        updated = lines[:insert_at] + [SECTION_HEADER] + new_items + [""] + lines[insert_at:]

    final_text = "\n".join(updated).rstrip() + "\n"
    if final_text != text:
        todo_path.write_text(final_text, encoding="utf-8")
    return added, removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Detect idle Antigravity chats missing a final response.")
    parser.add_argument("--min-idle-min", type=float, default=15.0, help="Minimum idle minutes before flagging")
    parser.add_argument("--max-age-days", type=float, default=14.0, help="Only check conversations updated within N days")
    parser.add_argument("--sync-todo", action="store_true", help="Sync dropped chats into ~/AI-TODO.md")
    parser.add_argument("--todo-file", type=Path, default=TODO_FILE, help="Path to AI-TODO.md")
    parser.add_argument("--dismiss", nargs="+", help="Conversation IDs (full or 8-char prefix) to ignore permanently")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.dismiss:
        d = load_dismissed()
        for cid in args.dismiss:
            d.add(cid.strip())
            d.add(cid.strip()[:8])
        save_dismissed(d)
        print(f"Dismissed {len(args.dismiss)} conversation(s).")
        return 0

    dropped = scan_dropped(args.min_idle_min, args.max_age_days)
    added = removed = 0
    if args.sync_todo:
        added, removed = sync_todo(dropped, args.todo_file)

    if args.json:
        print(json.dumps({"count": len(dropped), "added": added, "removed": removed, "dropped": dropped}, indent=2))
    else:
        print(f"Dropped idle chats (last {args.max_age_days:g}d, idle >={args.min_idle_min:g}m): {len(dropped)}")
        for d in dropped:
            print(f"- [{d['date']}] {d['title']} ({d['short_id']}) — {d['reason']}")
        if args.sync_todo:
            print(f"AI-TODO sync: +{added} added, -{removed} removed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
