"""TOOLKIT: plain-language results a beginner can act on."""
import json
import subprocess
import time
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from support import git, make_repo, run, write  # noqa: E402
import gate  # noqa: E402
import toolkit  # noqa: E402


class ExplainTests(unittest.TestCase):
    def test_known_problems_become_plain_sentences_with_a_next_step(self) -> None:
        raw = "\n".join(["AGENTS.md: changed since the last review", "CLAUDE.md:3: hidden characters",
                         "GEMINI.md:2: prompt-injection phrase", "stray or secret-looking new file: .env",
                         "notes.txt:4: trailing whitespace.", "protected file: gate.json", "Status: fail: 3"])
        items = toolkit.explain(raw)
        self.assertEqual(len(items), 6)
        for entry in items:
            self.assertTrue(entry["title"] and entry["fix"], entry)
            self.assertNotRegex(entry["title"] + entry["why"] + entry["fix"], r"baseline|hash|stdin|argv|exit code|regex")
        self.assertEqual(items[3]["level"], "bad")
        self.assertIn(".env", items[3]["title"])

    def test_same_problem_is_reported_once(self) -> None:
        self.assertEqual(len(toolkit.explain("a.md: changed since the last review\na.md: changed since the last review")), 1)

    def test_stray_file_explanation_never_tells_anyone_to_delete_process_files(self) -> None:
        items = toolkit.explain("stray new file (add to .gitignore; never delete OS/process files): app.log")
        self.assertEqual(len(items), 1)
        self.assertNotIn("Delete", items[0]["fix"])
        self.assertIn(".gitignore", items[0]["fix"])

    def test_setup_refuses_home_directory(self) -> None:
        res = toolkit.setup(Path.home())
        self.assertFalse(res["ok"])
        self.assertIn("Refusing to set up", res["items"][0]["title"])

    def test_ai_message_tells_the_ai_not_to_touch_the_guarded_files(self) -> None:
        msg = toolkit.ai_message([toolkit.item("bad", "X is broken", fix="Fix X.")])
        self.assertIn("X is broken", msg)
        self.assertIn("Do not edit AGENTS.md", msg)
        self.assertEqual(toolkit.ai_message([toolkit.item("good", "fine")]), "")


class DocsTests(unittest.TestCase):
    def test_how_it_works_names_every_tool_so_the_docs_cannot_rot(self) -> None:
        tools = Path(__file__).resolve().parent.parent / "tools"
        text = (tools.parent / "docs" / "HOW-IT-WORKS.md").read_text(encoding="utf-8")
        names = [p.name for p in tools.iterdir() if p.suffix in {".py", ".cjs", ".mjs"} and p.name not in {"toolkit_ui.html"}]
        missing = [n for n in names if n not in text]
        self.assertEqual(missing, [], f"add these to docs/HOW-IT-WORKS.md: {missing}")

    def test_routine_is_in_the_docs_and_the_window(self) -> None:
        docs = (Path(__file__).resolve().parent.parent / "docs" / "KEEP-IT-EFFECTIVE.md").read_text(encoding="utf-8")
        for title, _ in toolkit.GUIDE["routine"]:
            self.assertIn(title.split(",")[0].replace("Every time you work with an AI", "Every time you work with an AI"), docs)


class ActionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)

    def test_folder_that_is_not_a_project_gets_a_friendly_nudge(self) -> None:
        plain = self.base / "plain"
        plain.mkdir()
        res = toolkit.check(plain)
        self.assertEqual(res["needs"], "setup")
        self.assertIn("Set up", res["items"][0]["fix"])
        missing = toolkit.check(self.base / "nope")
        self.assertFalse(missing["ok"])

    def test_setup_starts_history_waits_for_the_ok_then_approves(self) -> None:
        proj = self.base / "p"
        write(proj, "AGENTS.md", "# Rules\nBe brief.\n")
        res = toolkit.setup(proj)
        self.assertTrue((proj / ".git").exists())
        self.assertTrue((proj / "gate.json").exists())
        self.assertFalse((proj / ".toolkit/instruction-hashes.json").exists())
        self.assertEqual(res["status"], "warn")
        res = toolkit.setup(proj, confirmed=True)
        self.assertTrue((proj / ".toolkit/instruction-hashes.json").exists())

    def test_check_explains_a_changed_instruction_file_in_plain_words(self) -> None:
        proj = self.base / "p"
        write(proj, "AGENTS.md", "# Rules\n")
        toolkit.setup(proj, confirmed=True)
        git(proj, "add", "-A")
        git(proj, "commit", "-qm", "start")
        self.assertEqual(toolkit.check(proj)["status"], "good")
        write(proj, "AGENTS.md", "# Rules\nsneaky\n")
        git(proj, "add", "-A")
        res = toolkit.check(proj)
        self.assertFalse(res["ok"])
        self.assertIn("AGENTS.md was changed since you last approved it", [i["title"] for i in res["items"]])
        self.assertEqual(res["ai_message"], "")  # approving rules is a person's job; an AI must never be asked to

    def test_status_points_at_one_next_step_in_order(self) -> None:
        proj = self.base / "p"
        write(proj, "AGENTS.md", "# Rules\n")
        self.assertEqual(toolkit.status(proj)["next"], "setup")
        toolkit.setup(proj)
        s = toolkit.status(proj)
        self.assertEqual((s["next"], s["state"]["review"]), ("review", "todo"))
        toolkit.review(proj, approve=True)
        self.assertEqual(toolkit.status(proj)["next"], "check")
        toolkit.check(proj)
        s = toolkit.status(proj)
        self.assertEqual((s["next"], s["state"]["check"]), ("ready", "done"))
        self.assertEqual(toolkit.status(self.base / "missing")["next"], "folder")

    def test_no_instruction_files_means_review_is_skipped(self) -> None:
        proj = self.base / "q"
        write(proj, "a.txt", "a\n")
        toolkit.setup(proj)
        s = toolkit.status(proj)
        self.assertEqual((s["state"]["review"], s["next"]), ("skip", "check"))

    def test_approval_is_never_handed_to_an_ai_and_review_speaks_in_context(self) -> None:
        proj = self.base / "p"
        write(proj, "AGENTS.md", "# Rules\n")
        toolkit.setup(proj)
        res = toolkit.review(proj)
        self.assertEqual(res["ai_message"], "")
        self.assertNotIn("Choose", res["items"][0]["fix"])
        self.assertIn("Read the files below", res["items"][0]["fix"])
        self.assertEqual(toolkit.check(proj).get("ai_message", ""), "")

    def test_each_action_offers_the_next_step(self) -> None:
        proj = self.base / "p"
        write(proj, "a.txt", "a\n")
        self.assertEqual(toolkit.setup(proj)["go"], "check")
        self.assertEqual(toolkit.check(proj)["go"], "ready")

    def test_review_shows_the_files_and_only_approves_when_asked(self) -> None:
        proj = self.base / "p"
        write(proj, "CLAUDE.md", "# Hello rules\n")
        toolkit.setup(proj)
        git(proj, "add", "-A")
        res = toolkit.review(proj)
        self.assertIn("Hello rules", res["files"]["CLAUDE.md"])
        self.assertFalse(res["ok"] and res["status"] == "good")
        self.assertTrue(toolkit.review(proj, approve=True)["ok"])

    def test_ready_flags_a_secret_file_and_clears_a_clean_project(self) -> None:
        proj = self.base / "p"
        make_repo(proj, {"a.txt": "a\n"})
        toolkit.setup(proj, confirmed=True)
        self.assertEqual(toolkit.check(proj)["headline"], "Everything looks good")
        self.assertIn("Your checklist (gate.json) is new or changed", [i["title"] for i in toolkit.ready(proj)["items"]])
        git(proj, "add", "-A")
        git(proj, "commit", "-qm", "set up")
        self.assertEqual(toolkit.ready(proj)["headline"], "Hold on before you share")  # the check predates this commit
        toolkit.check(proj)
        self.assertEqual(toolkit.ready(proj)["headline"], "Safe to share")
        write(proj, ".env", "KEY=1\n")
        res = toolkit.ready(proj)
        self.assertFalse(res["ok"])
        self.assertIn(".env looks like a password file, key, or leftover copy", [i["title"] for i in res["items"]])

    def test_health_notices_missing_guard_stale_checks_and_a_checklist_that_fell_behind(self) -> None:
        proj = self.base / "p"
        write(proj, "a.txt", "a\n")
        toolkit.setup(proj)
        titles = lambda r: [i["title"] for i in r["items"]]  # noqa: E731
        self.assertIn("You have never run a full check", titles(toolkit.health(proj)))
        toolkit.check(proj)
        res = toolkit.health(proj)
        self.assertIn("The save guard is installed", titles(res))
        self.assertIn("Checked recently", titles(res))
        self.assertIn("Claude Code is only asked to follow your rules, not made to", titles(res))
        self.assertNotIn("ai_message", res)
        write(proj, "tests/test_a.py", "import unittest\n")
        self.assertIn("Your checklist does not cover your tests", titles(toolkit.health(proj)))
        marker = proj / ".toolkit/last-gate.json"
        info = json.loads(marker.read_text(encoding="utf-8"))
        info["time"] -= 10 * 86400
        marker.write_text(json.dumps(info), encoding="utf-8")
        self.assertTrue(any("days ago" in t for t in titles(toolkit.health(proj))))

    def test_command_line_menu_and_actions(self) -> None:
        proj = self.base / "p"
        write(proj, "a.txt", "a\n")
        done = run("toolkit.py", "setup", "--folder", str(proj), cwd=self.base)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Your project is set up", done.stdout)
        menu = run("toolkit.py", cwd=self.base, stdin="2\n")
        self.assertIn("What would you like to do?", menu.stdout)


