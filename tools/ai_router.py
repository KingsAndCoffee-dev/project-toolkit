#!/usr/bin/env python3
"""AI ROUTER: route coding, media, and review tasks across Local, Gemini, Claude, and ChatGPT/Codex.

CONTACTS: usage_radar probes agy, codex-usage and local actuator. route_task stays offline.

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
    r"customers?|clients?|private|confidential|mail|emails?|invoices?|taxes|financial|pii|benefits?|salary|diagnosis|email|gmail|outlook|password|secret|token|billing|payment|money)\b",
    re.IGNORECASE,
)

LOCAL_EDIT = re.compile(
    r"^(?:please )?(?:rename (?:one |a |the )?file|list files|count lines|"
    r"show (?:the )?git diff|format (?:one |a |the )?file)\b", re.I)
RESEARCH = re.compile(r"\b(research|fact[- ]?check|verify sources|literature review)\b", re.I)
CODING_TASK = re.compile(
    r"\b(?:refactor\w*|fix(?:es|ing|ed)?|implement\w*|debug\w*|coding|patch|rewrite|"
    r"add|build|develop|modify|update|repair|migrate|scaffold|write|create|"
    r"unit tests?|integration tests?|test suite|code changes?|"
    r"(?:video|audio|browser|multimodal|automation) (?:parser|decoder|encoder|api|library|module|helper|plugin))\b",
    re.IGNORECASE)
AGY_CHECK = re.compile(
    r"^\s*(?:automation\s*$|script run\b)|\b(?:scheduled automation|automation (?:job|run|script run)|"
    r"(?:run|execute) (?:the )?automation script|"
    r"(?:browser|multimodal|visual|screenshots?|video|audio)[ -](?:qa|checks?|review|inspection|comparison)|"
    r"browser testing|(?:take|capture|compare|review|inspect|verify|check|analy[sz]e) "
    r"(?:(?:a|the|these) )?(?:screenshots?|browser|video|audio|visuals?|youtube)|"
    r"(?:check|verify|inspect|review) [^.!?\n]{1,60} in (?:the )?browser)\b", re.IGNORECASE)
VISUAL_ACTION = re.compile(
    r"\b(?:checks?|inspect|compare|verify|review|qa|screenshots?|visual|capture|analy[sz]e)\b",
    re.IGNORECASE)
HARD = re.compile(r"\b(architect\w*|debug\w*|security|multi[- ]file|complex|refactor\w*)\b", re.I)
BACKGROUND = re.compile(r"\b(background monitoring|monitor public|grok|x research|overnight monitoring)\b", re.I)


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
    r"\b(image batch|chatgpt|codex|dall-e|gpt|unit tests?|test suites?|second opinion|"
    r"scoped|pr review|scaffold|benchmark|routing|state machines?|backend contracts?|endpoints?|"
    r"terminal|cli execution|webdev|designarena|design review)\b",
    re.IGNORECASE,
)

TIER2_RE = re.compile(
    r"\b(refactor|debug|race|deadlock|security|auth|hook|migration|multi-file|rust|"
    r"tauri|fastapi|complex|fix bug|crash|memory leak|shader|webgl|animation|visualizer|"
    r"graphics|ui|design|architect|plan|css|tokens)\b",
    re.IGNORECASE,
)

GROK_UNSAFE_RE = re.compile(
    r"\b(refactor|auth|security|exploit|production|deploy|credential|ssh|kubeconfig|migration|multi-file)\b",
    re.IGNORECASE,
)

CONTEXT_K_RE = re.compile(r"\b(\d{3,4})\s*k\s*(?:tokens?|ctx|context)\b", re.IGNORECASE)
CONTEXT_M_RE = re.compile(r"\b1\s*m\s*(?:tokens?|ctx|context)\b", re.IGNORECASE)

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
        "name": "Tier 1: Gemini via Antigravity",
        "cli": "ai-dispatch run --lane public --role research --readonly -- \"<task>\"",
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
    "grok-manual": {
        "name": "Grok Build (headless via cursor-agent)",
        "cli": "cursor-agent -p \"<task>\" --model grok-4.7 --output-format text",
        "cost": "Grok Build included usage (public X/monitoring only; shared cloud VM — NO credentials/secrets)",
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
    if risk == "high" or (risk != "low" and (files >= 5 or diff_lines >= 250)):
        return "parallel"
    return "single"


def _estimate_context_k(task: str, context_k: int = 0) -> int:
    """Return explicit or estimated prompt context size in thousands of tokens."""
    if context_k > 0:
        return context_k
    m_match = CONTEXT_M_RE.search(task)
    if m_match:
        return 1000
    k_match = CONTEXT_K_RE.search(task)
    if k_match:
        return int(k_match.group(1))
    return max(0, len(task) // 4000)


def _select_effort(tier: str, task: str, risk: str = "normal", topology: str = "single") -> str:
    """Choose cost-effective reasoning effort per ecosystem (avoid Opus Max & Neon xHigh waste)."""
    if tier == "tier0-local":
        return "none"
    if tier == "grok-manual":
        return "low"
    if tier == "tier2-claude":
        if risk == "high":
            return "max"
        if topology == "parallel" or TIER2_RE.search(task):
            return "high"
        return "medium"
    if tier == "tier1-gemini":
        if risk == "high":
            return "high"
        if RESEARCH.search(task):
            return "low"
        return "medium"
    if tier == "tier3-codex":
        return "high" if risk == "high" else "medium"
    return "medium"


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
        if sensitive and ai in ("gemini", "agy"):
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
    context_k: int = 0,
) -> dict[str, object]:
    """Return routing decision dict for a task description."""
    import answer_cache
    is_sensitive = sensitive or answer_cache.sensitive(task) or bool(SENSITIVE_RE.search(task))
    local = TIER0_RE.search(task) or LOCAL_EDIT.search(task.strip())
    est_k = _estimate_context_k(task, context_k)
    reasons: list[str] = []
    forced_tier = _resolve_single_ai(single_ai, available)

    if forced_tier:
        tier = "tier0-local" if local else forced_tier
        if tier == "tier1-gemini" and is_sensitive:
            tier = "tier0-local"
            reasons.append("Sensitive Gemini request blocked. Handle locally.")
        else:
            reasons.append(f"Single-AI mode active ({tier}); multi-AI routing is optional.")
        info = TIERS[tier]
        topology = _select_topology(tier, files=files, diff_lines=diff_lines, risk=risk)
        return {
            "tier": tier,
            "topology": topology,
            "effort": _select_effort(tier, task, risk=risk, topology=topology),
            "context_k": est_k,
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

    grok_blocked = (
        is_sensitive
        or risk == "high"
        or est_k >= 200
        or bool(GROK_UNSAFE_RE.search(task))
    )
    if BACKGROUND.search(task) and not grok_blocked:
        tier = "grok-manual"
        reasons.append("Grok Build runs headless via cursor-agent -p (public only; shared VM — no credentials/secrets).")
    elif SHELL_GIT_RE.search(task) and not is_sensitive:
        tier = "tier0-local"
        reasons.append("Shell/git/push runs locally via safe_push.py or the active coordinator (with OK).")
    elif local:
        tier = "tier0-local"
        reasons.append("Deterministic check/status/gate fits local 0-token tools.")
    elif LLM_TRAINING_RE.search(task):
        tier = "tier3-codex" if is_sensitive else "tier1-gemini"
        reasons.append("AI training/LLM work avoids Claude per preference; routed to " + ("ChatGPT/Codex." if is_sensitive else "Gemini."))
    elif is_sensitive:
        if TIER3_RE.search(task) and est_k < 200:
            tier = "tier3-codex"
            reasons.append("Sensitive/private data detected: blocked free Gemini API; routed to ChatGPT subscription.")
        else:
            tier = "tier2-claude"
            reasons.append("Sensitive/private data detected: blocked free Gemini API; routed to Claude Code subscription.")
    elif RESEARCH.search(task) or TIER1_RE.search(task):
        tier = "tier1-gemini"
        reasons.append("Multimodal/UI/video/research/planning fits Gemini.")
    elif TIER3_RE.search(task):
        if est_k >= 200:
            tier = "tier1-gemini"
            reasons.append(f"Context ~{est_k}K >=200K avoids GPT-6.3 >272K cliff; routed to Gemini Neon long-context.")
        else:
            tier = "tier3-codex"
            reasons.append("Terminal/WebDev/scoped implementation/testing/image batch fits ChatGPT/Codex subscription.")
    elif TIER2_RE.search(task):
        tier = "tier2-claude"
        reasons.append("Multi-file refactor/debugging/hook-guarded work fits Claude Code.")
    elif est_k >= 200:
        tier = "tier1-gemini"
        reasons.append(f"Context ~{est_k}K >=200K fits Gemini Neon long-context retrieval.")
    else:
        tier = "tier2-claude"
        reasons.append("Defaulted to Claude Code for general coding; offload reads to Tier 0 first.")

    sb_tier, sb_note = _scoreboard_suggestion(task_type, sensitive=is_sensitive, db_path=scoreboard_db)
    if sb_tier and tier not in ("tier0-local", "grok-manual") and not (LLM_TRAINING_RE.search(task) and sb_tier == "tier2-claude"):
        if not (est_k >= 200 and sb_tier == "tier3-codex"):
            tier = sb_tier
            if sb_note:
                reasons.append(sb_note)

    topology = _select_topology(tier, files=files, diff_lines=diff_lines, risk=risk)
    if topology == "parallel":
        reasons.append(f"High complexity (files={files}, diff_lines={diff_lines}, risk={risk}): escalate to parallel specialists + independent review.")
    effort = _select_effort(tier, task, risk=risk, topology=topology)

    info = TIERS[tier]
    author_key = {"tier1-gemini": "gemini", "tier2-claude": "claude", "tier3-codex": "codex"}.get(tier, "claude")
    rev_primary, rev_alt = CROSS_REVIEW[author_key]
    if LLM_TRAINING_RE.search(task) and rev_primary == "tier2-claude":
        rev_primary, rev_alt = rev_alt, "tier3-codex"
    if topology != "parallel":
        rev_primary = rev_alt = "tier0-local"
    elif is_sensitive:
        rev_alt = "tier0-local"
    return {
        "tier": tier,
        "topology": topology,
        "effort": effort,
        "context_k": est_k,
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
        "fallback": "tier0-local" if sensitive else alt,
        "sensitive": sensitive,
        "reasons": [f"Cross-model rule: '{key}' wrote the code, so '{primary}' reviews it."],
    }


def select_reviewer(author, snap, sensitive):
    """Prefer independent coding workers. Only quota reserve permits agy review."""
    import usage_radar as radar

    author = {"chatgpt": "codex", "gemini": "agy"}.get(author, author)
    others = [name for name in ("claude", "codex") if name != author]
    ranked = radar.pick_chair(snap, sensitive=sensitive)["eligible"]
    for name in ranked:
        if name in others:
            return name, ""

    def availability(name):
        provider = snap["providers"].get(name, {})
        status = provider.get("status")
        if not provider.get("installed") or status in ("missing", "uninstalled", "unavailable"):
            return "unavailable"
        if status == "throttled" or radar.pressure(provider) >= 1:
            return "reserve"
        return "retry"

    states = {availability(name) for name in others}
    if states == {"reserve"} and not sensitive and author != "agy":
        if "agy" in ranked:
            return "agy", ""
        states.add(availability("agy"))
    if "retry" in states:
        return None, "No eligible independent reviewer. Retry when available."
    if "unavailable" in states:
        return "skipped", "no independent reviewer available"
    return "skipped", "All permitted independent reviewers at reserve."


def live_effort(task, risk, provider):
    from usage_radar import usage
    hard = risk == "high" or HARD.search(task)
    meters = [usage(provider, k) for k in ("five_hour_used_pct", "weekly_used_pct")]
    return "high" if hard and all(v is not None and v < 50 for v in meters) else "medium"


def agy_role(task, role, context_k):
    if role == "research" or context_k >= 200 or RESEARCH.search(task):
        return True
    if CODING_TASK.search(task):
        return False
    if role == "automation":
        return True
    if role in ("browser", "multimodal", "visual-qa") and VISUAL_ACTION.search(task):
        return True
    return bool(AGY_CHECK.search(task))


def workers(task, route, snap, role="", allowed=None):
    """Balance eligible workers. An empty list means wait or hand off."""
    import usage_radar as radar
    tier = route["tier"]
    if tier == "tier0-local":
        return ["local"]
    if tier == "grok-manual":
        return []
    private = route["sensitive"]
    required = agy_role(task, role, route.get("context_k", 0))
    if required and not private:
        order = ["agy", "claude", "codex"]
    elif tier == "tier3-codex":
        order = ["codex", "claude"]
    else:
        order = ["claude", "codex"]
    if allowed == ["agy"] and os.environ.get("AI_DISPATCH_ALLOW_AGY_CODING") == "1" and "agy" not in order:
        order.append("agy")
    if LLM_TRAINING_RE.search(task):
        order = [x for x in order if x != "claude"]
    if re.search(r"\bimage batch(?:es)?\b", task, re.I):
        order = ["codex"]
    if allowed is not None:
        engines = {"agy" if x == "gemini" else x for x in allowed}
        order = [x for x in order if x in engines]
    ranked = []
    for i, name in enumerate(order):
        if private and name in ("agy", "gemini"):
            continue
        if route.get("context_k", 0) >= 200 and name == "codex":
            continue
        if not radar.eligible(snap, name):
            continue
        load = radar.weighted_load(snap["providers"][name])
        ranked.append((load + i * 0.15, name))
    return [name for _, name in sorted(ranked)]


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv[:1] == ["relay"]:
        import _relay
        return _relay.main(raw_argv[1:])
    if raw_argv[:1] == ["scoreboard"]:
        import _outcomes
        return _outcomes.main(raw_argv[1:])
    if raw_argv and raw_argv[0] in ("chair", "run", "handoff"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import orchestrator
        return orchestrator.main(raw_argv)

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], epilog="Subcommands: relay, scoreboard, chair, run, handoff.")
    parser.add_argument("--task", help="Task description to route")
    parser.add_argument("--sensitive", action="store_true", help="Keep off free Gemini API (money/mail/customer/PII)")
    parser.add_argument("--review", action="store_true", help="Pick a cross-model reviewer")
    parser.add_argument("--author", help="Author AI for --review (gemini|claude|codex)")
    parser.add_argument("--single-ai", help="Single-AI mode (local|gemini|codex|claude); multi-AI is optional")
    parser.add_argument("--available", help="Comma-separated available engines (e.g. local,gemini)")
    parser.add_argument("--files", type=int, default=0, help="Estimated number of files touched")
    parser.add_argument("--diff-lines", type=int, default=0, help="Estimated diff line count")
    parser.add_argument("--risk", choices=("low", "normal", "high"), default="normal", help="Task risk level")
    parser.add_argument("--context-k", type=int, default=0, help="Estimated input context size in K tokens (flags >=200K cliffs)")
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
            context_k=args.context_k,
        )
    else:
        parser.error("Provide --task \"...\", --review --author <ai>, or subcommand: chair|run|handoff")

    if args.task and result["tier"] == "tier0-local":
        result["worker"] = "local"
    if args.review and not args.single_ai:
        import usage_radar
        snap = usage_radar.collect_snapshot()
        author = result["author"]
        worker, note = select_reviewer(author, snap, args.sensitive)
        result["worker"] = None if worker == "skipped" else worker
        if worker == "agy":
            result["reasons"] = ["Independent coding reviewer at reserve. Use agy for read-only review."]
        result["cli"] = (
            f'ai-dispatch run --ai {worker} --lane audit --role review --readonly '
            + (f"--author {author} " if worker == "agy" else "")
            + ("--sensitive " if args.sensitive else "") + '-- "<review task>"'
            if result["worker"] else note
        )
    if args.task and not args.review and result["tier"] != "tier0-local":
        import usage_radar
        snap = usage_radar.collect_snapshot()
        allowed = [x.strip() for x in args.available.split(",")] if args.available else None
        if result.get("single_ai"):
            allowed = [result["tier"].split("-")[-1]]
        choices = workers(args.task, result, snap, allowed=allowed)
        if result["tier"] == "grok-manual":
            result["worker"] = "grok" if usage_radar.eligible(snap, "grok") else None
            detail = snap["providers"]["grok"]["status"]
            result["cli"] = "cursor-agent -p \"<task>\" --model grok-4.7 --output-format text (manual handoff if missing or logged out)"
            if not result["worker"]:
                result["cli"] = "Wait for fresh, available Grok quota."
            result["reasons"].append("Grok meter: " + detail)
        else:
            result["eligible_workers"] = choices
            result["worker"] = choices[0] if choices else None
            result["quota_status"] = {k: v.get("status") for k, v in snap["providers"].items()}
            if choices:
                result["effort"] = live_effort(args.task, args.risk, snap["providers"][choices[0]])
                role = "research --readonly" if RESEARCH.search(args.task) else "build"
                flags = " --sensitive" if result["sensitive"] else ""
                if args.context_k >= 200:
                    flags += f" --context-k {args.context_k}"
                if allowed:
                    flags += " --ai " + choices[0]
                result["cli"] = f'ai-dispatch run --lane task --role {role}{flags} -- "<task>"'
                result["reasons"].append("Usage-adjusted worker: " + choices[0])
            else:
                result["cli"] = "Wait for quota or use local tools."
                result["reasons"].append("No eligible worker.")
    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    if "worker" in result:
        print("Live worker:", result["worker"] or "wait")
    print(f"Task fit  : {result['name']} [{result['tier']}]")
    if "topology" in result:
        print(f"Topology  : {result['topology']}")
    if "effort" in result:
        print(f"Effort    : {result['effort']}")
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
