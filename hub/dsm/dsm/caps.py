"""Registered capabilities: the only things a worker will do. No free shell text is ever accepted.

effect: read (retry freely), staging (writes only inside the workspace's own logs), external (needs a person).
"""
from __future__ import annotations

import ast
import base64
import glob
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List

from . import codexmodel, local, orca, procs

BRIDGE = "http://127.0.0.1:9931/v1/chat/completions"
OLLAMA = "http://127.0.0.1:11500/api/chat"  # the private server the local bridge already runs
CODER, BIG_CODER = "qwen3:8b", "qwen3-coder:30b"
VISION = "qwen2.5vl:7b"
SMALL = "qwen3.5:4b"  # what every computer has; stands in for a coder that is not installed
IMAGE_TYPES = (".png", ".jpg", ".jpeg")
BIG_RE = re.compile(r"^big\s*:\s*", re.I)
TESTS_RE = re.compile(r"^---[ \t]*tests[ \t]*---[ \t\r]*$", re.M | re.I)
DRAFT_TIMEOUT = 20


def _spec(effect: str, slot: str, workers: List[str], args: Dict[str, str], purpose: str,
          approval: bool = False, cache: bool = False, source: str = "dsm", once: bool = False) -> Dict[str, Any]:
    return {"version": "1", "effect": effect, "slot": slot, "workers": workers, "args": args, "purpose": purpose,
            "approval": approval, "cache": cache, "source": source, "once": once}


CAPS: Dict[str, Dict[str, Any]] = {
    "sys.info": _spec("read", "cpu", ["main-pc", "msi"], {}, "CPU threads and free disk space"),
    "file.list": _spec("read", "cpu", ["main-pc"], {"path": "path"}, "List a workspace folder", source="icm-actuator"),
    "file.read": _spec("read", "cpu", ["main-pc"], {"path": "path"}, "Read a workspace file", source="icm-actuator"),
    "git.status": _spec("read", "cpu", ["main-pc"], {"path": "path"}, "Git status of a workspace folder"),
    "gate.fast": _spec("staging", "cpu", ["main-pc", "msi"], {"path": "path"}, "Run a project's quick checks",
                       source="project-toolkit"),
    # Automatic since 2026-12-23 (TOOL-FIRST.md): it only reads, and only allowlisted generic words leave the PC.
    "research.search": _spec("read", "research", ["main-pc"], {"query": "str"},
                             "Sends a few generic keywords to GitHub, Hacker News and arXiv; files finds for your review",
                             source="project-toolkit"),
    "research.follow": _spec("read", "research", ["main-pc"], {"query": "str", "round": "str", "leads": "str"},
                             "Next research round, using what Codex and Antigravity suggested", source="project-toolkit"),
    "library.list": _spec("read", "cpu", ["main-pc"], {}, "What is on the toolkit shelf and awaiting review",
                          source="project-toolkit"),
    "llm.local": _spec("read", "gpu", ["msi", "main-pc"], {"prompt": "str"}, "qwen3.5:4b on this computer",
                       cache=True, source="local-ai"),
    "llm.coder": _spec("read", "gpu", ["main-pc"], {"prompt": "str"}, "Code drafts, free, on this computer",
                       cache=True, source="ollama"),
    "llm.vision": _spec("read", "gpu", ["main-pc"], {"path": "path", "question": "str"},
                        "Looks at a screenshot, free, on this computer", source="ollama"),
    "llm.draft": _spec("staging", "gpu", ["main-pc"], {"prompt": "str"},
                       "Drafts code with free local models until your tests pass; runs model-written code on this PC",
                       approval=True, source="ollama", once=True),
    "llm.claude": _spec("read", "paid", ["main-pc"], {"prompt": "str"}, "Claude Code, no tools",
                        approval=True, cache=True, source="anthropic"),
    "llm.codex": _spec("read", "paid", ["main-pc"], {"prompt": "str"}, "Codex, read-only sandbox",
                       approval=True, cache=True, source="openai"),
    "llm.antigravity": _spec("read", "paid", ["main-pc"], {"prompt": "str"}, "Antigravity (Gemini), planning mode",
                             approval=True, cache=True, source="google"),
    "orca.agent": _spec("external", "paid", ["main-pc"], {"path": "path", "agent": "str", "prompt": "str"},
                        "Starts an agent on your project inside Orca, in a separate worktree", approval=True, source="orca", once=True),
    "team.edit": _spec("external", "paid", ["main-pc"], {"path": "path", "program": "str", "files": "str", "job": "str"},
                       "Codex or Antigravity edits the named files in one project, with no network", approval=True,
                       source="team", once=True),
}