class ReviewFixes(unittest.TestCase):
    def test_a_request_cannot_pick_a_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "p"
            write(proj, "package.json", '{"name": "x"}\n')
            before = (proj / "package.json").read_text()
            toolkit.answers_view(proj, confirmed=True, name="../../package")
            toolkit.library_view(proj, confirmed=True, name="../../package")
            self.assertEqual((proj / "package.json").read_text(), before)

    def test_a_stale_or_dirty_gate_marker_is_not_trusted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = make_repo(Path(tmp) / "p", {"gate.json": "{}"})
            marker = proj / ".toolkit" / "last-gate.json"
            marker.parent.mkdir(exist_ok=True)
            head = subprocess.run(["git", "-C", str(proj), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            good = {"time": time.time(), "head": head, "state": gate.work_state(str(proj)), "full": True, "passed": True}
            marker.write_text(json.dumps(good))
            self.assertTrue(toolkit.gate_passed(proj))
            for change in ({"head": "abc"}, {"state": "changed"}, {"time": time.time() - 7200}):
                marker.write_text(json.dumps({**good, **change}))
                self.assertFalse(toolkit.gate_passed(proj), change)


class SettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.proj = make_repo(Path(self._tmp.name) / "p", {"a.txt": "a\n"})

    def on(self, res: dict, sid: str) -> bool:
        return next(s for s in res["switches"] if s["id"] == sid)["on"]

    def test_lookups_switch_off_and_on_and_keep_other_settings(self) -> None:
        (self.proj / ".toolkit").mkdir()
        (self.proj / ".toolkit" / "lookup.json").write_text('{"tools": ["WebSearch"]}')
        self.assertTrue(self.on(toolkit.settings_view(self.proj), "prompt_hook"))
        self.assertFalse(self.on(toolkit.toggle(self.proj, "prompt_hook", False), "prompt_hook"))
        conf = json.loads((self.proj / ".toolkit" / "lookup.json").read_text())
        self.assertEqual((conf["prompt_hook"], conf["tools"]), (False, ["WebSearch"]))
        self.assertTrue(self.on(toolkit.toggle(self.proj, "prompt_hook", True), "prompt_hook"))

    def test_each_ai_tool_has_a_switch_that_edits_its_settings(self) -> None:
        res = toolkit.settings_view(self.proj)
        for agent in ("claude", "codex", "gemini"):
            self.assertFalse(self.on(res, "agent:" + agent))
        res = toolkit.toggle(self.proj, "agent:codex", True)
        self.assertTrue(self.on(res, "agent:codex") and (self.proj / ".codex" / "hooks.json").is_file())
        self.assertFalse(self.on(toolkit.toggle(self.proj, "agent:codex", False), "agent:codex"))

    def test_a_stored_tool_can_be_switched_off_and_is_then_not_offered_or_run(self) -> None:
        import library
        import answer_cache
        store = library.store_dir(self.proj, None)
        entry = {"name": "hello", "version": "1", "summary": "say hello to anyone", "tags": ["greeting"], "licence": "MIT", "files": {}, "run": ["python3", "-c", "print(1)"]}
        (store / "hello").mkdir(parents=True)
        (store / "hello" / "files").mkdir()
        (store / "hello" / "entry.json").write_text(json.dumps(entry))
        self.assertTrue(self.on(toolkit.settings_view(self.proj), "tool:hello"))
        self.assertTrue(answer_cache.find_tools(self.proj, "say hello greeting", 1))
        self.assertFalse(self.on(toolkit.toggle(self.proj, "tool:hello", False), "tool:hello"))
        self.assertFalse(answer_cache.find_tools(self.proj, "say hello greeting", 1))
        self.assertEqual(library.cmd_use(self.proj, store, "hello", []), 1)

    def test_unknown_switches_and_odd_names_are_refused(self) -> None:
        for sid in ("agent:evil", "tool:../../x", "nonsense"):
            res = toolkit.toggle(self.proj, sid, True)
            self.assertFalse(res["ok"], sid)


if __name__ == "__main__":
    unittest.main()
