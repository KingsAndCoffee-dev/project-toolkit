from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .cartridges import Cartridge, is_tie, load_cartridges, route_cartridges, select_domain_adapter
from .engine import EngineResponse, infer_action
from .executors import execute_cartridge
from .flywheel import log_flywheel_record
from .grammar import validate_action
from .safety import evaluate_safety

CLAUSE_SPLIT_RE = re.compile(r"\s*(?:;|->|\bthen\b|\band\s+then\b)\s*", re.IGNORECASE)


@dataclass
class LoopStep:
    step: int
    backend: str
    tool: str
    args: Dict[str, Any]
    safety_verdict: str
    status: str
    output_preview: str = ""
    error: str = ""
    latency_ms: int = 0


@dataclass
class LoopReport:
    status: str  # "pass" | "fail" | "needs_confirm" | "escalated"
    steps_taken: int
    summary: str
    steps: List[LoopStep] = field(default_factory=list)
    total_latency_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "steps_taken": self.steps_taken,
            "summary": self.summary,
            "total_latency_ms": self.total_latency_ms,
            "steps": [s.__dict__ for s in self.steps],
        }


def _split_clauses(task: str) -> List[str]:
    parts = [p.strip() for p in CLAUSE_SPLIT_RE.split(task.strip()) if p.strip()]
    return parts if parts else [task.strip()]


def _build_step_prompt(
    active_clause: str,
    history: List[str],
    step_num: int,
    max_steps: int,
    all_clauses_done: bool,
) -> str:
    if not history:
        return active_clause
    last = history[-1]
    if all_clauses_done:
        hist_block = "\n".join(history[-2:])
        return f"STEP {step_num}/{max_steps} VERIFY:\n{hist_block}\nAll steps succeeded. Choose tool 'done' with a short summary."
    if last.startswith("FAIL"):
        return f"{active_clause}\nPREVIOUS_ERROR: {last}\nFix the arguments using exact paths from the request."
    return active_clause


def _route_for_step(
    active_clause: str,
    registry: Dict[str, Cartridge],
    completed_tools: set[str],
    top_k: int,
    min_route_score: float,
) -> List[Cartridge]:
    routed = route_cartridges(active_clause, registry, top_k=max(top_k, 2) + len(completed_tools), min_score=min_route_score)
    fresh = [item for item in routed if item[0].name not in completed_tools] or routed
    if is_tie(fresh):
        return []
    return [c for c, _ in fresh][:top_k]


def _infer_step(
    task: str,
    active_clause: str,
    history: List[str],
    step_num: int,
    max_steps: int,
    matched_list: List[Cartridge],
    backend: str,
    model_path: Optional[Path],
    fallback_model_path: Any,
    adapters_dir: Optional[Path],
    server_url: str,
    all_clauses_done: bool,
) -> EngineResponse:
    include_done = step_num > 1
    if backend == "heuristic" and include_done and all_clauses_done:
        done_act = {
            "tool": "done",
            "args": {"summary": "All ICM loop steps passed verification."},
            "risk": "safe",
            "reason": "Prior steps succeeded cleanly.",
        }
        return EngineResponse(action=done_act, backend="heuristic", raw_text=json.dumps(done_act), latency_ms=0)

    prompt = _build_step_prompt(active_clause, history, step_num, max_steps, all_clauses_done)
    lora_path = select_domain_adapter(matched_list, adapters_dir) if adapters_dir else None
    return infer_action(
        task=prompt,
        cartridges=matched_list,
        backend=backend,
        model_path=model_path,
        fallback_model_path=fallback_model_path,
        lora_path=lora_path,
        server_url=server_url,
        include_done=include_done,
    )


def _step_failure_report(
    status: str,
    summary: str,
    steps: List[LoopStep],
) -> LoopReport:
    return LoopReport(
        status=status,
        steps_taken=len(steps),
        summary=summary,
        steps=steps,
        total_latency_ms=sum(s.latency_ms for s in steps),
    )


