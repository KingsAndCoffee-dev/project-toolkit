#!/usr/bin/env python3
"""TOOL FIRST: split a prompt into its separate asks, find what we already have for each one, and name who does each.

    python3 tool_first.py "take screenshots of the menus, then compare them"     show the asks, tools and handlers
    python3 tool_first.py --root DIR tools "screenshot"                          search tools, actions, shelf, answers and finds

Used by the prompt hook and by toolkit_find. Order: built-in tools, actuator actions, the approved shelf, saved answers and
earlier internet finds; then an internet search (context_file.py); a model only gets what no tool can do. Local only. Stdlib only.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import answer_cache
import catalogue
import outgoing

TOOLS = Path(__file__).resolve().parent
CARTRIDGES = TOOLS.parent.parent / "icm-actuator" / "cartridges"
NOT_A_PROMPT = re.compile(r"^\s*(?:<(?:task-notification|system-reminder|command-|local-command|bash-|teammate-message|agent-message|user-prompt-submit-hook)"
                          r"|\[(?:SYSTEM NOTIFICATION|Request interrupted|Artifact comment)|This session is being continued|Caveat: The messages below"
                          r"|(?:Stop|\w+) hook (?:feedback|additional context)|Another Claude session sent)", re.I)
BLOCKS = re.compile(r"<(system-reminder|task-notification|local-command-\w+|command-\w+)\b[^>]*>.*?</\1[^>]*>|```.*?```", re.S | re.I)
VERBS = set("""add adjust analyze analyse animate apply arrange ask audit automate benchmark build capture change check choose classify clean collect compare compile
configure connect convert copy count create critique crop debug delegate delete deploy describe design develop diagnose document download draft edit email
estimate evaluate examine explain explore export extract file find fix format gather generate get give go grade hand identify implement import improve
index inspect install integrate investigate launch list locate look make map measure merge migrate move note open optimise optimize organise organize
plan polish post prepare print produce publish pull push rate read recommend record redesign refactor remove rename render replace report research
resize restyle review rewrite run save scan schedule score scrape scrub search send set shorten show simplify sketch sort split start stop store
submit suggest summarise summarize take tell test tidy track transcribe translate try update upgrade upload use validate verify write""".split())
STOP = set("""a an and all any are as at be been being but by can could did do does every each few for from had has have he her his how i if in into is it its just
like may me menu's more most my no not now of off on one onto or other our out over own please really same she should single so some such than that the
their them then there these they this those through thus to too under up us very was we were what when where which while who why will with would you your""".split())
SAME = [{"screenshot", "capture", "screen", "shot", "snapshot"}, {"menu", "button", "ui", "interface"}, {"scrub", "inspect", "audit", "walk"},
        {"find", "search", "research", "lookup"}, {"secret", "password", "leaked"}, {"summary", "summarize", "summarise"}, {"test", "unittest", "suite"},
        {"accessibility", "a11y", "wcag"}, {"license", "licence"}, {"duplicate", "dead", "unused"}, {"speed", "performance", "lighthouse"}, {"video", "transcript", "youtube"}]
TOO_COMMON = {"tool", "project", "file", "code", "run", "make", "use", "take", "check", "look", "new", "local", "model", "ai", "page", "game", "work", "game's",
              "write", "note", "fix", "compare", "show", "list", "set", "get", "read", "need", "want", "thing", "good", "find", "search", "name", "log", "long", "folder", "web", "lookup", "clean",
              "across", "update", "make", "sure", "everything", "keep", "set", "way", "step", "add", "lodestar"}
# Action words that say nothing about the subject: "remove" alone must not pick a tool that happens to remove something.
ANY_VERB = {"remove", "delete", "open", "start", "stop", "move", "change", "create", "build", "send", "save", "give"}
LEAD = re.compile(r"^(?:(?:please|also|and|then|now|next|finally|ok|so|just|can you|could you|i want you to|i need you to|go ahead and|try to|help me)\b[\s,]*)+", re.I)
USING = re.compile(r"^(?:using|with|via)\s+(?:the\s+)?[\w -]{2,30},\s*", re.I)
GOAL = re.compile(r"^do (?:a|an|another|the)\b", re.I)  # "do a thorough audit" is a request; "do" alone is not a verb here
PASTED = re.compile(r"<pasted_content\b[^>]*>(.*?)</pasted_content\b[^>]*>", re.S | re.I)
PROMPT_LINE = re.compile(r"^\s*(?:PS [A-Z]:\\[^>\n]*>|[A-Z]:\\[^>\n]*>|\$ )", re.M)
OUTPUT_LINE = re.compile(r"^\s*(?:(?:OK|WARNING|MISSING|PASS|FAIL|ERROR|INFO)(?:\s{2,}|:).*|Traceback \(.*|File \".*\", line \d+.*|---.*---\s*)$")
# Words that only say how well: a fragment made of nothing else belongs to the ask before it.
QUALITY = set("efficient efficiency efficiently properly proper perfect perfectly smooth smoothly seamless seamlessly optimal optimally correct correctly well good great flawless flawlessly".split())
FILLER = QUALITY | set("make sure ensure keep all everything its it's it run running runs work working works done right quality like oiled ship much very super totally percent".split())


def is_prompt(text: str) -> str:
    """The person's own words, or nothing: notifications, reminders and hook text are not requests."""
    if NOT_A_PROMPT.search(text):
        return ""
    return BLOCKS.sub(" ", text).strip()


