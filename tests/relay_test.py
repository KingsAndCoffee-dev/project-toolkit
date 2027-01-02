"""Offline CLI tests. No model, browser, live quota or real user log access."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import _outcomes
import _relay
import ai_router
import orchestrator
import usage_radar as radar

run_command = _relay.run_command


def finished(output="worker output", code=0):
    return subprocess.CompletedProcess([], code, output, "")


class RelayTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.tmp = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.tmp / "Developer" / "sample"
        self.repo.mkdir(parents=True)
        stack.callback(os.chdir, Path.cwd())
        os.chdir(self.repo)
        self.jobs = self.tmp / "jobs"
        stack.enter_context(
            patch.dict(
                os.environ,
                HOME=str(self.tmp),
                AI_JOBS_DIR=str(self.jobs),
                AI_DISPATCH_OUTCOME_DIR=str(self.tmp / "logs"),
                AI_DISPATCH_STATE_DIR=str(self.tmp / "state"),
                AI_SINGLE_ENGINE="",
                AI_DISPATCH_ALLOW_AGY_CODING="",
            )
        )
        self.providers = {
            name: {
                "installed": True,
                "status": "ok",
                "five_hour_used_pct": 25,
                "weekly_used_pct": 25,
                "recent_jobs": 0,
            }
            for name in ("claude", "codex", "agy")
        }
        self.snapshot = stack.enter_context(
            patch.object(radar, "collect_snapshot", return_value={"providers": self.providers})
        )
        stack.enter_context(patch.object(radar, "record_dispatch"))
        os.environ.pop("AI_RELAY_TIMEOUT", None)
        self.worker = stack.enter_context(patch.object(_relay, "run_command", return_value=finished()))

    def cli(self, *args, code=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            actual = ai_router.main(list(args))
        self.assertEqual(actual, code, output.getvalue())
        return json.loads(output.getvalue()) if "--json" in args else output.getvalue()

    def new(self, *flags, task="Implement sample widget"):
        result = self.cli(
            "relay",
            "new",
            "--task",
            task,
            "--done",
            "widget works",
            "--test",
            "python3 -m unittest",
            *flags,
            "--json",
        )
        self.job = result["job"]
        self.folder = Path(result["path"])
        self.assertEqual(self.jobs / self.job, self.folder)

    def status(self):
        return self.cli("relay", "status", self.job, "--json")

    def step(self, *flags, code=0):
        return self.cli("relay", "next", self.job, *flags, "--json", code=code)

    def outcomes(self):
        return [json.loads(line) for line in _outcomes.path().read_text().splitlines()]

    def test_notes_during_stage_reach_next_worker_without_changing_status(self):
        self.new()
        job = self.folder / "job.md"
        original = job.read_text()
        status = self.folder / "status.json"

        def during_plan(cmd, **kwargs):
            self.assertFalse(any("Check edge cases" in arg for arg in cmd))
            before = status.read_bytes()
            result = self.cli("relay", "note", self.job, "Check edge cases", "--json")
            self.assertEqual((result["state"], result["stage"]), ("open", "plan"))
            self.assertEqual(status.read_bytes(), before)
            return finished("plan complete")

        self.worker.side_effect = during_plan
        self.step()
        self.worker.side_effect = None
        before = status.read_bytes()
        self.cli("relay", "note", str(self.folder), "Also cover\r\nempty input")
        self.assertEqual(status.read_bytes(), before)
        amended = job.read_text()
        self.assertTrue(amended.startswith(original))
        self.assertEqual(amended.count("## Amendments"), 1)
        lines = amended.split("## Amendments\n")[1].splitlines()
        self.assertEqual(len(lines), 2)
        stamp = r"^- \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d: "
        self.assertRegex(lines[0], stamp + "Check edge cases$")
        self.assertRegex(lines[1], stamp + "Also cover empty input$")
        self.step()
        self.assertIn(amended, self.worker.call_args.args[0][-1])
        self.assertNotIn("Check edge cases", _outcomes.path().read_text())

    def test_note_in_existing_section_and_stopped_states(self):
        self.new()
        job = self.folder / "job.md"
        job.write_text(job.read_text() + "\n## Amendments\n- earlier\n\n## More\nKeep this.\n")
        status = self.folder / "status.json"
        for state in ("failed", "waiting-for-stephen"):
            with self.subTest(state=state):
                status.write_text(json.dumps(dict(self.status(), state=state)))
                before = status.read_bytes()
                self.assertIn(state, self.cli("relay", "note", self.job, "Check " + state))
                self.assertEqual(status.read_bytes(), before)
                section, rest = job.read_text().split("## More")
                self.assertIn("Check " + state, section.split("## Amendments")[1])
                self.assertEqual(rest, "\nKeep this.\n")
        self.worker.assert_not_called()

    def test_note_rejects_unknown_jobs_and_unsafe_input_before_writing(self):
        self.new()
        before = {p: p.read_bytes() for p in self.folder.iterdir()}
        self.assertIn("Unknown job", self.cli("relay", "note", "missing", "Update docs", code=1))
        self.cli("relay", "note", self.job, " \n ", code=1)
        self.cli("relay", "note", self.job, "Check", "--ui", code=1)
        self.cli("relay", "note", "--new", "Check", "--test", "git push", code=1)
        for text in (
            "password=sample",
            "API_KEY=demo",
            "ACCESS_TOKEN=demo",
            "Bearer example",
            "sk-" + "x" * 20,
            "confidential details",
        ):
            with self.subTest(text=text):
                for args in (
                    (self.job, text),
                    ("--new", text),
                    ("--new", "Check", "--test", text),
                    ("--new", "Check", "--done", text),
                ):
                    error = self.cli("relay", "note", *args, code=1)
                    self.assertIn("sensitive", error)
                    self.assertNotIn(text, error)
        self.assertEqual(list(self.jobs.iterdir()), [self.folder])
        self.assertEqual(before, {p: p.read_bytes() for p in self.folder.iterdir()})
        self.assertFalse(_outcomes.path().exists())

    def test_note_new_separate_job_and_gate_only(self):
        self.new()
        original = self.folder
        before = {p: p.read_bytes() for p in original.iterdir()}
        result = self.cli("relay", "note", "--new", "Check docs", "--json")
        self.job, self.folder = result["job"], Path(result["path"])
        self.assertNotEqual(original, self.folder)
        self.assertEqual(before, {p: p.read_bytes() for p in original.iterdir()})
        self.assertEqual(self.status()["task"], "Check docs")
        self.assertEqual(self.status()["test"], "")
        self.assertIn("Stephen confirms the result", (self.folder / "job.md").read_text())
        self.assertIn("mid-work comment", (self.folder / "handoff.md").read_text())
        self.step()
        self.step()
        self.worker.return_value = finished("Verdict: pass")
        self.assertEqual(self.step()["next"], "gate")
        self.worker.reset_mock()
        self.assertEqual(self.step()["state"], "waiting-for-stephen")
        self.worker.assert_called_once()
        self.assertEqual(
            self.worker.call_args.args[0], ["python3", str(Path(_relay.__file__).with_name("gate.py"))]
        )
        self.assertNotIn("## Tests", (self.folder / "05-gate.md").read_text())
        self.assertIn("mid-work comment", (self.folder / "handoff.md").read_text())

    def test_note_new_options_and_regular_new_requires_test(self):
        path = self.cli(
            "relay", "note", "--new", "Check layout", "--done", "Fits", "--test", "python3 check.py", "--ui"
        ).strip()
        folder = Path(path)
        self.assertIn("## Done\nFits", (folder / "job.md").read_text())
        self.assertTrue((folder / "04-qa.md").exists())
        self.assertEqual(self.cli("relay", "status", path, "--json")["test"], "python3 check.py")
        self.cli("relay", "new", "--task", "Check", "--done", "Fits", "--test", "", code=1)

    def test_readable_and_sensitive_job_names(self):
        self.new(task="Fix: Widget_2 / parser... Reject MALFORMED inputs now!")
        self.assertRegex(self.job, r"^\d{4}-\d\d-\d\d-fix-widget-2-parser-reject-malformed$")
        self.new(task="A" * 500)
        self.assertLessEqual(len(self.job), 100)
        self.new(task="!!!")
        self.assertTrue(self.job.endswith("-job"))
        self.new("--sensitive")
        first = self.job
        self.new(task="Update private widget")
        self.assertNotEqual(first, self.job)
        for job in (first, self.job):
            self.assertRegex(job, r"^\d{4}-\d\d-\d\d-private-[a-f0-9]{12}$")

    def test_new_requires_project_directory(self):
        args = ("relay", "new", "--task", "check", "--done", "done", "--test", "true")
        outside = self.tmp / "Developer-other"
        outside.mkdir()
        for directory in (Path("/"), self.tmp, outside):
            with self.subTest(directory=directory):
                os.chdir(directory)
                self.assertIn("Git working tree", self.cli(*args, code=1))
        self.assertFalse(self.jobs.exists())
        subprocess.run(["git", "init", "-q"], check=True)
        child = outside / "subdirectory"
        child.mkdir()
        os.chdir(child)
        self.new()
        self.assertEqual(self.status()["repo"], str(child))

    def test_build_git_guard(self):
        subprocess.run(["git", "init", "-q"], check=True)
        git = self.repo / ".git"
        hook = git / "hooks" / "example"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("original")
        child = self.repo / "src"
        child.mkdir()
        os.chdir(child)
        for name, path, contents in (
            ("hooks", hook, "modified"),
            ("config", git / "config", (git / "config").read_text() + "\n# changed\n"),
            ("HEAD", git / "HEAD", "ref: refs/heads/alternate\n"),
        ):
            with self.subTest(name=name):
                self.new()
                self.step()

                def change(*args, path=path, contents=contents, **kwargs):
                    path.write_text(contents)
                    return finished("builder response")

                self.worker.side_effect = change
                result = self.step(code=1)
                self.worker.side_effect = None
                self.assertEqual(result["state"], "failed")
                self.assertNotEqual(result["git_before"], result["git_after"])
                self.assertIn(name, result["note"])
                self.assertIn(name, (self.folder / "02-build.md").read_text())
                self.assertFalse(self.outcomes()[-1]["exit_ok"])
        self.new()
        self.step()

        def edit_source(*args, **kwargs):
            Path("sample").write_text("ok")
            return finished()

        self.worker.side_effect = edit_source
        result = self.step()
        self.assertEqual(result["git_before"], result["git_after"])
        self.assertEqual(result["next"], "review")

    def test_build_guard_checks_head_hash_even_after_timeout(self):
        self.new()
        self.step()
        self.worker.side_effect = subprocess.TimeoutExpired(["worker", "hidden prompt"], 1)
        with patch.object(_relay, "git_state", side_effect=[{"HEAD": "abc"}, {"HEAD": "def"}]):
            self.assertEqual(self.step(code=1)["state"], "failed")
        note = (self.folder / "02-build.md").read_text()
        self.assertIn("timed out", note)
        self.assertIn("HEAD", note)
        self.assertNotIn("hidden prompt", note)

    def test_timeout_override_and_gate_failure(self):
        self.new()
        with patch.dict(os.environ, AI_RELAY_TIMEOUT="2.5"):
            self.step()
            self.assertEqual(self.worker.call_args.kwargs["timeout"], 2.5)
            self.step()
            self.worker.return_value = finished("Verdict: pass")
            self.step()
            self.worker.side_effect = subprocess.TimeoutExpired("test", 2.5)
            self.assertEqual(self.step(code=1)["state"], "failed")
            self.assertTrue(0 < self.worker.call_args.kwargs["timeout"] <= 2.5)
        self.assertEqual(self.worker.call_count, 4)
        self.assertIn("timed out", self.status()["history"][-1]["note"])
        self.assertIn("timed out", (self.folder / "05-gate.md").read_text())
        self.assertEqual(self.outcomes()[-1]["tests"], "fail")

    def test_actual_shell_timeout(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            run_command("sleep 10 && echo done", timeout=0.1)

    def test_qa_requires_leading_pass(self):
        for output in (
            "visual done",
            "Verdict: fail",
            "intro\nVerdict: pass",
            "Verdict: pass-ish",
            "",
        ):
            with self.subTest(output=output):
                self.new("--ui")
                self.step()
                self.step()
                self.worker.return_value = finished("Verdict: pass")
                self.step()
                self.worker.return_value = finished(output)
                self.assertEqual(self.step(code=1)["state"], "failed")
                self.assertEqual(self.status()["stage"], "qa")
                self.assertEqual(self.status()["review_loops"], 0)
                self.assertIn("Verdict: pass", self.worker.call_args.args[0][2])

    def test_new_status_git_and_dry_run(self):
        (self.tmp / ".git").mkdir()
        self.new()
        self.assertEqual((self.jobs / ".gitignore").read_text().strip(), "*")
        self.assertEqual(
            {p.name for p in self.folder.iterdir()},
            {
                "job.md",
                "status.json",
                "handoff.md",
                "01-plan.md",
                "02-build.md",
                "03-review.md",
                "05-gate.md",
            },
        )
        self.assertIn(
            f"ai-dispatch relay next {self.job}",
            (self.folder / "handoff.md").read_text(),
        )
        self.assertIn("widget works", (self.folder / "job.md").read_text())
        self.assertIn("Attempts", self.cli("relay", "status", str(self.folder)))
        state = self.status()
        self.assertEqual(self.step("--dry-run")["worker"], "claude")
        self.providers["claude"]["weekly_used_pct"] = 85
        self.assertEqual(self.step("--dry-run")["worker"], "codex")
        self.assertEqual(self.status(), state)
        self.worker.assert_not_called()
        self.assertFalse(_outcomes.path().exists())
        self.new("--ui")
        self.assertTrue((self.folder / "04-qa.md").exists())
        self.assertEqual(len(self.cli("relay", "status", "--json")), 2)

    def test_stages_context_sandboxes_and_gate(self):
        self.new("--ui", "--risk", "high")
        outputs = [
            "unique-plan",
            "unique-build",
            "Verdict: pass\nunique-review",
            "Verdict: pass\nvisual done",
        ]
        self.worker.side_effect = [finished(s) for s in outputs + ["ok", "ok"]]
        job = (self.folder / "job.md").read_text()
        for i, name in enumerate(("claude", "codex", "claude", "agy")):
            result = self.step()
            self.assertEqual((result["worker"], result["effort"]), (name, "high"))
            cmd = self.worker.call_args.args[0]
            self.assertEqual(cmd[0], name)
            prompt = next(s for s in cmd if job in s)
            self.assertIn("Never commit, push, send", prompt)
            self.assertEqual([s for s in outputs if s in prompt], outputs[i - 1 : i] if i else [])
            self.assertIn(["--restricted", "workspace-write", "plan", "--sandbox"][i], cmd)
            if name == "codex":
                self.assertEqual(cmd[:4], ["codex", "exec", "--sandbox", "workspace-write"])
                self.assertIn("--ignore-user-config", cmd)
                self.assertIn("sandbox_workspace_write.network_access=false", cmd)
                self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", cmd)
                self.assertNotIn("--add-dir", cmd)
            self.assertEqual(self.worker.call_args.kwargs["timeout"], 1800)
            self.assertEqual(self.worker.call_args.kwargs["env"]["GIT_ALLOW_PROTOCOL"], "")
        self.assertNotEqual(self.status()["workers"]["review"], self.status()["workers"]["build"])
        self.snapshot.reset_mock()
        credentials = (
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "GITHUB_TOKEN",
            "GH_TOKEN",
            "GIT_ASKPASS",
            "SSH_AUTH_SOCK",
        )
        with (
            patch.dict(os.environ, dict.fromkeys(credentials, "sentinel")),
            patch.object(_relay, "git_state", side_effect=AssertionError("Gate must not snapshot Git")),
        ):
            self.assertEqual(self.step()["state"], "waiting-for-stephen")
        self.snapshot.assert_not_called()
        test, gate = self.worker.call_args_list[-2:]
        for call in (test, gate):
            env = call.kwargs["env"]
            self.assertTrue(set(credentials).isdisjoint(env))
            self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "")
            self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
            self.assertEqual(env["SHEPHERD_UNATTENDED"], "1")
            self.assertTrue(0 < call.kwargs["timeout"] <= 1200)
        self.assertEqual(test.args[0], "python3 -m unittest")
        self.assertEqual(
            gate.args[0],
            ["python3", str(Path(orchestrator.__file__).with_name("gate.py"))],
        )
        self.assertEqual(Path(gate.kwargs["cwd"]), Path.cwd())
        self.assertIn("Stephen", self.step()["note"])
        self.assertEqual(self.worker.call_count, 6)
        rows = self.outcomes()
        self.assertEqual(len(rows), 5)
        self.assertEqual(len({row["job"] for row in rows}), 1)
        self.assertNotIn("widget", _outcomes.path().read_text())
        self.assertEqual(rows[2]["review"], "pass")
        self.assertEqual(rows[-1]["tests"], "pass")
        self.assertEqual(rows[-1]["worker"], "local")

    def test_two_rebuilds_and_terminal_review_failure(self):
        self.new()
        self.worker.return_value = finished("first plan")
        self.step()
        for i in range(3):
            self.worker.return_value = finished("builder response")
            self.step()
            if i:
                prompt = self.worker.call_args.args[0][-1]
                self.assertIn(f"fix issue {i}", prompt)
                self.assertNotIn("first plan", prompt)
            self.worker.return_value = finished(f"Verdict: fail\nfix issue {i + 1}")
            result = self.step(code=int(i == 2))
            self.assertEqual(result["next"], "build" if i < 2 else None)
        self.assertEqual(self.status()["review_loops"], 2)
        self.assertEqual(self.status()["state"], "failed")
        self.step(code=1)
        self.assertEqual(self.worker.call_count, 7)
        self.assertEqual(self.outcomes()[-1]["retries"], 2)

    def test_invalid_review_stops(self):
        self.new()
        self.step()
        self.step()
        self.worker.return_value = finished("looks fine\nVerdict: pass")
        self.assertEqual(self.step(code=1)["state"], "failed")
        self.assertEqual(self.status()["review_loops"], 0)

    def test_load_effort_and_private_skip(self):
        self.new("--ui", "--sensitive", "--risk", "high")
        self.providers["claude"]["weekly_used_pct"] = None
        self.assertEqual(self.step()["effort"], "medium")
        self.providers["codex"]["recent_jobs"] = 5
        self.assertEqual(self.step()["worker"], "claude")
        self.providers["codex"]["weekly_used_pct"] = 50
        self.worker.return_value = finished("Verdict: pass")
        review = self.step()
        self.assertEqual((review["worker"], review["effort"]), ("codex", "medium"))
        self.assertEqual(self.step()["worker"], "skipped")
        self.assertEqual(self.worker.call_count, 3)
        for row in self.outcomes():
            self.assertEqual(row["task"], row["stage"])
            self.assertEqual(row["job"], self.job)

    def test_reserve_review_and_qa_skip(self):
        self.new("--ui")
        self.step()
        self.step()
        self.providers["codex"]["five_hour_used_pct"] = 70
        self.providers["claude"]["weekly_used_pct"] = 85
        self.assertEqual(self.step("--dry-run")["worker"], "agy")
        self.providers["agy"]["weekly_used_pct"] = 91
        self.assertEqual(self.step()["worker"], "skipped")
        self.assertEqual(self.step()["worker"], "skipped")
        self.assertIn("Skipped", (self.folder / "04-qa.md").read_text())
        self.assertEqual(self.status()["stage"], "gate")
        self.assertEqual(self.worker.call_count, 2)

    def test_gate_fails_fast(self):
        self.new()
        self.step()
        self.step()
        self.worker.return_value = finished("Verdict: pass")
        self.assertEqual(self.step()["next"], "gate")
        self.worker.return_value = finished("failing test", 1)
        self.assertEqual(self.step(code=1)["state"], "failed")
        self.assertEqual(self.worker.call_count, 4)
        self.assertEqual(self.outcomes()[-1]["tests"], "fail")
        self.assertIn("failing test", (self.folder / "05-gate.md").read_text())

    def test_only_independent_reviewer_reserve_allows_agy(self):
        self.new()
        self.step()
        self.assertEqual(self.step()["worker"], "codex")
        self.providers["codex"]["status"] = "throttled"
        other = self.providers["claude"]
        other["status"] = "error"
        self.assertIsNone(self.step(code=1)["worker"])
        other.update(status="ok", installed=False)
        # An uninstalled reviewer can never run, so the review is skipped with a note.
        skipped = self.step("--dry-run")
        self.assertEqual(skipped["worker"], "skipped")
        self.assertEqual(skipped["note"], "no independent reviewer available")
        self.providers["codex"]["status"] = "ok"
        other.update(status="throttled", installed=True)
        self.assertEqual(self.step("--dry-run")["worker"], "agy")
        other.update(status="ok", five_hour_used_pct=70)
        self.assertEqual(self.step("--dry-run")["worker"], "agy")
        self.providers["agy"]["status"] = "throttled"
        self.assertEqual(self.step()["worker"], "skipped")

    def test_worker_failure_and_unwritable_log(self):
        self.new()
        self.worker.return_value = finished("failed plan", 1)
        with patch.dict(os.environ, AI_DISPATCH_OUTCOME_DIR=str(self.folder / "job.md")):
            self.assertEqual(self.step(code=1)["state"], "failed")
        self.assertEqual(self.status()["attempts"]["plan"], 1)

    def test_no_self_review_when_other_worker_offline(self):
        self.new()
        self.step()
        self.step()
        self.providers["claude"]["status"] = "error"
        self.assertIsNone(self.step(code=1)["worker"])
        self.assertEqual(self.status()["stage"], "review")
        self.assertEqual(self.worker.call_count, 2)
        self.providers["claude"]["status"] = "ok"
        self.assertEqual(self.step("--dry-run")["worker"], "claude")

    def test_sensitive_prior_output_excludes_visual_worker(self):
        self.new("--ui")
        self.step()
        self.step()
        self.worker.return_value = finished("Verdict: pass\ncontains private data")
        self.step()
        self.assertEqual(self.step()["worker"], "skipped")
        self.assertEqual(self.worker.call_count, 3)

    def test_untrusted_locations_and_publish_commands_refused(self):
        args = ("relay", "new", "--task", "fix bug", "--done", "done", "--test")
        with patch.dict(os.environ, AI_JOBS_DIR=str(self.tmp / "Google Drive" / "jobs")):
            self.cli(*args, "true", code=1)
        self.cli(*args, "git push", code=1)
        for command in (
            "git -C x push origin topic",
            "git -c user.name=test --no-pager commit",
            "sh -c 'git -C . push'",
            'bash -lc "gh release create tag"',
            "gh --repo example/demo pr merge",
            "git --git-dir=.git send-email",
            "true && /usr/bin/mailx -s results",
            "echo hello | sendmail -t",
            "gog gmail send",
            "msmtp -t",
            "curl --mail-rcpt someone",
        ):
            with self.subTest(command=command):
                self.assertIn("Publishing", self.cli(*args, command, code=1))
        self.cli(*args, 'sh -c "git -C . status && python3 -m unittest"')
        self.cli("relay", "next", "../outside", code=1)
        self.worker.assert_not_called()

    def test_explicit_agy_coding_roles_refused(self):
        self.enter_worker_mock()
        for role in ("automation", "browser", "multimodal", "visual-qa"):
            with self.subTest(role=role):
                text = self.cli(
                    "run",
                    "--lane",
                    "demo",
                    "--ai",
                    "agy",
                    "--role",
                    role,
                    "--",
                    "refactor automation job",
                    code=1,
                )
                self.assertIn("Ordinary coding", text)
        self.worker.assert_not_called()

    def test_agy_worst_pool(self):
        self.enter_worker_mock()
        groups = [
            {
                "name": name,
                "buckets": [
                    {"window": "weekly", "remaining_fraction": weekly},
                    {"window": "5h", "remaining_fraction": short},
                ],
            }
            for name, weekly, short in (
                ("Gemini", 0.8, 0.6),
                ("Claude and GPT models", 0.09, 0.95),
            )
        ]
        self.worker.return_value = finished(json.dumps({"command": {"data": {"groups": groups}}}))
        with patch("shutil.which", return_value="agy"):
            provider = radar.probe_agy()
        self.assertEqual(provider["weekly_used_pct"], 91)
        self.assertEqual(provider["five_hour_used_pct"], 40)
        self.assertFalse(radar.eligible({"providers": {"agy": provider}}, "agy"))
        self.providers["agy"]["pools"] = {"claude_gpt": {"five_hour_used_pct": 70}}
        self.assertNotIn(
            "agy",
            self.cli("--task", "research public data", "--json")["eligible_workers"],
        )

    def test_run_fallback_logs_once(self):
        self.enter_worker_mock()
        self.worker.side_effect = [finished("failed", 1), finished("done")]
        with (
            patch("scoreboard.record_run"),
            patch("lessons.add_lesson"),
            patch("lessons.record_win"),
        ):
            self.cli("run", "--lane", "demo", "--sensitive", "--", "ordinary coding fix")
        self.assertEqual(
            [call.args[0][0] for call in self.worker.call_args_list],
            ["claude", "codex"],
        )
        (row,) = self.outcomes()
        self.assertEqual((row["worker"], row["retries"], row["task"]), ("codex", 1, "build"))

    def test_json_and_ordinary_coding(self):
        self.enter_worker_mock()
        route = self.cli("--task", "ordinary coding fix", "--json")
        self.assertEqual(
            set(route),
            {
                "tier",
                "topology",
                "effort",
                "context_k",
                "name",
                "cli",
                "cost",
                "fallback",
                "sensitive",
                "reviewer",
                "reviewer_alt",
                "reasons",
                "eligible_workers",
                "worker",
                "quota_status",
            },
        )
        self.assertNotIn("agy", route["eligible_workers"])
        for key in ("codex", "claude"):
            self.providers[key]["weekly_used_pct"] = 85
        self.assertIsNone(self.cli("--task", "write unit tests", "--json")["worker"])
        for task in (
            "automation",
            "browser check",
            "research public data",
            "inspect 200k context",
        ):
            self.assertEqual(self.cli("--task", task, "--json")["worker"], "agy")
        args = ("run", "--lane", "demo", "--ai", "agy", "--", "ordinary coding fix")
        self.cli(*args, code=1)
        self.worker.assert_not_called()
        with (
            patch.dict(os.environ, AI_DISPATCH_ALLOW_AGY_CODING="1"),
            patch.object(orchestrator, "_inject_lessons", return_value="ordinary coding fix"),
            patch("scoreboard.record_run"),
            patch("lessons.record_win"),
        ):
            self.cli(*args)
        self.assertEqual(self.outcomes()[0]["worker"], "agy")
        self.assertEqual(len(self.outcomes()), 1)

    def enter_worker_mock(self):
        # Non-relay commands use subprocess.run directly.
        mock = patch.object(subprocess, "run", self.worker)
        mock.start()
        self.addCleanup(mock.stop)

    def test_manual_record_sanitizes_and_aggregates(self):
        for ok in (True, False):
            row = {
                "worker": "codex",
                "task": "fix sample widget with arbitrary unexpected details in the prompt",
                "stage": "build",
                "exit_ok": ok,
                "tests": "pass" if ok else None,
                "review": "fail" if ok else "pass",
                "retries": 0 if ok else 2,
                "sensitive": not ok,
                "prompt": "do not store",
            }
            data = self.cli("scoreboard", "--record", json.dumps(row), "--json")
        self.assertEqual(
            data["codex"],
            {
                "jobs": 2,
                "success_rate": 0.5,
                "test_pass_rate": 1,
                "review_pass_rate": 0.5,
                "total_retries": 2,
                "average_retries": 1,
            },
        )
        first, second = self.outcomes()
        self.assertLessEqual(len(first["task"].split()), 8)
        self.assertEqual(second["task"], "build")
        self.assertNotIn("prompt", _outcomes.path().read_text())
        self.assertNotIn("widget", _outcomes.path().read_text())
        self.assertIn("50.0%", self.cli("scoreboard"))


if __name__ == "__main__":
    unittest.main()
