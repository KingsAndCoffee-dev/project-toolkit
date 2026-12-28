#!/usr/bin/env python3
"""CONTEXT INDEX: local SQLite FTS5 index across active repos' docs, decisions, and graphify symbols.

    python3 tools/context_index.py build [--root DIR] [--db FILE] [--repo NAME]
    python3 tools/context_index.py search QUERY [--db FILE] [--repo NAME] [--kind doc|symbol] [--limit 10] [--json]
    python3 tools/context_index.py status [--db FILE] [--json]
    python3 tools/context_index.py --hook [--root DIR] [--db FILE]

Pure Python stdlib only. Database defaults to ~/.cache/context-index.db (never inside iCloud or git repos).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path


def _safe_home() -> Path:
    """Home directory, or a safe fallback when the environment has none (e.g. stripped Windows env)."""
    try:
        return Path.home()
    except RuntimeError:
        return Path(os.environ.get("HOME") or os.environ.get("USERPROFILE") or tempfile.gettempdir())


DEFAULT_ROOT = _safe_home() / "Developer"
DEFAULT_DB = _safe_home() / ".cache" / "context-index.db"
CACHE_DIR = _safe_home() / ".cache"
MAX_DOC_BYTES = 262_144
MAX_CHUNK_CHARS = 4000
HOOK_COOLDOWN_SEC = 900  # 15 minutes

SKIP_NAME_PARTS = ("backup", "shots", "venv", "-diag", "-reviews", "-work")
SKIP_DIRS = {
    ".git", "node_modules", "target", "dist", "build", ".next",
    ".venv", "venv", "__pycache__", ".cache", "coverage", "graphify-out",
}

HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)")
LOC_RE = re.compile(r"L(\d+)(?:-L?(\d+))?")
TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY,
    repo TEXT NOT NULL,
    kind TEXT NOT NULL,
    mtime REAL NOT NULL,
    size INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(
    repo,
    path,
    kind,
    title,
    community,
    start_line UNINDEXED,
    end_line UNINDEXED,
    body,
    tokenize='porter unicode61'
);
"""


def connect_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    return conn