def _verb(text: str) -> bool:
    bare = LEAD.sub("", USING.sub("", text.strip()))
    m = re.match(r"[a-z]+", bare, re.I)
    return bool(GOAL.match(bare)) or (bool(m) and m.group().lower() in VERBS)


def without_output(text: str) -> str:
    """Pasted terminal output is something to read, not a list of requests. Other pasted text stays."""
    def body(m: re.Match) -> str:
        inner = m.group(1)
        shown = sum(bool(OUTPUT_LINE.match(line)) for line in inner.splitlines())
        return " " if PROMPT_LINE.search(inner) or shown >= 3 else f"\n{inner}\n"

    return "\n".join(line for line in PASTED.sub(body, text).splitlines() if not PROMPT_LINE.match(line) and not OUTPUT_LINE.match(line))


def _vague(words: list[str]) -> bool:
    words = [re.sub(r"(.)\1{2,}", r"\1\1", w).removesuffix("'s") for w in words]  # "runnning" is "running"
    return bool(QUALITY & set(words)) and all(w in FILLER or w in STOP for w in words)


def split_asks(text: str) -> tuple[list[str], list[str]]:
    """(asks, background). Lines, list items and sentences first; a comma or 'and' starts a new ask only when a verb follows it."""
    asks, rest = [], []
    for line in without_output(text).splitlines():
        line = re.sub(r"^\s*(?:[-*\u2022]|\d{1,2}[.)]|#+|>)\s+", "", line).strip()
        for sentence in re.split(r"(?<=[.?!;])\s+", line):
            parts: list[str] = []
            for piece in re.split(r"(\s*,\s*(?:and\s+|then\s+)*|\s+and\s+(?:then\s+)?|\s+then\s+|\s*;\s*)", sentence):
                if len(parts) >= 2 and _verb(piece) and not USING.match(parts[-2] + ", ") and re.search(r"[,;]|and|then", parts[-1]):
                    parts = _file("".join(parts[:-1]), asks, rest)
                parts.append(piece)
            _file("".join(parts), asks, rest)
    return asks, rest


def _file(text: str, asks: list[str], rest: list[str]) -> list[str]:
    text = text.strip(" ,;")
    bare = LEAD.sub("", USING.sub("", text)).strip()
    words = re.findall(r"[a-z']+", bare.lower())
    if asks and _vague(words):
        asks[-1] += f"; {bare.rstrip('.')}"
    elif len(words) >= 2 and (_verb(text) or bare.endswith("?") or re.search(r"\b(?:i want|i need|should|must|needs? to|have to|make sure)\b", text, re.I)):
        if bare not in asks:
            asks.append(bare.rstrip("."))
    elif words:
        rest.append(text)
    return []


def stem(word: str) -> str:
    for end in ("ing", "ies", "es", "s", "ed"):
        if word.endswith(end) and len(word) - len(end) >= 4:
            return word[:-len(end)] + ("y" if end == "ies" else "")
    return word


def terms(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z][a-z0-9]+", text.lower().replace("video game", "game")) if w not in STOP]


