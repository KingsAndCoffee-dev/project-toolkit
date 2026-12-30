"""Staged ICM workflows: each stage has inputs, one capability, an output folder and a check.

A plan file is JSON: {"stages": [{"id", "cap", "args", "inputs": [files], "needs": [ids], "check": "text"}]}.
"{out:<stage id>}" inside an argument is replaced by that stage's result.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict

OUT_RE = re.compile(r"\{out:([\w-]+)\}")


def _folder(project: Path, stage: Dict[str, Any]) -> Path:
    if not re.fullmatch(r"[\w-]+", stage["id"]):
        raise ValueError(f"bad stage id: {stage['id']}")
    return project / "stages" / stage["id"] / "output"


def fingerprint(project: Path, stage: Dict[str, Any]) -> str:
    """Changes when the stage's definition, its input files or an earlier result it uses change."""
    digest = hashlib.sha256(json.dumps(stage, sort_keys=True).encode())
    needed = [result_path(project, {"id": i}) for i in stage.get("needs", [])]
    for path in [project / name for name in stage.get("inputs", [])] + needed:
        digest.update(path.read_bytes() if path.is_file() else b"missing")
    return digest.hexdigest()[:16]


def result_path(project: Path, stage: Dict[str, Any]) -> Path:
    return _folder(project, stage) / "result.md"


def passed(project: Path, stage: Dict[str, Any]) -> bool:
    check = _folder(project, stage) / "check.md"
    if not check.is_file():
        return False
    text = check.read_text(encoding="utf-8")
    return text.startswith("Status: pass") and f"Inputs: {fingerprint(project, stage)}" in text


def record(project: Path, stage: Dict[str, Any], ok: bool, output: str) -> bool:
    folder = _folder(project, stage)
    folder.mkdir(parents=True, exist_ok=True)
    ok = ok and stage.get("check", "") in output
    result_path(project, stage).write_text(output, encoding="utf-8")
    (folder / "check.md").write_text(
        f"Status: {'pass' if ok else 'fail'}\nInputs: {fingerprint(project, stage)}\n", encoding="utf-8")
    return ok


def fill(project: Path, args: Dict[str, str]) -> Dict[str, str]:
    def read(match: re.Match) -> str:
        return result_path(project, {"id": match.group(1)}).read_text(encoding="utf-8")[:20000]

    return {key: OUT_RE.sub(read, value) for key, value in args.items()}
