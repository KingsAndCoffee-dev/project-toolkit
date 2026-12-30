"""Research that does not stop at a thin result.

A round searches the topic from several angles. Under THIN finds, it asks Codex and Antigravity for better
search words and sources (each job waits for the person's approval) and queues the next round behind them.
Model-suggested links are kept apart as unchecked leads and never counted as finds.
"""
import json
import re
import sys
from pathlib import Path

from . import autoapprove
from .store import content_hash

TARGET = 25
THIN = 8  # only under this do paid models get asked: every ask is a job the person has to approve
ROUNDS = 3
ANGLES = 4  # searches per round: few at a time
MODELS = ("llm.codex", "llm.antigravity")
MODIFIERS = ("library", "component", "design", "tutorial", "guide")
FILLER = set("a an the and or but of to for with in on at by from is are be it this that these those we you our your how why what when make use using need want "
             "please just also some any all more new get can should would will".split())
FIND_RE = re.compile(r"^- \[(.+?)\] (.*)\n {4}(https://\S+)", re.M)
LEAD_QUERY_RE = re.compile(r"^\W*QUERY:\s*(.+?)\W*$", re.M | re.I)
LEAD_LINK_RE = re.compile(r"^\W*SOURCE:\s*<?(https://[^\s>)\]]+)", re.M | re.I)


def installed() -> tuple:
    """The models that can answer on this computer: the laptop has no Codex, so asking it there only fails."""
    from . import caps

    return tuple(cap for cap, find in zip(MODELS, (caps.find_codex, caps.find_agy)) if find())


def angles(topic: str, leads: list, tried: list) -> list:
    """The queries for one round: what the models suggested first, then the topic cut several ways."""
    # the key phrases between the filler words are searched first, each on its own, then dug into
    runs, run = [], []
    for word in [*re.findall(r"[a-z0-9+#-]+|[.,;:!?]", topic.lower()), "."]:
        if len(word) > 1 and word not in FILLER:
            run.append(word)
        elif run:
            runs.append(run)
            run = []
    # whole phrases first, then one of them with a modifier, and only then cut into pairs
    phrases = list(dict.fromkeys(" ".join(r[:5]) for r in sorted(runs, key=len, reverse=True)))
    pairs = [" ".join(r[i:i + 2]) for r in runs for i in range(len(r) - 1)]
    made = list(leads) + phrases + [f"{p} {m}" for m in MODIFIERS for p in phrases] + pairs
    out = []
    for query in made:
        query = " ".join(query.lower().split()[:5])
        if query and query not in tried and query not in out:
            out.append(query)
    return out[:ANGLES]


def _state_path(root: Path, topic: str) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:60] or "topic"
    return Path(root) / ".toolkit" / "research" / f"{slug}.json"


def _search(root: Path, query: str) -> str:
    from . import caps

    done = caps._exec([sys.executable, str(Path(root) / "project-toolkit" / "tools" / "researcher.py"),
                       "--root", str(root), "search", "--file", "--", *query.split()], str(root), timeout=180)
    return done.stdout


def _study(root: Path, topic: str) -> str:
    """Read articles about the topic, and search for open-source versions of what they name."""
    from . import caps

    done = caps._exec([sys.executable, str(Path(root) / "project-toolkit" / "tools" / "researcher.py"),
                       "--root", str(root), "study", "--", *topic.split()], str(root), timeout=900)
    return done.stdout


def _ask(topic: str, have: int, tried: list) -> str:
    return (f"Research help. Topic: {topic}\nOur GitHub, Hacker News and arXiv keyword searches found only {have} "
            f"useful sources and we want {TARGET}. Queries already tried: {'; '.join(tried)}.\n"
            f"Reply with 10 lines 'QUERY: two to four plain keywords' covering different angles of the topic, "
            f"then up to {TARGET} lines 'SOURCE: https://...' for free, openly licensed projects, docs or papers "
            "you are confident exist, then a few lines on what is still unknown. Buy nothing, install nothing.")


def research(topic: str, root: Path, round_no: int = 1, lead_ids: list = (), store=None, search=None, study=None) -> dict:
    """One round. Returns the same shape as any capability: ok, output, error, usage."""
    if store is None:
        from . import controller

        store = controller.open_store()
    study = study or (_study if search is None else lambda _root, _topic: "")
    search = search or _search
    path = _state_path(root, topic)
    state = {"found": {}, "tried": [], "links": []}
    if round_no > 1 and path.is_file():
        state = json.loads(path.read_text(encoding="utf-8"))

    queries = []
    for jid in lead_ids:
        job = store.get(int(jid)) or {}
        if job.get("state") != "done":
            continue
        text = job.get("output") or ""
        queries += LEAD_QUERY_RE.findall(text)
        state["links"] = list(dict.fromkeys(state["links"] + LEAD_LINK_RE.findall(text)))

    failed, answered = [], 0
    if round_no == 1:
        out = study(root, topic)
        for source, title, url in FIND_RE.findall(out):
            state["found"][url] = f"[{source}] {title}"
        queries += re.findall(r"^LEARNED: (.+)$", out, re.M)
        answered += out.startswith("Status: pass")

    for query in angles(topic, queries, state["tried"]):
        if len(state["found"]) >= TARGET:
            break
        out = search(root, query)
        state["tried"].append(query)
        for source, title, url in FIND_RE.findall(out):
            state["found"][url] = f"[{source}] {title}"
        first = out.strip().splitlines()[0] if out.strip() else "no answer"
        answered += not first.startswith(("Status: fail", "no answer"))
        if first.startswith(("Status: fail", "Status: partial", "no answer")):
            failed.append(f"{query}: {first}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=1), encoding="utf-8")
    have = len(state["found"])
    lines = [f"Status: {'pass' if have >= TARGET else 'partial'}: {have} of {TARGET} sources after round {round_no}"]
    models = installed() if have < THIN and round_no < ROUNDS else ()
    if models:
        meta = {"route": f"thin research on: {topic[:80]}"}
        ids = []
        for cap in models:
            args = {"prompt": _ask(topic, have, state["tried"])}
            ids.append(store.submit(cap, args, meta={"auto": "research", **meta}))
            # what the loop itself wrote, so the person's auto switch may say yes to exactly this and nothing else
            autoapprove.vouch(content_hash({"id": ids[-1], "cap": cap, "meta": {}}, args))
        store.submit("research.follow", {"query": topic, "round": str(round_no + 1), "leads": ",".join(map(str, ids))},
                     needs=ids, meta={"any": True, **meta})
        asked = " and ".join(cap.split(".")[1].title() for cap in models)
        lines.append(f"Too thin: {asked} (jobs {', '.join(map(str, ids))}) wait for your approval; "
                     f"round {round_no + 1} then searches with what comes back.")
    lines += [f"- {title}\n    {url}" for url, title in state["found"].items()]
    if state["links"]:
        lines.append("Suggested by a model, NOT checked:")
        lines += [f"- {url}" for url in state["links"][:TARGET]]
    if failed:
        lines.append("Searches that did not fully answer: " + "; ".join(failed[:5]))
    # A round whose every search failed is never called done.
    ok = bool(state["found"] or state["links"] or answered)
    return {"ok": ok, "output": "\n".join(lines)[-20000:], "error": "" if ok else "; ".join(failed[:5]), "usage": {}}
