from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import List, Optional

from .cartridges import load_cartridges, route_cartridges
from .distill import prepare_distill_dataset, prepare_domain_datasets, record_correction
from .engine import is_llama_server_alive
from .grammar import build_action_gbnf, build_action_json_schema
from . import activity
from .flywheel import resolve_source
from .loop import run_loop
from .runner import run_batch, run_stage_dir, run_task, split_batch_tasks
from .startup import daemon_status, install_launch_agent, run_startup_preflight, uninstall_launch_agent
from .safety import redact_secrets
from .telemetry import (
    collect_stats,
    format_learn_routes_report,
    format_sarge_summary,
    format_stats_summary,
    learn_routing_keywords,
    save_learned_synonyms,
)
from .toolkit_bridge import import_toolkit_registry

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CARTRIDGES_DIR = PROJECT_ROOT / "cartridges"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_MODELS_DIR = PROJECT_ROOT / "models"
DEFAULT_ADAPTERS_DIR = PROJECT_ROOT / "adapters"


def _resolve_model(arg_model: Optional[str]) -> Optional[Path]:
    if arg_model:
        return Path(arg_model).expanduser()
    env_model = os.environ.get("ICM_ACTUATOR_MODEL")
    if env_model:
        return Path(env_model).expanduser()
    if DEFAULT_MODELS_DIR.exists():
        for name in (
            "qwen2.5-0.5b-instruct-q4_k_m.gguf",
            "SmolLM2-135M-Instruct-Q2_K.gguf",
            "SmolLM2-135M-Instruct-Q4_K_M.gguf",
        ):
            preferred = DEFAULT_MODELS_DIR / name
            if preferred.exists():
                return preferred
        ggufs = sorted(DEFAULT_MODELS_DIR.glob("*.gguf"))
        if ggufs:
            return ggufs[0]
    return None


def _resolve_fallback_model(arg_fallback: Optional[str]) -> Optional[Path]:
    if arg_fallback:
        return Path(arg_fallback).expanduser()
    candidate = DEFAULT_MODELS_DIR / "qwen2.5-0.5b-instruct-q4_k_m.gguf"
    return candidate if candidate.exists() else None


def _resolve_cwd(arg_cwd: Optional[str]) -> Optional[Path]:
    return Path(arg_cwd).expanduser() if arg_cwd else None


def cmd_doctor(args: argparse.Namespace) -> int:
    llama_cli = shutil.which("llama-cli")
    llama_server = shutil.which("llama-server")
    server_url = args.server_url
    server_up = is_llama_server_alive(server_url)
    cartridges = load_cartridges(Path(args.cartridges_dir))
    local_models = sorted(DEFAULT_MODELS_DIR.glob("*.gguf")) if DEFAULT_MODELS_DIR.exists() else []

    print("ICM Nano Actuator — Doctor")
    print(f"  llama-cli:     {llama_cli or 'MISSING'}")
    print(f"  llama-server:  {llama_server or 'MISSING'}")
    print(f"  warm server:   {'RUNNING at ' + server_url if server_up else 'not running'}")
    print(f"  cartridges:    {len(cartridges)} valid in {args.cartridges_dir}")
    print(f"  models/:       {len(local_models)} GGUF file(s)")
    for m in local_models:
        print(f"    - {m.name}")
    return 0


def cmd_cartridges(args: argparse.Namespace) -> int:
    registry = load_cartridges(Path(args.cartridges_dir))
    for cart in registry.values():
        print(cart.compact_spec())
    return 0


def cmd_route(args: argparse.Namespace) -> int:
    registry = load_cartridges(Path(args.cartridges_dir))
    tasks = split_batch_tasks(args.task) if ("\n" in args.task or args.batch) else [args.task]
    for idx, task in enumerate(tasks):
        if len(tasks) > 1:
            print(f"[{idx + 1}] {task}")
        routed = route_cartridges(task, registry, top_k=args.top_k)
        matched = [c for c, _ in routed]
        if args.format == "schema":
            print(json.dumps(build_action_json_schema(matched), indent=2))
        elif args.format == "gbnf":
            print(build_action_gbnf(matched))
        else:
            for cart, score in routed:
                print(f"{score:5.1f}  {cart.name:<18} risk={cart.risk:<7} {cart.summary}")
    return 0


