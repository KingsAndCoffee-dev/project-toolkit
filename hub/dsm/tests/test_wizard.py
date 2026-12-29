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
SPEC = {"name": "bake-shop", "idea": "A website for my bakery", "type": "Website", "look": "", "builder": "claude",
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

    def act(self, op, own=True, **body):
        return wizard.act({"op": op, **body}, self.root, self.home, self.store, own)

    def make(self, **over):
        return self.act("create", spec={**SPEC, **over})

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

    def test_refuses_bad_choices(self):
        for over in ({"type": "Spaceship"}, {"builder": "bash"}, {"look": "../x"}, {"must": "nope"}):
            with self.assertRaises(ValueError, msg=over):
                self.act("preview", spec={**SPEC, **over})
        self.assertEqual(list(self.root.iterdir()), [])


class CreateTests(Base):
    def test_preview_writes_nothing(self):
        out = self.act("preview", spec=SPEC)
        self.assertEqual(out["folder"], str(self.root / "bake-shop"))
        self.assertIn("PLAN.md", out["files"])
        self.assertIn("Show the menu", out["prompt"])
        self.assertFalse((self.root / "bake-shop").exists())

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
        self.assertEqual(out["warnings"], [])
        self.assertEqual(out["project"]["saves"], 1)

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
        self.assertTrue(any("save" in w.lower() for w in out["warnings"]), out["warnings"])
        self.assertEqual(out["project"]["saves"], 0)
        self.assertEqual(out["project"]["now"]["step"], "setup")

    def test_the_test_command_is_quoted_and_never_run(self):
        marker = self.root / "ran.txt"
        out = self.make(test=f'echo x > "{marker}"')
        self.assertFalse(marker.exists())
        self.assertIn("echo x", out["project"]["prompts"]["plan"])
        self.assertIn("echo x", out["project"]["tasks"][0]["prompt"])
        self.assertFalse(marker.exists())


class RulesTests(Base):
    def test_every_new_project_tells_its_chats_to_use_the_whole_kit_and_saves_it(self):
        self.make()
        folder = self.root / "bake-shop"
        for name in ("CLAUDE.md", "AGENTS.md"):
            text = (folder / name).read_text(encoding="utf-8")
            for tool in ("toolkit_actuator", "toolkit_find", "orchestrate", "Orca", "WORKLOG.md"):
                self.assertIn(tool, text, name)
        self.assertIn("CLAUDE.md", self.git("ls-files"))

class OpenChatTests(Base):
    def fake(self, *args, timeout=0):
        self.sent.append(args)
        if args[0] == "status":
            return {"runtime": {"reachable": True}}
        return {"repos": []}

    def test_opens_the_builder_in_the_project_folder_with_a_fixed_message(self):
        self.make()
        self.sent = []
        with mock.patch.object(wizard.orca, "call", self.fake):
            self.act("open", name="bake-shop", stage="plan")
        folder = str(self.root / "bake-shop")
        self.assertIn(("repo", "add", "--path", folder), self.sent)
        made = self.sent[-1]
        self.assertEqual(made[:4], ("terminal", "create", "--worktree", "path:" + folder))
        command = made[made.index("--command") + 1]
        self.assertEqual(command, "claude --model opus '" + wizard.OPENERS["plan"] + "'")

    def test_refuses_other_stages_other_pages_and_odd_branch_names(self):
        self.make()
        self.sent = []
        with mock.patch.object(wizard.orca, "call", self.fake):
            for stage, branch in (("rm -rf", ""), ("review", "x'; calc; '"), ("review", "not-there")):
                with self.assertRaises(ValueError):
                    self.act("open", name="bake-shop", stage=stage, branch=branch)
        self.assertEqual(self.sent, [])
        self.assertTrue(all("'" not in text for text in wizard.OPENERS.values()))

class StatusTests(Base):
    def status(self):
        return wizard.status("bake-shop", self.root, self.home, self.store)

    def test_steps_follow_what_really_happened(self):
        self.make()
        first = self.status()
        self.assertEqual(first["now"]["step"], "plan")
        self.assertEqual([s["id"] for s in first["steps"]], ["setup", "plan", "build", "handoff", "approve", "review", "next"])
        self.act("agree", name="bake-shop", agreed=True)
        self.assertEqual(self.status()["now"]["step"], "build")

        folder = self.root / "bake-shop"
        (folder / "index.html").write_text("hi", encoding="utf-8")
        self.assertEqual(self.status()["unsaved"], 1)
        self.git("add", "-A")
        self.git("commit", "-m", "first version")
        built = self.status()
        self.assertEqual((built["saves"], built["unsaved"], built["now"]["step"]), (2, 0, "handoff"))

        jid = self.store.submit("orca.agent", {"path": "bake-shop", "agent": "claude", "prompt": "Take orders"})
        waiting = self.status()
        self.assertEqual(waiting["now"]["step"], "approve")
        self.assertEqual(waiting["waiting"][0]["id"], jid)
        self.assertTrue(self.store.approve(jid, waiting["waiting"][0]["shown"]))
        self.assertEqual(self.status()["waiting"], [])

        self.git("checkout", "-b", "dsm-orders-ab12")
        (folder / "orders.txt").write_text("x", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-m", "orders")
        self.git("checkout", "-")
        review = self.status()
        self.assertEqual(review["now"]["step"], "review")
        self.assertEqual(review["branches"][0]["ahead"], 1)
        self.assertIn("orders.txt", review["branches"][0]["stat"])
        self.assertIn("dsm-orders-ab12", review["branches"][0]["prompt"])

        self.git("merge", "dsm-orders-ab12")
        self.assertEqual(self.status()["now"]["step"], "next")
        for task in ("Show the menu", "Take orders"):
            self.act("tick", name="bake-shop", task=task, done=True)
        done = self.status()
        self.assertTrue(done["finished"])
        self.assertEqual(done["percent"], 100)
        self.assertEqual(self.git("status", "--porcelain"), "", "ticking must not dirty the project")

    def test_tasks_come_from_the_tasks_heading_only(self):
        self.make()
        (self.root / "bake-shop" / "PLAN.md").write_text(
            "- [ ] not this\n## Tasks\n- [x] Done one\n* [ ] Open one\n## Later\n- [ ] nor this\n", encoding="utf-8")
        self.assertEqual([(t["text"], t["done"]) for t in self.status()["tasks"]], [("Done one", True), ("Open one", False)])

    def test_task_prompt_follows_the_template(self):
        self.make(test="")
        prompt = self.status()["tasks"][0]["prompt"]
        for part in ("Read PLAN.md and WORKLOG.md first.", "Task: Show the menu", "Work only in:", "Done when:",
                     "Don't: add paid services, change the database setup, or push.", "committing on your branch"):
            self.assertIn(part, prompt)
        self.assertNotIn("passes", prompt)

    def test_a_deleted_folder_is_shown_not_crashed_on(self):
        self.make()
        os.rename(self.root / "bake-shop", self.root / "moved")
        self.assertTrue(self.status()["missing"])

    def test_view_lists_projects_and_checks(self):
        self.make()
        with mock.patch.object(wizard, "checks", lambda fresh=False, home=None: [{"id": "git", "ok": True}]):
            out = wizard.view(self.root, self.home, self.store)
        self.assertEqual([p["name"] for p in out["projects"]], ["bake-shop"])
        self.assertIn("Website", out["types"])


class SuggestTests(Base):
    def suggest(self, reply=None, error=None):
        def ask(*_):
            if error:
                raise error
            return reply
        with mock.patch.object(wizard, "_model", ask):
            return self.act("suggest", idea="I want a game where a cat catches fish")

    def test_keyword_rules_when_the_model_is_down(self):
        out = self.suggest(error=OSError("down"))
        self.assertEqual((out["source"], out["spec"]["type"], out["spec"]["builder"]), ("rules", "Game", "claude"))
        wizard.folder_for(self.root, out["spec"]["name"])

    def test_every_value_from_the_model_is_checked(self):
        out = self.suggest(json.dumps({"name": "../Cat Fisher!!", "type": "Spaceship", "builder": "rm -rf",
                                       "who": ["x"], "must": ["Cat moves\nrm", 7, ""], "skip": "none"}))
        spec = out["spec"]
        self.assertEqual(out["source"], "model")
        self.assertEqual((spec["name"], spec["type"], spec["builder"], spec["who"], spec["skip"]),
                         ("cat-fisher", "Game", "claude", "", []))
        self.assertEqual(spec["must"], ["Cat moves rm"])

    def test_the_persons_own_words_beat_the_models_guess(self):
        out = self.suggest(json.dumps({"name": "crewlog", "type": "Tool or script", "builder": "codex"}))
        self.assertEqual((out["spec"]["type"], out["spec"]["builder"]), ("Game", "claude"))

    def test_nonsense_falls_back_and_a_taken_name_is_not_suggested(self):
        first = self.suggest("not json")
        self.assertEqual(first["source"], "rules")
        (self.root / first["spec"]["name"]).mkdir()
        self.assertNotEqual(self.suggest("[]")["spec"]["name"], first["spec"]["name"])


class ScreensTests(Base):
    NETSTAT = ("  TCP    127.0.0.1:6768   0.0.0.0:0   LISTENING   11\n"
               "  TCP    0.0.0.0:6769     0.0.0.0:0   LISTENING   11\n"
               "  TCP    [::1]:6770       [::]:0      LISTENING   11\n"
               "  TCP    0.0.0.0:80       0.0.0.0:0   LISTENING   99\n")

    def show(self, result, confirm=True, own=True, netstat=NETSTAT):
        sent = []

        def call(*args, timeout=0):
            sent.append(args)
            if args[0] == "status":
                return {"app": {"pid": 11}}
            if isinstance(result, Exception):
                raise result
            return result

        with mock.patch.object(orca, "call", call), mock.patch.object(wizard, "_netstat", lambda: netstat):
            return self.act("screens", own=own, confirm=confirm), sent

    def test_returns_the_web_link_and_warns_about_open_addresses(self):
        out, sent = self.show({"webClientUrl": "http://127.0.0.1:6768/web#pair=SECRET", "pairingUrl": "orca://pair?x"})
        self.assertIn(("pair", "--address", "127.0.0.1"), sent)
        self.assertEqual(out["url"], "http://127.0.0.1:6768/web#pair=SECRET")
        self.assertEqual(out["listening"], ["0.0.0.0:6769", "127.0.0.1:6768", "[::1]:6770"])
        self.assertEqual(out["open"], ["0.0.0.0:6769"])
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"SECRET", path.read_bytes())

    def test_needs_the_confirm_and_the_own_page(self):
        for over in ({"confirm": False}, {"own": False}):
            with self.assertRaises(ValueError):
                self.show({}, **over)

    def test_says_when_there_is_no_local_web_link(self):
        for result in ({"pairingUrl": "orca://pair?x"}, {"webClientUrl": "http://evil.example.com/x"}, {}):
            out, _ = self.show(result)
            self.assertEqual(out["url"], "")
            self.assertTrue(out["problem"])

    def test_an_error_never_carries_a_link(self):
        with self.assertRaises(ValueError) as caught:
            self.show(ValueError("bad output http://127.0.0.1:1/#SECRET orca://pair?code=SECRET"))
        self.assertNotIn("SECRET", str(caught.exception))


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
        self.assertEqual((status, json.loads(body)["projects"]), (200, []))
        self.assertEqual(self.fetch("/api/wizard", {"op": "preview", "spec": SPEC})[0], 403)
        status, body = self.fetch("/api/wizard", {"op": "preview", "spec": SPEC}, {"X-DSM-Token": "tok"})
        self.assertEqual(status, 200, body)
        status, body = self.fetch("/api/wizard", {"op": "nope"}, {"X-DSM-Token": "tok"})
        self.assertEqual(status, 400)

    def test_the_new_page_files_are_served_and_shipped(self):
        for name in ("wizard.js", "wizard.css"):
            self.assertIn(name, controller.ASSETS)
            self.assertEqual(self.fetch("/" + name)[0], 200)
        shipped = {target.as_posix() for _, target in setup.files(Path(__file__).resolve().parents[2])}
        self.assertTrue({"ui/wizard.js", "ui/wizard.css", "dsm/wizard.py"} <= shipped)


if __name__ == "__main__":
    unittest.main()
