#!/usr/bin/env python3
"""CONTEXT PACK: bundle selected files or query-matched slices into one clean Markdown context block.

    python3 tools/context_pack.py FILE [FILE ...] [--max-bytes 60000]
    python3 tools/context_pack.py --query "task" [--repo NAME] [--kind doc|symbol] [--max-bytes 24000]

Stdlib only. Useful for handing minimal context to an AI without bloat.
"""
from __future__ import annotations

import argparse
import inspect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import context_index

DEFAULT_MANUAL_BYTES = 60_000
DEFAULT_QUERY_BYTES = 24_000
_MAX_GRAPH_NEIGHBORS = 12


def _display_path(path: Path) -> str:
    try:
        rel = path.resolve().relative_to(Path.home().resolve())
        return f"~/{rel.as_posix()}"
    except ValueError:
        return str(path)


def _norm_rel(raw: str | None) -> str:
    if not raw:
        return ""
    s = str(raw).replace("\\", "/").strip()
    while s.startswith("./"):
        s = s[2:]
    return s


def _find_repo_root_with_graph(path: Path) -> Path | None:
    try:
        resolved = path.resolve()
    except OSError:
        return None
    for parent in (resolved.parent, *resolved.parents):
        if (parent / "graphify-out" / "graph.json").is_file():
            return parent
    return None


def _answer_cache_section(query: str, search_roots: list[Path]) -> str:
    try:
        import answer_cache
    except ImportError:
        return ""

    seen_stores: set[Path] = set()
    seen_ids: set[str] = set()
    matches: list[dict] = []

    for base in search_roots:
        try:
            store = answer_cache.store_dir(base).resolve()
        except OSError:
            continue
        if store in seen_stores or not store.is_dir():
            continue
        seen_stores.add(store)

        entry, _how = answer_cache.find(store, query)
        if entry and not answer_cache.is_stale(entry):
            eid = str(entry.get("id") or "")
            if eid not in seen_ids:
                seen_ids.add(eid)
                matches.append(entry)
            continue

        q_tokens = set(answer_cache.tokens(query))
        if not q_tokens:
            continue
        min_hits = 1 if len(q_tokens) == 1 else 2
        scored: list[tuple[int, dict]] = []
        for row in answer_cache.load_all(store):
            if answer_cache.is_stale(row):
                continue
            eid = str(row.get("id") or "")
            if eid in seen_ids:
                continue
            hay = set(answer_cache.tokens(f"{row.get('question', '')} {str(row.get('answer', ''))[:300]}"))
            overlap = len(q_tokens & hay)
            if overlap >= min_hits:
                scored.append((overlap, row))
        scored.sort(key=lambda item: (-item[0], -float(item[1].get("saved_at") or 0)))
        for _score, row in scored[:2]:
            eid = str(row.get("id") or "")
            seen_ids.add(eid)
            matches.append(row)

    if not matches:
        return ""

    lines = ["## Cached Answers", ""]
    for entry in matches[:3]:
        q_text = " ".join(str(entry.get("question") or "").split())[:120]
        a_text = " ".join(str(entry.get("answer") or "").split())[:350]
        meta = answer_cache.describe(entry)
        lines.append(f"- **{q_text}** ({meta}): {a_text}")
    return "\n".join(lines) + "\n"


def _lessons_section(query: str, search_roots: list[Path]) -> str:
    try:
        import lessons
    except ImportError:
        return ""

    fn = None
    for attr in ("find_lessons", "search_lessons", "query_lessons", "search", "query"):
        cand = getattr(lessons, attr, None)
        if callable(cand):
            fn = cand
            break
    if fn is None:
        return ""

    try:
        params = inspect.signature(fn).parameters
        base_kwargs: dict[str, object] = {}
        if "limit" in params:
            base_kwargs["limit"] = 3
        elif "top_k" in params:
            base_kwargs["top_k"] = 3

        results: list[object] = []
        if "path" in params:
            default_rel = getattr(lessons, "DEFAULT_REL", Path(".toolkit") / "lessons.jsonl")
            seen_paths: set[Path] = set()
            for base in search_roots:
                cand_path = (base / default_rel).resolve()
                if cand_path in seen_paths or not cand_path.is_file():
                    continue
                seen_paths.add(cand_path)
                found = fn(query, path=cand_path, **base_kwargs)
                if found:
                    results.extend(found)
        elif "root" in params and search_roots:
            found = fn(query, root=search_roots[0], **base_kwargs)
            if found:
                results.extend(found)
        else:
            found = fn(query, **base_kwargs)
            if found:
                results.extend(found)
    except Exception:
        return ""

    if not results:
        return ""

    bullets: list[str] = []
    seen_bullets: set[str] = set()
    for item in results:
        if len(bullets) >= 3:
            break
        if isinstance(item, dict):
            task = str(item.get("task") or item.get("title") or item.get("summary") or "").strip()
            failure = str(item.get("failure") or "").strip()
            fix = str(item.get("fix") or "").strip()
            body = str(item.get("lesson") or item.get("text") or item.get("rule") or item.get("body") or "").strip()
            if failure or fix:
                parts = [p for p in (failure, f"Fix: {fix}" if fix else "") if p]
                detail = " -> ".join(parts)
                text = f"**{task}**: {detail}" if task else detail
            elif task and body and task != body:
                text = f"**{task}**: {body}"
            else:
                text = task or body or json.dumps(item, ensure_ascii=False)
        else:
            text = str(item).strip()
        text = " ".join(text.split())[:300]
        if text and text not in seen_bullets:
            seen_bullets.add(text)
            bullets.append(f"- {text}")

    if not bullets:
        return ""
    return "## Past Lessons\n\n" + "\n".join(bullets) + "\n"


