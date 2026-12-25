#!/usr/bin/env python3
"""OUTGOING: the one gate for words that leave this PC, and the ways to phrase a search for one ask.

Only words on the short generic list in search_words.txt may be sent. A name, path, email, key or project name is
not on that list, so it is dropped rather than guessed at. Folder and project names are taken out first, because
those can be made of ordinary words. Local only: this file sends nothing.

    python3 outgoing.py "compare the game menus"      show what would be sent, for each way of asking
"""

from __future__ import annotations

import functools
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

MAX_WORDS = 5
WEAK = {"best", "free", "online", "local", "open", "source", "tool", "three", "file", "project", "system", "app", "example", "user", "code",
        "task", "word", "model", "agent", "computer", "content", "version", "list", "page", "test", "prompt", "folder", "search", "notes"}
CONTEXT = ["game", "website", "mobile", "ecommerce", "dashboard", "video", "music", "marketing", "education", "finance", "web", "desktop"]
ASSETS = {"font", "typeface", "shader", "icon", "component", "texture", "sound", "music", "sprite", "model", "illustration", "animation", "palette",
          "template", "theme", "effect", "image", "photo", "logo", "material", "tileset", "soundtrack", "particle", "emoji", "background", "graphic"}
SYNONYMS = {"screenshot": "visual regression testing", "capture": "screen recorder", "menu": "game ui hud", "button": "ui component", "compare": "visual diff",
            "comparison": "visual diff", "font": "typography typeface", "shader": "glsl effect", "component": "ui kit", "notes": "design review checklist",
            "icon": "svg icon", "sound": "audio effect", "scraper": "web crawler", "chart": "data visualization", "translation": "localization",
            "pdf": "document extraction", "test": "testing framework", "layout": "responsive grid", "color": "palette contrast", "video": "media editor",
            "email": "newsletter template", "calendar": "scheduling", "map": "routing navigation", "website": "landing page", "critique": "usability heuristics"}
NOUN = {"compare": "comparison", "compares": "comparison", "compared": "comparison", "summarize": "summarization", "summarise": "summarization",
        "transcribe": "transcription", "translate": "translation", "animate": "animation", "optimize": "optimization", "optimise": "optimization",
        "schedule": "scheduling", "classify": "classification", "debugging": "debug", "visualize": "visualization", "extract": "extraction"}
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#-]*")
PRIVATE = re.compile(r"\S*[@\\]\S*|\b[a-z]+://\S+|\b(?:[A-Za-z]:)?(?:[\w.~-]*/){1,}[\w.~-]+|\b\w+\.(?:[a-z]{2,4})\b|\b(?=\w*\d)(?=\w*[A-Za-z])\w{8,}\b", re.I)


@functools.lru_cache(maxsize=1)
def vocabulary() -> frozenset[str]:
    text = (Path(__file__).resolve().parent / "search_words.txt").read_text(encoding="utf-8")
    return frozenset(w for line in text.splitlines() if not line.startswith("#") for w in line.split())


def generic(word: str) -> str:
    """The word as it may be sent, or nothing. Endings are tried so 'fonts' and 'menus' count as font and menu."""
    w = word.lower().strip("-")
    w = NOUN.get(w, w)
    for form in (w, w[:-1] if w.endswith("s") else "", w[:-2] if w.endswith("es") else "", w[:-3] + "y" if w.endswith("ies") else ""):
        if form and form in vocabulary():
            return form
    return ""


def own_names(root: Path | None) -> list[str]:
    """Folder names on the way to a project, and its neighbours: any of them can be a project or a person's name."""
    names = {Path.home().name}
    if root:
        names |= {p.name for p in [root, *root.parents]}
        try:
            names |= {p.name for p in root.parent.iterdir() if p.is_dir()} | {p.name for p in (root / "github").iterdir() if p.is_dir()}
        except OSError:
            pass
    return [n for n in names if len(n) > 2 and (len(re.split(r"[\s_-]+", n)) > 1 or not generic(n))]


