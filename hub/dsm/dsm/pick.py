"""Who should lead a project: plain code scores the programs on this PC from public benchmark results.

One public file is read (Epoch AI's benchmark data, CC BY 4.0, no key). Nothing about the project is sent: the address
is fixed. The file is other people's data: only numbers and short model names are kept from it.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import time
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

URL = "https://epoch.ai/data/benchmark_data.zip"
SOURCE = "Epoch AI benchmark data (epoch.ai/benchmarks, CC BY 4.0)"
MAX_ZIP, MAX_MEMBER, MAX_ROWS = 20_000_000, 3_000_000, 6000
KEEP = 86400  # a day
RECENT_DAYS = 200  # an old model says little about what a program runs today

# id: (name the person sees, maker as the benchmark file spells it, job type in the queue for the person's marks)
PROGRAMS = {"claude": ("Claude", "Anthropic", "llm.claude"), "codex": ("Codex", "OpenAI", "llm.codex"),
            "antigravity": ("Antigravity", "Google DeepMind", "llm.antigravity")}  # this order is also the stated default
WORDS = {"claude": r"claude|anthropic", "codex": r"codex|chat ?gpt|openai|gpt", "antigravity": r"antigravity|gemini|google|agy"}

# key: (file in the zip, score column, date column, plain name)
BENCHMARKS = {
    "overall": ("epoch_capabilities_index/eci_scores.csv", "eci", "date", "Overall ability (Epoch Capabilities Index)"),
    "web": ("webdev_arena_external.csv", "Arena Score", "Release date", "Building websites (WebDev Arena)"),
    "software": ("deepswe_external.csv", "Pass@1", "Release date", "Software tasks (DeepSWE)"),
    "long": ("frontierswe_external.csv", "Score", "Release date", "Long coding jobs (FrontierSWE)"),
    "terminal": ("terminalbench_external.csv", "Accuracy mean", "Release date", "Command line work (Terminal-Bench)"),
}
BUILDING = {"software": 3, "long": 2, "overall": 1}
WEIGHTS = {"Website": {"web": 3, "software": 2, "overall": 1}, "Tool or script": {"terminal": 2, "software": 3, "overall": 1},
           "Data or report": {"overall": 3, "software": 1}}


def _download(url: str = URL) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Lodestar"})
    with urllib.request.urlopen(request, timeout=25) as response:
        data = response.read(MAX_ZIP + 1)
    if len(data) > MAX_ZIP:
        raise ValueError("the benchmark file is too big")
    return data


def _name(raw: Any) -> str:
    return re.sub(r"[^A-Za-z0-9 ._()+-]", "", str(raw or ""))[:40].strip()


def read(data: bytes) -> Dict[str, Any]:
    """Each maker's best recent result on each benchmark. Raises when there is nothing usable in the file."""
    rows: Dict[str, List[dict]] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as packed:
            for key, (member, *_) in BENCHMARKS.items():
                try:
                    if packed.getinfo(member).file_size > MAX_MEMBER:
                        continue
                    with packed.open(member) as handle:
                        text = handle.read(MAX_MEMBER).decode("utf-8-sig", "replace")
                    rows[key] = [row for _, row in zip(range(MAX_ROWS), csv.DictReader(io.StringIO(text)))]
                except (KeyError, csv.Error):
                    continue
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
        raise ValueError(f"the benchmark file could not be opened: {type(exc).__name__}") from None

    def day(raw: Any) -> Optional[date]:
        try:
            return date.fromisoformat(str(raw or "")[:10])
        except ValueError:
            return None

    dated = [d for key, found in rows.items() for d in (day(r.get(BENCHMARKS[key][2])) for r in found) if d]
    if not dated:
        raise ValueError("the benchmark file has no dated results")
    newest = max(dated)
    tables: Dict[str, Dict[str, list]] = {}
    for key, found in rows.items():
        _, column, when, _ = BENCHMARKS[key]
        for row in found:
            released = day(row.get(when))
            maker = next((m for _, m, _ in PROGRAMS.values() if m == row.get("Organization")), None)
            if not maker or not released or released < newest - timedelta(days=RECENT_DAYS):
                continue
            if row.get("Model accessibility") == "Limited access":  # no program here can run it
                continue
            try:
                score = float(row.get(column) or "")
            except ValueError:
                continue
            if not math.isfinite(score) or score <= 0:
                continue
            best = tables.setdefault(key, {})
            if maker not in best or score > best[maker][0]:
                best[maker] = [score, _name(row.get("Display name") or row.get("Name") or row.get("Model version"))]
    if not tables:
        raise ValueError("the benchmark file has no recent results for these makers")
    return {"tables": tables, "data_date": newest.isoformat()}


