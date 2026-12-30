from __future__ import annotations

import json
import pathlib
import re

_GPT_PREFIX = "gpt-"
_SOL_SUFFIX = "-sol"
_LEADING_VERSION_RE = re.compile(r"^(\d+(?:\.\d+)*)(.*)$", re.ASCII)
_TOKEN_RE = re.compile(r"\d+|\D+", re.ASCII)


def _sol_sort_key(
    slug: str,
) -> tuple[int, tuple[int, ...], int, tuple[tuple[int, int | str], ...]]:
    middle = slug[len(_GPT_PREFIX) : -len(_SOL_SUFFIX)]
    match = _LEADING_VERSION_RE.match(middle)
    if match:
        ver_str, rest = match.group(1), match.group(2)
        ver_nums = tuple(int(part) for part in ver_str.split("."))
        has_ver = 1
    else:
        ver_nums = ()
        rest = middle
        has_ver = 0

    is_plain = 1 if rest == "" else 0
    rest_tokens: tuple[tuple[int, int | str], ...] = tuple(
        (1, int(tok)) if (tok.isascii() and tok.isdigit()) else (0, tok)
        for tok in _TOKEN_RE.findall(rest)
    )
    return (has_ver, ver_nums, is_plain, rest_tokens)


def pick(home: pathlib.Path) -> str | None:
    """Return the newest gpt-*-sol slug, else the first gpt-* slug, else None."""
    cache_path = pathlib.Path(home) / ".codex" / "models_cache.json"
    try:
        raw = cache_path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, ValueError):
        return None

    if not isinstance(data, dict):
        return None
    models = data.get("models")
    if not isinstance(models, list):
        return None

    best_sol: str | None = None
    best_sol_key: (
        tuple[int, tuple[int, ...], int, tuple[tuple[int, int | str], ...]] | None
    ) = None
    first_gpt: str | None = None

    for entry in models:
        if not isinstance(entry, dict):
            continue
        slug = entry.get("slug")
        if not isinstance(slug, str) or not slug:
            continue

        if slug.startswith(_GPT_PREFIX) and len(slug) > len(_GPT_PREFIX):
            if first_gpt is None:
                first_gpt = slug

            if (
                slug.endswith(_SOL_SUFFIX)
                and len(slug) > len(_GPT_PREFIX) + len(_SOL_SUFFIX)
            ):
                key = _sol_sort_key(slug)
                if best_sol_key is None or key > best_sol_key:
                    best_sol = slug
                    best_sol_key = key

    if best_sol is not None:
        return best_sol
    return first_gpt
