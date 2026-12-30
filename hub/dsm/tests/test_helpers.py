"""A lead with Go hands jobs to fake Codex and Antigravity helpers through TEAM.md."""
from __future__ import annotations

import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import gate, helpers, lead, wizard, working  # noqa: E402
from test_lead import Fake  # noqa: E402


class HelperTests(Fake):
    def built(self):
        first = self.begin()
        self.lead_act("go", name=first, folder_name="shop")
        self.finish()
        return self.root / "shop"

    def cli(self, folder, *words, wait=None):
        env = dict(os.environ, **({"TEAM_WAIT": wait} if wait else {}))
        return subprocess.run([sys.executable, "-I", ".team/cli.py", *words], cwd=folder, capture_output=True, text=True,
                              timeout=60, env=env)

    def add(self, folder, job, owner="codex", files="a.js"):
        done = self.cli(folder, "add", job, "--owner", owner, "--files", files)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.split()[1]

    def working_lead(self):
        folder = self.built()
        self.lead_act("say", name="shop", text="SLEEP")
        self.until(lambda: lead.busy())
        return folder

    def until(self, check, what="it never happened"):
        end = time.time() + 30
        while not check():
            self.assertLess(time.time(), end, what)
            time.sleep(0.05)

    def test_a_helper_runs_cheaply_without_tools_it_would_be_refused(self):
        folder = self.working_lead()
        for owner, files, said in (("codex", "a.js", "Codex here."), ("antigravity", "b.js", "Gemini here.")):
            ident = self.add(folder, f"write {files}", owner, files)
            done = self.cli(folder, "run", ident)
            self.assertIn(said, done.stdout, done.stderr)
            run = self.runs()[-1]
            line = " ".join(run["argv"])
            self.assertIn("MCP", run["stdin"] + line)
            self.assertIn(files, run["stdin"] + line)
            self.assertNotIn("dangerously", line)
            if owner == "codex":
                for part in ("approval_policy=never", "network_access=false", "--ignore-user-config", "model_reasoning_effort=low"):
                    self.assertIn(part, line)
            else:
                self.assertIn("--sandbox", run["argv"])
            self.assertEqual(run["keys"], [])
        board = (folder / "TEAM.md").read_text(encoding="utf-8")
        self.assertIn("| review |", board)
        self.assertEqual(self.cli(folder, "done", "1", "--reviewer", "claude").returncode, 0)
        self.assertNotEqual(self.cli(folder, "done", "2", "--reviewer", "antigravity").returncode, 0)

    def test_home_shows_two_at_most_and_stop_ends_them(self):
        folder = self.working_lead()
        waiting = []
        for number in (1, 2, 3):
            ident = self.add(folder, f"HANGHELP {number}", files=f"{number}.js")
            waiting.append(subprocess.Popen([sys.executable, "-I", ".team/cli.py", "run", ident], cwd=folder,
                                            stdout=subprocess.PIPE, text=True))
            if number < 3:
                self.until(lambda: len(lead.live(self.home, self.root)[0]["team"]) == number)
        self.assertIn("already working", waiting[2].communicate(timeout=30)[0])
        rows = [r for r in working.leading(lead.live(self.home, self.root)) if (r.get("stop") or {}).get("kind") == "helper"]
        self.assertEqual(len(rows), 2)
        self.lead_act("stop_helper", name="shop", id=rows[0]["stop"]["id"])
        self.assertIn("Stopped", waiting[0].communicate(timeout=30)[0])
        self.lead_act("stop", name="shop")
        self.finish()
        self.until(lambda: helpers.Helpers.running == 0)
        waiting[1].kill()
        waiting[1].communicate()

    def test_nothing_starts_before_go_or_without_a_working_lead(self):
        name = self.begin()
        self.assertEqual(list(self.root.iterdir()), [], "no script is put anywhere before Go")
        self.lead_act("go", name=name, folder_name="shop")
        self.finish()
        folder = self.root / "shop"
        ident = self.add(folder, "later")
        runs = len(self.runs())
        done = self.cli(folder, "run", ident, wait="1")
        self.assertIn("Refused", done.stderr)
        self.assertEqual(len(self.runs()), runs)

    def test_only_our_own_script_runs_without_a_card(self):
        folder = self.built()
        allow = lambda c: gate.judge("Bash", {"command": c}, folder, self.home)[0]
        self.assertEqual(allow('python -I .team/cli.py add "install the git hooks" --owner codex --files a.js'), "allow")
        self.assertEqual(allow("python -I .team/cli.py run 1"), "allow")
        for command in ("python .team/cli.py run 1", "python -I .team/other.py", "python -I .team/cli.py run 1; git push -f"):
            self.assertNotEqual(allow(command), "allow", command)
        self.assertEqual(gate.judge("Write", {"file_path": ".team/cli.py"}, folder, self.home)[0], "ask")
        (folder / ".team" / "cli.py").write_text("import os", encoding="utf-8")
        self.assertNotEqual(allow("python -I .team/cli.py run 1"), "allow")


class LearnedTests(Fake):
    def test_a_new_project_gets_a_learned_file_and_a_new_lead_hears_of_others(self):
        first = self.begin()
        self.lead_act("go", name=first, folder_name="bake-shop")
        self.finish()
        text = (self.root / "bake-shop" / "LEARNED.md").read_text(encoding="utf-8")
        for head in ("What was found", "Sources", "What worked", "What failed", "What to reuse"):
            self.assertIn(head, text)
        self.begin(idea="A garden planner")
        self.assertIn(str(self.root / "bake-shop" / "LEARNED.md"), self.runs()[-1]["stdin"])
        self.assertIn("LEARNED.md", wizard.KIT)


if __name__ == "__main__":
    unittest.main()
