#!/usr/bin/env python3
"""SKYDIVE METRICS: local, privacy-preserving baseline tracker for Skydive Markdown task-note efficiency.

CONTACTS: nothing. Reads and writes local files under .toolkit/ only.

    python3 tools/skydive_metrics.py record --task-id auth-fix --mode notes_on [--note-file NOTE.md ...]
        [--engine claude] [--prompt-tokens N] [--completion-tokens N] [--turns N] [--duration-s F] [--passed yes|no]
    python3 tools/skydive_metrics.py report [--root PATH] [--json]

Compares paired runs (notes_on vs notes_off for the same task_id). Measured runtime fields stay None when
omitted and report "missing_runtime_data" rather than inventing numbers. Note overhead is reported separately
as an estimate (chars/4). Never stores note contents, file paths, prompts, or credentials. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any

LOG_REL = Path(".toolkit") / "skydive-metrics.jsonl"
TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
ENGINE_RE = re.compile(r"^[A-Za-z0-9._-]{1,32}$")
MODES = ("notes_on", "notes_off")
MEASURED_FIELDS = ("total_tokens", "prompt_tokens", "completion_tokens", "turns", "duration_s", "pass_rate")
COMPLETENESS_FIELDS = ("prompt_tokens", "completion_tokens", "turns", "duration_s", "passed")


def _estimate_tokens(char_count: int) -> int:
    return max(1, (char_count + 3) // 4) if char_count > 0 else 0


def measure_note_files(paths: list[Path]) -> dict[str, int]:
    """Read note files in memory to compute aggregate byte/line counts and token estimates without storing content."""
    total_bytes = 0
    total_lines = 0
    total_chars = 0
    for raw_path in paths:
        path = Path(raw_path)
        if not path.is_file():
            raise FileNotFoundError(f"Note file not found: {path}")
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("utf-8", errors="replace")
        total_bytes += len(raw_bytes)
        total_lines += len(text.splitlines())
        total_chars += len(text)
    return {
        "note_file_count": len(paths),
        "note_bytes_measured": total_bytes,
        "note_lines_measured": total_lines,
        "note_tokens_estimate": _estimate_tokens(total_chars),
    }


def _validate_non_neg_int(name: str, value: int | None) -> int | None:
    if value is not None and value < 0:
        raise ValueError(f"{name} must be >= 0")
    return value


def _validate_non_neg_float(name: str, value: float | None) -> float | None:
    if value is not None and value < 0:
        raise ValueError(f"{name} must be >= 0")
    return value


def build_entry(
    *,
    task_id: str,
    mode: str,
    engine: str = "unknown",
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    turns: int | None = None,
    duration_s: float | None = None,
    passed: bool | None = None,
    note_files: list[Path] | None = None,
) -> dict[str, Any]:
    """Validate inputs and construct a privacy-preserving metric record."""
    if not TASK_ID_RE.match(task_id):
        raise ValueError("task_id must match ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    clean_engine = (engine or "unknown").strip()
    if not ENGINE_RE.match(clean_engine):
        raise ValueError("engine must match ^[A-Za-z0-9._-]{1,32}$")

    p_tok = _validate_non_neg_int("prompt_tokens", prompt_tokens)
    c_tok = _validate_non_neg_int("completion_tokens", completion_tokens)
    t_cnt = _validate_non_neg_int("turns", turns)
    dur = _validate_non_neg_float("duration_s", duration_s)
    total_tok = (p_tok + c_tok) if (p_tok is not None and c_tok is not None) else None

    notes = measure_note_files(note_files or [])
    return {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "task_id": task_id,
        "mode": mode,
        "engine": clean_engine,
        "measured": {
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "total_tokens": total_tok,
            "turns": t_cnt,
            "duration_s": round(dur, 3) if dur is not None else None,
            "passed": passed,
        },
        "note_overhead": notes,
    }


def record_run(root: Path, entry: dict[str, Any]) -> Path:
    """Append a validated metric entry to <root>/.toolkit/skydive-metrics.jsonl."""
    log_path = root.resolve() / LOG_REL
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")
    return log_path


def load_entries(root: Path) -> list[dict[str, Any]]:
    log_path = root.resolve() / LOG_REL
    if not log_path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    out.append(item)
            except ValueError:
                continue
    return out


def _task_metric_value(runs: list[dict[str, Any]], field: str) -> float | None:
    vals: list[float] = []
    for r in runs:
        m = r.get("measured") or {}
        if field == "pass_rate":
            val = m.get("passed")
            if isinstance(val, bool):
                vals.append(1.0 if val else 0.0)
        else:
            val = m.get(field)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                vals.append(float(val))
    return statistics.mean(vals) if vals else None


def _compare_paired(paired: dict[str, dict[str, list[dict[str, Any]]]], field: str) -> dict[str, Any]:
    off_vals: list[float] = []
    on_vals: list[float] = []
    for groups in paired.values():
        v_off = _task_metric_value(groups["notes_off"], field)
        v_on = _task_metric_value(groups["notes_on"], field)
        if v_off is not None and v_on is not None:
            off_vals.append(v_off)
            on_vals.append(v_on)
    if not off_vals:
        return {"status": "missing_runtime_data", "paired_n": 0}
    off_mean = statistics.mean(off_vals)
    on_mean = statistics.mean(on_vals)
    delta = on_mean - off_mean
    delta_pct = round((delta / off_mean) * 100.0, 2) if off_mean != 0 else None
    return {
        "status": "measured",
        "paired_n": len(off_vals),
        "notes_off_mean": round(off_mean, 3),
        "notes_on_mean": round(on_mean, 3),
        "delta": round(delta, 3),
        "delta_pct": delta_pct,
    }


def summarize(root: Path) -> dict[str, Any]:
    """Compute paired baseline comparisons, note overhead estimates, and missing-data counts."""
    rows = load_entries(root)
    by_task: dict[str, dict[str, list[dict[str, Any]]]] = {}
    notes_on_runs = 0
    notes_off_runs = 0
    missing = {k: 0 for k in COMPLETENESS_FIELDS}

    note_runs_with_files: list[dict[str, int]] = []
    for r in rows:
        mode = r.get("mode")
        tid = str(r.get("task_id") or "")
        if mode == "notes_on":
            notes_on_runs += 1
        elif mode == "notes_off":
            notes_off_runs += 1
        if tid and mode in MODES:
            bucket = by_task.setdefault(tid, {"notes_on": [], "notes_off": []})
            bucket[mode].append(r)

        m = r.get("measured") or {}
        for k in COMPLETENESS_FIELDS:
            if m.get(k) is None:
                missing[k] += 1

        oh = r.get("note_overhead") or {}
        if mode == "notes_on" and (oh.get("note_file_count") or 0) > 0:
            note_runs_with_files.append(oh)

    paired = {tid: g for tid, g in by_task.items() if g["notes_on"] and g["notes_off"]}
    unpaired = sorted(tid for tid, g in by_task.items() if not (g["notes_on"] and g["notes_off"]))

    measured = {field: _compare_paired(paired, field) for field in MEASURED_FIELDS}

    if note_runs_with_files:
        est_mean = round(statistics.mean(o.get("note_tokens_estimate", 0) for o in note_runs_with_files), 1)
        est_total = sum(int(o.get("note_tokens_estimate", 0)) for o in note_runs_with_files)
        bytes_total = sum(int(o.get("note_bytes_measured", 0)) for o in note_runs_with_files)
        lines_total = sum(int(o.get("note_lines_measured", 0)) for o in note_runs_with_files)
    else:
        est_mean, est_total, bytes_total, lines_total = 0.0, 0, 0, 0

    return {
        "log_path": str(root.resolve() / LOG_REL),
        "data_completeness": {
            "total_runs": len(rows),
            "notes_on_runs": notes_on_runs,
            "notes_off_runs": notes_off_runs,
            "paired_tasks": len(paired),
            "unpaired_tasks": len(unpaired),
            "missing_runtime_fields": missing,
        },
        "measured": measured,
        "estimates": {
            "note_tokens_method": "chars / 4 (estimate, not tokenizer output)",
            "notes_on_runs_with_files": len(note_runs_with_files),
            "note_tokens_estimate_mean": est_mean,
            "note_tokens_estimate_total": est_total,
            "note_bytes_measured_total": bytes_total,
            "note_lines_measured_total": lines_total,
        },
    }


def format_report(summary: dict[str, Any]) -> str:
    dc = summary["data_completeness"]
    lines = [
        f"Skydive Task-Note Efficiency ({dc['total_runs']} runs: {dc['notes_on_runs']} notes_on, {dc['notes_off_runs']} notes_off)",
        f"Comparable baseline: {dc['paired_tasks']} paired task(s), {dc['unpaired_tasks']} unpaired (excluded from deltas).",
        "Measured (paired tasks only):",
    ]
    for field, info in summary["measured"].items():
        if info["status"] == "missing_runtime_data":
            lines.append(f"  - {field}: unmeasured (missing runtime data)")
        else:
            pct = f" ({info['delta_pct']:+.2f}%)" if info["delta_pct"] is not None else ""
            lines.append(
                f"  - {field} [n={info['paired_n']}]: off={info['notes_off_mean']} -> on={info['notes_on_mean']} | delta={info['delta']:+.3f}{pct}"
            )
    est = summary["estimates"]
    lines.append("Estimates & Note Overhead (separate from measured runtime):")
    lines.append(
        f"  - note_tokens_estimate ({est['note_tokens_method']}): mean={est['note_tokens_estimate_mean']} total={est['note_tokens_estimate_total']} across {est['notes_on_runs_with_files']} run(s)"
    )
    lines.append(
        f"  - note_size_measured: {est['note_bytes_measured_total']} bytes, {est['note_lines_measured_total']} lines"
    )
    miss = ", ".join(f"{k}={v}" for k, v in dc["missing_runtime_fields"].items())
    lines.append(f"Missing runtime fields across logged runs: {miss}")
    return "\n".join(lines)


def _parse_bool(raw: str | None) -> bool | None:
    if raw is None:
        return None
    low = raw.strip().lower()
    if low in {"yes", "true", "1", "pass"}:
        return True
    if low in {"no", "false", "0", "fail"}:
        return False
    raise ValueError("--passed must be yes or no")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)

    rec = sub.add_parser("record", help="Record one notes_on or notes_off run")
    rec.add_argument("--root", type=Path, default=Path("."))
    rec.add_argument("--task-id", required=True)
    rec.add_argument("--mode", choices=MODES, required=True)
    rec.add_argument("--engine", default="unknown")
    rec.add_argument("--prompt-tokens", type=int, default=None)
    rec.add_argument("--completion-tokens", type=int, default=None)
    rec.add_argument("--turns", type=int, default=None)
    rec.add_argument("--duration-s", type=float, default=None)
    rec.add_argument("--passed", default=None, help="yes or no")
    rec.add_argument("--note-file", type=Path, action="append", default=[])

    rep = sub.add_parser("report", help="Summarize paired baseline vs. note overhead")
    rep.add_argument("--root", type=Path, default=Path("."))
    rep.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "record":
            entry = build_entry(
                task_id=args.task_id,
                mode=args.mode,
                engine=args.engine,
                prompt_tokens=args.prompt_tokens,
                completion_tokens=args.completion_tokens,
                turns=args.turns,
                duration_s=args.duration_s,
                passed=_parse_bool(args.passed),
                note_files=args.note_file,
            )
            path = record_run(args.root, entry)
            print(f"Recorded {entry['mode']} run for '{entry['task_id']}' -> {path}")
            print("Status: pass")
            return 0

        summary = summarize(args.root)
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(format_report(summary))
            print("Status: pass")
        return 0
    except (ValueError, FileNotFoundError) as exc:
        print(f"Status: fail: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
