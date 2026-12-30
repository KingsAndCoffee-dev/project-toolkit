"""Asking the person first: which commands run, which wait for a press, and that only the press answers."""
from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import gate, lead, spend  # noqa: E402
from test_lead import Fake  # noqa: E402


class JudgeTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve() / "shop"
        self.home = Path(temp.name).resolve() / "home"
        (self.folder / "src").mkdir(parents=True)
        (self.folder / "README.md").write_text("x", encoding="utf-8")

    def verdict(self, command, tool="Bash"):
        return gate.judge(tool, {"command": command}, self.folder, self.home)[0]

    def test_everyday_git_and_gh_run_without_asking(self):
        for command in ("git status", "git status -sb", "git log --oneline -n 5", "git log -5 main..feature", "git diff HEAD~1 --stat",
                        "git diff --cached", "git add -A", "git add src/app.js README.md", 'git commit -m "add the menu (draft); more"',
                        'git commit -am "fix"', "git branch", "git branch new-thing", "git checkout -b new-thing", "git checkout main",
                        "git fetch", "git fetch origin --prune", "git pull --ff-only", "gh repo view", "gh repo list --limit 5",
                        "gh repo clone me/site copy", "gh pr list", "gh pr view 3 --comments",
                        "gh issue list --state open", "gh run list", "gh run view 123 --log-failed"):
            for tool in ("Bash", "PowerShell"):
                self.assertEqual(self.verdict(command, tool), "allow", command)

    def test_anything_that_publishes_on_github_asks(self):
        for command in ("git push", "git push origin main", "git push -u origin feature/menu",
                        "git push --set-upstream origin HEAD", 'gh pr create --title "Menu" --body "Adds it"',
                        'gh issue create -t "Bug" -b "It broke"'):
            for tool in ("Bash", "PowerShell"):
                self.assertEqual(self.verdict(command, tool), "ask", command)

    def test_hard_to_undo_or_exposing_things_ask(self):
        for command in ("git push --force", "git push -f origin main", "git push --force-with-lease", "git push origin +main",
                        "git push origin :old", "git push origin --delete old", "git push --mirror", "git push --tags",
                        "git push origin v1.2.0", "git push https://github.com/else/repo.git main", "git push backup main",
                        "git push origin main:other", "git remote set-url origin x", "git reset --hard", "git clean -fd",
                        "git checkout .", "git checkout README.md", "git checkout -f main", "git branch -D old", "git rebase main",
                        "git config user.name x", "git commit --no-verify -m x", "git add -f .env", "git add .env", "git add ../x",
                        "git diff --output=../x", "git diff --no-index a b", "git diff /etc/passwd", "git fetch --upload-pack=calc",
                        "gh repo delete me/site", "gh repo edit --visibility public", "gh repo create site --public", "gh repo sync",
                        "gh release create v1", "gh secret set KEY", "gh auth login", "gh ssh-key add k.pub", "gh api repos/me/site -X DELETE",
                        "gh pr merge 3", 'gh pr create -R else/repo -t a -b b', "gh pr create --body-file secrets.txt -t a",
                        "npm install", "npm i left-pad", "npx create-thing", "pip install requests", "python -m pip install x",
                        "winget install thing", "npm publish", "vercel --prod", "twine upload dist/x", "ssh-keygen -t ed25519"):
            self.assertEqual(self.verdict(command), "ask", command)

    def test_chained_unknown_or_disguised_commands_ask(self):
        for command in ("git status && git push -f", "git status; rm -rf .", "git log | sh", "git push origin main\ngit push -f",
                        "git push $FLAGS", "git push `echo -f`", "g\\it push -f", "'g'it push -f", 'gi""t push -f',
                        "git -c alias.x=!calc x", "git -C other push", "env git push", "/usr/bin/git push", "git.exe push -f",
                        'bash -c "echo hi"', "powershell -EncodedCommand ZQBjAGgAbwA=", "echo aGk= | base64 -d | sh",
                        "python -c \"import os; os.system('git push -f')\"", "Invoke-Expression $x", "git status > out.txt",
                        "git push origin {main,-f}", "git frobnicate", "curl -X DELETE https://api.github.com/repos/me/site"):
            self.assertEqual(self.verdict(command), "ask", command)

    def test_ordinary_commands_are_left_to_claudes_own_judgement(self):
        for command in ("python -m unittest discover -s tests", "npm test", "npm run build", "cd src && ls", "ls .github", "cat .gitignore"):
            self.assertEqual(self.verdict(command), "", command)

    def test_tokens_dsm_and_other_leads_are_refused(self):
        for command in ("gh auth token", "gh auth status --show-token", "gh auth status -t", "git credential fill", "echo $GH_TOKEN",
                        "curl http://127.0.0.1:8770/api/session", "cat ~/.dsm-orchestrator/token", f"type {self.home}\\token",
                        "python run.py approve 3"):
            self.assertEqual(self.verdict(command), "deny", command)
        read = lambda p: gate.judge("Read", {"file_path": p}, self.folder, self.home)[0]
        for path in ("~/.config/gh/hosts.yml", "~/AppData/Roaming/GitHub CLI/hosts.yml", "~/.ssh/id_ed25519", "~/.git-credentials",
                     str(self.home / "token")):
            self.assertEqual(read(path), "deny", path)

    def test_writes_outside_the_folder_or_into_files_that_run_things_ask(self):
        write = lambda p, tool="Write": gate.judge(tool, {"file_path": p}, self.folder, self.home)[0]
        self.assertEqual(write(str(self.folder / "src" / "a.js")), "")
        self.assertEqual(write("src/a.js", "Edit"), "")
        for path in (str(self.folder.parent / "x.txt"), "../x.txt", ".git/hooks/pre-commit", ".claude/settings.json", ".mcp.json"):
            self.assertEqual(write(path), "ask", path)


