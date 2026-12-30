from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple


@dataclass
class IcmStage:
    path: Path
    title: str
    sections: Dict[str, List[str]] = field(default_factory=dict)

    @property
    def in_lines(self) -> List[str]:
        return self.sections.get("in", [])

    @property
    def do_lines(self) -> List[str]:
        return self.sections.get("do", [])

    @property
    def out_lines(self) -> List[str]:
        return self.sections.get("out", [])

    @property
    def check_lines(self) -> List[str]:
        return self.sections.get("check", [])

    def compact_prompt(self) -> str:
        parts = [f"STAGE: {self.title}"]
        for key in ("in", "do", "out", "check"):
            lines = self.sections.get(key, [])
            if lines:
                parts.append(f"{key.upper()}: " + " | ".join(lines))
        return "\n".join(parts)


def parse_stage_file(stage_file: Path) -> IcmStage:
    text = stage_file.read_text(encoding="utf-8")
    title = stage_file.parent.name
    sections: Dict[str, List[str]] = {}
    current = None

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            current = line[3:].strip().lower()
            sections.setdefault(current, [])
            continue
        if current is not None:
            cleaned = re.sub(r"^[-*]\s+", "", line)
            sections[current].append(cleaned)

    return IcmStage(path=stage_file, title=title, sections=sections)


def lint_icm_markdown(md_file: Path, max_words: int = 15) -> List[Tuple[int, int, str]]:
    """Return list of (line_no, word_count, line_text) violating max_words."""
    violations: List[Tuple[int, int, str]] = []
    in_fence = False
    for idx, raw in enumerate(md_file.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped:
            continue
        # Strip markdown list markers and heading hashes before counting words
        cleaned = re.sub(r"^(#+\s+|[-*]\s+|\d+\.\s+)", "", stripped)
        words = [w for w in cleaned.split() if w]
        if len(words) > max_words:
            violations.append((idx, len(words), stripped))
    return violations


def write_check_file(
    stage_dir: Path,
    status: str,
    summary: str,
    details: List[str] | None = None,
) -> Path:
    if status not in ("pass", "fail", "needs_confirm"):
        raise ValueError(f"Invalid ICM check status: {status}")
    out_dir = stage_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    check_path = out_dir / "check.md"

    # Enforce short <=15 word lines
    summary_words = summary.strip().split()
    short_summary = " ".join(summary_words[:14]) if summary_words else "Done."

    lines = [
        f"Status: {status}",
        "",
        "## Summary",
        f"- {short_summary}",
    ]
    if details:
        lines.append("")
        lines.append("## Checks")
        for item in details:
            w = item.strip().split()
            lines.append("- " + " ".join(w[:14]))

    check_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return check_path