def _newest(pattern: str) -> str:
    found = glob.glob(os.path.expandvars(pattern))
    return max(found, key=os.path.getmtime) if found else ""


def find_claude() -> str:
    return os.environ.get("DSM_CLAUDE") or _newest(r"%APPDATA%\Claude\claude-code\*\*\claude.exe")


def find_codex() -> str:
    return os.environ.get("DSM_CODEX") or _newest(r"%LOCALAPPDATA%\OpenAI\Codex\bin\*\codex.exe")


def inside(root: Path, raw: str) -> Path:
    """Resolve a path and refuse anything outside the workspace or secret-looking."""
    from icm_actuator.safety import is_secret_path

    target = (root / raw).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError(f"outside the workspace: {raw}")
    if is_secret_path(str(target)) or target.name.startswith(".env"):
        raise ValueError(f"secret files are off limits: {raw}")
    return target


def find_agy() -> str:
    return os.environ.get("DSM_AGY") or _newest(r"%LOCALAPPDATA%\agy\bin\agy.exe")


PAID_KEY_PREFIXES = ("CLAUDE", "ANTHROPIC", "OPENAI", "AZURE_OPENAI", "CODEX_API", "GEMINI", "GOOGLE_API",
                     "GOOGLE_GENAI", "GOOGLE_APPLICATION", "OPENROUTER", "XAI_")


def plan_env(extra: Dict[str, str] | None = None) -> Dict[str, str]:
    """This computer's settings minus every key that bills per use."""
    free = {name.strip().upper() for name in os.environ.get("DSM_FREE_KEYS", "").split(",")}
    env = {k: v for k, v in os.environ.items() if k.upper() in free or not k.upper().startswith(PAID_KEY_PREFIXES)}
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(extra or {})
    return env