def index(root: Path | None = None) -> list[dict]:
    """Built-in tools (title, one-liner, header comment) and actuator actions (name, summary, keywords)."""
    rows = []
    reg = json.loads((TOOLS / "registry.json").read_text(encoding="utf-8"))["tools"]
    for row in reg.values():
        path = TOOLS / row["file"]
        if row.get("status", "active") not in ("active", "ok", "") or not path.is_file():
            continue
        with path.open(encoding="utf-8", errors="replace") as h:
            head = h.read(900)
        missing = "playwright" in head.lower() and not any((d / "node_modules" / "playwright").is_dir() for d in (TOOLS, TOOLS.parent, root or TOOLS))
        rows.append({"where": "tool", "name": row["file"], "what": row["describer"] + (", needs Playwright" if missing else ""), "missing": missing, "strong": f"{path.stem.replace('_', ' ')} {row['title']} {row['describer']}", "weak": head})
    try:
        import toolbox  # tools made from scripts an assistant wrote before

        for t in toolbox.auto_tools():
            rows.append({"where": "tool", "name": t["name"], "what": f"{t['use_when']} (run it: actuator {'tool_run_change' if t['changes'] else 'tool_run'}, name {t['name']})",
                         "strong": t["use_when"], "weak": t["name"].replace("-", " ")})
    except (OSError, ValueError, KeyError):
        pass
    for path in sorted(CARTRIDGES.glob("*.json")) if CARTRIDGES.is_dir() else []:
        try:
            c = json.loads(path.read_text(encoding="utf-8"))
            if c["name"].startswith("macos_") and sys.platform != "darwin":
                continue
            rows.append({"where": "actuator", "name": c["name"], "what": c["summary"], "strong": f"{c['name'].replace('_', ' ')} {' '.join(c['keywords'])}", "weak": c["summary"]})
        except (OSError, ValueError, KeyError):
            continue
    return rows


def match(ask: str, rows: list[dict], limit: int = 3) -> list[dict]:
    """The rows that fit one ask. A hit must be on a telling word in a row's name or one-liner, not on a common one."""
    bags = [(r, set(terms(r["strong"])), set(terms(r["weak"]))) for r in rows]
    seen = Counter(t for _, strong, weak in bags for t in strong | weak)
    wanted: dict[str, float] = {}
    for t in terms(ask):
        wanted[t] = 1.0
        for group in SAME:
            if t in group:
                for other in group - {t}:
                    wanted.setdefault(other, 0.6)
    scored = []
    for row, strong, weak in bags:
        score, telling = 0.0, 0
        for t, weight in wanted.items():
            rare = weight * math.log(1 + len(bags) / (1 + seen[t]))
            if t in strong:
                score += (0.5 if t in TOO_COMMON else 2.0) * rare
                telling += t not in TOO_COMMON and t not in ANY_VERB and weight == 1.0
            elif t in weak:
                score += 0.4 * rare
        if row["where"] == "actuator" and set(terms(row["name"])) <= {t for t, weight in wanted.items() if weight == 1.0}:
            score, telling = score + 6.0, 2  # the ask says the action's whole name, as in "list the files"
        score *= 0.6 if row.get("missing") else 1.0  # one that can run now goes first
        # In a long sentence one shared word was usually a coincidence; a short ask names its subject.
        if (telling >= (2 if len(terms(ask)) > 7 else 1) and score >= 3.5) or score >= CLEAR:
            scored.append((score, row))
    scored.sort(key=lambda s: -s[0])
    return [{**row, "score": round(score, 1)} for score, row in scored if score >= scored[0][0] * 0.45][:limit]


def shelf(ask: str, root: Path) -> list[dict]:
    """Approved shelf entries, a saved answer, and earlier internet finds (unreviewed) for one ask."""
    out, core = [], [w for w in outgoing.keep(ask, None, 12) if w not in outgoing.WEAK]
    try:
        # A shelf entry has to share two telling words with the ask: one shared word was usually a coincidence.
        words = [t for t in terms(ask) if t not in TOO_COMMON and len(t) > 3]
        for e in answer_cache.find_tools(root, " ".join(words), min_words=2)[:2] if len(words) >= 2 else []:
            out.append({"where": "shelf", "name": e["name"], "what": e.get("summary", "")[:80]})
        saved, _ = answer_cache.find(answer_cache.store_dir(root, None), ask)
        if saved:
            out.append({"where": "answer", "name": "saved answer", "what": saved["question"][:80]})
    except Exception:  # no shelf in this project
        pass
    for row in catalogue.search(core[:4], 2, root) if len(core) >= 2 else []:
        out.append({"where": "found", "name": row["title"], "what": f"{row['status']}, licence {row['licence']}, {row['url']}"})
    return out


