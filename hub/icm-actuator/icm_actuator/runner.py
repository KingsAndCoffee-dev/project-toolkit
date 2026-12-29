from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .cache import DEFAULT_TTL_SECONDS, get_cached_result, store_cached_result
from .cartridges import Cartridge, is_tie, load_cartridges, route_cartridges, select_domain_adapter
from .engine import EngineResponse, infer_action
from .executors import ExecutionResult, execute_cartridge
from .fastpath import match_tier0_fastpath
from .flywheel import log_flywheel_record
from .grammar import validate_action
from .icm_stage import parse_stage_file, write_check_file
from .safety import SafetyDecision, evaluate_safety, redact_secrets


@dataclass
class RunReport:
    status: str  # "pass" | "fail" | "needs_confirm" | "escalated" | "dry_run"
    backend: str
    matched_tools: List[str]
    action: Dict[str, Any]
    safety_verdict: str
    safety_reason: str
    output: str = ""
    error: str = ""
    latency_ms: int = 0
    flywheel_log: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "status": self.status,
            "backend": self.backend,
            "matched_tools": self.matched_tools,
            "action": self.action,
            "safety_verdict": self.safety_verdict,
            "safety_reason": self.safety_reason,
            "output": self.output,
            "error": self.error,
            "latency_ms": self.latency_ms,
            "flywheel_log": self.flywheel_log,
        }
        if self.extra:
            data["extra"] = self.extra
        return data


@dataclass
class BatchReport:
    status: str  # "pass" | "partial" | "fail"
    count: int
    passed: int
    failed: int
    results: List[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "count": self.count,
            "passed": self.passed,
            "failed": self.failed,
            "results": self.results,
        }


def _apply_cwd_to_args(cart: Cartridge, args: Dict[str, Any], cwd: Optional[Path]) -> Dict[str, Any]:
    if cwd is None:
        return args
    updated = dict(args)
    cwd_str = str(cwd.expanduser())
    for key in ("cwd", "repo_path", "path"):
        if key in cart.args:
            val = updated.get(key)
            if val is None or str(val).strip() in ("", "."):
                updated[key] = cwd_str
    return updated


def _tier0_escalate_report(
    task: str,
    data_dir: Path,
    min_route_score: float,
    caller: str = "",
    source: str = "agent",
) -> RunReport:
    esc_action = {
        "tool": "escalate",
        "args": {"needed_capability": f"No local cartridge matched task (score < {min_route_score})"},
        "risk": "confirm",
        "reason": "Tier 0 router short-circuited out-of-domain task in 0ms.",
    }
    log_path = log_flywheel_record(
        data_dir, "escalations", task, [], esc_action, "escalated", "out_of_domain_t0", "tier0-gate",
        caller=caller, source=source,
    )
    return RunReport(
        status="escalated",
        backend="tier0-gate",
        matched_tools=[],
        action=esc_action,
        safety_verdict="confirm",
        safety_reason="Tier 0 confidence gate blocked out-of-domain task in 0ms (0 tokens).",
        latency_ms=0,
        flywheel_log=str(log_path),
    )


def _try_l2_exec_heal(
    task: str,
    matched_list: List[Cartridge],
    matched_map: Dict[str, Cartridge],
    eng: EngineResponse,
    fallback_model_path: Any,
    server_url: str,
    approved: bool,
    decision: SafetyDecision,
    res: ExecutionResult,
    cwd: Optional[Path] = None,
) -> tuple[SafetyDecision, ExecutionResult]:
    has_l2_http = isinstance(fallback_model_path, str) and fallback_model_path.startswith("http")
    has_l2_file = isinstance(fallback_model_path, Path) and fallback_model_path.exists()
    if not (has_l2_http or has_l2_file):
        return decision, res
    try:
        l2 = infer_action(
            task=task,
            cartridges=matched_list,
            backend="llama-server" if has_l2_http else "llama-cli",
            model_path=fallback_model_path if has_l2_file else None,
            server_url=str(fallback_model_path) if has_l2_http else server_url,
        )
        if not validate_action(l2.action, matched_map) and l2.action["tool"] in matched_map:
            l2_cart = matched_map[l2.action["tool"]]
            l2_args = _apply_cwd_to_args(l2_cart, l2.action["args"], cwd)
            l2_dec = evaluate_safety(l2_cart, l2_args, approved=approved, cwd=cwd)
            if l2_dec.verdict == "allow":
                l2_res = execute_cartridge(l2_cart, l2_args, cwd=cwd)
                if l2_res.ok:
                    l2.action["args"] = l2_args
                    eng.action = l2.action
                    tag = "L2-server-exec-heal" if has_l2_http else f"L2-exec-heal({fallback_model_path.stem})"
                    eng.backend = f"cascade:{tag}"
                    eng.latency_ms += l2.latency_ms
                    return l2_dec, l2_res
    except Exception:
        pass
    return decision, res


