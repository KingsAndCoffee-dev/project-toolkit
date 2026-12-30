from __future__ import annotations

import datetime
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .cartridges import SYNONYM_ALIASES, load_cartridges

STOPWORDS = {
    "the", "and", "for", "from", "with", "this", "that", "into", "local", "please",
    "can", "you", "show", "give", "what", "whats", "check", "run", "get", "all",
    "are", "was", "were", "have", "has", "not", "but", "our", "your", "out", "now",
    "file", "files", "path", "folder", "dir", "repo", "project", "current", "here",
}
TOKEN_RE = re.compile(r"[a-z][a-z0-9_]{2,}")

# Conservative estimated cloud tokens saved per successful local offload (prompt + tool round-trip)
TOOL_TOKEN_ESTIMATES = {
    "file_list": 350,
    "git_status": 400,
    "file_read": 600,
    "ai_todo_read": 550,
    "folder_map_lookup": 450,
    "gate_fast": 900,
    "royal_roast_gate": 850,
    "royal_roast_library": 700,
    "python_verify": 900,
}


def estimate_tokens_saved(tool: str, backend: str = "", cache_hit: bool = False) -> int:
    """Estimate cloud tokens saved by one successful local offload (conservative heuristic)."""
    if not tool or tool in ("escalate", "none"):
        return 0
    if tool in TOOL_TOKEN_ESTIMATES:
        base = TOOL_TOKEN_ESTIMATES[tool]
    elif tool.startswith("tk_"):
        base = 800
    else:
        base = 450
    bonus = 100 if (backend == "tier0-fastpath" or cache_hit) else 0
    return base + bonus


def _iter_jsonl(path: Path) -> Iterable[Dict[str, Any]]:
    if not path.exists():
        return
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if isinstance(rec, dict):
                    yield rec
            except json.JSONDecodeError:
                continue


def _parse_day(ts: str) -> str:
    if len(ts) >= 10 and ts[4] == "-" and ts[7] == "-":
        return ts[:10]
    return "unknown"


def _is_within_days(day: str, cutoff_day: str) -> bool:
    if day == "unknown":
        return True
    return day >= cutoff_day


def _empty_caller_bucket() -> Dict[str, Any]:
    return {
        "calls": 0,
        "passed": 0,
        "escalated": 0,
        "fastpath_hits": 0,
        "cache_hits": 0,
        "est_tokens_saved": 0,
    }


def collect_stats(
    data_dir: Path,
    include_soak: bool = False,
    days: int = 30,
    top_n: int = 5,
) -> Dict[str, Any]:
    """Aggregate offload telemetry: per-day, per-tool, per-caller Sarge summary, escalation rate, and token savings."""
    flywheel_dir = data_dir / "flywheel"
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=max(1, days))).strftime("%Y-%m-%d")

    buckets: List[tuple[Path, str]] = [
        (flywheel_dir / "successes.jsonl", "success"),
        (flywheel_dir / "escalations.jsonl", "escalation"),
    ]
    if include_soak:
        buckets.extend([
            (flywheel_dir / "soak" / "successes.jsonl", "success"),
            (flywheel_dir / "soak" / "escalations.jsonl", "escalation"),
            (flywheel_dir / "test" / "successes.jsonl", "success"),
            (flywheel_dir / "test" / "escalations.jsonl", "escalation"),
        ])

    by_day: Counter[str] = Counter()
    by_tool: Counter[str] = Counter()
    by_caller: Counter[str] = Counter()
    by_backend: Counter[str] = Counter()
    esc_phrases: Counter[str] = Counter()
    per_caller: Dict[str, Dict[str, Any]] = {}
    success_count = 0
    escalation_count = 0
    fastpath_hits = 0
    cache_hits = 0
    est_tokens_saved_total = 0

    for path, kind in buckets:
        for rec in _iter_jsonl(path):
            src = str(rec.get("source", "agent"))
            if not include_soak and src in ("soak", "test"):
                continue
            day = _parse_day(str(rec.get("timestamp", "")))
            if not _is_within_days(day, cutoff):
                continue

            by_day[day] += 1
            caller = str(rec.get("caller") or "unknown")
            by_caller[caller] += 1
            cb = per_caller.setdefault(caller, _empty_caller_bucket())
            cb["calls"] += 1

            backend = str(rec.get("backend") or "unknown")
            by_backend[backend] += 1
            is_fp = backend == "tier0-fastpath"
            is_cache = bool(rec.get("cache_hit", False))
            if is_fp:
                fastpath_hits += 1
                cb["fastpath_hits"] += 1
            if is_cache:
                cache_hits += 1
                cb["cache_hits"] += 1

            action = rec.get("action") or {}
            tool = str(action.get("tool") or "none")
            if kind == "success":
                success_count += 1
                cb["passed"] += 1
                by_tool[tool] += 1
                saved = estimate_tokens_saved(tool, backend, is_cache)
                est_tokens_saved_total += saved
                cb["est_tokens_saved"] += saved
            else:
                escalation_count += 1
                cb["escalated"] += 1
                phrase = " ".join(str(rec.get("task") or "").strip().lower().split())[:100]
                if phrase:
                    esc_phrases[phrase] += 1

    for cb in per_caller.values():
        c_total = cb["calls"]
        cb["escalation_rate_pct"] = round((cb["escalated"] / c_total) * 100.0, 1) if c_total else 0.0

    total = success_count + escalation_count
    esc_rate = round((escalation_count / total) * 100.0, 1) if total else 0.0

    return {
        "window_days": days,
        "include_soak": include_soak,
        "total_calls": total,
        "success_count": success_count,
        "escalation_count": escalation_count,
        "escalation_rate_pct": esc_rate,
        "fastpath_hits": fastpath_hits,
        "cache_hits": cache_hits,
        "est_tokens_saved_total": est_tokens_saved_total,
        "by_day": dict(sorted(by_day.items(), reverse=True)),
        "by_tool": dict(by_tool.most_common(15)),
        "by_caller": dict(by_caller.most_common(10)),
        "per_caller": dict(sorted(per_caller.items(), key=lambda kv: -kv[1]["calls"])),
        "by_backend": dict(by_backend.most_common(10)),
        "top_escalated_phrasings": [
            {"task": phrase, "count": cnt} for phrase, cnt in esc_phrases.most_common(top_n)
        ],
    }


