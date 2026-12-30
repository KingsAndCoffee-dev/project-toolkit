from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, Optional

from .cartridges import Cartridge
from .executors import ExecutionResult

DEFAULT_TTL_SECONDS = 15.0
MAX_CACHE_ENTRIES = 128
CACHEABLE_EXECUTORS = {"file_read", "file_list", "git"}
CACHEABLE_TEMPLATES = {"ai_todo_read", "folder_map_lookup"}

_MEM_CACHE: Dict[str, Dict[str, Any]] = {}


def _stat_sig(path: Path) -> str:
    try:
        st = path.stat()
        return f"{st.st_mtime_ns}:{st.st_size}"
    except OSError:
        return "missing"


def compute_mtime_fingerprint(cartridge: Cartridge, args: Dict[str, Any], cwd: Optional[Path] = None) -> Optional[str]:
    """Return a filesystem mtime fingerprint for read-only cartridges, or None if not cacheable."""
    if cartridge.risk != "safe":
        return None
    ex = cartridge.executor
    base = cwd.expanduser().resolve() if cwd else Path.cwd()

    if ex in ("file_read", "file_list"):
        raw = str(args.get("path", "."))
        p = Path(raw).expanduser()
        if not p.is_absolute():
            p = base / p
        return _stat_sig(p.resolve(strict=False))

    if ex == "git":
        raw = str(args.get("repo_path", "."))
        repo = Path(raw).expanduser()
        if not repo.is_absolute():
            repo = base / repo
        repo = repo.resolve(strict=False)
        git_dir = repo / ".git"
        return "|".join([
            _stat_sig(repo),
            _stat_sig(git_dir / "index"),
            _stat_sig(git_dir / "HEAD"),
        ])

    if ex == "template_cmd" and cartridge.name in CACHEABLE_TEMPLATES:
        target = Path("~/AI-TODO.md" if cartridge.name == "ai_todo_read" else "~/FOLDER-MAP.md").expanduser()
        return _stat_sig(target)

    return None


def _make_key(cartridge: Cartridge, args: Dict[str, Any], fingerprint: str, cwd: Optional[Path]) -> str:
    payload = {
        "tool": cartridge.name,
        "args": args,
        "cwd": str(cwd.resolve()) if cwd else "",
        "fp": fingerprint,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _cache_file(data_dir: Path) -> Path:
    return data_dir / "cache" / "readonly_cache.json"


def _load_disk_cache(data_dir: Path) -> Dict[str, Dict[str, Any]]:
    path = _cache_file(data_dir)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_disk_cache(data_dir: Path, entries: Dict[str, Dict[str, Any]]) -> None:
    path = _cache_file(data_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Keep only freshest MAX_CACHE_ENTRIES
        if len(entries) > MAX_CACHE_ENTRIES:
            ordered = sorted(entries.items(), key=lambda kv: kv[1].get("ts", 0), reverse=True)
            entries = dict(ordered[:MAX_CACHE_ENTRIES])
        path.write_text(json.dumps(entries), encoding="utf-8")
    except OSError:
        pass


def get_cached_result(
    data_dir: Path,
    cartridge: Cartridge,
    args: Dict[str, Any],
    cwd: Optional[Path] = None,
    ttl_seconds: float = DEFAULT_TTL_SECONDS,
) -> Optional[ExecutionResult]:
    fp = compute_mtime_fingerprint(cartridge, args, cwd)
    if fp is None:
        return None
    key = _make_key(cartridge, args, fp, cwd)
    now = time.time()

    entry = _MEM_CACHE.get(key)
    if entry is None:
        disk = _load_disk_cache(data_dir)
        entry = disk.get(key)
        if entry is not None:
            _MEM_CACHE[key] = entry
    if entry is None:
        return None
    if (now - float(entry.get("ts", 0.0))) > ttl_seconds:
        _MEM_CACHE.pop(key, None)
        return None
    return ExecutionResult(
        ok=True,
        output=str(entry.get("output", "")),
        error="",
        exit_code=int(entry.get("exit_code", 0)),
    )


def store_cached_result(
    data_dir: Path,
    cartridge: Cartridge,
    args: Dict[str, Any],
    result: ExecutionResult,
    cwd: Optional[Path] = None,
) -> None:
    if not result.ok:
        return
    fp = compute_mtime_fingerprint(cartridge, args, cwd)
    if fp is None:
        return
    key = _make_key(cartridge, args, fp, cwd)
    entry = {"ts": time.time(), "output": result.output, "exit_code": result.exit_code}
    _MEM_CACHE[key] = entry
    disk = _load_disk_cache(data_dir)
    disk[key] = entry
    _save_disk_cache(data_dir, disk)


def clear_memory_cache() -> None:
    _MEM_CACHE.clear()