def results(home: Path, now: Optional[float] = None) -> Dict[str, Any]:
    """Today's copy, else a fresh download, else the last copy marked as old, else nothing."""
    now = now or time.time()
    path = home / "benchmarks.json"
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        saved["tables"].items(), float(saved["at"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        saved = None
    if saved and 0 <= now - saved["at"] < KEEP:
        return {**saved, "stale": False}
    try:
        fresh = {**read(_download()), "at": now}
    except Exception as exc:  # offline, blocked, changed: say so and carry on
        return {**(saved or {"tables": {}, "data_date": "", "at": 0}), "stale": True, "problem": type(exc).__name__}
    try:
        home.mkdir(parents=True, exist_ok=True)
        temp = path.with_name("benchmarks.json.tmp")
        temp.write_text(json.dumps(fresh), encoding="utf-8")
        os.replace(temp, path)
    except OSError:
        pass
    return {**fresh, "stale": False}


def marks(scores: Dict[str, Dict[str, list]], cap: str) -> List[int]:
    """[kept, rated] over every kind of work, from the person's own "useful" marks."""
    pairs = [tally[cap] for tally in scores.values() if cap in tally]
    return [sum(p[0] for p in pairs), sum(p[1] for p in pairs)]


def choose(kind: str, found: List[str], home: Path, scores: Dict[str, Dict[str, list]]) -> Dict[str, Any]:
    """The lead for this kind of project among the programs found here, and why, in plain words."""
    found = [p for p in PROGRAMS if p in found]
    if not found:
        raise ValueError("No AI program was found on this computer. Install and sign in to Claude, Codex or Antigravity.")
    data = results(home)
    names = {p: PROGRAMS[p][0] for p in found}
    totals, weight, why = {p: 0.0 for p in found}, 0, []
    for key, value in WEIGHTS.get(kind, BUILDING).items():
        table = data["tables"].get(key, {})
        if not all(PROGRAMS[p][1] in table for p in found):
            continue  # comparing only counts when every candidate has a recent result
        best = max(table[PROGRAMS[p][1]][0] for p in found)
        for p in found:
            totals[p] += value * table[PROGRAMS[p][1]][0] / best
        weight += value
        shown = sorted(found, key=lambda p: -table[PROGRAMS[p][1]][0])
        why.append(f"{BENCHMARKS[key][3]}: " + ", ".join(
            f"{names[p]} {table[PROGRAMS[p][1]][0]:.4g} ({_name(table[PROGRAMS[p][1]][1])})" for p in shown) + ".")
    compared = bool(weight)
    for p in found:
        kept, rated = marks(scores, PROGRAMS[p][2])
        totals[p] = totals[p] / weight if weight else 0.0
        if rated >= 3:  # the person's own marks nudge it, and can settle a close call
            totals[p] += (kept / rated - 0.5) * 0.04
            why.append(f"You marked {kept} of {rated} answers from {names[p]} as useful.")
    lead = max(found, key=lambda p: totals[p])  # ties go to the first in the default order
    if len(found) == 1:
        summary = f"{names[lead]} is the only AI program found on this computer, so it leads."
    elif compared:
        summary = f"{names[lead]} looks best suited to lead this {kind.lower() if kind != 'Something else' else 'project'}."
    else:
        summary = f"There were no results to compare, so I went with the usual order: {names[lead]}."
    if data["stale"]:
        summary += (f" I could not read the newest results, so this uses the copy from {data['data_date']}."
                    if data["tables"] else " I could not read the benchmark results at all.")
    if why and compared:
        why.append("These are each maker's best listed model; the program may use another one. Benchmarks lag behind new "
                   "models and disagree with each other, so treat this as advice.")
    return {"lead": lead, "name": names[lead], "summary": summary, "why": why,
            "source": SOURCE if data["tables"] else "", "date": data["data_date"], "stale": data["stale"],
            "programs": [{"id": p, "name": names[p]} for p in found]}


def wanted(text: str, found: List[str], bare: bool = False) -> Optional[str]:
    """Is the person asking for another lead, in their own words? "use Codex", "I want Gemini to lead".

    bare: the box they typed in only asks who should lead, so a name anywhere in it counts.
    """
    words = " ".join(str(text).lower().split()).strip(" .!?")
    if not words or len(words) > 90:
        return None
    for program in found:
        name = rf"\b(?:{WORDS[program]})\b"
        if bare:
            match = re.search(name, words) and not re.search(rf"\b(?:not|no|instead of)\s+(?:{WORDS[program]})\b", words)
        else:  # in the chat a name alone, or a clear request: a page about "Google reviews" is not a change of lead
            match = (re.fullmatch(rf"(?:please )?(?:{WORDS[program]})(?: please| instead)?", words)
                     or re.search(rf"\b(?:use|switch to|change to|swap to|go with|pick|choose)\s+{name}(?: instead| please| to lead| as (?:the )?lead)?$", words)
                     or re.search(rf"\b(?:want|let|have|make)\s+{name}\s+(?:to )?(?:lead|take over|be in charge|run (?:it|this))\b", words)
                     or re.search(rf"{name}\s+(?:should|can|to)\s+(?:lead|take over)\b", words))
        if match:
            return program
    return None
