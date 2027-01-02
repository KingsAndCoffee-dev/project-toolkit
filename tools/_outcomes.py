"""Best-effort local JSONL outcomes for ai-dispatch, separate from the SQLite router."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import answer_cache
from ai_router import SENSITIVE_RE

# A closed vocabulary keeps arbitrary names, addresses and prompt fragments out.
LABELS = {
    "testing": r"tests?|testing|coverage|assertions?",
    "repair": r"bugs?|fix|repair|debug|crash|failure",
    "implementation": r"code|coding|implement|build|add|create",
    "interface": r"ui|layout|visual|design|browser|css",
    "documentation": r"docs?|documentation|readme|write",
    "maintenance": r"refactor|update|cleanup|migration",
    "analysis": r"research|compare|check|review|audit|inspect",
    "planning": r"plan|architecture|design",
}


def sensitive(*parts):
    return answer_cache.sensitive(*parts) or any(SENSITIVE_RE.search(s) for s in parts)


def label(task, stage):
    tags = [name for name, pattern in LABELS.items() if re.search(rf"\b({pattern})\b", task, re.IGNORECASE)]
    result = " ".join(tags)
    return result if result and result != task.strip().lower() else stage


def path():
    root = os.getenv("AI_DISPATCH_OUTCOME_DIR") or "~/Library/Logs/ai-dispatch"
    return Path(root).expanduser() / "outcomes.jsonl"


def clean(data):
    if not isinstance(data, dict) or data.get("worker") not in (
        "claude",
        "codex",
        "agy",
        "local",
        "gemini",
        "grok",
    ):
        raise ValueError("Provide a known worker.")
    if not isinstance(data.get("exit_ok"), bool):
        raise TypeError("exit_ok must be a boolean.")
    retries = data.get("retries", 0)
    if type(retries) is not int or retries < 0:
        raise ValueError("retries must be a nonnegative integer.")
    stage = data.get("stage", "run")
    if not isinstance(stage, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,23}", stage):
        stage = "run"
    task = str(data.get("task", ""))
    private = data.get("sensitive") or sensitive(task)
    job = str(data.get("job", "run"))
    anonymous = re.fullmatch(r"\d{4}-\d\d-\d\d-private-[0-9a-f]{12}", job)
    if not anonymous and (
        private or sensitive(job) or not re.fullmatch(r"\d{4}-\d\d-\d\d-[a-z0-9-]{1,100}", job)
    ):
        job = "run"
    effort = data.get("effort", "none")
    return {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "job": job,
        "task": stage if private else label(task, stage),
        "stage": stage,
        "worker": data["worker"],
        "effort": effort if effort in ("none", "low", "medium", "high", "max") else "none",
        "exit_ok": data["exit_ok"],
        "retries": retries,
        **{k: data.get(k) if data.get(k) in ("pass", "fail") else None for k in ("tests", "review")},
    }


def append(**data):
    try:
        line = json.dumps(clean(data)) + "\n"
        target = path()
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as stream:
            stream.write(line)
        return True
    except (OSError, ValueError, TypeError, RuntimeError):
        return False


def summary():
    totals = defaultdict(Counter)
    try:
        with path().open(encoding="utf-8", errors="replace") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    if (
                        not isinstance(row, dict)
                        or not isinstance(row.get("worker"), str)
                        or not isinstance(row.get("exit_ok"), bool)
                        or type(row.get("retries")) is not int
                    ):
                        continue
                except (ValueError, TypeError):
                    continue
                counts = totals[row["worker"]]
                counts["jobs"] += 1
                counts["wins"] += row["exit_ok"]
                counts["total_retries"] += row["retries"]
                for key in ("tests", "review"):
                    if row.get(key) in ("pass", "fail"):
                        counts[key] += 1
                        counts[key + "_wins"] += row[key] == "pass"
    except FileNotFoundError:
        pass
    return {
        worker: {
            "jobs": c["jobs"],
            "success_rate": c["wins"] / c["jobs"],
            "test_pass_rate": c["tests_wins"] / c["tests"] if c["tests"] else None,
            "review_pass_rate": c["review_wins"] / c["review"] if c["review"] else None,
            "total_retries": c["total_retries"],
            "average_retries": c["total_retries"] / c["jobs"],
        }
        for worker, c in totals.items()
    }


def main(argv):
    parser = argparse.ArgumentParser(prog="ai-dispatch scoreboard", description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--record", help="JSON object with worker and exit_ok")
    args = parser.parse_args(argv)
    try:
        if args.record is not None:
            data = json.loads(args.record)
            clean(data)
            if not append(**data):
                raise OSError("Could not append outcome.")
        rows = summary()
    except (OSError, ValueError, TypeError) as error:
        print(error, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(rows, indent=2, sort_keys=True))
    else:
        print("Worker    Jobs  Success    Tests   Review  Retries  Average")
        for worker, row in sorted(rows.items()):
            rates = [row[k] for k in ("success_rate", "test_pass_rate", "review_pass_rate")]
            columns = " ".join(f"{v:7.1%}" if v is not None else "      -" for v in rates)
            print(
                f"{worker:8} {row['jobs']:5d}  {columns}  {row['total_retries']:7d}  {row['average_retries']:7.2f}"
            )
        if not rows:
            print("No outcomes recorded.")
    return 0
