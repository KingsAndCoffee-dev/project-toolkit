"""New project wizard: safe folders, real git in temp folders, no paid model, no real Orca pairing."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import types
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import caps, controller, local, orca, setup, wizard  # noqa: E402
from dsm.store import Store  # noqa: E402

WHO = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
SPEC = {"name": "bake-shop", "idea": "A website for my bakery", "type": "Website", "look": "", "lead": "Claude",
        "who": "Local customers", "must": ["Show the menu", "Take orders"], "skip": ["Payments"], "test": "npm test"}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root, self.home = base / "root", base / "home"
        self.root.mkdir()
        self.home.mkdir()
        env = mock.patch.dict(os.environ, WHO)
        env.start()
        self.addCleanup(env.stop)
        self.store = Store(self.home / "queue.db", caps.CAPS)
        self.addCleanup(self.store.db.close)

    def act(self, op, **body):
        return wizard.act({"op": op, **body}, self.root, self.home)

    def make(self, **over):
        return wizard.create({"check": "", **SPEC, **over}, self.root)

    def git(self, *args, name="bake-shop"):
        return subprocess.run(["git", "-C", str(self.root / name), *args], capture_output=True, text=True, check=True).stdout


class NameTests(Base):
    def test_refuses_bad_reserved_and_existing_names(self):
        (self.root / "taken").mkdir()
        for name in ("", "-x", "_x", "a b", "a/b", "..", ".git", "x" * 61, "CON", "com1", "LPT9", "nul", "taken", "Taken"):
            with self.assertRaises(ValueError, msg=name):
                wizard.folder_for(self.root, name)

    def test_accepts_a_plain_name_inside_the_workspace(self):
        self.assertEqual(wizard.folder_for(self.root, "My_app-2"), self.root / "My_app-2")

class CreateTests(Base):
    def test_makes_the_files_and_the_first_save(self):
        out = self.make()
        folder = self.root / "bake-shop"
        for name in ("PLAN.md", "WORKLOG.md", ".gitignore", "gate.json", ".git"):
            self.assertTrue((folder / name).exists(), name)
        self.assertFalse((folder / "DESIGN.md").exists())
        plan = (folder / "PLAN.md").read_text(encoding="utf-8")
        self.assertIn("## Tasks\n- [ ] Show the menu\n- [ ] Take orders\n", plan)
        for heading in ("## Goal", "## Workflow", "## Todo", "## Context", "## Changelog"):
            self.assertIn(heading, (folder / "WORKLOG.md").read_text(encoding="utf-8"))
        ignore = (folder / ".gitignore").read_text(encoding="utf-8").split()
        self.assertTrue({".toolkit/", ".env*"} <= set(ignore))
        self.assertEqual(self.git("rev-list", "--count", "HEAD").strip(), "1")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(out, [])

    def test_a_chosen_look_is_copied_in(self):
        designs = self.home / "designs"
        (designs / "soft").mkdir(parents=True)
        (designs / "soft" / "DESIGN.md").write_text('description: "Soft look"\n', encoding="utf-8")
        with mock.patch.dict(os.environ, {"DSM_DESIGNS": str(designs)}):
            self.make(look="soft")
        self.assertIn("Soft look", (self.root / "bake-shop" / "DESIGN.md").read_text(encoding="utf-8"))

    def test_without_a_git_identity_the_folder_stays_and_it_is_reported(self):
        with mock.patch.dict(os.environ, {"GIT_AUTHOR_NAME": "", "GIT_COMMITTER_NAME": ""}):
            out = self.make()
        self.assertTrue((self.root / "bake-shop" / "PLAN.md").is_file())
        self.assertTrue(any("save" in w.lower() for w in out), out)

class RulesTests(Base):
    def test_every_new_project_tells_its_chats_to_use_the_whole_kit_and_saves_it(self):
        self.make()
        folder = self.root / "bake-shop"
        for name in ("CLAUDE.md", "AGENTS.md"):
            text = (folder / name).read_text(encoding="utf-8")
            for tool in ("toolkit_actuator", "toolkit_find", "orchestrate", "At most 2", "WORKLOG.md"):
                self.assertIn(tool, text, name)
        self.assertIn("CLAUDE.md", self.git("ls-files"))

    def test_every_project_tells_all_the_ais_to_work_as_a_team(self):
        self.make()
        folder = self.root / "bake-shop"
        rules_md = (Path(wizard.__file__).with_name("rules.md")).read_text(encoding="utf-8")
        for name in ("CLAUDE.md", "AGENTS.md", "GEMINI.md"):
            text = (folder / name).read_text(encoding="utf-8")
            team = text[text.index("## Work as a team"):].strip()
            self.assertIn(team, rules_md, "one wording everywhere")
            for part in ("TEAM.md", "| id | job | owner | files | status |", "local models", "Codex", "Antigravity",
                         "plan room", "a named part", "tools/", "toolkit_find", "library.py propose", "different AI reviews"):
                self.assertIn(part, team, name)
        self.assertIn("GEMINI.md", self.git("ls-files"))
        for part in ("TEAM.md", "plan room", "named part", "tools/ folder", "library.py propose", "different AI reviews"):
            self.assertIn(part, wizard.KIT)
        for mark in "'\"`$|;\n":
            self.assertNotIn(mark, wizard.KIT, "it goes on a shell line")

    def test_older_rules_get_the_team_text_once(self):
        before_team = wizard.RULES[:-len(wizard.TEAM)]
        oldest = before_team.replace(wizard.NEW_HELPERS, wizard.OLD_HELPERS).replace(wizard.NEW_SAFETY, wizard.OLD_SAFETY)
        for number, old in enumerate((before_team, oldest, before_team.replace("It is free.", "My own edit."))):
            folder = self.root / f"old-{number}"
            folder.mkdir()
            (folder / "CLAUDE.md").write_text("# mine\n\n" + old, encoding="utf-8")
            wizard.write_rules(folder)
            wizard.write_rules(folder)
            text = (folder / "CLAUDE.md").read_text(encoding="utf-8")
            for once in ("## How to work in this project", "## Work as a team", "## Compact Instructions", "1. Safety"):
                self.assertEqual(text.count(once), 1, (number, once))
            self.assertTrue(text.startswith("# mine\n\n"))
        self.assertIn("My own edit.", text, "what the person changed is left alone")

    def test_the_old_never_start_agents_rule_is_replaced_not_added_to(self):
        folder = self.root / "old"
        folder.mkdir()
        old = wizard.RULES.replace(wizard.NEW_HELPERS, wizard.OLD_HELPERS)
        (folder / "CLAUDE.md").write_text("# mine\n\n" + old, encoding="utf-8")
        wizard.write_rules(folder)
        wizard.write_rules(folder)
        text = (folder / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertEqual(text, "# mine\n\n" + wizard.RULES)
        self.assertNotIn("Never start agents", text)

    def test_the_toolkit_order_is_told_to_the_lead(self):
        at = 0  # the order matters: research, toolkit, research again, toolkit again, then build
        for step in ("royal-roast-toolkit", "toolkit_actuator", "orchestrate research", "toolkit_find", "Research again",
                     "toolkit_find again", "Only then build", "every agent", "saved tools", "icm", "orchestrate local",
                     "cheaper subagents", "before installing"):
            at = wizard.KIT.find(step, at)
            self.assertGreaterEqual(at, 0, step)

class LifetimeTests(Base):
    """What keeps a project continuable: its rules, what survives compaction, and when compaction happens."""

    def test_every_new_project_carries_the_order_the_records_and_the_compact_rules(self):
        self.make()
        folder = self.root / "bake-shop"
        for name in ("CLAUDE.md", "AGENTS.md"):
            text = (folder / name).read_text(encoding="utf-8")
            at = 0
            for step in ("toolkit_actuator", "orchestrate research", "toolkit_find", "Research again", "toolkit_find again", "Only then build"):
                at = text.find(step, at)
                self.assertGreaterEqual(at, 0, f"{name}: {step}")
            for part in ("## Records", "PLAN.md", "WORKLOG.md", "Changelog", "Todo", "WORKLOG-archive.md",
                         "as soon as", "## Compact Instructions", "word for word", "not verified", "read again"):
                self.assertIn(part, text, name)

    def test_the_project_compacts_at_500k_and_that_is_saved_with_it(self):
        self.make()
        settings = self.root / "bake-shop" / ".claude" / "settings.json"
        self.assertEqual(json.loads(settings.read_text(encoding="utf-8"))["autoCompactWindow"], 500_000)
        self.assertIn(".claude/settings.json", self.git("ls-files"))

    def test_settings_already_there_are_kept_and_a_broken_file_is_left_alone(self):
        folder = self.root / "p"
        (folder / ".claude").mkdir(parents=True)
        path = folder / ".claude" / "settings.json"
        path.write_text('{"model": "sonnet"}', encoding="utf-8")
        self.assertTrue(wizard.write_settings(folder))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"model": "sonnet", "autoCompactWindow": 500_000})
        path.write_text("{broken", encoding="utf-8")
        self.assertFalse(wizard.write_settings(folder))
        self.assertEqual(path.read_text(encoding="utf-8"), "{broken")


class FolderTests(Base):
    """Every folder in the workspace is listed, and opening one changes nothing."""

    def old(self, name="old-thing", **files):
        folder = self.root / name
        folder.mkdir()
        for file, text in files.items():
            (folder / file.replace("_", ".")).write_text(text, encoding="utf-8")
        return folder

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and ".git" not in p.parts}

    def view(self):
        with mock.patch.object(wizard, "checks", lambda fresh=False, home=None: []):
            return wizard.view(self.root, self.home)

    def test_old_folders_are_listed_beside_the_ones_made_here(self):
        self.make()
        self.old(README_md="# Old thing\n\nA tracker for plants.\n")
        self.old("My Old App")
        self.old(".hidden")
        (self.root / "loose.txt").write_text("x", encoding="utf-8")
        out = self.view()
        self.assertEqual(sorted(f["name"] for f in out["folders"]), ["My Old App", "bake-shop", "old-thing"])
        self.assertEqual(next(f for f in out["folders"] if f["name"] == "old-thing")["about"], "A tracker for plants.")

    def test_opening_reads_the_notes_and_changes_nothing(self):
        self.old(PLAN_md="## Tasks\n- [ ] Water plants\n- [x] Buy pots\n", WORKLOG_md="## Goal\nKeep plants alive.\n")
        before = self.snapshot()
        out = self.act("open_folder", name="old-thing")
        self.assertEqual([(t["text"], t["done"]) for t in out["tasks"]], [("Water plants", False), ("Buy pots", True)])
        self.assertEqual([f["name"] for f in out["files"]], ["PLAN.md", "WORKLOG.md"])
        self.assertFalse(out["git"])
        self.assertFalse(out["chat"])
        self.act("ask", idea="add a reminder", name="old-thing", answers={})
        self.assertEqual(self.snapshot(), before)

    def test_only_folders_in_the_workspace_can_be_opened(self):
        self.old()
        for name in ("..", ".", "", "nope", "old-thing/..", str(self.home), None):
            with self.assertRaises(ValueError, msg=name):
                self.act("open_folder", name=name)

class QuestionTests(Base):
    def reply(self, reply=None, error=None):
        def ask(*_, **__):
            self.asked += 1
            if error:
                raise error
            return reply
        return mock.patch.object(wizard, "_model", ask)

    def setUp(self):
        super().setUp()
        self.asked = 0

    def ask(self, idea="A website for my bakery", **answers):
        return self.act("ask", idea=idea, answers=answers)

    def test_code_picks_the_gap_and_when_to_stop(self):
        answers, seen = {}, []
        with self.reply(error=OSError("off")):
            while True:
                out = self.ask(**answers)
                if out.get("done"):
                    break
                self.assertTrue(out["question"] and out["answers"])
                self.assertEqual(out["source"], "rules")
                seen.append(out["gap"])
                answers[out["gap"]] = ""  # Skip counts as answered
        self.assertEqual(seen, ["who", "must", "skip", "look", "test"])

    def test_a_script_is_not_asked_how_it_looks(self):
        with self.reply(error=OSError("off")):
            out = self.ask("a script that renames photos", who="me", must=["rename"], skip="")
        self.assertEqual((out["gap"], out["total"]), ("test", 4))

    def test_the_model_only_words_the_question_and_its_words_are_cleaned(self):
        with self.reply(json.dumps({"question": "Who will\nbuy bread?", "answers": ["Neighbours", "Neighbours", 7, "", "a", "b", "c", "d"],
                                    "gap": "test", "done": True})):
            out = self.ask()
        self.assertEqual((out["gap"], out["source"], out["question"]), ("who", "model", "Who will buy bread?"))
        self.assertEqual(out["answers"], ["Neighbours", "a", "b", "c"])

    def test_nonsense_from_the_model_falls_back_to_fixed_words(self):
        for bad in ("not json", "[]", '{"question": 4, "answers": "x"}'):
            with self.reply(bad):
                out = self.ask()
            self.assertEqual(out["source"], "rules", bad)

    def test_the_looks_offered_are_only_real_ones(self):
        with self.reply(json.dumps({"question": "Which look?", "answers": ["Invented look"]})):
            out = self.ask(who="", must="", skip="")
        self.assertEqual(out["gap"], "look")
        self.assertNotIn("Invented look", out["answers"])
        self.assertEqual(out["answers"][0], wizard.MY_LOOK)

    def test_a_switched_off_model_is_not_asked(self):
        with mock.patch.object(wizard.gpu, "settings", lambda home: {"off": True}), self.reply("{}"):
            self.assertEqual(self.ask()["source"], "rules")
        self.assertEqual(self.asked, 0)


class RouteTests(Base):
    def setUp(self) -> None:
        super().setUp()
        server = controller.Server(("127.0.0.1", 0), controller.BaseHTTPRequestHandler)
        port = server.server_address[1]
        patches = [mock.patch.object(controller, "PORT", port), mock.patch.object(controller, "HOME", self.home),
                   mock.patch.object(controller, "ROOT", self.root),
                   mock.patch.object(wizard, "checks", lambda fresh=False, home=None: [])]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        server.RequestHandlerClass = controller.make_handler(types.SimpleNamespace(token="tok", store=self.store))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{port}"

    def fetch(self, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.url + path, data=data, headers=headers or {})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def test_get_is_for_the_own_page_and_post_needs_the_token(self):
        self.assertEqual(self.fetch("/api/wizard")[0], 403)
        status, body = self.fetch("/api/wizard", headers={"Sec-Fetch-Site": "same-origin"})
        self.assertEqual((status, json.loads(body)["folders"]), (200, []))
        self.assertEqual(self.fetch("/api/wizard", {"op": "ask", "idea": "x"})[0], 403)
        status, body = self.fetch("/api/wizard", {"op": "open_folder", "name": "nope"}, {"X-DSM-Token": "tok"})
        self.assertEqual(status, 400, body)
        status, body = self.fetch("/api/wizard", {"op": "nope"}, {"X-DSM-Token": "tok"})
        self.assertEqual(status, 400)

    def test_starting_or_stopping_a_lead_needs_the_token_and_the_own_page(self):
        token, own = {"X-DSM-Token": "tok"}, {"Sec-Fetch-Site": "same-origin"}
        with mock.patch.object(controller.lead, "act", lambda *a: {"ran": True}):
            for op in ("pick", "begin", "say", "go", "continue", "stop"):
                body = {"op": op, "name": "x"}
                self.assertEqual(self.fetch("/api/lead", body, own)[0], 403, op)
                self.assertEqual(self.fetch("/api/lead", body, token)[0], 403, op)
                self.assertEqual(self.fetch("/api/lead", body, {**token, "Sec-Fetch-Site": "cross-site"})[0], 403, op)
                self.assertEqual(self.fetch("/api/lead", body, {**token, **own})[0], 200, op)
        self.assertEqual(self.fetch("/api/lead?name=x")[0], 403)
        self.assertEqual(self.fetch("/api/lead?name=x", headers=own)[0], 400)

    def test_the_new_page_files_are_served_and_shipped(self):
        for name in ("wizard.js", "wizard.css"):
            self.assertIn(name, controller.ASSETS)
            self.assertEqual(self.fetch("/" + name)[0], 200)
        shipped = {target.as_posix() for _, target in setup.files(Path(__file__).resolve().parents[2])}
        self.assertTrue({"ui/wizard.js", "ui/wizard.css", "dsm/wizard.py"} <= shipped)


if __name__ == "__main__":
    unittest.main()
