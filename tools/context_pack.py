#!/usr/bin/env python3
"""CONTEXT PACK: bundle selected files or query-matched slices into one clean Markdown context block.

    python3 tools/context_pack.py FILE [FILE ...] [--max-bytes 60000]
    python3 tools/context_pack.py --query "task" [--repo NAME] [--kind doc|symbol] [--max-bytes 24000]

Stdlib only. Useful for handing minimal context to an AI without bloat.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import context_index

DEFAULT_MANUAL_BYTES = 60_000
DEFAULT_QUERY_BYTES = 24_000


def _display_path(path: Path) -> str:
    try:
        rel = path.resolve().relative_to(Path.home().resolve())
        return f"~/{rel.as_posix()}"
    except ValueError:
        return str(path)


def _merge_ranges(ranges: list[tuple[int, int, str]], gap: int = 5) -> list[tuple[int, int, str]]:
    """Sort and merge overlapping or nearby (within `gap` lines) line ranges for one file."""
    ordered = sorted(ranges, key=lambda r: (r[0], r[1]))
    merged: list[tuple[int, int, list[str]]] = []
    for start, end, title in ordered:
        if not merged or start > merged[-1][1] + gap:
            merged.append((start, end, [title] if title else []))
        else:
            prev_s, prev_e, titles = merged[-1]
            if title and title not in titles:
                titles.append(title)
            merged[-1] = (prev_s, max(prev_e, end), titles)
    return [(s, e, ", ".join(t[:3])) for s, e, t in merged]


def pack_query(
    query: str,
    db_path: Path | None = None,
    repo: str | None = None,
    kind: str | None = None,
    max_bytes: int = DEFAULT_QUERY_BYTES,
    radius: int = 25,
    limit: int = 12,
) -> tuple[int, str]:
    """Query the local FTS5 index and return (exit_code, formatted_markdown)."""
    db = db_path or context_index.DEFAULT_DB
    if not db.is_file():
        return 1, f"Status: fail: context index missing at {db}; run context_index.py build"

    hits = context_index.search_index(query, db_path=db, repo=repo, kind=kind, limit=limit)
    if not hits:
        return 0, "No matches.\nStatus: pass: packed 0 slice(s) from 0 file(s), 0 bytes"

    by_file: dict[str, list[tuple[int, int, str]]] = {}
    file_order: list[str] = []
    for h in hits:
        p_str = h["path"]
        p = Path(p_str)
        if not p.is_file():
            continue
        s_line = max(1, int(h["start_line"]))
        e_line = max(s_line, int(h["end_line"]))
        if h["kind"] == "symbol":
            s_line = max(1, s_line - radius)
            e_line = e_line + radius
        if p_str not in by_file:
            by_file[p_str] = []
            file_order.append(p_str)
        by_file[p_str].append((s_line, e_line, str(h.get("title") or "")))

    out: list[str] = []
    total_bytes = 0
    slice_count = 0
    used_files: set[str] = set()

    for p_str in file_order:
        p = Path(p_str)
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        if not lines:
            continue
        total_lines = len(lines)
        disp = _display_path(p)
        for s_line, e_line, title in _merge_ranges(by_file[p_str]):
            s_clamped = max(1, min(s_line, total_lines))
            e_clamped = max(s_clamped, min(e_line, total_lines))
            snippet = "\n".join(lines[s_clamped - 1 : e_clamped]).rstrip()
            label = f" ({title})" if title else ""
            block = f"## {disp}:L{s_clamped}-L{e_clamped}{label}\n\n```\n{snippet}\n```\n"
            block_bytes = len(block.encode("utf-8"))
            if total_bytes + block_bytes > max_bytes:
                if slice_count == 0:
                    # Ensure at least one trimmed slice fits if possible
                    continue
                out.append(f"Status: pass: packed {slice_count} slice(s) from {len(used_files)} file(s), {total_bytes} bytes")
                return 0, "\n".join(out)
            out.append(block)
            total_bytes += block_bytes
            slice_count += 1
            used_files.add(p_str)

    out.append(f"Status: pass: packed {slice_count} slice(s) from {len(used_files)} file(s), {total_bytes} bytes")
    return 0, "\n".join(out)


def pack_files(files: list[Path], max_bytes: int = DEFAULT_MANUAL_BYTES) -> tuple[int, str, str]:
    """Pack explicit file paths. Returns (exit_code, stdout_text, stderr_text)."""
    out: list[str] = []
    total = 0
    for p in files:
        if not p.is_file():
            return 1, "", f"Status: fail: missing file {p}"
        text = p.read_text(encoding="utf-8", errors="replace")
        total += len(text.encode("utf-8"))
        if total > max_bytes:
            return 1, "", f"Status: fail: pack exceeds {max_bytes} bytes at {p}"
        out.append(f"## {p}\n\n```\n{text.rstrip()}\n```\n")
    out.append(f"Status: pass: packed {len(files)} file(s), {total} bytes")
    return 0, "\n".join(out), ""


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--query", default=None, help="search context index and pack top slices")
    ap.add_argument("--repo", default=None, help="filter --query results to one repo")
    ap.add_argument("--kind", choices=["doc", "symbol"], default=None, help="filter --query by doc or symbol")
    ap.add_argument("--db", type=Path, default=None, help="path to context-index.db")
    ap.add_argument("--radius", type=int, default=25, help="context lines around matched symbols")
    ap.add_argument("--limit", type=int, default=12, help="max search hits to consider")
    ap.add_argument("--max-bytes", type=int, default=None)
    args = ap.parse_args(argv)

    if args.query:
        budget = args.max_bytes if args.max_bytes is not None else DEFAULT_QUERY_BYTES
        code, text = pack_query(
            args.query,
            db_path=args.db,
            repo=args.repo,
            kind=args.kind,
            max_bytes=budget,
            radius=args.radius,
            limit=args.limit,
        )
        if code != 0:
            print(text, file=sys.stderr)
            return code
        print(text)
        return 0

    if not args.files:
        ap.error("provide FILE [FILE ...] or --query TEXT")

    budget = args.max_bytes if args.max_bytes is not None else DEFAULT_MANUAL_BYTES
    code, out_text, err_text = pack_files(args.files, max_bytes=budget)
    if err_text:
        print(err_text, file=sys.stderr)
    if out_text:
        print(out_text)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