def _print_brief_report(status: str, output: str, error: str, safety_verdict: str, safety_reason: str) -> None:
    print(f"Status: {status}")
    if output:
        print(redact_secrets(output))
    elif safety_verdict != "allow" and safety_reason:
        print(safety_reason)
    if error:
        print(f"Error: {redact_secrets(error)}", file=sys.stderr)


def cmd_run(args: argparse.Namespace) -> int:
    model_path = _resolve_model(args.model)
    fallback_path = _resolve_fallback_model(args.fallback_model)
    shown = activity.start(args.task) if resolve_source() == "agent" and not args.dry_run else None  # the dashboard's Live view
    report = run_task(
        task=args.task,
        cartridges_dir=Path(args.cartridges_dir),
        data_dir=Path(args.data_dir),
        backend=args.backend,
        model_path=model_path,
        fallback_model_path=fallback_path,
        adapters_dir=DEFAULT_ADAPTERS_DIR,
        server_url=args.server_url,
        top_k=args.top_k,
        approved=args.approve,
        dry_run=args.dry_run,
        cwd=_resolve_cwd(args.cwd),
        caller=args.caller,
    )
    activity.finish(shown, report.status in ("pass", "dry_run"), report.error or report.output or "")
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    elif args.brief:
        _print_brief_report(report.status, report.output, report.error, report.safety_verdict, report.safety_reason)
    else:
        print(f"Status: {report.status}  (backend={report.backend}, safety={report.safety_verdict})")
        print(f"Action: {json.dumps(report.action)}")
        if report.safety_verdict != "allow":
            print(f"Gate:   {report.safety_reason}")
        if report.output:
            print(f"\n{report.output}")
        if report.error:
            print(f"Error:  {report.error}", file=sys.stderr)
    return 0 if report.status in ("pass", "dry_run") else 2 if report.status == "needs_confirm" else 1


def cmd_batch(args: argparse.Namespace) -> int:
    if args.file:
        tasks_text = Path(args.file).expanduser().read_text(encoding="utf-8")
    elif args.tasks == "-":
        tasks_text = sys.stdin.read()
    else:
        tasks_text = args.tasks or ""

    batch = run_batch(
        tasks_text=tasks_text,
        cartridges_dir=Path(args.cartridges_dir),
        data_dir=Path(args.data_dir),
        backend=args.backend,
        model_path=_resolve_model(args.model),
        fallback_model_path=_resolve_fallback_model(args.fallback_model),
        adapters_dir=DEFAULT_ADAPTERS_DIR,
        server_url=args.server_url,
        top_k=args.top_k,
        approved=args.approve,
        dry_run=args.dry_run,
        cwd=_resolve_cwd(args.cwd),
        caller=args.caller,
    )
    if args.json:
        print(json.dumps(batch.to_dict(), indent=2))
    elif args.brief:
        for item in batch.results:
            rep = item["report"]
            print(f"[{rep['status']}] {item['task']}")
            if rep["output"]:
                print(rep["output"])
            elif rep["error"]:
                print(f"Error: {rep['error']}")
    else:
        print(f"Batch: {batch.status} ({batch.passed}/{batch.count} passed)")
        for idx, item in enumerate(batch.results, 1):
            rep = item["report"]
            print(f"  [{idx}] {rep['status']:<13} ({rep['backend']}) {item['task']}")
            if rep["output"]:
                print(rep["output"])
            elif rep["error"] or rep["safety_verdict"] != "allow":
                print(f"      {rep['error'] or rep['safety_reason']}")
    return 0 if batch.status == "pass" else 1


