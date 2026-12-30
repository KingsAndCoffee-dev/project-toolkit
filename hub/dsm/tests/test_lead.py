"""One chat, one lead: fake programs only, so no plan is ever used."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import caps, lead, pick, spend  # noqa: E402
from test_wizard import Base  # noqa: E402

# Answers in each program's own line format, and writes down how it was run.
FAKE = r'''
import json, os, subprocess, sys, time
argv = sys.argv[1:]
if argv[:1] == ["usage"]:
    for group, gemini in (("Gemini Models", "100%"), ("Claude and GPT models", "90%")):
        for window in ("Weekly Limit Remaining", "Five Hour Limit Remaining"):
            print(f"{group}\t{window}\t{os.environ.get('FAKE_AGY_LEFT') or gemini}\t")
    sys.exit(0)
if argv[:2] == ["login", "status"]:
    print("Logged in using ChatGPT"); sys.exit(0)
def out(value):
    print(json.dumps(value), flush=True)
def hear():
    raw = sys.stdin.readline()
    return json.loads(raw) if raw else None
hooks = None
if "--input-format" in argv:  # Claude's control protocol: one JSON line each way, and its input stays open
    while True:
        heard = hear()
        if heard["type"] == "control_request":
            hooks = heard["request"].get("hooks")
            out({"type": "control_response", "response": {"subtype": "success", "request_id": heard["request_id"]}})
        else:
            said = heard["message"]["content"]
            break
else:
    said = sys.stdin.read()
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"argv": argv, "stdin": said, "cwd": os.getcwd(),
                          "keys": [k for k in os.environ if k.startswith(("ANTHROPIC", "OPENAI", "GEMINI"))]}) + "\n")
def ask(request):
    ask.n = getattr(ask, "n", 0) + 1
    out({"type": "control_request", "request_id": f"r{ask.n}", "request": request})
    heard = hear()
    reply = heard["response"]["response"] if heard else None
    open(os.environ["FAKE_LOG"] + ".replies", "a").write(json.dumps(reply) + "\n")
    return reply
if argv[:1] == ["models"]:
    sys.exit(0)
who = "codex" if "exec" in argv else "antigravity" if "--print" in argv else "claude"
if who == "antigravity":
    said = argv[argv.index("--print") + 1]
def limits(five, week=0.8, **more):
    later = time.time() + 3600
    out({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning", "resetsAt": later, "isUsingOverage": False,
         "unifiedWindows": {"five_hour": {"utilization": five, "resetsAt": later}, "seven_day": {"utilization": week, "resetsAt": later}},
         **more}, "session_id": "c-1"})
def block(kind, content, parent=None):
    out({"type": kind, "parent_tool_use_id": parent, "session_id": "c-1", "message": {"content": [content]}})
if who == "claude":
    out({"type": "system", "subtype": "hook_started", "hook_name": "SessionStart"})
    out({"type": "system", "subtype": "hook_response", "output": "the person's own hook"})
    out({"type": "system", "subtype": "init", "session_id": "c-1", "permissionMode": "default"})
    last = said.rsplit("Now:", 1)[-1]
    if "OVERAGE" in said:
        limits(0.3, isUsingOverage=True); time.sleep(60)
    if "MIDSTEP" in said:
        block("assistant", {"type": "tool_use", "id": "t1", "name": "Write", "input": {}})
        limits(0.96)
        time.sleep(1)
        open(os.environ["FAKE_LOG"] + ".wrote", "w").write("the step finished")
        block("user", {"type": "tool_result", "tool_use_id": "t1", "content": "ok"})
        time.sleep(60)
    if "LIMITERROR" in said:
        out({"type": "result", "subtype": "success", "is_error": True, "result": "Claude usage limit reached. Try later."}); sys.exit(1)
    limits(0.96 if "NEARNOW" in said else 0.3, 0.8)
    if "BREAK" in said:
        print("it fell over", file=sys.stderr); sys.exit(3)
    for want in said.split("WANT ")[1:]:  # "WANT Tool {json input} END": asks the way the real program does
        tool, _, rest = want.partition(" ")
        given = json.loads(rest.split(" END")[0])
        hook = ask({"subtype": "hook_callback", "callback_id": "gate", "input": {"hook_event_name": "PreToolUse",
                    "tool_name": tool, "tool_input": given}}) if hooks else None
        decided = ((hook or {}).get("hookSpecificOutput") or {}).get("permissionDecision")
        if decided not in ("allow", "deny"):
            decided = ask({"subtype": "can_use_tool", "tool_name": tool, "input": given, "tool_use_id": "u1"})["behavior"]
        if decided == "allow":
            open(os.environ["FAKE_LOG"] + ".ran", "a").write(tool + " " + json.dumps(given) + "\n")
    if "BUSYSTEP" in last:
        block("assistant", {"type": "tool_use", "id": "t9", "name": "Write", "input": {}})
        open(os.environ["FAKE_LOG"] + ".started", "w").write("x")
        time.sleep(1.5)
        open(os.environ["FAKE_LOG"] + ".wrote", "w").write("the step finished")
        block("user", {"type": "tool_result", "tool_use_id": "t9", "content": "ok"})
        time.sleep(60)
    out("not an object"); print("not json", flush=True)
    block("assistant", {"type": "thinking", "thinking": "", "signature": "x"})
    block("assistant", {"type": "text", "text": "<b>Here is the plan.</b>"})
    block("assistant", {"type": "tool_use", "id": "a1", "name": "Agent", "input": {"description": "draw the menu"}})
    block("assistant", {"type": "text", "text": "helper chatter"}, "a1")
    if "TREE" in said:
        open(os.environ["FAKE_LOG"] + ".pid.0", "w").write(str(os.getpid()))
        grand = "import os,sys,time; open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(60)"
        middle = ("import os,subprocess,sys,time; open(sys.argv[1], 'w').write(str(os.getpid())); "
                  "subprocess.Popen([sys.executable, '-c', sys.argv[3], sys.argv[2]]); time.sleep(60)")
        log = os.environ["FAKE_LOG"]
        subprocess.Popen([sys.executable, "-c", middle, log + ".pid.1", log + ".pid.2", grand])
        time.sleep(60)
    if "SLEEP" in said:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        open(os.environ["FAKE_LOG"] + ".child", "w").write(str(child.pid))
        time.sleep(60)
    out({"type": "result", "subtype": "success", "is_error": False, "result": "Here is the plan.", "session_id": "c-1",
         "usage": {"input_tokens": 2, "cache_creation_input_tokens": 500, "cache_read_input_tokens": 600, "output_tokens": 13}})
    if "--input-format" in argv:
        sys.stdin.read()  # the real one waits for its input to close
elif who == "codex":
    out({"type": "thread.started", "thread_id": "x-1"})
    out({"type": "item.completed", "item": {"id": "item_0", "type": "error", "message": "Model metadata not found."}})
    out({"type": "turn.started"})
    if "REFUSED" in said:
        why = "The 'old' model is not supported when using Codex with a ChatGPT account."
        out({"type": "error", "message": why}); out({"type": "turn.failed", "error": {"message": why}}); sys.exit(1)
    if "BUSYSTEP" in said.rsplit("Now:", 1)[-1]:
        out({"type": "item.started", "item": {"id": "item_9", "type": "command_execution", "command": "dir"}})
        open(os.environ["FAKE_LOG"] + ".started", "w").write("x")
        time.sleep(1.5)
        open(os.environ["FAKE_LOG"] + ".wrote", "w").write("the step finished")
        out({"type": "item.completed", "item": {"id": "item_9", "type": "command_execution"}})
        time.sleep(60)
    if "HANGHELP" in said:
        time.sleep(60)
    if "EDITFILE" in said:
        open("a.js", "w").write(said[:40])
    out({"type": "item.started", "item": {"type": "command_execution", "command": "dir"}})
    need = "\nNEEDS: network access to push the work to GitHub" if "NEEDSNET" in said.rsplit("Now:", 1)[-1] else ""
    out({"type": "item.completed", "item": {"type": "agent_message", "text": "Codex here." + need}})
    out({"type": "turn.completed", "usage": {"input_tokens": 2000, "cached_input_tokens": 900, "output_tokens": 30}})
else:
    def step(index, kind, state="DONE", **more):
        out({"event": "step_update", "step_update": {"conversation_id": "a-1", "step_index": index, "state": state,
                                                     "step_type": kind, **more}})
    out({"event": "init", "conversation_id": "a-1", "init": {"permission_mode": "request-review"}})
    if "EDITFILE" in said:
        open("b.js", "w").write("made")
    step(0, "user_input")
    step(1, "agent_response", usage={"input_tokens": 17122 - 3598, "output_tokens": 3598})
    step(2, "tool", tool_name="write_file", usage={"input_tokens": 3620, "output_tokens": 1012})
    step(3, "agent_response", "ACTIVE", text_delta="Gemini here.")
    step(3, "agent_response", text_delta="\n")
    if "NEEDSNET" in said.rsplit("Now:", 1)[-1]:
        step(4, "agent_response", text_delta="NEEDS: the network")
    out({"event": "result", "result": {"conversation_id": "a-1", "status": "SUCCESS", "response": "Gemini here.\n"}})
'''


def packed(**files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as out:
        for name, text in files.items():
            out.writestr(name, text)
    return data.getvalue()


ECI = ("Model,Display name,eci,date,Organization,Model accessibility\n"
       "a,Claude New,170,2026-12-01,Anthropic,API access\n"
       "b,GPT New,160,2026-12-01,OpenAI,API access\n"
       "c,Gemini New,150,2026-11-01,Google DeepMind,API access\n"
       "d,Locked,999,2026-12-02,OpenAI,Limited access\n"
       "e,Ancient,998,2024-01-01,Google DeepMind,API access\n"
       "f,Broken,nan,2026-12-01,Google DeepMind,API access\n")
WEB = ("Model version,Arena Score,Release date,Organization\n"
       "claude-x,1500,2026-10-01,Anthropic\n"
       "gpt-x,1800,2026-10-01,OpenAI\n"
       "gemini-x,1400,2026-10-01,Google DeepMind\n")


class Fake(Base):
    def setUp(self) -> None:
        super().setUp()
        base = self.home.parent
        fake, self.log = base / "fake.py", base / "log.jsonl"
        fake.write_text(FAKE, encoding="utf-8")
        env = mock.patch.dict(os.environ, {"DSM_CLAUDE": str(fake), "DSM_CODEX": str(fake), "DSM_AGY": str(fake),
                                           "FAKE_LOG": str(self.log), "ANTHROPIC_API_KEY": "nope", "OPENAI_API_KEY": "nope",
                                           "DSM_FREE_KEYS": ""})
        env.start()
        self.addCleanup(env.stop)
        model = mock.patch.object(lead, "codex_model", lambda: "gpt-6.1-sol")
        model.start()
        self.addCleanup(model.stop)
        self.codex_logs = base / "codex-sessions"
        logs = mock.patch.object(spend, "codex_dir", lambda: self.codex_logs)
        logs.start()
        self.addCleanup(logs.stop)
        spend._AGY.clear()
        net = mock.patch.object(pick, "_download", lambda url=pick.URL: packed(**{
            "epoch_capabilities_index/eci_scores.csv": ECI, "webdev_arena_external.csv": WEB}))
        net.start()
        self.addCleanup(net.stop)
        self.addCleanup(self.finish, True)

    def finish(self, stop=False):
        if stop:
            lead.stop_all()
        until = time.time() + 30
        while lead.busy() and time.time() < until:
            time.sleep(0.02)
        self.assertFalse(lead.busy(), "a turn never ended")

    def lead_act(self, op, **body):
        out = lead.act({"op": op, **body}, self.root, self.home, self.store)
        return out

    def state(self, name):
        return lead.state(name, self.root, self.home)

    def runs(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []

    def begin(self, who="claude", idea="A website for my bakery", **more):
        out = self.lead_act("begin", idea=idea, answers={"must": ["Show the menu"], "test": "I will try it"}, lead=who, **more)
        self.finish()
        return out["name"]

    def texts(self, name, who="lead"):
        return [m["text"] for m in self.state(name)["messages"] if m["who"] == who]

    def old(self, name="old-thing"):
        folder = self.root / name
        folder.mkdir()
        (folder / "PLAN.md").write_text("## Tasks\n- [ ] Water plants\n- [x] Buy pots\n", encoding="utf-8")
        return folder


class BeforeGoTests(Fake):
    def test_a_new_project_is_read_only_and_no_folder_is_made(self):
        name = self.begin()
        self.assertEqual(list(self.root.iterdir()), [])
        run = self.runs()[0]
        argv = run["argv"]
        self.assertEqual(argv[argv.index("--tools") + 1], "Read,Glob,Grep")
        for flag in ("--strict-mcp-config", "--safe-mode"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--permission-prompt-tool") + 1], "stdio")
        self.assertEqual(argv[argv.index("--input-format") + 1], "stream-json")
        self.assertEqual(run["keys"], [], "no paid key reaches the program")
        self.assertIn("NOT pressed Go", run["stdin"])
        self.assertIn("Show the menu", run["stdin"])
        self.assertFalse(Path(run["cwd"]).is_relative_to(self.root))
        self.assertNotIn("Show the menu", " ".join(argv), "what the person typed is never on the program line")
        out = self.state(name)
        self.assertEqual((out["lead"], out["go"], out["running"]), ("claude", False, False))
        self.assertEqual(self.texts(name), ["<b>Here is the plan.</b>"], "kept as plain text; the helper's chatter left out")
        self.assertIn("A helper started: draw the menu", self.texts(name, "note"))
        self.assertIn("Claude is now leading", self.texts(name, "divider"))

    def test_the_person_and_the_session_carry_on(self):
        name = self.begin()
        self.lead_act("say", name=name, text="Make it green")
        self.finish()
        run = self.runs()[1]
        self.assertEqual(run["argv"][run["argv"].index("--resume") + 1], "c-1")
        self.assertTrue(run["stdin"].startswith("(Still before Go: read only, change nothing.)\nMake it green\n(Team rule:"))
        self.assertIn("Make it green", self.texts(name, "you"))

    def test_an_existing_folder_is_read_in_place_and_left_alone(self):
        folder = self.old()
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        self.begin(folder="old-thing", idea="add a reminder")
        self.assertEqual(Path(self.runs()[0]["cwd"]), folder)
        self.assertEqual({p.name: p.read_bytes() for p in folder.iterdir()}, before)
        self.assertEqual(self.state("old-thing")["tasks"], [{"text": "Water plants", "done": False}, {"text": "Buy pots", "done": True}])
        with self.assertRaises(ValueError):
            self.begin(folder="old-thing")

    def test_only_listed_folders_and_found_programs(self):
        for body in ({"folder": "..", "lead": "claude"}, {"folder": "nope", "lead": "claude"}, {"lead": "bash"}):
            with self.assertRaises(ValueError, msg=body):
                self.lead_act("begin", idea="x", **body)
        with self.assertRaises(ValueError):
            self.lead_act("say", name="nope", text="hi")
        self.assertEqual(self.runs(), [])

    def test_antigravity_stays_out_of_an_existing_folder_until_go(self):
        folder = self.old()
        self.begin("antigravity", folder="old-thing", idea="add a reminder")
        run = self.runs()[0]
        self.assertFalse(Path(run["cwd"]).is_relative_to(self.root))
        said = run["argv"][run["argv"].index("--print") + 1]
        self.assertNotIn(str(folder), said)
        self.assertIn("Water plants", said)
        self.lead_act("go", name="old-thing")
        self.finish()
        self.assertEqual(Path(self.runs()[-1]["cwd"]), folder)

    def test_each_program_gets_its_own_read_only_line(self):
        self.begin("codex", idea="A tool that renames photos")
        self.begin("antigravity", idea="A game about cats")
        codex, agy = (r["argv"] for r in self.runs())
        self.assertEqual(codex[codex.index("--sandbox") + 1], "read-only")
        self.assertIn("--ignore-user-config", codex)
        self.assertIn("--ignore-rules", codex)
        self.assertEqual(codex[-1], "-")
        self.assertEqual(agy[agy.index("--mode") + 1], "plan")
        self.assertEqual(codex[codex.index("-m") + 1], "gpt-6.1-sol")
        self.assertIn("NOT pressed Go", agy[agy.index("--print") + 1])
        self.assertEqual(self.runs()[1]["stdin"], "")
        newest = lead.records(self.home)
        self.assertEqual([[x.strip() for x in self.texts(c["name"])] for c in newest], [["Gemini here."], ["Codex here."]])
        self.assertIn("not been proven", " ".join(self.texts(newest[0]["name"], "local")))

    def test_no_line_ever_skips_permissions_and_a_resume_keeps_its_limits(self):
        for program in ("claude", "codex", "antigravity"):
            for go in (False, True):
                for session in ("", "s-1"):
                    line = " ".join(lead.command(program, "x.exe", go, session, "hello"))
                    self.assertNotRegex(line, "dangerously|bypass|danger-full", line)
                    self.assertEqual(bool(session), "s-1" in line)
                    if program == "codex":
                        self.assertIn("workspace-write" if go else "read-only", line)
                        self.assertIn("--ignore-rules", line)

    def test_switching_the_lead_in_words(self):
        name = self.begin()
        self.lead_act("say", name=name, text="use Codex instead")
        self.finish()
        self.assertEqual(self.state(name)["lead"], "codex")
        self.assertIn("Codex is now leading", self.texts(name, "divider"))
        self.assertIn("exec", self.runs()[-1]["argv"])
        self.assertIn("Here is the plan.", self.runs()[-1]["stdin"], "the new lead is given the chat so far")
        self.lead_act("say", name=name, text="add a page that shows our Google reviews")
        self.finish()
        self.assertEqual(self.state(name)["lead"], "codex")

    def test_a_long_message_still_fits_on_antigravitys_program_line(self):
        message = "RULES " + '"x" ' * 20_000 + " Now: build it"
        line = lead.command("antigravity", "x.exe", False, "", message)
        self.assertLessEqual(len(subprocess.list2cmdline(line)), 30_000)
        self.assertTrue(line[-1].startswith("RULES ") and line[-1].endswith("Now: build it"))

    def test_claude_plan_use_is_shown_and_paid_extra_use_stops_it(self):
        name = self.begin()
        self.assertEqual(self.state(name)["usage"], "Claude plan used: 30% of the 5-hour limit, 80% of the week.")
        started = time.time()
        other = self.begin(idea="OVERAGE")
        self.assertLess(time.time() - started, 30)
        self.assertIn("charging extra", self.texts(other, "note")[-1])

    def test_codexs_own_error_text_is_shown(self):
        name = self.begin("codex", idea="REFUSED")
        self.assertIn("is not supported when using Codex", self.texts(name, "note")[-1])

    def test_a_failure_is_said_and_the_chat_can_go_on(self):
        name = self.begin(idea="BREAK")
        self.assertIn("it fell over", self.texts(name, "note")[-1])
        self.assertEqual(lead._load(self.home, name)["session"], "", "a session that failed at once is not resumed")


class TeamTextTests(Fake):
    def test_every_way_a_lead_is_started_or_carried_on_carries_the_team_rule(self):
        name = self.begin()
        self.assertIn("## Work as a team", self.runs()[-1]["stdin"], "before Go")
        self.lead_act("go", name=name, folder_name="shop")
        self.finish()
        self.assertIn("## Work as a team", self.runs()[-1]["stdin"], "after Go")
        for op, body in (("say", {"text": "Make it green"}), ("continue", {}), ("say", {"text": "codex, take over"})):
            self.lead_act(op, name="shop", **body)
            self.finish()
            said = self.runs()[-1]["stdin"]
            self.assertIn("TEAM.md", said, op)
            self.assertIn("cheapest model", said, op)
        self.assertNotIn("--model", " ".join(a for run in self.runs() for a in run["argv"]), "no model is forced on Claude")


class GoTests(Fake):
    def test_go_makes_the_folder_and_only_then_may_it_write(self):
        name = self.begin()
        self.lead_act("go", name=name, folder_name="bake-shop")
        self.finish()
        folder = self.root / "bake-shop"
        self.assertIn("- [ ] Show the menu", (folder / "PLAN.md").read_text(encoding="utf-8"))
        self.assertIn("At most 2", (folder / "CLAUDE.md").read_text(encoding="utf-8"))
        run = self.runs()[-1]
        argv = run["argv"]
        self.assertEqual(Path(run["cwd"]), folder)
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "auto")
        self.assertEqual(argv[argv.index("--permission-prompt-tool") + 1], "stdio")
        self.assertNotIn("--safe-mode", argv)
        self.assertNotIn("--resume", argv, "the planning session belonged to another folder")
        for part in ("Bash(*.dsm-orchestrator*)", "Bash(claude *)", "Bash(gh auth token*)", "PowerShell(*127.0.0.1:8770*)"):
            self.assertIn(part, argv)
        for part in ("Bash(git push*)", "Bash(npm publish*)", "Bash(pip install*)", "Bash(gh repo*)"):
            self.assertNotIn(part, argv, "these ask now, instead of being refused")
        self.assertIn("mcp__royal-roast-toolkit", argv)
        for part in ("has pressed Go", "toolkit_actuator", "PLAN.md", "WORKLOG.md", "every task is ticked",
                     "At most 2 helpers", "Needs you", "Here is the plan."):
            self.assertIn(part, run["stdin"])
        out = self.state("bake-shop")
        self.assertTrue(out["go"] and out["folder"] == str(folder))
        with self.assertRaises(ValueError):
            self.state(name)
        with self.assertRaises(ValueError):
            self.lead_act("go", name="bake-shop")
        self.lead_act("continue", name="bake-shop")
        self.finish()
        self.assertIn("--resume", self.runs()[-1]["argv"])
        self.assertIn("unticked", self.runs()[-1]["stdin"])

    def test_go_on_an_existing_folder_adds_the_rules_and_keeps_what_is_there(self):
        folder = self.old()
        (folder / "CLAUDE.md").write_text("# mine\n", encoding="utf-8")
        plan = (folder / "PLAN.md").read_bytes()
        self.begin("codex", folder="old-thing", idea="add a reminder")
        self.lead_act("go", name="old-thing")
        self.finish()
        self.assertTrue((folder / "CLAUDE.md").read_text(encoding="utf-8").startswith("# mine\n\n## How to work"))
        self.assertTrue((folder / ".claude" / "settings.json").is_file())
        self.assertEqual((folder / "PLAN.md").read_bytes(), plan)
        argv = self.runs()[-1]["argv"]
        self.assertNotIn("resume", argv, "the planning session could only read")
        self.assertEqual(argv[argv.index("--sandbox") + 1], "workspace-write")
        self.assertIn("sandbox_workspace_write.network_access=false", argv)
        self.lead_act("continue", name="old-thing")
        self.finish()
        argv = self.runs()[-1]["argv"]
        self.assertEqual(argv[:2], ["exec", "resume"], "then the building session carries on")
        self.assertIn("sandbox_mode=workspace-write", argv)

    def test_go_refuses_a_bad_or_taken_name_and_stays_unpressed(self):
        name = self.begin()
        (self.root / "taken").mkdir()
        for bad in ("../x", "taken", "a b"):
            with self.assertRaises(ValueError, msg=bad):
                self.lead_act("go", name=name, folder_name=bad)
        self.assertFalse(self.state(name)["go"])
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["taken"])


class LimitTests(Fake):
    def build(self):
        """A project Claude is leading, after Go."""
        name = self.begin()
        self.lead_act("go", name=name, folder_name="bake-shop")
        self.finish()
        return "bake-shop"

    def only_claude(self):
        patch = mock.patch.object(lead, "found", lambda: ["claude"])
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_reading_is_the_higher_window_that_has_not_reset(self):
        lead._remember(self.home, {"five_hour": [0.99, 500.0], "seven_day": [0.4, 2000.0]})
        self.assertEqual(lead.used(self.home, now=100.0), (0.99, 500.0))
        self.assertEqual(lead.used(self.home, now=600.0), (0.4, 2000.0))
        self.assertEqual(lead.used(self.home, now=3000.0), (0.0, 0.0))

    def test_below_the_line_claude_keeps_leading(self):
        name = self.build()
        lead._remember(self.home, {"five_hour": [0.949, time.time() + 600]})
        self.lead_act("say", name=name, text="hello")
        self.finish()
        self.assertEqual(self.state(name)["lead"], "claude")

    def test_at_the_line_before_a_turn_the_next_best_takes_over_with_the_same_go(self):
        name = self.build()
        (self.root / name / "WORKLOG.md").write_text("Todo: the order form\n", encoding="utf-8")
        before = {p.name: p.read_bytes() for p in (self.root / name).iterdir() if p.is_file()}
        lead._remember(self.home, {"five_hour": [0.95, time.time() + 600]})
        self.lead_act("continue", name=name)
        self.finish()
        out = self.state(name)
        self.assertEqual((out["lead"], out["go"]), ("codex", True))  # codex scores next for a website
        self.assertIn("Claude is near its limit (95%). Codex is now leading.", self.texts(name, "divider"))
        run = self.runs()[-1]
        self.assertEqual(run["argv"][run["argv"].index("--sandbox") + 1], "workspace-write")
        for part in ("taking over", "## How to work in this project", "Todo: the order form", "- [ ] Show the menu",
                     "Here is the plan.", "has pressed Go", "At most 2 helpers"):
            self.assertIn(part, run["stdin"])
        self.assertEqual({p.name: p.read_bytes() for p in (self.root / name).iterdir() if p.is_file()}, before)
        lead._remember(self.home, {"five_hour": [0.96, time.time() + 600]})
        with self.assertRaises(ValueError):
            self.lead_act("say", name=name, text="use claude")
        lead._remember(self.home, {"five_hour": [0.1, time.time() + 600]})
        self.lead_act("continue", name=name)
        self.finish()
        self.assertEqual(self.state(name)["lead"], "codex", "it does not switch back by itself")
        self.lead_act("say", name=name, text="use claude")
        self.finish()
        self.assertEqual(self.state(name)["lead"], "claude")

    def test_crossing_the_line_mid_turn_waits_for_the_step_then_hands_over(self):
        name = self.build()
        started = time.time()
        self.lead_act("say", name=name, text="MIDSTEP")
        self.finish()
        self.assertLess(time.time() - started, 40)
        self.assertTrue(Path(str(self.log) + ".wrote").is_file(), "the write was not cut off")
        self.assertEqual(self.state(name)["lead"], "codex")
        self.assertNotIn("It did not work", " ".join(self.texts(name, "note")))

    def test_an_unfinished_build_carries_on_and_a_finished_plan_answer_does_not_start_another(self):
        name = self.build()
        self.lead_act("say", name=name, text="NEARNOW")
        self.finish()
        self.assertEqual(self.state(name)["lead"], "codex")
        self.assertIn("exec", self.runs()[-1]["argv"])
        lead._remember(self.home, {"five_hour": [0.1, time.time() + 600]})
        runs = len(self.runs())
        planning = self.begin(idea="NEARNOW a game")
        self.assertEqual((self.state(planning)["lead"], len(self.runs())), ("claude", runs + 1))

    def test_a_limit_error_hands_over_even_without_a_reading(self):
        name = self.build()
        self.lead_act("say", name=name, text="LIMITERROR")
        self.finish()
        self.assertEqual(self.state(name)["lead"], "codex")
        self.assertIn("Claude reached its limit. Codex is now leading.", self.texts(name, "divider"))
        self.assertGreaterEqual(lead.used(self.home)[0], lead.NEAR_LIMIT)

    def test_with_nothing_else_it_pauses_and_says_when_claude_resets(self):
        self.only_claude()
        name = self.begin()
        runs = len(self.runs())
        lead._remember(self.home, {"seven_day": [0.97, time.time() + 600]})
        with self.assertRaisesRegex(ValueError, "paused. Claude resets"):
            self.lead_act("say", name=name, text="hello")
        self.assertEqual((len(self.runs()), lead.busy()), (runs, False))
        lead._remember(self.home, {"seven_day": [0.1, time.time() + 600]})
        self.lead_act("say", name=name, text="NEARNOW then LIMITERROR")
        self.finish()
        self.assertIn("paused", self.texts(name, "note")[-1])


class ModelTests(Base):
    def test_codex_is_given_a_model_its_account_lists(self):
        folder = self.home / ".codex"
        folder.mkdir()
        with mock.patch.object(lead.Path, "home", lambda: self.home):
            self.assertEqual(lead.codex_model(), lead.CODEX_FALLBACK)
            rows = [{"slug": "top", "visibility": "list", "priority": 1}, {"slug": "hidden", "visibility": "hide", "priority": 0},
                    {"slug": lead.CODEX_FALLBACK, "visibility": "list", "priority": 5}]
            (folder / "models_cache.json").write_text(json.dumps({"models": rows}), encoding="utf-8")
            (folder / "config.toml").write_text('model = "gone"\n', encoding="utf-8")
            self.assertEqual(lead.codex_model(), lead.CODEX_FALLBACK)
            (folder / "config.toml").write_text('model = "top"\n', encoding="utf-8")
            self.assertEqual(lead.codex_model(), "top")


class ChatPageCodexTests(unittest.TestCase):
    def line(self, models) -> list:
        """The exact line the Chat page's Codex job runs, with this account's model list."""
        seen = []
        def fake(cmd, cwd, stdin=None, timeout=900, env_extra=None):
            seen.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "Logged in using ChatGPT" if "login" in cmd else
                                               '{"item": {"type": "agent_message", "text": "hi"}}', "")
        with tempfile.TemporaryDirectory() as home:
            if models is not None:
                (Path(home) / ".codex").mkdir()
                (Path(home) / ".codex" / "models_cache.json").write_text(json.dumps({"models": models}), encoding="utf-8")
            with mock.patch.object(caps, "find_codex", lambda: "codex.exe"), mock.patch.object(caps, "_exec", fake), \
                    mock.patch.object(Path, "home", classmethod(lambda cls: Path(home))):
                self.assertTrue(caps.run("llm.codex", {"prompt": "hello"}, Path(home))["ok"])
        return seen[-1]

    def test_it_names_a_model_the_account_lists(self):
        line = self.line([{"slug": "gpt-5.5"}, {"slug": "gpt-6.1-sol"}])
        self.assertEqual(line[line.index("-m") + 1], "gpt-6.1-sol")
        self.assertEqual(line[-1], "-")

    def test_with_no_list_it_names_none(self):
        self.assertNotIn("-m", self.line(None))


class StopTests(Fake):
    def test_stop_ends_the_program_and_what_it_started_and_one_turn_runs_at_a_time(self):
        out = self.lead_act("begin", idea="SLEEP", lead="claude")
        name = out["name"]
        child_file = Path(str(self.log) + ".child")
        until = time.time() + 20
        while time.time() < until and not (child_file.exists() and child_file.read_text()):
            time.sleep(0.05)
        child = int(child_file.read_text())
        self.assertTrue(self.state(name)["running"])
        with self.assertRaises(ValueError):
            self.lead_act("say", name=name, text="hello")
        with self.assertRaises(ValueError):
            self.lead_act("go", name=name)
        with mock.patch.object(lead, "MAX_LEADS", 1):
            other = self.lead_act("begin", idea="another thing", lead="claude")
            self.assertIn("already working", other["messages"][-1]["text"])
        started = time.time()
        after = self.lead_act("stop", name=name)
        self.assertLess(time.time() - started, 15)
        self.assertFalse(after["running"])
        self.assertIn("Stopped", after["messages"][-1]["text"])
        self.assertEqual(lead._load(self.home, name)["session"], "c-1", "it can be resumed")
        for _ in range(100):
            if not alive(child):
                break
            time.sleep(0.05)
        self.assertFalse(alive(child), "the helper process was left running")


def alive(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True
    found = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"], capture_output=True, text=True)
    return f'"{pid}"' in found.stdout


class PickTests(Fake):
    def test_code_scores_recent_results_for_the_kind_of_project(self):
        out = pick.choose("Website", ["claude", "codex", "antigravity"], self.home, {})
        self.assertEqual(out["lead"], "codex")  # websites count most for a website
        self.assertEqual(pick.choose("Game", ["claude", "codex", "antigravity"], self.home, {})["lead"], "claude")
        self.assertEqual(out["date"], "2026-12-02")
        self.assertIn("epoch.ai", out["source"])
        self.assertNotIn("Locked", " ".join(out["why"]))
        self.assertNotIn("Ancient", " ".join(out["why"]))

    def test_the_persons_marks_settle_a_close_call_and_one_program_needs_no_contest(self):
        scores = {"code": {"llm.codex": [0, 6], "llm.claude": [6, 6]}}
        self.assertEqual(pick.choose("Website", ["claude", "codex"], self.home, {})["lead"], "codex")
        self.assertIn("You marked 6 of 6", " ".join(pick.choose("Game", ["claude", "codex"], self.home, scores)["why"]))
        self.assertEqual(pick.choose("Website", ["antigravity"], self.home, {})["lead"], "antigravity")
        with self.assertRaises(ValueError):
            pick.choose("Website", [], self.home, {})

    def test_one_day_cache_then_the_last_copy_then_the_stated_default(self):
        def down(url=pick.URL):
            raise OSError("offline")

        with mock.patch.object(pick, "_download", down):
            none = pick.choose("Website", ["codex", "claude"], self.home, {})
        self.assertEqual((none["lead"], none["source"]), ("claude", ""))
        self.assertIn("could not read", none["summary"])
        first = pick.results(self.home, now=1000.0)
        self.assertFalse(first["stale"])
        with mock.patch.object(pick, "_download", down):
            self.assertFalse(pick.results(self.home, now=1000.0 + 3600)["stale"])
            old = pick.results(self.home, now=1000.0 + pick.KEEP + 1)
        self.assertEqual((old["stale"], old["tables"]), (True, first["tables"]))

    def test_a_bad_or_huge_file_is_refused(self):
        for data in (b"not a zip", packed(**{"other.csv": "a,b"}), packed(**{"webdev_arena_external.csv": "x,y\n1,2\n"})):
            with self.assertRaises(ValueError):
                pick.read(data)
        with mock.patch.object(pick, "MAX_MEMBER", 10), self.assertRaises(ValueError):
            pick.read(packed(**{"webdev_arena_external.csv": WEB}))

    def test_names_in_the_persons_words(self):
        found = ["claude", "codex", "antigravity"]
        for text, who in (("use Codex", "codex"), ("I want Gemini to lead", "antigravity"), ("claude please", "claude"),
                          ("let ChatGPT lead", "codex"), ("switch to antigravity instead", "antigravity"),
                          ("add Google sign in", None), ("make a page about Claude Monet", None), ("", None)):
            self.assertEqual(pick.wanted(text, found), who, text)
        self.assertEqual(pick.wanted("I would rather have Gemini", found, bare=True), "antigravity")
        self.assertIsNone(pick.wanted("not claude", ["claude"], bare=True))

    def test_the_pick_op_takes_another_name_and_starts_nothing(self):
        out = self.lead_act("pick", idea="A website", say="I would rather have claude")
        self.assertEqual((out["lead"], out["name"]), ("claude", "Claude"))
        with self.assertRaises(ValueError):
            self.lead_act("pick", idea="A website", say="banana")
        self.assertEqual((self.runs(), list(self.root.iterdir()), lead.records(self.home)), ([], [], []))


if __name__ == "__main__":
    unittest.main()