def _exec(cmd: List[str], cwd: str, stdin: str = "", timeout: int = 600,
          env_extra: Dict[str, str] | None = None) -> subprocess.CompletedProcess:
    # No helper may ever bill per use: without keys, Codex and Antigravity can only use the signed-in plan.
    # A key the person knows is free (no billing on it) goes through when named in DSM_FREE_KEYS, comma separated.
    env = plan_env(env_extra)
    return procs.run(cmd, cwd=cwd, input=stdin, capture_output=True, text=True, encoding="utf-8",
                     errors="replace", timeout=timeout, env=env,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _done(ok: bool, output: str = "", error: str = "", usage: Dict[str, Any] | None = None) -> Dict[str, Any]:
    return {"ok": ok, "output": output, "error": error, "usage": usage or {}}


def _sys_info(args, root) -> Dict[str, Any]:
    disk = shutil.disk_usage(root if root.exists() else Path.home())
    return _done(True, json.dumps({"host": platform.node(), "threads": os.cpu_count(),
                                   "free_gb": round(disk.free / 1e9, 1), "python": platform.python_version()}))


def _file_list(args, root) -> Dict[str, Any]:
    target = inside(root, args["path"])
    names = sorted(p.name + ("/" if p.is_dir() else "") for p in target.iterdir())
    return _done(True, "\n".join(names[:500]))


def _file_read(args, root) -> Dict[str, Any]:
    from icm_actuator.safety import redact_secrets

    return _done(True, redact_secrets(inside(root, args["path"]).read_text(encoding="utf-8", errors="replace")[:60000]))


def _git_status(args, root) -> Dict[str, Any]:
    done = _exec(["git", "status", "--short", "--branch"], str(inside(root, args["path"])), timeout=60)
    return _done(done.returncode == 0, done.stdout, done.stderr)


def _gate_fast(args, root) -> Dict[str, Any]:
    done = _exec([sys.executable, str(root / "project-toolkit" / "tools" / "gate.py"), "--fast"],
                 str(inside(root, args["path"])))
    return _done(done.returncode == 0, done.stdout[-4000:], done.stderr[-2000:])


def _toolkit(root: Path, tool: str, *args: str) -> Dict[str, Any]:
    done = _exec([sys.executable, str(root / "project-toolkit" / "tools" / tool), "--root", str(root), *args],
                 str(root), timeout=180)
    return _done(done.returncode == 0, done.stdout[-20000:], done.stderr[-2000:] or done.stdout[-500:] if done.returncode else "")


def _research(args, root) -> Dict[str, Any]:
    # The toolkit keeps only generic keywords, refuses private-looking ones, and never approves anything.
    # Under deep.THIN finds, deep.py asks Codex and Antigravity (after approval) and searches again.
    from . import deep

    return deep.research(args["query"], root)


def _research_follow(args, root) -> Dict[str, Any]:
    from . import deep

    return deep.research(args["query"], root, int(args["round"]), args["leads"].split(","))


def _library_list(args, root) -> Dict[str, Any]:
    return _toolkit(root, "library.py", "list")


def _llm_local(args, root) -> Dict[str, Any]:
    body = json.dumps({"messages": [{"role": "user", "content": args["prompt"]}], "max_tokens": 800}).encode()
    request = urllib.request.Request(BRIDGE, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=240) as response:
        data = json.load(response)
    return _done(True, data["choices"][0]["message"]["content"], usage={"local": data.get("usage", {})})


# Without this a fresh model knows nothing and tells the person their setup is not connected.
ABOUT = ("You are answering one request typed into the person's own DSM Orchestrator dashboard. Facts about it: it runs on "
         "their PC 'MAIN-PC' and also uses their MSI laptop. It sends simple file and system checks to plain code, "
         "summaries to a free local model, code questions to Codex, other mid-level work to Antigravity (Claude if that is not installed); paid ones wait for their "
         "approval. ICM Actuator and Project Toolkit are part of it. New Claude Code chats hand suitable sub-tasks to it "
         "automatically; the chat itself is still answered by Claude. In this request you have no tools and no memory of earlier "
         "requests, so do not claim to have checked anything. Answer plainly and briefly.")


def _llm_antigravity(args, root) -> Dict[str, Any]:
    exe = find_agy()
    if not exe:
        return _done(False, error="Antigravity was not found on this computer")
    prompt = f"{ABOUT}\n\nRequest:\n{args['prompt']}"
    if len(prompt) > 24000:  # it goes on the command line, which Windows limits
        return _done(False, error="Too long for Antigravity: send a shorter request")
    with tempfile.TemporaryDirectory() as empty:
        done = _exec([exe, "--no-server", "--mode", "plan", "--sandbox", "--disable-slash-commands", "--print-timeout", "9m",
                      "--output-format", "json", "-p", prompt], empty)
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        answer = {}
    text = str(answer.get("response") or "").strip()
    ok = done.returncode == 0 and answer.get("status") == "SUCCESS" and bool(text)
    return _done(ok, text, "" if ok else (done.stderr or done.stdout or "no answer")[-1000:],
                 {"tokens": answer.get("usage", {})})


def _home() -> Path:
    return Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator")


def _ollama(model: str, prompt: str, images: List[str] | None = None) -> str:
    ask = {"model": model, "stream": False, "options": local.options(_home()),
           "keep_alive": local.prefs(_home())["keep_alive"]}
    if model in (CODER, SMALL):  # left thinking, it runs out of room before writing any code
        ask["think"], prompt = False, prompt + " /no_think"
    ask["messages"] = [{"role": "user", "content": prompt}]
    if images:
        ask["messages"][0]["images"] = images
    data = procs.post_json(OLLAMA, json.dumps(ask).encode(), 600)
    return data.get("message", {}).get("content", "")


def _llm_coder(args, root) -> Dict[str, Any]:
    prompt, model = args["prompt"], CODER
    if BIG_RE.match(prompt):
        prompt, model = BIG_RE.sub("", prompt, count=1), BIG_CODER
    try:
        text = _ollama(model, prompt)
    except urllib.error.HTTPError as err:
        if err.code != 404:  # 404 = that model is not installed on this computer
            raise
        model = SMALL
        text = _ollama(model, prompt)
    return _done(bool(text), text, "" if text else "no answer from Ollama", {"model": model})


def _llm_vision(args, root) -> Dict[str, Any]:
    path = inside(root, args["path"])
    if path.stat().st_size > 20_000_000:
        return _done(False, error="the image is over 20 MB")
    data = path.read_bytes()
    if not data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        return _done(False, error=f"not a PNG or JPG image: {args['path']}")
    text = _ollama(VISION, args["question"], [base64.b64encode(data).decode()])
    return _done(bool(text), text, "" if text else "no answer from Ollama", {"model": VISION})


# The checked-drafts loop runs model-written code. This guard catches the obvious ways out; it is not a sandbox.
ALLOWED_IMPORTS = frozenset(
    "__future__ base64 bisect cmath collections collections.abc copy dataclasses datetime decimal difflib enum "
    "fractions functools hashlib heapq itertools json math random re statistics string textwrap time typing "
    "unicodedata unittest".split())
BANNED_NAMES = frozenset("open exec eval compile getattr setattr delattr vars globals locals input breakpoint help "
                         "memoryview".split())
BANNED_ATTRS = frozenset(  # modules and string-to-object helpers that allowed modules happen to expose
    "os sys builtins subprocess importlib io mock modules inspect ctypes loader Formatter attrgetter methodcaller "
    "get_type_hints ForwardRef TestLoader defaultTestLoader loadTestsFromName loadTestsFromNames discover".split())
FRAME_PREFIXES = ("f_", "gi_", "cr_", "ag_", "tb_", "co_")


def guard(code: str) -> str:
    """Why this code may not be run, or "" if nothing was found."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError) as exc:
        return f"not valid Python: {exc}"
    dunder = lambda name: name.startswith("__") and name.endswith("__")
    for node in ast.walk(tree):
        imported, attrs = [], []
        if isinstance(node, ast.Import):
            imported = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            imported = ["." if node.level else str(node.module)]
            attrs = [(alias.name, None) for alias in node.names]
        elif isinstance(node, ast.Name):
            if node.id in BANNED_NAMES or (dunder(node.id) and node.id != "__name__"):
                return f"not allowed: {node.id}"
        elif isinstance(node, ast.Attribute):
            attrs = [(node.attr, node.value)]
        elif isinstance(node, ast.MatchClass):
            attrs = [(name, None) for name in node.kwd_attrs]
        for name in imported:
            if name not in ALLOWED_IMPORTS:
                return f"import not allowed: {name}"
        for name, owner in attrs:
            own = isinstance(owner, ast.Name) and owner.id in ("self", "cls")
            parent = isinstance(owner, ast.Call) and getattr(owner.func, "id", "") == "super"
            if name in BANNED_ATTRS or name.startswith(FRAME_PREFIXES):
                return f"not allowed: {name}"
            if dunder(name):
                if name != "__name__" and not (parent and name == "__init__"):
                    return f"dunder access not allowed: {name}"
            elif name.startswith("_") and not own:
                return f"private access not allowed: {name}"
    return ""


HARNESS = """import sys, types, unittest
unittest.main = lambda *a, **k: None
module = sys.modules["__main__"] = types.ModuleType("__main__")
space = module.__dict__
exec(compile(open("draft.py", encoding="utf-8").read(), "draft.py", "exec"), space)
for name, value in list(space.items()):
    if name.startswith("test_") and callable(value):
        value()
cases = [v for v in list(space.values())
         if isinstance(v, type) and issubclass(v, unittest.TestCase) and v is not unittest.TestCase]
suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in cases)
if suite.countTestCases() and not unittest.TextTestRunner().run(suite).wasSuccessful():
    sys.exit(1)
