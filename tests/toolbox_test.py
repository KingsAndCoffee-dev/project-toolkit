import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import toolbox  # noqa: E402

REUSABLE = '''"""Count lines in every file of one kind under a folder."""
import sys
from pathlib import Path

kind = sys.argv[1]
total = 0
for path in Path(".").rglob("*." + kind):
    total += len(path.read_text(errors="replace").splitlines())
print("lines:", total)
'''
ONE_OFF = '''from pathlib import Path
p = Path("C:/Users/someone/project/ui/app.js")
t = p.read_text()
t = t.replace("old", "new")
t = t.replace("a", "b")
t = t.replace("c", "d")
t = t.replace("e", "f")
p.write_text(t)
'''


def use(name, tool, **given):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": name, "name": tool, "input": given}]}}


class ToolboxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        os.environ["DSM_HOME"] = str(self.home)

    def tearDown(self):
        os.environ.pop("DSM_HOME", None)
        self.tmp.cleanup()

    def transcript(self, *lines):
        path = self.home / "chat.jsonl"
        path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
        return path

    def test_reusable_script_becomes_a_tool_and_runs(self):
        toolbox.capture(self.transcript(use("1", "Write", file_path=str(self.home / "count.py"), content=REUSABLE)))
        made = toolbox.auto_tools()
        self.assertEqual(len(made), 1)
        self.assertIn("Count lines", made[0]["use_when"])
        (self.home / "x.txt").write_text("a\nb\n")
        code, out = toolbox.run(made[0]["name"], "txt", cwd=self.home, changes=False)
        self.assertEqual((code, out.strip().splitlines()[-1]), (0, "lines: 2"))

    def test_one_off_script_is_recorded_with_a_reason(self):
        command = f"python - <<'EOF'\n{ONE_OFF}EOF"
        chat = self.transcript(use("1", "Bash", command=command, description="Swap words in the app script"))
        toolbox.capture(chat)
        toolbox.capture(chat)  # a second Stop must not count it twice
        self.assertEqual(toolbox.auto_tools(), [])
        (row,) = toolbox.not_made()
        self.assertEqual(row["what"], "Swap words in the app script")
        self.assertIn("one file", row["why"])
        self.assertEqual(row["times"], 1)

    def test_person_can_make_or_dismiss_a_recorded_one(self):
        command = f"python - <<'EOF'\n{ONE_OFF}EOF"
        toolbox.capture(self.transcript(use("1", "Bash", command=command, description="Swap words")))
        toolbox.decide(toolbox.not_made()[0]["id"], "make")
        self.assertEqual(toolbox.not_made(), [])
        (tool,) = toolbox.auto_tools()
        self.assertTrue(tool["changes"])  # it writes a file, so it asks first
        code, out = toolbox.run(tool["name"], "", changes=False)
        self.assertEqual(code, 2)
        self.assertIn("tool_run_change", out)
        toolbox.decide(tool["name"], "remove")
        self.assertEqual(toolbox.auto_tools(), [])

    def test_reading_commands_and_secrets_are_not_kept(self):
        key = "sk-" + "a1B2" * 12
        toolbox.capture(self.transcript(
            use("1", "Bash", command="cd x; ls; grep -n a b | head", description="Look"),
            use("2", "Write", file_path=str(self.home / "s.py"), content=REUSABLE + f"KEY = '{key}'\n")))
        self.assertEqual(toolbox.auto_tools() + toolbox.not_made(), [])

    def test_project_edit_is_not_a_tool_and_only_pure_readers_run_unasked(self):
        edit = ONE_OFF.replace("C:/Users/someone/project/ui/app.js", "ui/app.js")
        toolbox.capture(self.transcript(use("1", "Bash", command=f"python - <<'EOF'\n{edit}EOF", description="Edit app")))
        self.assertEqual(toolbox.auto_tools(), [])
        self.assertFalse(toolbox._changes(REUSABLE, ".py"))
        for bad in ("import shutil\n", "import os\n", "open('x', 'w')\n", "p.replace(q)\n", "exec(s)\n"):
            self.assertTrue(toolbox._changes(REUSABLE + bad, ".py"), bad)

    def test_shelf_approval_cannot_be_run(self):
        code, out = toolbox.run("library.py", "approve thing", changes=True)
        self.assertEqual(code, 2)
        self.assertIn("person", out)

    def test_registry_tools_are_listed_and_found(self):
        names = {t["name"] for t in toolbox.tools()}
        self.assertIn("registry.py", names)
        self.assertIn("registry.py", [t["name"] for t in toolbox.find("register a new tool in the registry")])



class ChoreToolsTest(unittest.TestCase):
    def test_worklog_line_goes_on_top_and_chats_and_jobs_are_readable(self):
        import sqlite3

        import chat_search
        import queue_jobs
        import worklog_add

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "WORKLOG.md"
            log.write_text("# log\n\n## Changelog\n- old\n", encoding="utf-8")
            worklog_add.add(log, "new  thing")
            self.assertRegex(log.read_text(encoding="utf-8"), r"## Changelog\n- \d{4}-\d\d-\d\d new thing\n- old")
            (root / "p").mkdir()
            (root / "p" / "c.jsonl").write_text(json.dumps({"message": {"content": "where is the purple button"}}) + "\n", encoding="utf-8")
            self.assertIn("purple button", chat_search.search("purple button", root=root)[0])
            con = sqlite3.connect(root / "q.db")
            con.execute("create table jobs (id, state, cap, worker, error, output)")
            con.execute("insert into jobs values (7, 'done', 'llm.local', 'msi', '', 'hi')")
            con.commit()
            con.close()
            self.assertEqual(queue_jobs.rows(root / "q.db"), ["#7 done llm.local on msi"])


if __name__ == "__main__":
    unittest.main()
