#!/usr/bin/env python3
"""AI ROUTER: route coding, media, and review tasks across Local, Gemini, Claude, and ChatGPT/Codex.

CONTACTS: nothing. Pure local deterministic routing (0 cloud tokens).

    python3 tools/ai_router.py --task "refactor auth across 5 files"
    python3 tools/ai_router.py --task "analyze YouTube tutorial" --json
    python3 tools/ai_router.py --review --author claude

Tiers:
  - tier0-local  : icm-actuator (:9931) + Royal Roast tools ($0, 0 cloud tokens)
  - tier1-gemini : Antigravity / gemini CLI (wide context, video/UI, web research; no sensitive data on free API)
  - tier2-claude : Claude Code subscription (multi-file refactors, deep debugging, hook-guarded edits)
  - tier3-codex  : ChatGPT / codex CLI subscription (scoped features/tests, cross-AI review, image batches <=70%)

Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys

SENSITIVE_RE = re.compile(
    r"\b(ssn|social security|medicare|ssdi|bank|routing|account number|invoice|tax|payroll|"
    r"customer|benefits?|salary|diagnosis|email|gmail|outlook|password|secret|token|billing|payment|money)\b",
    re.IGNORECASE,
)

TIER0_RE = re.compile(
    r"\b(git status|lint|ruff|gate|tree_check|graphify|doctor|format|status|check links|"
    r"token budget|cache|secret scan|ui check|workflow-doctor)\b",
    re.IGNORECASE,
)

TIER1_RE = re.compile(
    r"\b(youtube|video|audio|frame|thumbnail|screenshot|browser|research|"
    r"explore|wide|multimodal|diagram|storyboard|landing page)\b",
    re.IGNORECASE,
)

TIER3_RE = re.compile(
    r"\b(image batch|chatgpt|codex|dall-e|gpt|unit test|test suite|second opinion|"
    r"scoped|pr review|scaffold|benchmark|routing|state machine|backend contract|endpoint)\b",
    re.IGNORECASE,
)

TIER2_RE = re.compile(
    r"\b(refactor|debug|race|deadlock|security|auth|hook|migration|multi-file|rust|"
    r"tauri|fastapi|complex|fix bug|crash|memory leak|shader|webgl|animation|visualizer|"
    r"graphics|ui|design|architect|plan|css|tokens)\b",
    re.IGNORECASE,
)

LLM_TRAINING_RE = re.compile(
    r"\b(llm|abliterated|gguf|lora|fine-?tune|ai training|model training|shepard|llama\.cpp|mlx-lm)\b",
    re.IGNORECASE,
)

SHELL_GIT_RE = re.compile(
    r"\b(git commit|git push|safe_push|bash script|run bash|push to github|commit and push)\b",
    re.IGNORECASE,
)

TIERS = {
    "tier0-local": {
        "name": "Tier 0: Local (icm-actuator + Royal Roast)",
        "cli": "~/bin/icm-actuator run \"<task>\"  # or python3 ~/Developer/project-toolkit/tools/gate.py gate.json",
        "cost": "$0 / 0 cloud tokens",
        "fallback": "tier2-claude",
    },
    "tier1-gemini": {
        "name": "Tier 1: Gemini (Antigravity / gemini CLI)",
        "cli": "gemini -p \"<task>\"  # or Antigravity / ~/bin/gemini-research",
        "cost": "Gemini subscription / free tier (non-sensitive only)",
        "fallback": "tier2-claude",
    },
    "tier2-claude": {
        "name": "Tier 2: Claude (Claude Code subscription)",
        "cli": "claude -p \"<task>\"",
        "cost": "Claude subscription (never Anthropic API key)",
        "fallback": "tier3-codex",
    },
    "tier3-codex": {
        "name": "Tier 3: ChatGPT / Codex (ChatGPT subscription)",
        "cli": "~/bin/codex-usage && codex exec \"<task>\"",
        "cost": "ChatGPT subscription (pace <=70% 5h window)",
        "fallback": "tier2-claude",
    },
    "sarge-grok": {
        "name": "Sarge Grok Bot (Bash / Commit / Push Executor)",
        "cli": "# Hand off one verified bash/commit/push block to Grok Bot (run on Stephen's OK)",
        "cost": "Grok subscription / Sarge executor",
        "fallback": "tier0-local",
    },
}

CROSS_REVIEW = {
    "claude": ("tier3-codex", "tier1-gemini"),
    "gemini": ("tier2-claude", "tier3-codex"),
    "codex": ("tier2-claude", "tier1-gemini"),
    "chatgpt": ("tier2-claude", "tier1-gemini"),
}


SINGLE_MAP = {
    "local": "tier0-local",
    "gemini": "tier1-gemini",
    "claude": "tier2-claude",
    "codex": "tier3-codex",
    "chatgpt": "tier3-codex",
}


def _resolve_single_ai(single_ai: str | None, available: str | None) -> str | None:
    if single_ai:
        key = single_ai.strip().lower()
        if key not in SINGLE_MAP:
            raise ValueError(f"Unknown --single-ai '{single_ai}'. Choose from: local, gemini, codex, claude.")
        return SINGLE_MAP[key]
    env_single = os.environ.get("AI_SINGLE_ENGINE", "").strip().lower()
    if env_single and env_single in SINGLE_MAP:
        return SINGLE_MAP[env_single]
    if available:
        engines = [e.strip().lower() for e in available.split(",") if e.strip() and e.strip().lower() != "local"]
        if len(engines) == 1 and engines[0] in SINGLE_MAP:
            return SINGLE_MAP[engines[0]]
        if not engines:
            return "tier0-local"
    return None


def _select_topology(tier: str, files: int = 0, diff_lines: int = 0, risk: str = "normal") -> str:
    """Choose execution density: local (0-token), single (1 AI), or parallel (specialists + review)."""
    if tier == "tier0-local":
        return "local"
    if risk == "high" or files >= 5 or diff_lines >= 250:
        return "parallel"
    return "single"


def _scoreboard_suggestion(task_type: str | None, sensitive: bool, db_path=None) -> tuple[str | None, str | None]:
    """Consult local scoreboard.py (if present) for cheapest reliable AI on this task_type."""
    if not task_type:
        return None, None
    try:
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import scoreboard
        ranked = scoreboard.best_ai(task_type, db_path=db_path, min_runs=2)
    except Exception:
        return None, None
    ai_to_tier = {
        "local": "tier0-local",
        "gemini": "tier1-gemini",
        "agy": "tier1-gemini",
        "claude": "tier2-claude",
        "codex": "tier3-codex",
    }
    for row in ranked:
        if row.get("pass_rate", 0.0) < 0.8:
            continue
        ai = str(row.get("ai", "")).lower()
        if sensitive and ai == "gemini":
            continue
        mapped = ai_to_tier.get(ai)
        if mapped:
            note = f"Scoreboard: {ai} ({row['pass_rate']*100:.0f}% pass over {row['runs']} runs) recommended for '{task_type}'."
            return mapped, note
    return None, None


def route_task(
    task: str,
    sensitive: bool = False,
    single_ai: str | None = None,
    available: str | None = None,
    files: int = 0,
    diff_lines: int = 0,
    risk: str = "normal",
    task_type: str | None = None,
    scoreboard_db=None,
) -> dict[str, object]:
    """Return routing decision dict for a task description."""
    is_sensitive = sensitive or bool(SENSITIVE_RE.search(task))
    reasons: list[str] = []
    forced_tier = _resolve_single_ai(single_ai, available)

    if forced_tier:
        tier = "tier0-local" if TIER0_RE.search(task) else forced_tier
        if tier == "tier1-gemini" and is_sensitive:
            reasons.append("Single-AI mode (gemini) with sensitive data: keep off free Gemini API; handle locally.")
        else:
            reasons.append(f"Single-AI mode active ({tier}); multi-AI routing is optional.")
        info = TIERS[tier]
        return {
            "tier": tier,
            "topology": _select_topology(tier, files=files, diff_lines=diff_lines, risk=risk),
            "name": info["name"],
            "cli": info["cli"],
            "cost": info["cost"],
            "fallback": "tier0-local",
            "sensitive": is_sensitive,
            "single_ai": True,
            "reviewer": "self-check (single-AI mode: run gate.py + checklist)",
            "reviewer_alt": "tier0-local",
            "reasons": reasons,
        }

    if SHELL_GIT_RE.search(task):
        tier = "sarge-grok"
        reasons.append("Bash/commit/push execution is handled by Sarge Grok Bot on Stephen's OK.")
    elif TIER0_RE.search(task):
        tier = "tier0-local"
        reasons.append("Deterministic check/status/gate fits local 0-token tools.")
    elif LLM_TRAINING_RE.search(task):
        tier = "tier3-codex" if is_sensitive else "tier1-gemini"
        reasons.append("AI training/LLM work avoids Claude per preference; routed to " + ("ChatGPT/Codex." if is_sensitive else "Gemini."))
    elif is_sensitive:
        if TIER3_RE.search(task):
            tier = "tier3-codex"
            reasons.append("Sensitive/private data detected: blocked free Gemini API; routed to ChatGPT subscription.")
        else:
            tier = "tier2-claude"
            reasons.append("Sensitive/private data detected: blocked free Gemini API; routed to Claude Code subscription.")
    elif TIER1_RE.search(task):
        tier = "tier1-gemini"
        reasons.append("Multimodal/UI/video/research/planning fits Gemini.")
    elif TIER3_RE.search(task):
        tier = "tier3-codex"
        reasons.append("Scoped implementation/testing/image batch fits ChatGPT/Codex subscription.")
    elif TIER2_RE.search(task):
        tier = "tier2-claude"
        reasons.append("Multi-file refactor/debugging/hook-guarded work fits Claude Code.")
    else:
        tier = "tier2-claude"
        reasons.append("Defaulted to Claude Code for general coding; offload reads to Tier 0 first.")

    sb_tier, sb_note = _scoreboard_suggestion(task_type, sensitive=is_sensitive, db_path=scoreboard_db)
    if sb_tier and tier not in ("tier0-local", "sarge-grok") and not (LLM_TRAINING_RE.search(task) and sb_tier == "tier2-claude"):
        tier = sb_tier
        if sb_note:
            reasons.append(sb_note)

    topology = _select_topology(tier, files=files, diff_lines=diff_lines, risk=risk)
    if topology == "parallel":
        reasons.append(f"High complexity (files={files}, diff_lines={diff_lines}, risk={risk}): escalate to parallel specialists + independent review.")

    info = TIERS[tier]
    author_key = {"tier1-gemini": "gemini", "tier2-claude": "claude", "tier3-codex": "codex"}.get(tier, "claude")
    rev_primary, rev_alt = CROSS_REVIEW[author_key]
    if LLM_TRAINING_RE.search(task) and rev_primary == "tier2-claude":
        rev_primary, rev_alt = rev_alt, "tier3-codex"
    return {
        "tier": tier,
        "topology": topology,
        "name": info["name"],
        "cli": info["cli"],
        "cost": info["cost"],
        "fallback": info["fallback"],
        "sensitive": is_sensitive,
        "reviewer": rev_primary,
        "reviewer_alt": rev_alt,
        "reasons": reasons,
    }


def route_review(author: str, sensitive: bool = False) -> dict[str, object]:
    """Enforce cross-model review: reviewer != author."""
    key = author.strip().lower()
    if key not in CROSS_REVIEW:
        raise ValueError(f"Unknown author '{author}'. Choose from: gemini, claude, codex.")
    primary, alt = CROSS_REVIEW[key]
    if sensitive and primary == "tier1-gemini":
        primary = alt
    info = TIERS[primary]
    return {
        "mode": "cross-model-review",
        "author": key,
        "tier": primary,
        "name": info["name"],
        "cli": info["cli"],
        "fallback": alt,
        "sensitive": sensitive,
        "reasons": [f"Cross-model rule: '{key}' wrote the code, so '{primary}' reviews it."],
    }


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv and raw_argv[0] in ("chair", "run", "handoff"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import orchestrator
        return orchestrator.main(raw_argv)

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--task", help="Task description to route")
    parser.add_argument("--sensitive", action="store_true", help="Keep off free Gemini API (money/mail/customer/PII)")
    parser.add_argument("--review", action="store_true", help="Pick a cross-model reviewer")
    parser.add_argument("--author", help="Author AI for --review (gemini|claude|codex)")
    parser.add_argument("--single-ai", help="Single-AI mode (local|gemini|codex|claude); multi-AI is optional")
    parser.add_argument("--available", help="Comma-separated available engines (e.g. local,gemini)")
    parser.add_argument("--files", type=int, default=0, help="Estimated number of files touched")
    parser.add_argument("--diff-lines", type=int, default=0, help="Estimated diff line count")
    parser.add_argument("--risk", choices=("low", "normal", "high"), default="normal", help="Task risk level")
    parser.add_argument("--task-type", help="Optional task category for scoreboard lookup")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    if args.review:
        if not args.author:
            parser.error("--review requires --author <gemini|claude|codex>")
        if args.single_ai:
            result = {
                "mode": "single-ai-self-check",
                "author": args.author,
                "tier": "tier0-local",
                "name": TIERS["tier0-local"]["name"],
                "cli": "python3 ~/Developer/project-toolkit/tools/gate.py",
                "fallback": "tier0-local",
                "sensitive": args.sensitive,
                "reasons": ["Single-AI mode: run local gate.py + checklist instead of cross-model review."],
            }
        else:
            result = route_review(args.author, sensitive=args.sensitive)
    elif args.task:
        result = route_task(
            args.task,
            sensitive=args.sensitive,
            single_ai=args.single_ai,
            available=args.available,
            files=args.files,
            diff_lines=args.diff_lines,
            risk=args.risk,
            task_type=args.task_type,
        )
    else:
        parser.error("Provide --task \"...\", --review --author <ai>, or subcommand: chair|run|handoff")

    # Consult usage_radar when not in single-AI mode to flag throttled/cooldown providers
    if not result.get("single_ai") and result.get("tier") in ("tier1-gemini", "tier2-claude", "tier3-codex"):
        try:
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import usage_radar
            snap = usage_radar.collect_snapshot()
            tier_map = {"tier1-gemini": "agy", "tier2-claude": "claude", "tier3-codex": "codex"}
            prov = tier_map.get(result["tier"])
            pinfo = snap["providers"].get(prov, {})
            if pinfo.get("status") in ("cooldown", "throttled", "error"):
                pick = usage_radar.pick_chair(snap, sensitive=args.sensitive)
                result["reasons"].append(f"Usage radar: {prov} is {pinfo['status']}; recommended chair is {pick['chair']}.")
        except Exception:
            pass

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Route     : {result['name']} [{result['tier']}]")
    if "topology" in result:
        print(f"Topology  : {result['topology']}")
    print(f"Run       : {result['cli']}")
    if "reviewer" in result:
        print(f"Reviewer  : {result['reviewer']} (alt: {result['reviewer_alt']})")
    if result.get("sensitive"):
        print("Privacy   : SENSITIVE (free Gemini API blocked)")
    print(f"Why       : {' '.join(result['reasons'])}")
    print("Status: pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