def _execute_and_finalize(
    task: str,
    cart: Cartridge,
    matched_list: List[Cartridge],
    matched_map: Dict[str, Cartridge],
    matched_names: List[str],
    eng: EngineResponse,
    decision: SafetyDecision,
    data_dir: Path,
    backend: str,
    fallback_model_path: Any,
    server_url: str,
    approved: bool,
    cwd: Optional[Path] = None,
    caller: str = "",
    source: str = "agent",
    use_cache: bool = True,
    cache_ttl_seconds: float = DEFAULT_TTL_SECONDS,
) -> RunReport:
    action_args = _apply_cwd_to_args(cart, eng.action["args"], cwd)
    eng.action["args"] = action_args

    cache_hit = False
    res: Optional[ExecutionResult] = None
    if use_cache:
        res = get_cached_result(data_dir, cart, action_args, cwd=cwd, ttl_seconds=cache_ttl_seconds)
        if res is not None:
            cache_hit = True

    if res is None:
        res = execute_cartridge(cart, action_args, cwd=cwd)
        if not res.ok and backend == "cascade" and eng.backend.startswith("cascade:L1"):
            decision, res = _try_l2_exec_heal(
                task, matched_list, matched_map, eng, fallback_model_path, server_url, approved, decision, res, cwd=cwd
            )
        if use_cache and res.ok:
            store_cached_result(data_dir, cart, eng.action["args"], res, cwd=cwd)

    bucket = "successes" if res.ok else "escalations"
    status = "pass" if res.ok else "fail"
    log_path = log_flywheel_record(
        data_dir, bucket, task, matched_list, eng.action, status, "" if res.ok else res.error, eng.backend,
        caller=caller, source=source, cache_hit=cache_hit,
    )
    extra: Dict[str, Any] = {"cache_hit": True} if cache_hit else {}
    return RunReport(
        status=status,
        backend=eng.backend,
        matched_tools=matched_names,
        action=eng.action,
        safety_verdict="allow",
        safety_reason=decision.reason,
        output=redact_secrets(res.output),
        error="" if res.ok else redact_secrets(res.error),
        latency_ms=0 if cache_hit else eng.latency_ms,
        flywheel_log=str(log_path),
        extra=extra,
    )


def run_task(
    task: str,
    cartridges_dir: Path,
    data_dir: Path,
    backend: str = "auto",
    model_path: Optional[Path] = None,
    fallback_model_path: Any = None,
    adapters_dir: Optional[Path] = None,
    server_url: str = "http://127.0.0.1:9931",
    top_k: int = 3,
    min_route_score: float = 3.0,
    approved: bool = False,
    dry_run: bool = False,
    cwd: Optional[Path] = None,
    caller: str = "",
    source: str = "agent",
    use_fastpath: bool = True,
    use_cache: bool = True,
    cache_ttl_seconds: float = DEFAULT_TTL_SECONDS,
    registry: Optional[Dict[str, Cartridge]] = None,
) -> RunReport:
    reg = registry if registry is not None else load_cartridges(cartridges_dir)
    if not reg:
        return RunReport("fail", backend, [], {}, "deny", "No cartridges loaded.", error=f"No cartridges in {cartridges_dir}")

    # Tier 0 exact fast path skips nano model in 0ms for obvious read-only tasks
    fast_action = match_tier0_fastpath(task, reg, cwd=cwd) if use_fastpath else None
    if fast_action is not None:
        cart = reg[fast_action["tool"]]
        matched_list = [cart]
        matched_map = {cart.name: cart}
        matched_names = [cart.name]
        eng = EngineResponse(action=fast_action, raw_text="", backend="tier0-fastpath", latency_ms=0)
    else:
        routed = route_cartridges(task, reg, top_k=max(top_k, 2), min_score=min_route_score)
        if not routed or is_tie(routed):
            return _tier0_escalate_report(task, data_dir, min_route_score, caller=caller, source=source)

        matched_list = [c for c, _ in routed[:top_k]]
        matched_map = {c.name: c for c in matched_list}
        matched_names = [c.name for c in matched_list]
        lora_path = select_domain_adapter(matched_list, adapters_dir) if adapters_dir else None

        try:
            eng = infer_action(task, matched_list, backend, model_path, fallback_model_path, lora_path, server_url)
        except Exception as exc:
            lp = log_flywheel_record(
                data_dir, "escalations", task, matched_list, {}, "fail", str(exc), backend,
                caller=caller, source=source,
            )
            return RunReport("fail", backend, matched_names, {}, "deny", "Inference error.", error=str(exc), flywheel_log=str(lp))

    val_errors = validate_action(eng.action, matched_map)
    if val_errors:
        err = "; ".join(val_errors)
        lp = log_flywheel_record(
            data_dir, "escalations", task, matched_list, eng.action, "fail", err, eng.backend,
            caller=caller, source=source,
        )
        return RunReport("fail", eng.backend, matched_names, eng.action, "deny", "Schema validation failed.", error=err, latency_ms=eng.latency_ms, flywheel_log=str(lp))

    tool_name = eng.action["tool"]
    if tool_name == "escalate":
        lp = log_flywheel_record(
            data_dir, "escalations", task, matched_list, eng.action, "escalated",
            eng.action["args"].get("needed_capability", ""), eng.backend, caller=caller, source=source,
        )
        return RunReport("escalated", eng.backend, matched_names, eng.action, "confirm", "Nano requested escalation.", latency_ms=eng.latency_ms, flywheel_log=str(lp))

    cart = matched_map[tool_name]
    action_args = _apply_cwd_to_args(cart, eng.action["args"], cwd)
    eng.action["args"] = action_args
    decision = evaluate_safety(cart, action_args, approved=approved, cwd=cwd)
    if decision.verdict == "deny":
        lp = log_flywheel_record(
            data_dir, "escalations", task, matched_list, eng.action, "denied", decision.reason, eng.backend,
            caller=caller, source=source,
        )
        return RunReport("fail", eng.backend, matched_names, eng.action, "deny", decision.reason, error=decision.reason, latency_ms=eng.latency_ms, flywheel_log=str(lp))
    if decision.verdict == "confirm":
        return RunReport("needs_confirm", eng.backend, matched_names, eng.action, "confirm", decision.reason, latency_ms=eng.latency_ms)
    if dry_run:
        return RunReport("dry_run", eng.backend, matched_names, eng.action, "allow", decision.reason, latency_ms=eng.latency_ms)

    return _execute_and_finalize(
        task, cart, matched_list, matched_map, matched_names, eng, decision, data_dir,
        backend, fallback_model_path, server_url, approved,
        cwd=cwd, caller=caller, source=source, use_cache=use_cache, cache_ttl_seconds=cache_ttl_seconds,
    )


