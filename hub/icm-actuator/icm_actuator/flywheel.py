from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
from typing import Any, Dict, List

from .cartridges import Cartridge
from .engine import SYSTEM_PROMPT, build_user_prompt


def resolve_caller(caller: str = "") -> str:
    if caller and caller.strip():
        return caller.strip().lower()
    env_caller = os.environ.get("ICM_ACTUATOR_CALLER", "").strip()
    return env_caller.lower() if env_caller else "unknown"


def resolve_source(source: str = "") -> str:
    val = (source or os.environ.get("ICM_ACTUATOR_SOURCE", "") or "agent").strip().lower()
    return val if val in ("agent", "soak", "test") else "agent"


def log_flywheel_record(
    data_dir: Path,
    bucket: str,
    task: str,
    matched_cartridges: List[Cartridge],
    action: Dict[str, Any],
    status: str,
    error: str = "",
    backend: str = "",
    caller: str = "",
    source: str = "agent",
    cache_hit: bool = False,
) -> Path:
    """Append an SFT/LoRA-ready JSONL record, separating agent calls from soak/test logs."""
    resolved_source = resolve_source(source)
    resolved_caller = resolve_caller(caller)
    flywheel_dir = data_dir / "flywheel"
    if resolved_source in ("soak", "test"):
        flywheel_dir = flywheel_dir / resolved_source
    flywheel_dir.mkdir(parents=True, exist_ok=True)
    log_path = flywheel_dir / f"{bucket}.jsonl"

    record = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": resolved_source,
        "caller": resolved_caller,
        "status": status,
        "backend": backend,
        "cache_hit": bool(cache_hit),
        "task": task,
        "matched_tools": [c.name for c in matched_cartridges],
        "action": action,
        "error": error,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(task, matched_cartridges)},
            {"role": "assistant", "content": json.dumps(action, separators=(",", ":"))},
        ],
    }
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return log_path