def cmd_stats(args: argparse.Namespace) -> int:
    stats = collect_stats(
        data_dir=Path(args.data_dir),
        include_soak=args.include_soak,
        days=args.days,
        top_n=args.top_n,
    )
    if args.json:
        print(json.dumps(stats, indent=2))
    elif args.sarge:
        print(format_sarge_summary(stats))
    else:
        print(format_stats_summary(stats))
    return 0


def cmd_learn_routes(args: argparse.Namespace) -> int:
    report = learn_routing_keywords(
        data_dir=Path(args.data_dir),
        cartridges_dir=Path(args.cartridges_dir),
        include_soak=args.include_soak,
        min_count=args.min_count,
        top_n=args.top_n,
    )
    if args.apply and report["suggested_aliases"]:
        out = save_learned_synonyms(Path(args.data_dir), report["suggested_aliases"])
        report["applied_to"] = str(out)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_learn_routes_report(report))
        if report.get("applied_to"):
            print(f"  Applied {len(report['suggested_aliases'])} alias(es) to {report['applied_to']}")
    return 0


def cmd_stage(args: argparse.Namespace) -> int:
    model_path = _resolve_model(args.model)
    report = run_stage_dir(
        stage_dir=Path(args.stage_dir),
        cartridges_dir=Path(args.cartridges_dir),
        data_dir=Path(args.data_dir),
        backend=args.backend,
        model_path=model_path,
        server_url=args.server_url,
        approved=args.approve,
    )
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.status == "pass" else 1


def cmd_distill_prepare(args: argparse.Namespace) -> int:
    stats = prepare_distill_dataset(
        cartridges_dir=Path(args.cartridges_dir),
        data_dir=Path(args.data_dir),
        out_dir=Path(args.out_dir),
        include_seeds=not args.no_seeds,
    )
    print(json.dumps(stats.__dict__, indent=2))
    return 0


def cmd_distill_correct(args: argparse.Namespace) -> int:
    action = json.loads(args.action_json)
    out = record_correction(
        data_dir=Path(args.data_dir),
        cartridges_dir=Path(args.cartridges_dir),
        task=args.task,
        action=action,
    )
    print(f"Saved gold correction to {out}")
    return 0


def cmd_distill_domains(args: argparse.Namespace) -> int:
    counts = prepare_domain_datasets(
        cartridges_dir=Path(args.cartridges_dir),
        out_root=Path(args.out_dir),
    )
    print(json.dumps(counts, indent=2))
    return 0


def cmd_import_toolkit(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir) if args.out_dir else Path(args.cartridges_dir) / "toolkit"
    counts = import_toolkit_registry(Path(args.registry_json).expanduser(), out_dir)
    print(json.dumps(counts, indent=2))
    return 0


def cmd_preflight(args: argparse.Namespace) -> int:
    model_path = _resolve_model(args.model)
    res = run_startup_preflight(
        project_root=PROJECT_ROOT,
        cartridges_dir=Path(args.cartridges_dir),
        model_path=model_path,
        server_url=args.server_url,
        trigger_os_prompts=not args.no_os_prompts,
    )
    print(json.dumps(res, indent=2))
    return 0 if res["status"] == "pass" else 1


def cmd_loop(args: argparse.Namespace) -> int:
    old_cwd = os.getcwd()
    target_cwd = _resolve_cwd(args.cwd)
    try:
        if target_cwd is not None:
            os.chdir(str(target_cwd))
        rep = run_loop(
            task=args.task,
            cartridges_dir=Path(args.cartridges_dir),
            data_dir=Path(args.data_dir),
            max_steps=args.max_steps,
            backend=args.backend,
            model_path=_resolve_model(args.model),
            fallback_model_path=_resolve_fallback_model(args.fallback_model),
            adapters_dir=DEFAULT_ADAPTERS_DIR,
            server_url=args.server_url,
            top_k=args.top_k,
            approved=args.approve,
        )
    finally:
        if target_cwd is not None:
            os.chdir(old_cwd)
    if args.json:
        print(json.dumps(rep.to_dict(), indent=2))
    elif args.brief:
        print(f"Status: {rep.status}")
        if rep.summary:
            print(rep.summary)
    else:
        print(f"Status: {rep.status} ({rep.steps_taken} step(s), {rep.total_latency_ms}ms) — {rep.summary}")
        for s in rep.steps:
            print(f"  [{s.step}] {s.tool} ({s.status}, safety={s.safety_verdict}, {s.backend})")
    return 0 if rep.status == "pass" else 2 if rep.status == "needs_confirm" else 1