def _graph_neighbors_section(matched_files: list[str], max_neighbors: int = _MAX_GRAPH_NEIGHBORS) -> str:
    graph_cache: dict[Path, tuple[dict[str, dict], list[dict]]] = {}
    bullets: list[str] = []
    seen_bullets: set[str] = set()

    for p_str in matched_files[:5]:
        if len(bullets) >= max_neighbors:
            break
        p = Path(p_str)
        repo_root = _find_repo_root_with_graph(p)
        if repo_root is None:
            continue
        graph_path = repo_root / "graphify-out" / "graph.json"
        if graph_path not in graph_cache:
            try:
                data = json.loads(graph_path.read_text(encoding="utf-8", errors="replace"))
            except (OSError, ValueError):
                graph_cache[graph_path] = ({}, [])
            else:
                nodes = data.get("nodes") if isinstance(data, dict) else []
                links = (data.get("links") or data.get("edges") or []) if isinstance(data, dict) else []
                node_map = {
                    str(n["id"]): n
                    for n in (nodes if isinstance(nodes, list) else [])
                    if isinstance(n, dict) and n.get("id") is not None
                }
                link_list = [e for e in (links if isinstance(links, list) else []) if isinstance(e, dict)]
                graph_cache[graph_path] = (node_map, link_list)

        node_map, links = graph_cache[graph_path]
        if not node_map or not links:
            continue

        try:
            rel_path = p.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            continue

        seed_ids = {
            nid for nid, node in node_map.items()
            if _norm_rel(node.get("source_file")) == rel_path
        }
        if not seed_ids:
            continue

        for edge in links:
            if len(bullets) >= max_neighbors:
                break
            src = str(edge.get("source") or "")
            tgt = str(edge.get("target") or "")
            if src in seed_ids and tgt not in seed_ids:
                neighbor_id, arrow = tgt, "->"
            elif tgt in seed_ids and src not in seed_ids:
                neighbor_id, arrow = src, "<-"
            else:
                continue

            neighbor = node_map.get(neighbor_id)
            if not neighbor:
                continue
            n_label = str(neighbor.get("label") or neighbor_id)
            n_file = _norm_rel(neighbor.get("source_file"))
            rel_name = str(edge.get("relation") or "").strip()
            file_part = f" (`{n_file}`)" if n_file and n_file != rel_path else ""
            rel_part = f" [{rel_name}]" if rel_name else ""
            bullet = f"- `{rel_path}` {arrow} `{n_label}`{file_part}{rel_part}"
            if bullet not in seen_bullets:
                seen_bullets.add(bullet)
                bullets.append(bullet)

    if not bullets:
        return ""
    return "## Graph Neighbors\n\n" + "\n".join(bullets) + "\n"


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
    include_extra: bool = True,
    root: Path | None = None,
) -> tuple[int, str]:
    """Query the local FTS5 index and return (exit_code, formatted_markdown)."""
    db = db_path or context_index.DEFAULT_DB
    if not db.is_file():
        return 1, f"Status: fail: context index missing at {db}; run context_index.py build"

    hits = context_index.search_index(query, db_path=db, repo=repo, kind=kind, limit=limit)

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
    budget_full = False

    for p_str in file_order:
        if budget_full:
            break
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
                budget_full = True
                break
            out.append(block)
            total_bytes += block_bytes
            slice_count += 1
            used_files.add(p_str)

    if include_extra:
        search_roots: list[Path] = [root] if root is not None else [Path.cwd()]
        for p_str in file_order:
            repo_root = _find_repo_root_with_graph(Path(p_str))
            if repo_root is not None and repo_root not in search_roots:
                search_roots.append(repo_root)

        extra_sections = [
            _answer_cache_section(query, search_roots),
            _lessons_section(query, search_roots),
            _graph_neighbors_section(file_order),
        ]
        for sec in extra_sections:
            if not sec:
                continue
            sec_bytes = len(sec.encode("utf-8"))
            if total_bytes + sec_bytes <= max_bytes:
                out.append(sec)
                total_bytes += sec_bytes

    if not hits and not out:
        return 0, "No matches.\nStatus: pass: packed 0 slice(s) from 0 file(s), 0 bytes"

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
    ap.add_argument("--no-extra", action="store_true", help="skip cached answers, lessons, and graph neighbors")
    ap.add_argument("--unified", action="store_true", help="include cached answers, lessons, and graph neighbors (default)")
    args = ap.parse_args(argv)

    if args.query:
        budget = args.max_bytes if args.max_bytes is not None else DEFAULT_QUERY_BYTES
        include_extra = True if args.unified else (not args.no_extra)
        code, text = pack_query(
            args.query,
            db_path=args.db,
            repo=args.repo,
            kind=args.kind,
            max_bytes=budget,
            radius=args.radius,
            limit=args.limit,
            include_extra=include_extra,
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