def strip_private(text: str, names: list[str]) -> str:
    text = PRIVATE.sub(" ", text)
    for name in sorted(names, key=len, reverse=True):
        parts = [re.escape(p) for p in re.split(r"[\s_-]+", name) if p]
        if parts:
            text = re.sub(r"\b" + r"[\s_-]*".join(parts) + r"\b", " ", text, flags=re.I)
    # "Mark Stone Studio": a run of capitalised words with an unknown word in it is a name, so all of it goes.
    return re.sub(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)+\b", lambda m: m.group() if all(generic(w) for w in m.group().split()) else " ", text)


def keep(text: str, names: list[str] | None = None, limit: int = MAX_WORDS) -> list[str]:
    out: list[str] = []
    for token in TOKEN.findall(strip_private(text, names or [])):
        w = generic(token)
        if w and w not in out:
            out.append(w)
    return out[:limit]


FILLER = set("""a an the and or but of to for with without in on at by from into onto is are be been being was were it its this that these those
i you we they he she me my our your their them us im ill dont cant just also too very so as if then than when where what which who how why
do does did done doing make made get got go going use used using need needs want wanted please thing things stuff new more less most all any
every each other another some lot lots way ways sure like lets let stop start over up out down off not no yes one can could should would will""".split())


def keyphrases(text: str, names: list[str] | None = None, limit: int = 4) -> list[str]:
    """The subjects a request is about, as short phrases: runs of sendable words between the filler.
    Ranked so phrases come before single words, then by how often they are said. These are searched first."""
    found: dict[str, int] = {}
    for chunk in re.split(r"[.,;:!?()\[\]{}\n\r\"/]+", strip_private(text, names or [])):
        run: list[str] = []
        for token in [*TOKEN.findall(chunk), ""]:
            w = "" if token.lower() in FILLER else generic(token)
            if w.endswith("s") and w[:-1] in vocabulary():
                w = w[:-1]
            if w:
                if w not in run:
                    run.append(w)
                continue
            if any(x not in WEAK for x in run):
                phrase = " ".join(run[-4:])
                found[phrase] = found.get(phrase, 0) + 1
            run = []
    return sorted(found, key=lambda p: (" " in p, found[p]), reverse=True)[:limit]


def variants(ask: str, whole: str = "", names: list[str] | None = None) -> list[dict]:
    """Several ways to search for one ask: each is {"kind", "query"}, already through the filter."""
    words = keep(ask, names, 12)
    if "game" in words and "video" in words:
        words.remove("video")  # "video game" is a game, not a video
    core = sorted((w for w in words if w not in WEAK), key=lambda w: w in NOUN.values())  # the thing first, what to do with it last
    around = [w for w in keep(whole or ask, names, 60) if w in CONTEXT]
    ctx = around[0] if around else ""
    if not core:
        return []
    assets = [w for w in core if w in ASSETS]
    if len(assets) > 1:
        core = [w for w in (ctx, assets[0]) if w]  # one query cannot find three kinds of thing at once
    lead = core[:3] if ctx in core[:3] or not ctx else [ctx, *core[:2]]
    subject = next((w for w in core if w != ctx), core[0])
    made = [*[("key", p.split()) for p in keyphrases(ask, names, 1) if " " in p], ("plain", core[:4]), ("tool", [*core[:2], "tool"]), ("library", [*lead[:2], "library"]),
            *[("asset", [ctx, a, "" if a in assets else "asset"]) for a in (assets or [subject])[:4]],
            ("how-to", [*lead, "guide"]), *[("synonyms", SYNONYMS[w].split()) for w in (assets or core) if w in SYNONYMS and w not in CONTEXT][:3]]
    out, seen = [], set()
    for kind, parts in made:
        query = " ".join(keep(" ".join(p for p in parts if p), names))  # the filter once more, on what is really sent
        if query and query not in seen:
            seen.add(query)
            out.append({"kind": kind, "query": query})
    return out


if __name__ == "__main__":
    for row in variants(" ".join(sys.argv[1:])):
        print(f"{row['kind']:9} {row['query']}")
    print("Status: pass: nothing was sent")