def format_sarge_summary(stats: Dict[str, Any]) -> str:
    """Per-AI Sarge coordination breakdown showing which AIs offload vs escalate."""
    lines = [
        f"Sarge Per-AI Summary (last {stats['window_days']}d, est. cloud tokens saved: ~{stats['est_tokens_saved_total']:,})"
    ]
    per_caller = stats.get("per_caller") or {}
    if not per_caller:
        lines.append("  No calls recorded in window.")
        return "\n".join(lines)
    for caller, cb in per_caller.items():
        lines.append(
            f"  - {caller:<10} calls={cb['calls']} pass={cb['passed']} esc={cb['escalated']} "
            f"({cb['escalation_rate_pct']}%) fastpath={cb['fastpath_hits']} cache={cb['cache_hits']} "
            f"est_saved=~{cb['est_tokens_saved']:,} tok"
        )
    return "\n".join(lines)


def format_stats_summary(stats: Dict[str, Any]) -> str:
    lines = [
        f"ICM Actuator Stats (last {stats['window_days']}d, soak={'on' if stats['include_soak'] else 'off'})",
        f"  Total calls:     {stats['total_calls']} (pass={stats['success_count']}, escalated/fail={stats['escalation_count']}, esc_rate={stats['escalation_rate_pct']}%)",
        f"  Tier 0 fastpath: {stats['fastpath_hits']}  |  Cache hits: {stats['cache_hits']}",
        f"  Est. saved:      ~{stats['est_tokens_saved_total']:,} cloud tokens (estimate)",
    ]
    if stats["by_caller"]:
        callers = ", ".join(f"{k}={v}" for k, v in stats["by_caller"].items())
        lines.append(f"  By caller:       {callers}")
    if stats["by_tool"]:
        tools = ", ".join(f"{k}={v}" for k, v in list(stats["by_tool"].items())[:8])
        lines.append(f"  Top tools:       {tools}")
    if stats["by_day"]:
        days_str = ", ".join(f"{k}:{v}" for k, v in list(stats["by_day"].items())[:7])
        lines.append(f"  By day:          {days_str}")
    if stats.get("per_caller"):
        lines.append("  Per-AI breakdown:")
        for caller, cb in stats["per_caller"].items():
            lines.append(
                f"    - {caller:<10} pass={cb['passed']}/{cb['calls']} esc={cb['escalation_rate_pct']}% "
                f"fp={cb['fastpath_hits']} cache={cb['cache_hits']} saved=~{cb['est_tokens_saved']:,} tok"
            )
    if stats["top_escalated_phrasings"]:
        lines.append("  Top escalated phrasings:")
        for item in stats["top_escalated_phrasings"]:
            lines.append(f"    - ({item['count']}x) {item['task']}")
    return "\n".join(lines)