CLEAR = 12.0
OWNER = re.compile(r"^(?:install|buy|purchase|pay|publish|deploy|push|send|email|submit|post|delete|download|upload)\b", re.I)
WEB = re.compile(r"\b(?:online|internet|on the web|github|websites?)\b", re.I)
HAND_OFF = re.compile(r"\b(?:delegate|hand (?:off|out|over)|both (?:pcs|computers)|across (?:the |both )?(?:pcs|computers|models))\b", re.I)
LOCAL = re.compile(r"^(?:compare|make notes|take notes|note|write up|write|summari[sz]e|draft|describe|classify|critique|rate|score|translate|rewrite|shorten|suggest|explain|report)\b", re.I)
# Checking work is judgement or a script's job, never a small model's draft. "mak\w su\w e" also takes the typos of "make sure".
CHECKING = re.compile(r"^(?:do (?:a|an|another|the) (?:[\w-]+ ){0,2}(?:audit|review|check)|audit|review|check|verify|inspect|investigate|ensure|mak\w{0,2} su\w{0,2}e)\b", re.I)
CODE = re.compile(r"^(?:build|implement|create|develop|add|fix|refactor|debug|convert|automate|animate|integrate|update|change|make)\b", re.I)


OWN_WORK = re.compile(r"^(?:fix|debug|explain|tell|answer|rename|update|change|read|open|move|review|give|say|set|remove|continue)\b", re.I)  # about this project's own files: nothing online does it


def handler(ask: str, hits: list[dict], extra: list[dict]) -> tuple[str, str]:
    """(kind, words). Every ask gets one: a tool, a model tier, or the owner."""
    if OWNER.search(ask):
        return "owner", "needs the owner's yes"
    if HAND_OFF.search(ask):
        return "tool", "TOOL orchestrate: local models on both PCs first (action 'local' with requests), then the others"
    if WEB.search(ask) and re.match(r"(?:find|search|look|research|get|gather|collect|locate|explore)", ask, re.I):
        return "search", "TOOL researcher.py: internet search, runs by itself"
    if (LOCAL.search(ask) or (GOAL.match(ask) and CHECKING.match(ask))) and not any(h["score"] >= CLEAR for h in hits):
        hits = []  # writing, comparing and a whole audit are model work unless a tool plainly does it
    tools = hits + [e for e in extra if e["where"] == "shelf"]
    if tools:
        return "tool", "TOOL " + ", ".join(f"{h['name']} ({'actuator action' if h['where'] == 'actuator' else h['what'].rstrip('.')[:44]})" for h in tools[:2])
    if any(e["where"] == "answer" for e in extra):
        return "tool", "SAVED ANSWER: call toolkit_find"
    if CHECKING.search(ask):
        return "chat", "this chat or a script checks it (no local model)"
    if LOCAL.search(ask):
        return "local", "local models, both PCs (orchestrate 'local'); this chat checks"
    if CODE.search(ask):
        return "code", "local coder drafts (orchestrate 'local', 'coder: ...'); this chat decides and checks"
    return "chat", "this chat (no tool or local model fits)"


def study(prompt: str, root: Path) -> dict | None:
    """All of it for one prompt: its asks, what we have for each, the handler, and what still needs an internet search."""
    text = is_prompt(prompt)
    if not text or text[0] in "/#!":
        return None
    asks, background = split_asks(text)
    if not asks:
        return None
    rows, names, out = index(root), outgoing.own_names(root), []
    for ask in asks[:40]:
        hits, extra = match(ask, rows), shelf(ask, root)
        kind, who = handler(ask, hits, extra)
        ways = outgoing.variants(ask, text, names)
        need = bool(ways) and kind in ("search", "local", "code", "chat") and (kind == "search" or " " in ways[0]["query"]) and not (kind in ("code", "chat") and OWN_WORK.match(ask))
        out.append({"ask": ask, "tools": hits, "have": extra, "kind": kind, "who": who, "ways": ways, "search": need})
    return {"asks": out, "background": background + asks[40:], "text": text}