def cmd_daemon(args: argparse.Namespace) -> int:
    if args.daemon_cmd == "status":
        print(json.dumps(daemon_status(args.server_url), indent=2))
        return 0
    if args.daemon_cmd == "install":
        model_path = _resolve_model(args.model)
        if not model_path:
            print("Error: no GGUF model found in models/", file=sys.stderr)
            return 1
        res = install_launch_agent(model_path, port=args.port)
        print(json.dumps(res, indent=2))
        return 0 if res["server_alive"] else 1
    if args.daemon_cmd == "uninstall":
        print(json.dumps(uninstall_launch_agent(), indent=2))
        return 0
    return 1


def _add_distill_and_daemon_parsers(sub: argparse._SubParsersAction) -> None:
    p_distill = sub.add_parser("distill", help="Stage 04 MLX LoRA self-distillation dataset tools")
    dsub = p_distill.add_subparsers(dest="distill_cmd", required=True)
    p_dp = dsub.add_parser("prepare", help="Build train.jsonl and valid.jsonl for MLX LoRA")
    p_dp.add_argument("--out-dir", default=str(DEFAULT_DATA_DIR / "distill"))
    p_dp.add_argument("--no-seeds", action="store_true")
    p_dp.set_defaults(func=cmd_distill_prepare)
    p_dc = dsub.add_parser("correct", help="Record a gold (task -> action) correction into flywheel")
    p_dc.add_argument("task")
    p_dc.add_argument("action_json")
    p_dc.set_defaults(func=cmd_distill_correct)
    p_dd = dsub.add_parser("domains", help="Split training datasets per ICM domain for ~2 MB LoRAs")
    p_dd.add_argument("--out-dir", default=str(DEFAULT_DATA_DIR / "distill_domains"))
    p_dd.set_defaults(func=cmd_distill_domains)

    p_imp = sub.add_parser("import-toolkit", help="Auto-generate ICM cartridges from project-toolkit registry.json")
    p_imp.add_argument("registry_json")
    p_imp.add_argument("--out-dir", default=None)
    p_imp.set_defaults(func=cmd_import_toolkit)

    p_pre = sub.add_parser("preflight", help="Trigger one-time OS/folder permissions and verify warm server")
    p_pre.add_argument("--model", default=None)
    p_pre.add_argument("--no-os-prompts", action="store_true")
    p_pre.set_defaults(func=cmd_preflight)

    p_dae = sub.add_parser("daemon", help="Manage always-on macOS LaunchAgent background server")
    daesub = p_dae.add_subparsers(dest="daemon_cmd", required=True)
    daesub.add_parser("status", help="Show LaunchAgent and warm server health").set_defaults(func=cmd_daemon)
    p_di = daesub.add_parser("install", help="Install and start macOS LaunchAgent on port 9931")
    p_di.add_argument("--model", default=None)
    p_di.add_argument("--port", type=int, default=9931)
    p_di.set_defaults(func=cmd_daemon)
    daesub.add_parser("uninstall", help="Stop and remove macOS LaunchAgent").set_defaults(func=cmd_daemon)