def _suggest_cartridge(tokens: List[str], registry: Dict[str, Any]) -> Optional[str]:
    best_name: Optional[str] = None
    best_score = 0
    for name, cart in registry.items():
        if cart.risk != "safe":
            continue
        haystack = set(cart.keywords) | set(TOKEN_RE.findall(cart.summary.lower())) | set(name.split("_"))
        score = 0
        for tok in tokens:
            if tok in haystack:
                score += 3
            elif any(len(tok) >= 4 and len(h) >= 4 and (tok.startswith(h) or h.startswith(tok)) for h in haystack):
                score += 1
        if score > best_score:
            best_score = score
            best_name = name
    return best_name if best_score >= 1 else None


def learn_routing_keywords(
    data_dir: Path,
    cartridges_dir: Path,
    include_soak: bool = False,
    min_count: int = 2,
    top_n: int = 15,
) -> Dict[str, Any]:
    """Mine flywheel escalations to discover recurring candidate routing keywords & phrase aliases."""
    registry = load_cartridges(cartridges_dir)
    existing_keywords = {kw for cart in registry.values() for kw in cart.keywords}
    existing_aliases = set(SYNONYM_ALIASES.keys())

    flywheel_dir = data_dir / "flywheel"
    files = [flywheel_dir / "escalations.jsonl"]
    if include_soak:
        files.append(flywheel_dir / "soak" / "escalations.jsonl")

    unigrams: Counter[str] = Counter()
    bigrams: Counter[str] = Counter()
    scanned = 0

    for path in files:
        for rec in _iter_jsonl(path):
            src = str(rec.get("source", "agent"))
            if not include_soak and src in ("soak", "test"):
                continue
            task = str(rec.get("task") or "").strip().lower()
            if not task:
                continue
            scanned += 1
            toks = [t for t in TOKEN_RE.findall(task) if t not in STOPWORDS]
            for t in set(toks):
                if t not in existing_keywords:
                    unigrams[t] += 1
            for a, b in zip(toks, toks[1:]):
                phrase = f"{a} {b}"
                if phrase not in existing_aliases:
                    bigrams[phrase] += 1

    cand_keywords = [
        {"keyword": kw, "count": cnt, "suggested_cartridge": _suggest_cartridge([kw], registry) or "out_of_domain"}
        for kw, cnt in unigrams.most_common(top_n)
        if cnt >= min_count
    ]
    cand_phrases = [
        {"phrase": ph, "count": cnt, "suggested_cartridge": _suggest_cartridge(ph.split(), registry) or "out_of_domain"}
        for ph, cnt in bigrams.most_common(top_n)
        if cnt >= min_count
    ]
    suggested_aliases = {
        item["phrase"]: f"{item['suggested_cartridge']} {item['phrase']}"
        for item in cand_phrases
        if item["suggested_cartridge"] != "out_of_domain"
    }

    return {
        "escalations_scanned": scanned,
        "min_count": min_count,
        "candidate_keywords": cand_keywords,
        "candidate_phrases": cand_phrases,
        "suggested_aliases": suggested_aliases,
    }


def save_learned_synonyms(data_dir: Path, aliases: Dict[str, str]) -> Path:
    """Persist approved learned phrase aliases to data_dir/learned_synonyms.json (never mutates risk)."""
    out_path = data_dir / "learned_synonyms.json"
    existing: Dict[str, str] = {}
    if out_path.exists():
        try:
            loaded = json.loads(out_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = {str(k).lower(): str(v) for k, v in loaded.items()}
        except Exception:
            pass
    for k, v in aliases.items():
        existing[str(k).lower()] = str(v)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(existing, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out_path


def format_learn_routes_report(report: Dict[str, Any]) -> str:
    lines = [
        f"Learned Routing Candidates (scanned {report['escalations_scanned']} escalations, min_count={report['min_count']})"
    ]
    if report["candidate_phrases"]:
        lines.append("  Candidate phrases:")
        for item in report["candidate_phrases"][:10]:
            lines.append(f"    - ({item['count']}x) {item['phrase']!r} -> {item['suggested_cartridge']}")
    if report["candidate_keywords"]:
        lines.append("  Candidate keywords:")
        for item in report["candidate_keywords"][:10]:
            lines.append(f"    - ({item['count']}x) {item['keyword']!r} -> {item['suggested_cartridge']}")
    if not report["candidate_phrases"] and not report["candidate_keywords"]:
        lines.append("  No recurring candidate keywords found above threshold.")
    return "\n".join(lines)