SECRET = re.compile(r"(?i)\b(sk-[\w-]{16,}|gh[pousr]_\w{20,}|AIza[\w-]{30,}|AKIA[0-9A-Z]{16}|eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}|(?<=password)\s*(?:is|[:=])\s*\S+|(?<=token)\s*[:=]\s*\S+)")


def keep_words(prompt: str, cwd: str | None, session: str = "") -> None:
    """Save the person's message word for word, so a new chat has their exact wording. Obvious keys are masked."""
    import time

    import lookup_hook
    root = lookup_hook.project_root(cwd)
    if lookup_hook.settings(root).get("keep_words") is False:
        return
    prompt = re.sub(r"(?s)<(system-reminder|task-notification)\b[^>]*>.*?</\1>", "", prompt)  # not the person's words; code they paste stays
    folder = root / ".toolkit" / "said"  # .toolkit is neither synced nor committed
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9]", "", session)[:8] or "chat"
    old = next(folder.glob(f"*-{name}.md"), None)
    path = old or folder / f"{time.strftime('%Y-%m-%d')}-{name}.md"
    with path.open("a", encoding="utf-8") as h:
        h.write(f"## {time.strftime('%m-%d %H:%M')}\n{SECRET.sub('[hidden]', prompt.strip())}\n\n")


def hook_note(prompt: str, cwd: str | None, session: str = "") -> str:
    """The short text a prompt hook puts in front of the AI, at most 14 lines. Starts the background search and the context file."""
    import context_file
    import lookup_hook
    root = lookup_hook.project_root(cwd)
    result = study(prompt, root) if lookup_hook.settings(root).get("tool_first") is not False else None
    if not result:
        return ""
    if len(result["text"].split()) < 15 and not context_file.last_job(session, None) and all(a["kind"] in ("code", "chat", "local") and not a["have"] for a in result["asks"]):
        return ""  # a short follow-up with nothing to point at: the note would only add reading
    path = job = None
    problem = ""
    try:
        path = context_file.save(root, result) if context_file.is_big(result) else None
        job = context_file.start(root, result, path, session)
    except Exception as exc:  # the asks and tools are still worth showing
        problem = f"Context file or search did not start ({type(exc).__name__}); say so."
    asks, lines = result["asks"], []
    for i, a in enumerate(asks[:8], 1):
        found = [e["name"] for e in a["have"] if e["where"] == "found"][:1]
        lines.append(f"{i}. {a['ask'][:70]} -> {a['who']}" + (f"; found earlier, unreviewed: {found[0]}" if found else ""))
    if len(asks) > 8:
        lines.append(f"(+{len(asks) - 8} more asks, with handlers, in the context file)")
    searching = [str(i) for i, a in enumerate(asks, 1) if a["search"]]
    if job:
        lines.append(f"No tool here covers {', '.join(searching)}: an internet search (generic keywords only) runs in the background; results go to " + ("the context file" if path else "toolkit_find") + ".")
    elif searching:
        lines.append(f"NOT searched online: {', '.join(searching)} (today's limit, or it did not start).")
    if path:
        lines.append(f"Context file, the reference for this job; update its Progress lines: {path}")
    earlier = context_file.last_job(session, job)
    if any(line for line in (problem, earlier)):
        lines.append(" ".join(x for x in (problem, earlier) if x))
    return "\n".join([f"[TOOL FIRST] {len(asks)} ask(s). Use the named handler; no model redoes what a tool does, it checks the result. Tools are in {TOOLS}. "
                      "Found online is not installed: installing or running it needs the person's yes.", *lines])


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[args.index("--root") + 1]).resolve() if "--root" in args else Path(".").resolve()
    if "--root" in args:
        del args[args.index("--root"):args.index("--root") + 2]
    if args[:1] == ["tools"]:
        ask = " ".join(args[1:])
        rows = match(ask, index(root), 5) + shelf(ask, root)
        for r in rows:
            print(f"- [{r['where']}] {r['name']}: {r['what']}")
        print(f"Status: {'pass' if rows else 'miss'}: {len(rows)} found")
        return 0
    result = study(" ".join(args), root)
    for i, a in enumerate(result["asks"] if result else [], 1):
        print(f"{i}. {a['ask']}\n   -> {a['who']}" + ("\n   -> internet search needed: " + ", ".join(w["query"] for w in a["ways"]) if a["search"] else ""))
    print("Status: pass" if result else "Status: miss: no ask in that text")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