print(MARK)
"""


def _run_code(code: str, tests: str) -> str:
    """Run a draft against its tests in a throwaway folder. Returns "" on a pass, otherwise what went wrong."""
    mark = "PASSED-" + secrets.token_hex(8)  # leaving early must not look like a pass
    env = {k: v for k, v in os.environ.items() if k.upper() == "SYSTEMROOT"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        Path(folder, "draft.py").write_text(f"{code}\n\n{tests}\n", encoding="utf-8")
        Path(folder, "harness.py").write_text(HARNESS.replace("MARK", repr(mark)), encoding="utf-8")
        log = Path(folder, "output.txt")
        with log.open("wb") as out:
            try:
                done = procs.run([sys.executable, "-I", "-X", "utf8", "harness.py"], cwd=folder, env=env,
                                      stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                      timeout=DRAFT_TIMEOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired:
                return f"timed out after {DRAFT_TIMEOUT} seconds"
        with log.open("rb") as out:
            out.seek(max(0, log.stat().st_size - 1500))
            tail = out.read().decode("utf-8", "replace").strip()
    if done.returncode == 0 and mark in tail:
        return ""
    return tail or f"stopped with exit code {done.returncode} before the tests finished"


def _code_of(reply: str) -> str:
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.S)
    blocks = re.findall(r"```[\w+-]*[ \t]*\r?\n(.*?)```", reply, re.S)
    return (blocks[-1] if blocks else reply).strip()


def _split_draft(prompt: str) -> List[str]:
    return [part.strip("\r\n") for part in TESTS_RE.split(prompt, maxsplit=1)]


def _llm_draft(args, root) -> Dict[str, Any]:
    wanted, tests = _split_draft(args["prompt"])
    problem = guard(tests)
    if problem:
        return _done(False, error=f"The tests were not run: {problem}")
    ask = (f"Write Python code for this request:\n{wanted.strip()}\n\nIt must pass these tests, which are added after "
           f"your code in the same file:\n```python\n{tests}\n```\n\nReply with one Python code block holding only "
           f"your code, not the tests. Standard library only; you may import only: "
           f"{', '.join(sorted(ALLOWED_IMPORTS))}. No files, network, processes, exec or eval.")
    code, failure, lines, attempts = "", "", [], []
    for model in (CODER, CODER, BIG_CODER, BIG_CODER):
        prompt = ask
        if failure:
            prompt += f"\n\nYour previous code:\n```python\n{code[:6000]}\n```\nIt failed:\n{failure}\nFix it."
        procs.check()  # Stop ends the whole loop, not just the attempt it lands in
        started = time.time()
        try:
            code = _code_of(_ollama(model, prompt))
            problem = guard(code) if code else "no code in the answer"
            failure = f"not run: {problem}" if problem else _run_code(code, tests)
        except Exception as exc:  # a model that is missing or busy must not stop the next one
            failure = f"{type(exc).__name__}: {exc}"
        attempts.append({"model": model, "passed": not failure, "seconds": round(time.time() - started, 1)})
        why = failure.strip().splitlines()[-1][:150] if failure else ""
        lines.append(f"attempt {len(attempts)} {model}: " + (f"failed: {why}" if failure else "passed"))
        if not failure:
            break
    head = f"All {len(attempts)} attempts failed." if failure else f"Passed: {model}, try {len(attempts)}"
    last = f"\n\nLast error:\n{failure[-800:]}" if failure else ""
    shown = f"\n\n```python\n{code}\n```" if code else ""
    report = "\n".join([head, *lines]) + last + shown
    return _done(not failure, report, report if failure else "", {"attempts": attempts})


def _llm_claude(args, root) -> Dict[str, Any]:
    exe = find_claude()
    if not exe:
        return _done(False, error="Claude Code was not found on this computer")
    with tempfile.TemporaryDirectory() as empty:
        done = _exec([exe, "-p", "--output-format", "json", "--tools", "", "--no-session-persistence",
                      "--strict-mcp-config", "--append-system-prompt", ABOUT],
                     empty, stdin=args["prompt"])
    try:
        data = json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return _done(False, error=(done.stderr or done.stdout)[-1000:])
    usage = {"tokens": data.get("usage", {}), "reported_cost_usd": data.get("total_cost_usd")}
    ok = done.returncode == 0 and not data.get("is_error")
    return _done(ok, str(data.get("result", "")), "" if ok else str(data.get("result", "")), usage)


def _llm_codex(args, root) -> Dict[str, Any]:
    exe = find_codex()
    if not exe:
        return _done(False, error="Codex was not found on this computer")
    signed = _exec([exe, "login", "status"], str(Path.home()), timeout=60)
    if "ChatGPT" not in f"{signed.stdout}{signed.stderr}":
        return _done(False, error="Codex is not signed in with the ChatGPT plan, so it was not run (no paid API use)")
    model = codexmodel.pick(Path.home())  # the person's configured model may not be one their sign-in allows
    with tempfile.TemporaryDirectory() as empty:
        done = _exec([exe, "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--json",
                      *(["-m", model] if model else []), "-"],
                     empty, stdin=f"{ABOUT}\n\nRequest:\n{args['prompt']}")
    text, usage = "", {}
    for line in done.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("item", {}).get("type") == "agent_message":
            text = event["item"].get("text", "")
        if event.get("type") == "turn.completed":
            usage = {"tokens": event.get("usage", {})}
    ok = done.returncode == 0 and bool(text)
    return _done(ok, text, "" if ok else (done.stderr or done.stdout)[-1000:], usage)


def _orca_agent(args, root) -> Dict[str, Any]:
    return _done(True, orca.send(args, root))


def _team_edit(args, root) -> Dict[str, Any]:
    from . import helpers, lead, spend  # here: the lead engine itself is built on this module

    folder = inside(root, args["path"])
    if not folder.is_dir() or folder == root.resolve():
        return _done(False, error="name one project folder inside the workspace")
    home, program = _home(), args["program"]
    parser = lead.Parser(program)
    out = helpers.edit(args, folder, lambda who, brief: lead.helper_command(home, who, brief), procs.run, parser, plan_env())
    spend.record(home, folder.name, program, parser.tokens)
    return out


RUNNERS: Dict[str, Callable] = {
    "team.edit": _team_edit,
    "orca.agent": _orca_agent,
    "sys.info": _sys_info, "file.list": _file_list, "file.read": _file_read, "git.status": _git_status,
    "gate.fast": _gate_fast, "research.search": _research, "research.follow": _research_follow, "library.list": _library_list,
    "llm.local": _llm_local, "llm.claude": _llm_claude, "llm.codex": _llm_codex,
    "llm.antigravity": _llm_antigravity,
    "llm.coder": _llm_coder,
    "llm.draft": _llm_draft,
    "llm.vision": _llm_vision,
}


def check_args(cap: str, args: Dict[str, Any]) -> str:
    if cap not in CAPS:
        return f"unknown capability: {cap}"
    want = CAPS[cap]["args"]
    if set(args) != set(want) or not all(isinstance(v, str) for v in args.values()):
        return f"{cap} takes exactly these text arguments: {sorted(want)}"
    if cap == "llm.vision" and not (args["path"].lower().endswith(IMAGE_TYPES) and args["question"].strip()):
        return "to look at a picture: look: <png or jpg inside the project> <question>"
    if cap == "orca.agent":
        return orca.check(args)
    if cap == "team.edit":
        from . import helpers

        return helpers.edit_problem(args)
    if cap == "llm.draft":
        parts = _split_draft(args["prompt"])
        if len(parts) != 2 or not all(p.strip() for p in parts):
            return "a draft needs: draft: <what to write>, a line ---tests---, then Python test code"
    return ""


def run(cap: str, args: Dict[str, Any], root: Path) -> Dict[str, Any]:
    problem = check_args(cap, args)
    if problem:
        return _done(False, error=problem)
    try:
        return RUNNERS[cap](args, root)
    except Exception as exc:  # a failed job must report, never crash the worker
        return _done(False, error=f"{type(exc).__name__}: {exc}")