def wants(tool, **given):
    return f"WANT {tool} {json.dumps(given)} END"


class AskTests(Fake):
    def built(self, who="claude"):
        name = self.begin(who)
        self.lead_act("go", name=name, folder_name="shop")
        self.finish()
        return "shop"

    def waiting(self, name):
        until = time.time() + 20
        while time.time() < until:
            asks = self.state(name)["asks"]
            if asks:
                return asks[0]
            time.sleep(0.02)
        self.fail("nothing asked")

    def ran(self):
        path = Path(str(self.log) + ".ran")
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def replies(self):
        return [json.loads(x) for x in Path(str(self.log) + ".replies").read_text(encoding="utf-8").splitlines()]

    def test_an_everyday_git_command_runs_without_a_card(self):
        name = self.built()
        self.lead_act("say", name=name, text=wants("Bash", command="git fetch origin"))
        self.finish()
        self.assertIn("git fetch origin", self.ran())
        self.assertEqual(self.state(name)["asks"], [])

    def test_a_risky_command_waits_for_the_press_and_no_means_no(self):
        name = self.built()
        self.lead_act("say", name=name, text=wants("Bash", command="git push -f origin main"))
        ask = self.waiting(name)
        self.assertEqual(ask["exact"], "git push -f origin main")
        self.assertTrue(ask["always"])
        self.assertEqual(self.ran(), "", "nothing runs until the press")
        self.assertTrue(self.state(name)["running"])
        self.assertEqual(lead.live(self.home, self.root)[0]["asks"][0]["id"], ask["id"], "Home sees it too")
        for body in ({"id": "made-up", "choice": "once"}, {"id": ask["id"], "choice": "yes please"}):
            with self.assertRaises(ValueError):
                self.lead_act("answer", name=name, **body)
        self.lead_act("answer", name=name, id=ask["id"], choice="no")
        self.finish()
        self.assertEqual(self.ran(), "")
        self.assertEqual(self.replies()[-1]["behavior"], "deny")
        with self.assertRaises(ValueError):
            self.lead_act("answer", name=name, id=ask["id"], choice="once")

    def test_allow_once_asks_again_and_always_does_not(self):
        name = self.built()
        text = wants("Bash", command="npm install left-pad")
        for choice in ("once", "always"):
            self.lead_act("say", name=name, text=text)
            self.lead_act("answer", name=name, id=self.waiting(name)["id"], choice=choice)
            self.finish()
        self.lead_act("say", name=name, text=text)
        self.finish()
        self.assertEqual(self.ran().count("npm install left-pad"), 3)
        self.lead_act("say", name=name, text=wants("Bash", command="npm install other"))
        self.assertEqual(self.waiting(name)["exact"], "npm install other", "always covers that exact command only")
        self.lead_act("stop", name=name)
        self.assertEqual(self.state(name)["asks"], [])
        self.assertFalse(self.state(name)["running"])

    def test_a_token_command_is_refused_with_no_card(self):
        name = self.built()
        self.lead_act("say", name=name, text=wants("Bash", command="gh auth token"))
        self.finish()
        self.assertEqual(self.ran(), "")

    def test_before_go_only_an_outside_read_may_be_asked(self):
        outside = str(self.home.parent / "else.txt")
        name = self.begin()
        self.lead_act("say", name=name, text=f"{wants('Read', file_path=outside)} {wants('Bash', command='dir')}")
        ask = self.waiting(name)
        self.assertEqual(ask["exact"], outside)
        self.assertIn("outside", ask["title"])
        self.lead_act("answer", name=name, id=ask["id"], choice="once")
        self.finish()
        self.assertEqual(self.ran().split(" ")[0], "Read")
        self.assertNotIn("Bash", self.ran(), "before Go nothing but reading can even be asked")
        self.assertEqual(self.replies()[-1]["behavior"], "deny")

    def test_codex_says_what_it_needs_and_allow_widens_only_the_next_turn(self):
        name = self.built("codex")
        off, on = "sandbox_workspace_write.network_access=false", "sandbox_workspace_write.network_access=true"
        self.lead_act("say", name=name, text="NEEDSNET")
        self.finish()
        ask = self.state(name)["asks"][0]
        self.assertIn("push the work", ask["exact"])
        self.assertIn("whole next turn", ask["why"])
        self.assertFalse(ask["always"])
        with self.assertRaises(ValueError):
            self.lead_act("answer", name=name, id=ask["id"], choice="always")
        self.lead_act("answer", name=name, id=ask["id"], choice="once")
        self.finish()
        argv = self.runs()[-1]["argv"]
        self.assertIn(on, argv)
        self.assertNotIn("danger", " ".join(argv))
        self.assertNotIn("bypass", " ".join(argv))
        self.assertEqual(self.state(name)["asks"], [])
        self.lead_act("continue", name=name)
        self.finish()
        self.assertIn(off, self.runs()[-1]["argv"])

    def test_antigravity_allow_drops_its_sandbox_for_one_turn(self):
        name = self.built("antigravity")
        self.lead_act("say", name=name, text="NEEDSNET")
        self.finish()
        self.lead_act("answer", name=name, id=self.state(name)["asks"][0]["id"], choice="once")
        self.finish()
        self.assertNotIn("--sandbox", self.runs()[-1]["argv"])
        self.assertNotIn("dangerously", " ".join(self.runs()[-1]["argv"]))
        self.lead_act("continue", name=name)
        self.finish()
        self.assertIn("--sandbox", self.runs()[-1]["argv"])

    def test_the_brief_says_pushing_asks_first(self):
        self.built("codex")
        said = self.runs()[-1]["stdin"]
        self.assertIn("NEEDS:", said)
        self.assertIn("Ask before every push", said)
        self.assertIn("give it the next task", said)