def _exec_loop_step(
    step_num: int,
    active: str,
    matched_list: List[Cartridge],
    matched_map: Dict[str, Cartridge],
    eng: EngineResponse,
    data_dir: Path,
    approved: bool,
    completed_tools: set[str],
    history: List[str],
    steps: List[LoopStep],
) -> tuple[bool, Optional[LoopReport]]:
    tool, args = eng.action["tool"], eng.action["args"]
    dec = evaluate_safety(matched_map[tool], args, approved=approved)
    if dec.verdict == "deny":
        steps.append(LoopStep(step_num, eng.backend, tool, args, "deny", "fail", error=dec.reason, latency_ms=eng.latency_ms))
        log_flywheel_record(data_dir, "escalations", active, matched_list, eng.action, "denied", dec.reason, eng.backend)
        return False, _step_failure_report("fail", f"Step {step_num}: {dec.reason}", steps)
    if dec.verdict == "confirm":
        steps.append(LoopStep(step_num, eng.backend, tool, args, "confirm", "needs_confirm", error=dec.reason, latency_ms=eng.latency_ms))
        return False, _step_failure_report("needs_confirm", f"Step {step_num}: {dec.reason}", steps)

    res = execute_cartridge(matched_map[tool], args)
    preview = res.output.splitlines()[0][:100] if res.output else ""
    steps.append(LoopStep(step_num, eng.backend, tool, args, "allow", "pass" if res.ok else "fail", output_preview=preview, error=res.error[:120], latency_ms=eng.latency_ms))
    if res.ok:
        completed_tools.add(tool)
        history.append(f"OK step {step_num}: {tool}")
        log_flywheel_record(data_dir, "successes", active, matched_list, eng.action, "pass", "", eng.backend)
        return True, None
    history.append(f"FAIL {tool} ({args}) -> {res.error[:80]}")
    log_flywheel_record(data_dir, "escalations", active, matched_list, eng.action, "fail", res.error, eng.backend)
    return False, None


def run_loop(
    task: str,
    cartridges_dir: Path,
    data_dir: Path,
    max_steps: int = 4,
    backend: str = "cascade",
    model_path: Optional[Path] = None,
    fallback_model_path: Any = None,
    adapters_dir: Optional[Path] = None,
    server_url: str = "http://127.0.0.1:9931",
    top_k: int = 2,
    min_route_score: float = 3.0,
    approved: bool = False,
) -> LoopReport:
    """Bounded ICM In -> Do -> Out -> Check -> Reflect/Retry loop reasoning."""
    registry = load_cartridges(cartridges_dir)
    if not registry:
        return LoopReport("fail", 0, f"No cartridges found in {cartridges_dir}")

    clauses, clause_idx = _split_clauses(task), 0
    history: List[str] = []
    steps: List[LoopStep] = []
    completed_tools: set[str] = set()
    seen_calls: set[str] = set()

    for step_num in range(1, max(1, max_steps) + 1):
        all_done = clause_idx >= len(clauses)
        active = clauses[min(clause_idx, len(clauses) - 1)]
        matched_list = [] if all_done else _route_for_step(active, registry, completed_tools, top_k, min_route_score)
        if not all_done and not matched_list:
            steps.append(LoopStep(step_num, "tier0-gate", "escalate", {"needed_capability": active}, "confirm", "escalated", error="Out of domain (T0)"))
            return _step_failure_report("escalated", f"Step {step_num}: Tier 0 escalated out-of-domain goal.", steps)

        matched_map = {c.name: c for c in matched_list}
        eng = _infer_step(task, active, history, step_num, max_steps, matched_list, backend, model_path, fallback_model_path, adapters_dir, server_url, all_done)
        if validate_action(eng.action, matched_map):
            return _step_failure_report("fail", f"Step {step_num}: invalid schema output.", steps)

        tool, args = eng.action["tool"], eng.action["args"]
        if tool == "done":
            steps.append(LoopStep(step_num, eng.backend, "done", args, "allow", "pass", output_preview=str(args.get("summary", "")), latency_ms=eng.latency_ms))
            return _step_failure_report("pass", str(args.get("summary", "Loop completed.")), steps)
        if tool == "escalate":
            steps.append(LoopStep(step_num, eng.backend, "escalate", args, "confirm", "escalated", error=str(args.get("needed_capability", "")), latency_ms=eng.latency_ms))
            return _step_failure_report("escalated", f"Step {step_num}: escalated ({args.get('needed_capability', '')}).", steps)

        sig = f"{tool}:{json.dumps(args, sort_keys=True)}"
        if sig in seen_calls:
            return _step_failure_report("pass" if all_done else "escalated", "Stopped duplicate action loop cleanly.", steps)
        seen_calls.add(sig)

        step_ok, early = _exec_loop_step(step_num, active, matched_list, matched_map, eng, data_dir, approved, completed_tools, history, steps)
        if early is not None:
            return early
        if step_ok:
            clause_idx += 1
            if clause_idx >= len(clauses) and step_num == max_steps:
                return _step_failure_report("pass", f"Completed {len(clauses)} step(s).", steps)

    final_ok = clause_idx >= len(clauses) and bool(steps) and steps[-1].status == "pass"
    return _step_failure_report("pass" if final_ok else "fail", "Reached max loop steps.", steps)