def discover_repos(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    repos: list[Path] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        if any(part in entry.name for part in SKIP_NAME_PARTS):
            continue
        if (entry / ".git").is_file():  # git worktree copy
            continue
        if (
            (entry / ".git").exists()
            or (entry / "AGENTS.md").is_file()
            or (entry / "icm" / "INDEX.md").is_file()
            or (entry / "graphify-out" / "graph.json").is_file()
        ):
            repos.append(entry)
    return repos


def _walk_md(base: Path) -> list[Path]:
    if not base.is_dir():
        return []
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fname in sorted(filenames):
            if fname.endswith(".md"):
                found.append(Path(dirpath) / fname)
    return found


def collect_doc_files(repo_dir: Path) -> list[Path]:
    candidates: list[Path] = []
    if repo_dir.name == "design":
        candidates.extend(_walk_md(repo_dir))
    else:
        for rel in ("AGENTS.md", "CONTEXT.md", "README.md", "icm/INDEX.md"):
            p = repo_dir / rel
            if p.is_file():
                candidates.append(p)
        for sub in ("icm/areas", "_shared"):
            d = repo_dir / sub
            if d.is_dir():
                candidates.extend(sorted(p for p in d.glob("*.md") if p.is_file()))
        candidates.extend(_walk_md(repo_dir / "docs"))

    unique: list[Path] = []
    seen: set[Path] = set()
    for p in candidates:
        try:
            rp = p.resolve()
        except OSError:
            continue
        if rp in seen or not rp.is_file():
            continue
        try:
            if rp.stat().st_size > MAX_DOC_BYTES:
                continue
        except OSError:
            continue
        seen.add(rp)
        unique.append(rp)
    return unique


def home_doc_files() -> list[Path]:
    home = _safe_home()
    paths = [
        home / "FOLDER-MAP.md",
        home / "AI-TODO.md",
        home / "AI-RULES.md",
        home / "ai-rules" / "AI-RULES-REF.md",
        home / "my-tools" / "INDEX.md",
    ]
    out: list[Path] = []
    for p in paths:
        if p.is_file():
            try:
                if p.stat().st_size <= MAX_DOC_BYTES:
                    out.append(p.resolve())
            except OSError:
                pass
    return out


def chunk_markdown(path: Path) -> list[tuple[str, str, int, int, str]]:
    """Return list of (title, community, start_line, end_line, body)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if not lines:
        return []

    chunks: list[tuple[str, str, int, int, str]] = []
    h1_ctx = path.stem
    cur_title = path.name
    cur_community = path.parent.name
    cur_start = 1
    buf: list[str] = []

    def flush(end_line: int) -> None:
        nonlocal buf
        body = "\n".join(buf).strip()
        if body:
            chunks.append((cur_title, cur_community, cur_start, end_line, body[:MAX_CHUNK_CHARS]))
        buf = []

    for idx, line in enumerate(lines, start=1):
        m = HEADING_RE.match(line)
        if m:
            flush(idx - 1)
            level, heading = len(m.group(1)), m.group(2).strip()
            if level == 1:
                h1_ctx = heading
            cur_title = heading
            cur_community = h1_ctx if level > 1 else path.name
            cur_start = idx
            buf = [line]
        else:
            buf.append(line)
    flush(len(lines))
    return chunks


def parse_source_location(loc: str | None) -> tuple[int, int]:
    if not loc:
        return 1, 1
    m = LOC_RE.search(str(loc))
    if not m:
        return 1, 1
    start = max(1, int(m.group(1)))
    end = max(start, int(m.group(2))) if m.group(2) else start
    return start, end


def extract_graph_symbols(repo_dir: Path, graph_path: Path) -> list[tuple[str, str, str, int, int, str]]:
    """Return list of (path, title, community, start_line, end_line, body)."""
    try:
        data = json.loads(graph_path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return []
    nodes = data.get("nodes")
    if not isinstance(nodes, list):
        return []
    rows: list[tuple[str, str, str, int, int, str]] = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        src = node.get("source_file")
        label = node.get("label")
        if not src or not label:
            continue
        start_line, end_line = parse_source_location(node.get("source_location"))
        norm_label = str(node.get("norm_label") or "")
        community = str(node.get("community_name") or "")
        full_path = str((repo_dir / str(src)).resolve())
        body = f"{label} {norm_label} {community} {src}".strip()[:MAX_CHUNK_CHARS]
        rows.append((full_path, str(label), community, start_line, end_line, body))
    return rows


def _delete_file_rows(conn: sqlite3.Connection, path_str: str, is_graph: bool, repo_name: str) -> None:
    if is_graph:
        conn.execute("DELETE FROM chunks WHERE repo = ? AND kind = 'symbol'", (repo_name,))
    else:
        conn.execute("DELETE FROM chunks WHERE path = ? AND kind = 'doc'", (path_str,))
    conn.execute("DELETE FROM files WHERE path = ?", (path_str,))


def build_index(
    root: Path = DEFAULT_ROOT,
    db_path: Path = DEFAULT_DB,
    repo_filter: str | None = None,
    include_home: bool | None = None,
) -> dict:
    root = root.resolve()
    if include_home is None:
        include_home = root == DEFAULT_ROOT.resolve()

    conn = connect_db(db_path)
    stats = {
        "repos": 0,
        "files_indexed": 0,
        "files_skipped": 0,
        "files_removed": 0,
        "doc_chunks": 0,
        "symbols": 0,
    }

    try:
        existing = {
            row["path"]: (row["repo"], row["kind"], row["mtime"], row["size"])
            for row in conn.execute("SELECT path, repo, kind, mtime, size FROM files")
        }

        groups: list[tuple[str, Path | None, list[Path], Path | None]] = []
        if include_home and (repo_filter is None or repo_filter == "home"):
            groups.append(("home", None, home_doc_files(), None))

        for repo_dir in discover_repos(root):
            if repo_filter and repo_dir.name != repo_filter:
                continue
            graph_file = repo_dir / "graphify-out" / "graph.json"
            groups.append((
                repo_dir.name,
                repo_dir,
                collect_doc_files(repo_dir),
                graph_file.resolve() if graph_file.is_file() else None,
            ))

        seen_paths: set[str] = set()
        stats["repos"] = len(groups)

        for repo_name, repo_dir, doc_files, graph_path in groups:
            with conn:
                for doc in doc_files:
                    p_str = str(doc)
                    seen_paths.add(p_str)
                    st = doc.stat()
                    prev = existing.get(p_str)
                    if prev and prev[2] == st.st_mtime and prev[3] == st.st_size:
                        stats["files_skipped"] += 1
                        continue
                    conn.execute("DELETE FROM chunks WHERE path = ? AND kind = 'doc'", (p_str,))
                    chunks = chunk_markdown(doc)
                    if chunks:
                        conn.executemany(
                            "INSERT INTO chunks (repo, path, kind, title, community, start_line, end_line, body) VALUES (?, ?, 'doc', ?, ?, ?, ?, ?)",
                            [(repo_name, p_str, title, comm, s, e, body) for title, comm, s, e, body in chunks],
                        )
                        stats["doc_chunks"] += len(chunks)
                    conn.execute(
                        "INSERT OR REPLACE INTO files (path, repo, kind, mtime, size) VALUES (?, ?, 'doc', ?, ?)",
                        (p_str, repo_name, st.st_mtime, st.st_size),
                    )
                    stats["files_indexed"] += 1

                if graph_path is not None and repo_dir is not None:
                    g_str = str(graph_path)
                    seen_paths.add(g_str)
                    st = graph_path.stat()
                    prev = existing.get(g_str)
                    if prev and prev[2] == st.st_mtime and prev[3] == st.st_size:
                        stats["files_skipped"] += 1
                    else:
                        conn.execute("DELETE FROM chunks WHERE repo = ? AND kind = 'symbol'", (repo_name,))
                        sym_rows = extract_graph_symbols(repo_dir, graph_path)
                        if sym_rows:
                            conn.executemany(
                                "INSERT INTO chunks (repo, path, kind, title, community, start_line, end_line, body) VALUES (?, ?, 'symbol', ?, ?, ?, ?, ?)",
                                [(repo_name, sp, title, comm, s, e, body) for sp, title, comm, s, e, body in sym_rows],
                            )
                            stats["symbols"] += len(sym_rows)
                        conn.execute(
                            "INSERT OR REPLACE INTO files (path, repo, kind, mtime, size) VALUES (?, ?, 'graph', ?, ?)",
                            (g_str, repo_name, st.st_mtime, st.st_size),
                        )
                        stats["files_indexed"] += 1

        with conn:
            for p_str, (r_name, r_kind, _, _) in existing.items():
                if repo_filter and r_name != repo_filter:
                    continue
                if p_str not in seen_paths:
                    _delete_file_rows(conn, p_str, r_kind == "graph", r_name)
                    stats["files_removed"] += 1

            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('last_build', ?)", (now_iso,))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('root', ?)", (str(root),))
    finally:
        conn.close()

    return stats


def sanitize_fts_query(query: str) -> str:
    tokens = TOKEN_RE.findall(query)
    if not tokens:
        return ""
    deduped = list(dict.fromkeys(tokens))[:16]
    return " OR ".join(f'"{t}"' for t in deduped)


def search_index(
    query: str,
    db_path: Path = DEFAULT_DB,
    repo: str | None = None,
    kind: str | None = None,
    limit: int = 10,
) -> list[dict]:
    if not db_path.is_file():
        return []
    fts_q = sanitize_fts_query(query)
    if not fts_q:
        return []

    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        where = ["chunks MATCH ?"]
        params: list[object] = [fts_q]
        if repo:
            where.append("repo = ?")
            params.append(repo)
        if kind:
            where.append("kind = ?")
            params.append(kind)
        params.append(max(1, min(50, limit)))

        sql = f"""
            SELECT
                repo, path, kind, title, community, start_line, end_line,
                snippet(chunks, 7, '[', ']', '...', 18) AS snippet,
                bm25(chunks, 1.0, 0.5, 0.5, 4.0, 2.0, 1.0) AS score
            FROM chunks
            WHERE {' AND '.join(where)}
            ORDER BY score
            LIMIT ?
        """
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def index_status(db_path: Path = DEFAULT_DB) -> dict:
    if not db_path.is_file():
        return {
            "exists": False,
            "db_path": str(db_path),
            "size_bytes": 0,
            "last_build": None,
            "repos": 0,
            "doc_chunks": 0,
            "symbols": 0,
        }
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        meta = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM meta")}
        repos = conn.execute("SELECT COUNT(DISTINCT repo) AS n FROM files").fetchone()["n"]
        doc_chunks = conn.execute("SELECT COUNT(*) AS n FROM chunks WHERE kind = 'doc'").fetchone()["n"]
        symbols = conn.execute("SELECT COUNT(*) AS n FROM chunks WHERE kind = 'symbol'").fetchone()["n"]
        return {
            "exists": True,
            "db_path": str(db_path),
            "size_bytes": db_path.stat().st_size,
            "last_build": meta.get("last_build"),
            "root": meta.get("root"),
            "repos": repos,
            "doc_chunks": doc_chunks,
            "symbols": symbols,
        }
    finally:
        conn.close()


def run_hook(root: Path, db_path: Path) -> int:
    log = CACHE_DIR / "context-index.log"
    lock = CACHE_DIR / "context-index.lock"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if log.exists() and time.time() - log.stat().st_mtime < HOOK_COOLDOWN_SEC:
        return 0
    if lock.exists() and time.time() - lock.stat().st_mtime > HOOK_COOLDOWN_SEC:
        try:
            lock.rmdir()
        except OSError:
            pass
    try:
        lock.mkdir()
    except FileExistsError:
        return 0
    try:
        with open(log, "w", encoding="utf-8") as out:
            subprocess.Popen(
                [sys.executable, __file__, "build", "--root", str(root), "--db", str(db_path)],
                stdout=out, stderr=out, stdin=subprocess.DEVNULL, start_new_session=True,
            )
    finally:
        try:
            lock.rmdir()
        except OSError:
            pass
    return 0


def _display_path(path_str: str) -> str:
    try:
        rel = Path(path_str).resolve().relative_to(_safe_home().resolve())
        return f"~/{rel.as_posix()}"
    except ValueError:
        return path_str


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hook", action="store_true", help="silent background refresh (15m cooldown)")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)

    sub = ap.add_subparsers(dest="cmd")

    p_build = sub.add_parser("build", help="build or incrementally refresh the index")
    p_build.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    p_build.add_argument("--db", type=Path, default=DEFAULT_DB)
    p_build.add_argument("--repo", default=None)
    p_build.add_argument("--no-home", action="store_true")

    p_search = sub.add_parser("search", help="search indexed docs and symbols")
    p_search.add_argument("query")
    p_search.add_argument("--db", type=Path, default=DEFAULT_DB)
    p_search.add_argument("--repo", default=None)
    p_search.add_argument("--kind", choices=["doc", "symbol"], default=None)
    p_search.add_argument("--limit", type=int, default=10)
    p_search.add_argument("--json", action="store_true", dest="as_json")

    p_status = sub.add_parser("status", help="show index statistics")
    p_status.add_argument("--db", type=Path, default=DEFAULT_DB)
    p_status.add_argument("--json", action="store_true", dest="as_json")

    args = ap.parse_args(argv)
    if args.hook:
        return run_hook(args.root, args.db)

    if args.cmd == "build":
        t0 = time.monotonic()
        st = build_index(
            root=args.root,
            db_path=args.db,
            repo_filter=args.repo,
            include_home=False if args.no_home else None,
        )
        ms = int((time.monotonic() - t0) * 1000)
        print(
            f"Status: pass: {st['repos']} repo(s), indexed={st['files_indexed']} "
            f"skipped={st['files_skipped']} removed={st['files_removed']} "
            f"(+{st['doc_chunks']} docs, +{st['symbols']} symbols) in {ms}ms -> {args.db}"
        )
        return 0

    if args.cmd == "search":
        if not args.db.is_file():
            print(f"Status: fail: index missing at {args.db}; run context_index.py build", file=sys.stderr)
            return 1
        hits = search_index(args.query, db_path=args.db, repo=args.repo, kind=args.kind, limit=args.limit)
        if args.as_json:
            print(json.dumps(hits, indent=2))
            return 0
        if not hits:
            print("No matches.")
            return 0
        for h in hits:
            loc = f"{_display_path(h['path'])}:L{h['start_line']}-L{h['end_line']}"
            print(f"{h['repo']} | {loc} | [{h['kind']}] {h['title']} — {h['snippet']}")
        return 0

    if args.cmd == "status":
        st = index_status(args.db)
        if args.as_json:
            print(json.dumps(st, indent=2))
            return 0
        if not st["exists"]:
            print(f"Index not built yet ({st['db_path']}). Run: context_index.py build")
            return 0
        kb = st["size_bytes"] // 1024
        print(
            f"DB: {st['db_path']} ({kb} KB) | repos={st['repos']} | "
            f"doc_chunks={st['doc_chunks']} | symbols={st['symbols']} | last_build={st['last_build']}"
        )
        return 0

    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