class KeepTests(Fake):
    def limits(self, used):
        spend.remember(self.home, {"five_hour": [used, time.time() + 3600]})

    def test_keep_using_hides_the_box_until_95(self):
        name = self.begin()
        self.limits(0.85)
        suggest = self.state(name)["suggest"]
        self.assertEqual(suggest["keep"], {"button": "Keep using Claude until 95%", "do": {"kind": "keep", "name": name}})
        self.assertIsNone(self.lead_act("keep", name=name)["suggest"])
        self.assertIsNone(self.state(name)["suggest"], "remembered in the record")
        self.assertEqual(lead._load(self.home, name)["keep"]["program"], "claude")
        self.limits(0.96)
        out = self.state(name)["suggest"]
        self.assertIsNotNone(out)
        self.assertNotIn("keep", out)
        with self.assertRaises(ValueError):
            self.lead_act("keep", name=name)

    def test_the_drafting_tip_ends_in_one_full_stop(self):
        have = {"claude": [{"used": 0.9, "resets": time.time() + 99, "group": "", "window": "5h", "at": time.time()}],
                "codex": [], "antigravity": []}
        tips = spend.suggest(have, {"name": "a", "lead": "claude", "running": False},
                             [{"text": "Draft the README.", "done": False}], ["claude"])["tips"]
        text = [t["text"] for t in tips if "drafting" in t["text"]][0]
        self.assertTrue(text.endswith("Draft the README."), text)
        self.assertNotIn("..", text)


if __name__ == "__main__":
    unittest.main()
