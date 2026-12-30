import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from dsm.projectmap import ProjectMap


def user(uid, text, cwd, at, **extra):
    return {"type": "user", "uuid": uid, "sessionId": "s1", "cwd": str(cwd), "timestamp": at,
            "origin": {"kind": "human"}, "message": {"content": text}, **extra}


def use(tid, name, data):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": tid, "name": name, "input": data}]}}


def result(tid, text):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": tid,
                                                      "content": [{"type": "text", "text": text}]}]}}


class MapTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "setup"
        for name in ("game", "tool"):
            (self.root / name / ".git").mkdir(parents=True)
        (self.root / "WORKLOG.md").write_text("x")
        self.logs = base / "logs" / "p"
        self.logs.mkdir(parents=True)
        self.db = base / "queue.db"
        con = sqlite3.connect(self.db)
        con.execute("create table jobs(id integer primary key, cap text, args text, state text, meta text, created real)")
        t = 1766660400.0  # 2025-12-25T11:00:00Z
        con.executemany("insert into jobs values(?,?,?,?,?,?)", [
            (7, "llm.codex", '{"prompt": "draw menus"}', "needs-approval", "{}", t + 5000),
            (8, "research.follow", '{"query": "menus"}', "done", '{"leads": "7"}', t + 9000),
            (9, "sys.info", "{}", "done", "{}", t - 90000)])
        con.commit()
        con.close()
        self.log = self.logs / "s1.jsonl"
        self.write([
            user("a", "<system-reminder>no</system-reminder>fix the menus password=hunter2", self.root, "2025-12-25T11:00:00Z"),
            use("1", "Edit", {"file_path": str(self.root / "game" / "menu.py")}),
            use("2", "mcp__ccd_turn__update_plan", {"items": [{"content": "Read menu", "status": "in_progress"},
                                                               {"content": "Fix it", "status": "pending"}]}),
            use("3", "mcp__ccd_turn__update_plan", {"advance": True}),
            use("4", "Agent", {"description": "Check menu", "subagent_type": "Explore"}),
            use("5", "mcp__royal-roast-toolkit__orchestrate", {"action": "ask", "request": "draw menus"}),
            result("5", "job 7: needs approval"),
            user("b", "now the tool", self.root, "2025-12-25T12:00:00Z"),
            use("6", "Bash", {"command": 'cd "%s" && ls' % (self.root / "tool").as_posix()}),
            user("c", "note", self.root, "2025-12-25T12:30:00Z", isMeta=True),
        ])
        self.map = ProjectMap(self.logs.parent, self.db, base / "edits.json")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rows, mode="w", tail=""):
        with open(self.log, mode, encoding="utf-8", newline="\n") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows) + tail)

    def projects(self):
        return {p["name"]: p for p in self.map.build()["projects"]}

    def test_prompts_are_grouped_by_the_project_they_touched(self):
        p = self.projects()
        self.assertEqual([q["id"] for q in p["game"]["prompts"]], ["a"])
        self.assertEqual([q["id"] for q in p["tool"]["prompts"]], ["b"])
        self.assertNotIn("setup", p)

    def test_prompt_holds_its_tasks_agents_and_jobs(self):
        q = self.projects()["game"]["prompts"][0]
        self.assertEqual([(t["name"], t["status"]) for t in q["tasks"]],
                         [("Read menu", "completed"), ("Fix it", "in_progress")])
        self.assertEqual(q["agents"][0]["name"], "Check menu")
        self.assertEqual([j["id"] for j in q["jobs"]], [7, 8])  # 8 follows from 7
        self.assertEqual(q["status"], "waiting")
        self.assertTrue(q["text"].startswith("fix the menus"))
        self.assertNotIn("hunter2", q["text"])

    def test_unmatched_jobs_get_their_own_group(self):
        other = self.projects()["Not linked to a chat"]
        self.assertEqual([j["id"] for j in other["prompts"][0]["jobs"]], [9])

    def test_reads_only_new_lines_and_waits_for_a_whole_line(self):
        self.map.build()
        half = json.dumps(user("d", "more", self.root / "tool", "2025-12-25T13:00:00Z"))
        self.write([], "a", half[:20])
        self.assertEqual(len(self.projects()["tool"]["prompts"]), 1)
        self.write([], "a", half[20:] + "\n")
        self.assertEqual([q["id"] for q in self.projects()["tool"]["prompts"]], ["b", "d"])

    def test_edits_are_saved_apart_and_can_be_undone(self):
        self.map.edit({"op": "set", "id": "q:a", "name": "Menus", "status": "Done"})
        self.map.edit({"op": "add", "parent": "q:a", "name": "Ask a friend"})
        doc = self.map.build()["edits"]
        self.assertEqual(doc["nodes"]["q:a"]["name"], "Menus")
        self.assertEqual(doc["added"][0]["parent"], "q:a")
        self.assertEqual(self.map.edit({"op": "undo"})["added"], [])
        with self.assertRaises(ValueError):
            self.map.edit({"op": "boom"})
        with self.assertRaises(ValueError):
            self.map.edit({"op": "set", "id": "nope", "name": "x"})


if __name__ == "__main__":
    unittest.main()