def split_batch_tasks(tasks_text: str) -> List[str]:
    """Split newline-separated batch tasks, skipping blank lines and # comments."""
    items: List[str] = []
    for raw in tasks_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        items.append(line)
    return items


def run_batch(
    tasks_text: str,
    cartridges_dir: Path,
    data_dir: Path,
    backend: str = "auto",
    model_path: Optional[Path] = None,
    fallback_model_path: Any = None,
    adapters_dir: Optional[Path] = None,
    server_url: str = "http://127.0.0.1:9931",
    top_k: int = 3,
    approved: bool = False,
    dry_run: bool = False,
    cwd: Optional[Path] = None,
    caller: str = "",
    source: str = "agent",
) -> BatchReport:
    """Execute newline-separated tasks in one process start, loading cartridges once."""
    tasks = split_batch_tasks(tasks_text)
    registry = load_cartridges(cartridges_dir)
    results: List[Dict[str, Any]] = []
    passed = 0
    failed = 0
    for t in tasks:
        rep = run_task(
            task=t,
            cartridges_dir=cartridges_dir,
            data_dir=data_dir,
            backend=backend,
            model_path=model_path,
            fallback_model_path=fallback_model_path,
            adapters_dir=adapters_dir,
            server_url=server_url,
            top_k=top_k,
            approved=approved,
            dry_run=dry_run,
            cwd=cwd,
            caller=caller,
            source=source,
            registry=registry,
        )
        ok = rep.status in ("pass", "dry_run")
        if ok:
            passed += 1
        else:
            failed += 1
        results.append({"task": t, "report": rep.to_dict()})

    status = "pass" if failed == 0 else ("partial" if passed > 0 else "fail")
    return BatchReport(status=status, count=len(tasks), passed=passed, failed=failed, results=results)


def run_stage_dir(
    stage_dir: Path,
    cartridges_dir: Path,
    data_dir: Path,
    backend: str = "auto",
    model_path: Optional[Path] = None,
    server_url: str = "http://127.0.0.1:9931",
    approved: bool = False,
) -> RunReport:
    stage_file = stage_dir / "STAGE.md"
    if not stage_file.exists():
        raise FileNotFoundError(f"Missing STAGE.md in {stage_dir}")
    stage = parse_stage_file(stage_file)
    report = run_task(stage.compact_prompt(), cartridges_dir, data_dir, backend, model_path, server_url=server_url, approved=approved)
    check_status = report.status if report.status in ("pass", "fail", "needs_confirm") else "fail"
    write_check_file(stage_dir, check_status, f"Tool {report.action.get('tool', 'none')} finished with {report.status}.", [f"Backend: {report.backend}", f"Safety: {report.safety_verdict}"])
    return report