def _add_common_exec_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--backend", choices=["auto", "cascade", "llama-server", "llama-cli", "heuristic"], default="cascade")
    p.add_argument("--model", default=None)
    p.add_argument("--fallback-model", default=None)
    p.add_argument("--top-k", type=int, default=2)
    p.add_argument("--cwd", default=None, help="Project working directory for the task")
    p.add_argument("--caller", default="", help="Calling AI identifier (claude, gemini, grok, mcp)")
    p.add_argument("--approve", action="store_true", help="Explicitly approve confirm-gated actions")
    p.add_argument("--brief", action="store_true", help="Emit concise status + result only")
    p.add_argument("--json", action="store_true", help="Emit JSON report")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="icm-actuator", description="Universal ICM Nano Automation Actuator")
    parser.add_argument("--cartridges-dir", default=str(DEFAULT_CARTRIDGES_DIR))
    parser.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    parser.add_argument("--server-url", default=os.environ.get("ICM_ACTUATOR_SERVER_URL", "http://127.0.0.1:9931"))

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Inspect local llama.cpp runtime, cartridges, and models").set_defaults(func=cmd_doctor)
    sub.add_parser("cartridges", help="List and validate registered tool cartridges").set_defaults(func=cmd_cartridges)

    p_route = sub.add_parser("route", help="Test Tier 0 zero-token routing and grammar compilation")
    p_route.add_argument("task")
    p_route.add_argument("--top-k", type=int, default=4)
    p_route.add_argument("--format", choices=["list", "schema", "gbnf"], default="list")
    p_route.add_argument("--batch", action="store_true", help="Split task string on newlines")
    p_route.set_defaults(func=cmd_route)

    p_run = sub.add_parser("run", help="Execute a task through the 4-tier ICM actuator")
    p_run.add_argument("task")
    _add_common_exec_flags(p_run)
    p_run.add_argument("--dry-run", action="store_true", help="Plan and safety-check without executing")
    p_run.set_defaults(func=cmd_run)

    p_batch = sub.add_parser("batch", help="Execute newline-separated tasks in one process start")
    p_batch.add_argument("tasks", nargs="?", default="", help="Newline-separated tasks, or '-' for stdin")
    p_batch.add_argument("--file", default=None, help="Read newline-separated tasks from a file")
    _add_common_exec_flags(p_batch)
    p_batch.add_argument("--dry-run", action="store_true", help="Plan and safety-check without executing")
    p_batch.set_defaults(func=cmd_batch)

    p_stats = sub.add_parser("stats", help="Show offload counts, escalation rate, token savings, and per-AI summary")
    p_stats.add_argument("--days", type=int, default=30)
    p_stats.add_argument("--top-n", type=int, default=5)
    p_stats.add_argument("--include-soak", action="store_true", help="Include soak/test logs")
    p_stats.add_argument("--sarge", action="store_true", help="Print compact Sarge per-AI coordination summary")
    p_stats.add_argument("--json", action="store_true")
    p_stats.set_defaults(func=cmd_stats)

    p_learn = sub.add_parser("learn-routes", help="Mine flywheel escalations for candidate routing keywords/aliases")
    p_learn.add_argument("--include-soak", action="store_true", help="Include soak escalation logs")
    p_learn.add_argument("--min-count", type=int, default=2)
    p_learn.add_argument("--top-n", type=int, default=15)
    p_learn.add_argument("--apply", action="store_true", help="Save suggested safe aliases to data/learned_synonyms.json")
    p_learn.add_argument("--json", action="store_true")
    p_learn.set_defaults(func=cmd_learn_routes)

    p_loop = sub.add_parser("loop", help="Run bounded ICM loop reasoning (In -> Do -> Out -> Check -> Reflect)")
    p_loop.add_argument("task")
    p_loop.add_argument("--max-steps", type=int, default=4)
    _add_common_exec_flags(p_loop)
    p_loop.set_defaults(func=cmd_loop)

    p_stage = sub.add_parser("stage", help="Run an ICM stage folder and write output/check.md")
    p_stage.add_argument("stage_dir")
    p_stage.add_argument("--backend", choices=["auto", "llama-server", "llama-cli", "heuristic"], default="auto")
    p_stage.add_argument("--model", default=None)
    p_stage.add_argument("--approve", action="store_true")
    p_stage.set_defaults(func=cmd_stage)

    _add_distill_and_daemon_parsers(sub)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
