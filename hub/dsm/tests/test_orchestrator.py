from __future__ import annotations

import sys
import tempfile
from unittest import mock
import base64
import contextlib
import datetime
import io
import subprocess
import socket
import os
import json
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dsm import caps, controller, panels, router, workflow, usage, models
from dsm import apps, nightly, notify, share  # noqa: E402
from unittest import mock  # noqa: E402
import run  # noqa: E402
from dsm.store import Store  # noqa: E402

FAKE = {
    "t.read": {"effect": "read", "slot": "cpu", "workers": ["a", "b"], "approval": False, "cache": True, "args": {"x": "str"}},
    "t.send": {"effect": "external", "slot": "cpu", "workers": ["a"], "approval": True, "cache": False, "args": {}},
}


class LoadedModelTests(unittest.TestCase):
    def test_lists_models_from_whichever_server_answers(self):
        def get(url):
            if ":11500/" not in url:
                raise OSError("refused")
            return {"models": [{"name": "qwen3:8b", "size": 5_200_000_000}]}
        self.assertEqual(models.loaded(get), [{"name": "qwen3:8b", "gb": 5.2}])

    def test_no_server_means_no_models(self):
        def get(url):
            raise OSError("refused")
        self.assertEqual(models.loaded(get), [])


class LayoutTests(unittest.TestCase):
    def test_a_handed_over_draft_and_a_retry_run_here_not_back_on_the_laptop(self):
        slots = controller.layout("MAIN-PC")[1]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(controller, "SLOTS", slots), \
                mock.patch.object(controller.gpu, "settings", lambda home: {"off": False}), \
                mock.patch.object(controller.threading, "Thread") as thread:
            hub = controller.Controller.__new__(controller.Controller)
            hub.store = Store(Path(folder) / "q.db", caps.CAPS)
            hub.offline_until, hub.lock = 0, threading.Lock()
            hub._defer = lambda: None

            def ran_on():
                hub.busy = {w: {slot: 0 for slot in caps_of} for w, caps_of in slots.items()}
                self.assertTrue(hub.dispatch_once())
                return thread.call_args.kwargs["args"]

            hub.store.submit("llm.local", {"prompt": "theirs"}, meta={"route": share.BORROWED})
            self.assertEqual(ran_on()[0], "main-pc")
            hub.store.submit("llm.local", {"prompt": "ours"})
            worker, job = ran_on()
            self.assertEqual(worker, "msi")
            hub.store.finish(job["id"], job["fence"], False, "", "model app closed")
            with mock.patch.object(time, "time", lambda now=time.time(): now + 30):
                self.assertEqual(ran_on()[0], "main-pc")
            hub.store.db.close()

    def test_small_drafts_go_to_the_laptop_first_and_stay_here_when_it_cannot_take_them(self):
        hub = controller.Controller.__new__(controller.Controller)
        hub.busy = {"main-pc": {}, "msi": {}}
        hub.offline_until = 0
        slots = controller.layout("MAIN-PC")[1]
        with mock.patch.object(controller, "SLOTS", slots), mock.patch.object(controller.gpu, "settings", lambda home: {"off": False}):
            self.assertIn("llm.local", hub._may_take("msi"))
            self.assertNotIn("llm.local", hub._may_take("main-pc"))  # this PC stays free for code and pictures
            hub.busy["msi"] = {"gpu": 1}
            self.assertIn("llm.local", hub._may_take("main-pc"))
            hub.busy["msi"] = {}
            hub.offline_until = time.time() + 60
            self.assertIn("llm.local", hub._may_take("main-pc"))

    def test_the_hub_shows_both_computers(self):
        names, slots = controller.layout("MAIN-PC")
        self.assertEqual(names, {"MAIN-PC": "main-pc", "MSI": "msi"})
        self.assertTrue(slots["msi"])

    def test_the_msi_shows_only_itself_and_never_calls_itself(self):
        names, slots = controller.layout("MSI")
        self.assertEqual(names, {"MSI": "main-pc"})  # "main-pc" is the queue's name for "run here"
        self.assertEqual(slots["msi"], {})
        self.assertTrue(slots["main-pc"])


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.dir.name) / "q.db", FAKE)

    def tearDown(self) -> None:
        self.store.close()
        self.dir.cleanup()

    def test_two_claimers_never_get_the_same_job(self) -> None:
        for i in range(40):
            self.store.submit("t.read", {"x": str(i)})
        got: list[int] = []

        def grab() -> None:
            while (job := self.store.claim("a", ["t.read"])) is not None:
                got.append(job["id"])

        threads = [threading.Thread(target=grab) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual((len(got), len(set(got))), (40, 40))

    def test_identical_read_job_is_not_queued_twice(self) -> None:
        self.assertEqual(self.store.submit("t.read", {"x": "1"}), self.store.submit("t.read", {"x": "1"}))

    def test_late_result_from_an_expired_lease_is_refused(self) -> None:
        jid = self.store.submit("t.read", {"x": "1"})
        old = self.store.claim("a", ["t.read"], lease=-1)
        self.store.expire()
        new = self.store.claim("b", ["t.read"])
        self.assertFalse(self.store.finish(jid, old["fence"], True, "stale"))
        self.assertTrue(self.store.finish(jid, new["fence"], True, "fresh"))
        self.assertEqual(self.store.get(jid)["output"], "fresh")

    def test_lost_external_job_waits_for_a_person(self) -> None:
        jid = self.store.submit("t.send", {})
        self.assertEqual(self.store.get(jid)["state"], "needs-approval")
        self.assertIsNone(self.store.claim("a", ["t.send"]))
        self.store.approve(jid)
        self.store.claim("a", ["t.send"], lease=-1)
        self.store.expire()
        self.assertEqual(self.store.get(jid)["state"], "needs-approval")

    def test_paid_jobs_are_never_retried_on_their_own(self) -> None:
        paid = dict(FAKE["t.read"], slot="paid")
        self.store.caps = {**FAKE, "t.paid": paid}
        jid = self.store.submit("t.paid", {"x": "1"})
        job = self.store.claim("a", ["t.paid"])
        self.store.finish(jid, job["fence"], False, "", "quota")
        self.assertEqual(self.store.get(jid)["state"], "failed")

    def test_dependencies_run_in_order_and_failure_cancels(self) -> None:
        a = self.store.submit("t.read", {"x": "a"}, max_attempts=1)
        b = self.store.submit("t.read", {"x": "b"}, needs=[a])
        self.assertEqual(self.store.get(b)["state"], "waiting")
        job = self.store.claim("a", ["t.read"])
        self.assertEqual(job["id"], a)
        self.store.finish(a, job["fence"], False, "", "boom")
        self.assertEqual(self.store.get(b)["state"], "cancelled")

    def test_cancel_and_pause(self) -> None:
        jid = self.store.submit("t.read", {"x": "p"})
        self.store.pause(jid)
        self.assertIsNone(self.store.claim("a", ["t.read"]))
        self.store.resume(jid)
        self.store.cancel(jid)
        self.assertEqual(self.store.get(jid)["state"], "cancelled")


class CapabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / "a.txt").write_text("hello", encoding="utf-8")

    def tearDown(self) -> None:
        self.dir.cleanup()

    def test_unknown_capability_and_arguments_are_refused(self) -> None:
        self.assertFalse(caps.run("shell.anything", {}, self.root)["ok"])
        self.assertFalse(caps.run("file.read", {"path": "a.txt", "extra": "1"}, self.root)["ok"])

    def test_paths_outside_the_workspace_and_secret_files_are_refused(self) -> None:
        for path in ("../outside.txt", "C:/Windows/win.ini", ".env"):
            with self.subTest(path=path):
                self.assertFalse(caps.run("file.read", {"path": path}, self.root)["ok"])

    def test_read_file(self) -> None:
        out = caps.run("file.read", {"path": "a.txt"}, self.root)
        self.assertTrue(out["ok"], out)
        self.assertIn("hello", out["output"])


class PlanOnlyTests(unittest.TestCase):
    def test_helpers_never_see_paid_api_keys(self):
        keys = {"OPENAI_API_KEY": "x", "GEMINI_API_KEY": "x", "GOOGLE_API_KEY": "x", "CODEX_API_KEY": "x"}
        with mock.patch.dict(os.environ, keys), mock.patch.object(caps.subprocess, "run") as run:
            caps._exec(["helper"], ".")
        self.assertFalse(set(keys) & set(run.call_args.kwargs["env"]))

    def test_a_key_named_as_free_goes_through(self):
        keys = {"GEMINI_API_KEY": "x", "OPENAI_API_KEY": "x", "DSM_FREE_KEYS": "gemini_api_key"}
        with mock.patch.dict(os.environ, keys), mock.patch.object(caps.subprocess, "run") as run:
            caps._exec(["helper"], ".")
        env = run.call_args.kwargs["env"]
        self.assertIn("GEMINI_API_KEY", env)
        self.assertNotIn("OPENAI_API_KEY", env)

    def test_codex_on_an_api_key_is_not_run(self):
        status = subprocess.CompletedProcess([], 0, "Logged in using an API key", "")
        with mock.patch.object(caps, "find_codex", return_value="codex"), \
                mock.patch.object(caps, "_exec", return_value=status) as ran:
            result = caps._llm_codex({"prompt": "hi"}, Path("."))
        self.assertFalse(result["ok"])
        self.assertEqual(ran.call_count, 1)


class RouterTests(unittest.TestCase):
    def test_cheapest_route_first(self) -> None:
        cases = {
            "read the README.md file": "file.read",
            "what's changed": "git.status",
            "how much disk space is free": "sys.info",
            "summarize this paragraph: the crew arrived": "llm.local",
            "fix the failing test in the scheduler": "llm.codex",
            "plan a marketing approach for spring": "llm.claude",
        }
        with mock.patch.object(caps, "find_agy", return_value=""):
            for text, cap in cases.items():
                with self.subTest(text=text):
                    self.assertEqual(router.route(text)[0], cap)

    def test_paid_models_always_wait_for_approval(self) -> None:
        for cap in ("llm.claude", "llm.codex"):
            self.assertTrue(caps.CAPS[cap]["approval"])


class ResearchAndAuditTests(unittest.TestCase):
    def test_research_requests_are_routed_and_start_at_once(self) -> None:
        cap, args, _ = router.route("research pdf table extraction")
        self.assertEqual((cap, args), ("research.search", {"query": "pdf table extraction"}))
        self.assertEqual((caps.CAPS[cap]["approval"], caps.CAPS[cap]["effect"]), (False, "read"))
        paid = ("llm.draft", "llm.claude", "llm.codex", "llm.antigravity")
        self.assertTrue(all(caps.CAPS[c]["approval"] for c in paid))  # every other gate is as it was

    def test_a_search_a_site_did_not_answer_is_never_plainly_done(self) -> None:
        def job(code: int, text: str):
            done = subprocess.CompletedProcess([], code, text, "")
            with tempfile.TemporaryDirectory() as tmp:
                store = Store(Path(tmp) / "q.db", caps.CAPS)  # never the real queue
                try:
                    with mock.patch.object(caps, "_exec", return_value=done),                             mock.patch.object(controller, "open_store", return_value=store):
                        return caps._research({"query": "game font"}, Path(tmp))
                finally:
                    store.db.close()
        self.assertFalse(job(1, "Status: fail: nothing found, and github did not answer (HTTP 403)")["ok"])
        partial = job(0, "Status: partial: 2 found, but github did not answer (HTTP 403)\n- x")
        self.assertTrue(partial["ok"] and partial["output"].startswith("Status: partial") and "did not fully answer" in partial["output"])

    def test_audit_is_done_by_a_different_model_and_waits_for_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "q.db", caps.CAPS)
            try:
                for author, reviewer in (("llm.claude", "llm.codex"), ("llm.codex", "llm.claude"), ("llm.local", "llm.codex")):
                    jid = store.submit(author, {"prompt": f"task for {author}"})
                    store.approve(jid)
                    job = store.claim("main-pc", [author])
                    store.finish(jid, job["fence"], True, "an answer")
                    review = store.get(controller.submit_audit(store, jid)["id"])
                    self.assertEqual((review["cap"], review["state"], review["meta"]["audits"]),
                                     (reviewer, "needs-approval", jid))
                    self.assertIn("an answer", review["args"]["prompt"])
                self.assertRaises(ValueError, controller.submit_audit, store, 999)
            finally:
                store.close()


class PanelTests(unittest.TestCase):
    def test_reads_cartridges_shelf_and_activity_and_survives_junk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path, text in {
                "icm-actuator/cartridges/a.json": '{"name": "file_read", "summary": "Read", "risk": "safe"}',
                "icm-actuator/cartridges/bad.json": "{",
                ".toolkit/library/ok/entry.json": '{"name": "ok", "summary": "s", "kind": "skill"}',
                ".toolkit/library/_pending/ref/entry.json": '{"name": "ref", "summary": "s", "kind": "reference"}',
                ".toolkit/activity.jsonl": '{"at": "t", "who": "toolkit", "text": "hello"}\nnot json\n',
            }.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text, encoding="utf-8")
            got = panels.read(root, actuator_url="http://127.0.0.1:1/health")
            self.assertEqual(got["icm"]["online"], False)
            self.assertEqual([c["name"] for c in got["icm"]["cartridges"]], ["file_read"])
            self.assertEqual([(e["name"], e["waiting"]) for e in got["toolkit"]["shelf"]], [("ok", False), ("ref", True)])
            self.assertEqual([a["text"] for a in got["toolkit"]["activity"]], ["hello"])
            self.assertEqual(panels.read(root / "nothing", "http://127.0.0.1:1/x")["toolkit"]["shelf"], [])


class ShelfApprovalTests(unittest.TestCase):
    def test_only_the_named_waiting_item_is_approved(self) -> None:
        workspace = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = apps._library(workspace)
            store = library.store_dir(root, None)
            with contextlib.redirect_stdout(io.StringIO()):
                library.cmd_seed(root, store)
            names = [entry["name"] for entry, _, pending in library.all_entries(store) if pending]
            self.assertGreater(len(names), 1)
            with mock.patch.object(apps, "_library", return_value=library):
                self.assertEqual(apps.approve(root, names[:1])["approved"], names[:1])
                self.assertEqual([e["name"] for e, _, waiting in library.all_entries(store) if waiting], names[1:])
                for bad in ([], ["../x"], "all"):
                    with self.assertRaises(ValueError):
                        apps.approve(root, bad)


class BigTaskTests(unittest.TestCase):
    def test_batched_searches_start_without_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "q.db", caps.CAPS)
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    run.research(store, ["pdf table extraction", " ", "gps mileage tracking"])
                    run.show(store, ["1", "99"])
                self.assertEqual([j["state"] for j in store.recent(10)], ["ready", "ready"])
                self.assertIn("job 99: not found", out.getvalue())
            finally:
                store.close()


class WaitTests(unittest.TestCase):
    def test_wait_ends_when_jobs_are_settled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "q.db", caps.CAPS)
            try:
                jid = store.submit("research.search", {"query": "x"})
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(run.wait(store, [str(jid)], every=0.01, limit=0.05), 1)
                    store.cancel(jid)
                    self.assertEqual(run.wait(store, [str(jid)], every=0.01, limit=1), 0)
            finally:
                store.close()

    def test_shelf_wait_reports_what_the_person_approved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / ".toolkit" / "library"
            for name in ("keep", "later"):
                (library / "_pending" / name).mkdir(parents=True)
                (library / "_pending" / name / "entry.json").write_text("{}", encoding="utf-8")
            threading.Timer(0.1, lambda: (library / "_pending" / "keep").rename(library / "keep")).start()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(run.wait_shelf(Path(tmp), every=0.02, quiet=0.2, limit=5), 0)
            self.assertIn("Approved: keep", out.getvalue())
            self.assertIn("do not use): later", out.getvalue())


class UsageTests(unittest.TestCase):
    def test_last_task_is_costed_and_long_chats_are_flagged(self) -> None:
        def reply(mid: str, old: int, parts: list) -> dict:
            return {"type": "assistant", "message": {"id": mid, "model": "claude-opus-5-5", "content": parts,
                    "usage": {"cache_read_input_tokens": old, "output_tokens": 100}}}
        rows = [{"type": "user", "message": {"content": "old task"}}, reply("a", 900_000, []),
                {"type": "user", "message": {"content": "new task"}},
                reply("b", 200_000, [{"type": "tool_use", "id": "t", "name": "Read", "input": {}}]),
                {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": "x" * 80_000}]}},
                reply("b", 200_000, [])]
        with tempfile.TemporaryDirectory() as tmp:
            chat = Path(tmp) / "chat.jsonl"
            chat.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            with mock.patch.object(usage, "LOG", Path(tmp) / "usage.jsonl"):
                note = usage.record({"transcript_path": str(chat), "session_id": "s"})
                usage.record({"transcript_path": str(chat), "session_id": "s"})
                got = usage.recent()
        self.assertIn("200k", note)
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["asked"], got[0]["steps"], got[0]["units"]), ("new task", 1, 20_500))
        self.assertTrue(any("local model" in tip for tip in got[0]["tips"]))


class HandoffTests(unittest.TestCase):
    def test_a_long_chat_is_told_once_to_hand_off(self) -> None:
        def chat_of(tmp: str, context: int) -> str:
            chat = Path(tmp) / f"{context}.jsonl"
            rows = [{"type": "user", "message": {"content": "task"}},
                    {"type": "assistant", "message": {"id": "a", "content": [],
                     "usage": {"cache_read_input_tokens": context}}}]
            chat.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            return str(chat)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(usage, "LOG", Path(tmp) / "usage.jsonl"):
                long = {"transcript_path": chat_of(tmp, 200_000), "session_id": "one"}
                self.assertEqual(usage.stop({"transcript_path": chat_of(tmp, 1000), "session_id": "one"}), {})
                busy = usage.stop({**long, "stop_hook_active": True})
                first = usage.stop(long)
                again = usage.stop(long)
                other = usage.stop({**long, "session_id": "two"})
        self.assertNotIn("decision", busy)
        self.assertEqual(first["decision"], "block")
        for word in ("WORKLOG.md", "done", "not done", "files", "new chat"):
            self.assertIn(word, first["reason"])
        self.assertIn("200k", first["systemMessage"])
        self.assertNotIn("decision", again)
        self.assertEqual(other["decision"], "block")


class NoticeTests(unittest.TestCase):
    def test_each_new_approval_wait_is_announced_once_without_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store, sent = Store(Path(tmp) / "q.db", FAKE), []
            try:
                store.submit("t.read", {"x": "no approval needed"})
                jid = store.submit("t.send", {"token": "SECRET"})
                seen = notify.check(store, set(), sent.append)
                with mock.patch.object(notify, "PING", Path(tmp) / "ping.json"):
                    self.assertEqual(notify.ping_url(), "")
                    self.assertIn("https://ntfy.sh/dsm-", notify.command("on"))
                    first = notify.ping_url()
                    notify.command("on")
                    self.assertEqual(notify.ping_url(), first)  # asking again keeps the subscribed topic
                    notify.command("off")
                    self.assertEqual(notify.ping_url(), "")
                    notify.PING.write_text('{"url": "http://example.test/x"}', encoding="utf-8")
                    self.assertEqual(notify.ping_url(), "")
                with mock.patch.object(usage, "LOG", Path(tmp) / "week.jsonl"):
                    day = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "session": "a", "asked": "x", "units": 5, "context": 200_000}
                    old = {**day, "at": "2020-01-01T00:00:00", "asked": "y"}
                    usage.LOG.write_text("".join(json.dumps(r) + "\n" for r in (old, day, {**day, "units": 7})), encoding="utf-8")
                    self.assertEqual(usage.week(), {"tasks": 1, "units": 7, "long": 1})
                seen = notify.check(store, seen, sent.append)
                self.assertEqual(len(sent), 1)
                self.assertIn(f"Job {jid} (t.send)", sent[0])
                self.assertNotIn("SECRET", sent[0])
                store.approve(jid)
                self.assertEqual(notify.check(store, seen, sent.append), set())
                store.submit("t.send", {})
                store.submit("t.send", {})
                notify.check(store, set(), sent.append)
                self.assertIn("2 jobs", sent[1])
                self.assertEqual(len(sent), 2)
            finally:
                store.close()

    def test_the_notification_is_started_and_not_waited_for(self) -> None:
        with mock.patch.object(notify.subprocess, "Popen") as popen:
            notify.toast("it's \u2019 $(waiting)")
        command = popen.call_args[0][0]
        self.assertEqual(command[0], "powershell")
        self.assertIn("'it''s \u2019\u2019 $(waiting)'", command[-1])
        self.assertEqual(popen.return_value.method_calls, [])
        with mock.patch.object(notify.subprocess, "Popen", side_effect=OSError):
            notify.toast("waiting")


class NotesTests(unittest.TestCase):
    def test_notes_are_found_from_a_subfolder_and_capped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "sub").mkdir()
            (Path(tmp) / "WORKLOG.md").write_text("## Todo\n- ship it\n" + "x" * 9000, encoding="utf-8")
            with mock.patch.object(usage, "LOG", Path(tmp) / "none.jsonl"):
                got = usage.notes({"cwd": str(Path(tmp) / "sub")})
        self.assertIn("- ship it", got)
        self.assertIn("cut here", got)
        self.assertLess(len(got), usage.NOTES_LIMIT + 400)


class LearningTests(unittest.TestCase):
    def test_only_recurring_waste_becomes_advice_and_it_fades(self) -> None:
        def entry(n: int, tips: list) -> str:
            return json.dumps({"session": "s", "asked": str(n), "tips": tips})
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(usage, "LOG", Path(tmp) / "usage.jsonl"):
                usage.LOG.write_text("\n".join([entry(n, ["Big file reads: x"]) for n in range(3)] +
                                               [entry(9, ["Long chat: x"])]), encoding="utf-8")
                self.assertEqual(len(usage.learned()), 1)
                self.assertIn("Learned", usage.notes({"cwd": tmp}))
                with usage.LOG.open("a", encoding="utf-8") as log:
                    log.write("\n" + "\n".join(entry(n, []) for n in range(100, 120)))
                self.assertEqual(usage.learned(), [])


class CommandHeadTests(unittest.TestCase):
    def test_a_leading_cd_is_not_a_repeat(self) -> None:
        self.assertEqual(usage._head('cd "C:/a b"; export X=1; git status --short'), "git status")
        self.assertEqual(usage._head("cd /x && python - <<'EOF'\nprint()\nEOF"), "")


class BatchTests(unittest.TestCase):
    def test_every_request_is_reported_even_when_unfinished(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "q.db", caps.CAPS)
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(run.batch(store, ["a", "b"], wait=0), 1)
                self.assertIn("--- 2 (job 2", out.getvalue())
            finally:
                store.close()


class AntigravityTests(unittest.TestCase):
    def test_it_takes_mid_level_work_and_names_are_honoured(self) -> None:
        with mock.patch.object(caps, "find_agy", return_value="agy"):
            self.assertEqual(router.route("plan a marketing approach for spring")[0], "llm.antigravity")
            self.assertEqual(router.route("claude: plan it")[:2], ("llm.claude", {"prompt": "plan it"}))
        self.assertTrue(caps.CAPS["llm.antigravity"]["approval"])

    def test_runs_locked_down_and_reads_the_json_answer(self) -> None:
        reply = subprocess.CompletedProcess([], 0, json.dumps({"status": "SUCCESS", "response": "READY\n"}), "")
        with mock.patch.object(caps, "find_agy", return_value="agy"), \
                mock.patch.object(caps, "_exec", return_value=reply) as ran:
            self.assertEqual(caps.run("llm.antigravity", {"prompt": "hi"}, Path("."))["output"], "READY")
        cmd = ran.call_args[0][0]
        self.assertIn("--sandbox", cmd)
        self.assertEqual(cmd[cmd.index("--mode") + 1], "plan")
        self.assertNotIn("--dangerously-skip-permissions", cmd)


class CoderTests(unittest.TestCase):
    def test_free_and_picks_the_model_by_name(self) -> None:
        self.assertFalse(caps.CAPS["llm.coder"]["approval"])
        self.assertEqual(router.route("coder: add two numbers")[:2], ("llm.coder", {"prompt": "add two numbers"}))
        self.assertEqual(router.route("bigcoder: parse it")[1], {"prompt": "big: parse it"})
        reply = io.BytesIO(json.dumps({"message": {"content": "ok"}}).encode())
        with mock.patch("urllib.request.OpenerDirector.open", return_value=reply) as sent:
            self.assertEqual(caps.run("llm.coder", {"prompt": "big: parse it"}, Path("."))["output"], "ok")
        body = json.loads(sent.call_args[0][0].data)
        self.assertEqual((body["model"], body["messages"][0]["content"]), (caps.BIG_CODER, "parse it"))


class DraftTests(unittest.TestCase):
    TESTS = "assert add(2, 3) == 5"
    GOOD = "```python\ndef add(a, b):\n    return a + b\n```"
    BAD = "```python\ndef add(a, b):\n    return a - b\n```"

    def draft(self, replies, tests=TESTS):
        with mock.patch.object(caps, "_ollama", side_effect=replies) as asked:
            result = caps.run("llm.draft", {"prompt": f"add two numbers\n---tests---\n{tests}"}, Path("."))
        return result, asked

    def test_always_needs_one_approval_and_never_reruns_by_itself(self) -> None:
        route = router.route("draft: add\n---tests---\nassert add(1, 1) == 2")
        self.assertEqual(route[0], "llm.draft")
        self.assertTrue(caps.CAPS["llm.draft"]["approval"])
        self.assertIn("runs model-written code on this PC", caps.CAPS["llm.draft"]["purpose"])
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "q.db", caps.CAPS)
            first = controller.submit_request(store, {"cap": route[0], "args": route[1]})
            self.assertEqual(first["state"], "needs-approval")
            self.assertNotEqual(controller.submit_request(store, {"cap": route[0], "args": route[1]})["id"], first["id"])
            store.approve(first["id"])
            job = store.claim("main-pc", ["llm.draft"])
            store.finish(job["id"], job["fence"], False, "", "no pass")
            self.assertEqual(store.get(job["id"])["state"], "failed")
            store.close()

    def test_missing_tests_are_refused_before_approval(self) -> None:
        self.assertTrue(caps.check_args("llm.draft", {"prompt": "add two numbers"}))

    def test_stops_at_the_first_pass_and_retries_carry_the_failure(self) -> None:
        result, asked = self.draft([self.BAD, self.GOOD])
        self.assertTrue(result["ok"], result["output"])
        self.assertIn("Passed: qwen3:8b, try 2", result["output"])
        self.assertIn("return a + b", result["output"])
        self.assertEqual(asked.call_count, 2)
        self.assertIn("return a - b", asked.call_args[0][1])
        self.assertIn("AssertionError", asked.call_args[0][1])
        self.assertEqual([a["passed"] for a in result["usage"]["attempts"]], [False, True])

    def test_two_small_then_two_big_then_says_so(self) -> None:
        result, asked = self.draft([self.BAD] * 4)
        self.assertFalse(result["ok"])
        self.assertEqual([c[0][0] for c in asked.call_args_list],
                         [caps.CODER, caps.CODER, caps.BIG_CODER, caps.BIG_CODER])
        self.assertIn("All 4 attempts failed", result["output"])
        self.assertIn("return a - b", result["output"])
        self.assertIn("AssertionError", result["error"])

    def test_unittest_classes_really_run(self) -> None:
        tests = ("import unittest\nclass T(unittest.TestCase):\n    def test_add(self):\n"
                 "        self.assertEqual(add(2, 3), 5)\nif __name__ == '__main__':\n    unittest.main()")
        self.assertTrue(self.draft([self.GOOD], tests)[0]["ok"])
        self.assertFalse(self.draft([self.BAD] * 4, tests)[0]["ok"])

    def test_leaving_early_is_not_a_pass(self) -> None:
        early = "```python\nraise SystemExit(0)\n```"
        self.assertFalse(self.draft([early] * 4)[0]["ok"])

    def test_guard_refuses_dangerous_code_without_running_it(self) -> None:
        for code in ("import os", "import subprocess", "from unittest import mock", "import unittest.mock",
                     "open('x', 'w')", "exec('1')", "eval('1')", "__import__('os')", "getattr(1, 'real')",
                     "().__class__", "__builtins__", "import random\nrandom._os", "import typing\ntyping.sys",
                     "from random import _os", "def add(:",
                     "match 1:\n    case object(__class__=c):\n        pass",
                     "g = (i for i in [])\ng.gi_frame",
                     "import unittest\nunittest.TestLoader().loadTestsFromName('os')"):
            self.assertTrue(caps.guard(code), code)
        self.assertEqual(caps.guard("import math\nclass A:\n    def __init__(self):\n        self._x = math.pi"), "")
        with mock.patch.object(caps, "_run_code") as ran:
            self.assertFalse(self.draft(["```python\nimport os\n```"] * 4)[0]["ok"])
        ran.assert_not_called()

    def test_dangerous_tests_stop_the_job_before_any_model_is_asked(self) -> None:
        result, asked = self.draft([], "import os")
        self.assertFalse(result["ok"])
        asked.assert_not_called()

    def test_runs_isolated_with_a_timeout(self) -> None:
        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as ran:
            caps._run_code("x = 1", "assert x")
        cmd, kw = ran.call_args[0][0], ran.call_args[1]
        self.assertIn("-I", cmd)
        self.assertTrue(kw["timeout"])
        self.assertLessEqual(set(kw["env"]), {"SYSTEMROOT"})
        with mock.patch.object(caps, "DRAFT_TIMEOUT", 1):
            self.assertIn("timed out", caps._run_code("while True:\n    pass", "assert True"))


class ScoreboardTests(unittest.TestCase):
    def test_counts_only_measured_finished_jobs_per_model(self) -> None:
        def job(cap, state, seconds, usage=None, prompt="x"):
            return {"cap": cap, "state": state, "started": 100.0, "finished": 100.0 + seconds,
                    "usage": usage or {}, "args": {"prompt": prompt}}

        tried = lambda *rows: {"attempts": [{"model": m, "passed": p, "seconds": s} for m, p, s in rows]}
        small, big = caps.CODER, caps.BIG_CODER
        rows = panels.scoreboard([
            job("llm.coder", "done", 4, {"model": small}),
            job("llm.coder", "failed", 8, prompt="big: parse it"),
            job("llm.draft", "done", 5, tried((small, True, 5))),
            job("llm.draft", "done", 60, tried((small, False, 2), (small, False, 4), (big, True, 40))),
            job("llm.local", "done", 2),
            job("llm.local", "done", 6),
            job("llm.codex", "cancelled", 9),
            job("llm.draft", "failed", 1),  # refused before any model was asked
        ])
        by = {r["model"]: r for r in rows}
        self.assertEqual(sorted(by), sorted([small, big, "qwen3.5:4b"]))
        self.assertEqual(by[small], {"model": small, "run": 3, "done": 2, "failed": 1,
                                     "passed_first": 1, "passed_later": 0, "median_seconds": 5})
        self.assertEqual(by[big], {"model": big, "run": 2, "done": 1, "failed": 1,
                                   "passed_first": 0, "passed_later": 1, "median_seconds": 24})
        self.assertEqual((by["qwen3.5:4b"]["run"], by["qwen3.5:4b"]["median_seconds"]), (2, 4))

    def test_the_store_hands_over_every_finished_model_job(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "q.db", caps.CAPS)
            for cap, args in (("llm.local", {"prompt": "a"}), ("sys.info", {})):
                store.submit(cap, args)
                taken = store.claim("main-pc", [cap])
                store.finish(taken["id"], taken["fence"], True, "ok")
            store.submit("llm.local", {"prompt": "still queued"})
            self.assertEqual([j["args"]["prompt"] for j in store.finished_models()], ["a"])
            store.close()


class ToolsFirstGuardTests(unittest.TestCase):
    HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "tools_first_guard.py"

    def denied(self, tool: str, port: str, agent: str = "", **args) -> bool:
        event = {"tool_name": tool, "tool_input": args, "cwd": str(Path(__file__).parent)}
        if agent:
            event["agent_type"] = agent
        done = subprocess.run([sys.executable, str(self.HOOK)], input=json.dumps(event), text=True, capture_output=True,
                              env=dict(os.environ, ICM_PORT=port), timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return '"deny"' in done.stdout

    def test_plain_reads_searches_and_status_go_to_the_actuator(self) -> None:
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen(64)
            up = str(server.getsockname()[1])
            blocked = [("Bash", {"command": c}) for c in ("git status", "git status --short", 'cd "a b" && git status',
                       "cat notes.txt", "grep -rn word src", "rg word", "find . -name '*.py'")]
            blocked += [("PowerShell", {"command": c}) for c in ("git status", "Get-Content notes.txt", "Select-String word a.py")]
            blocked += [("Read", {"file_path": __file__}), ("Grep", {"pattern": "def main"}), ("Glob", {"pattern": "**/*.py"})]
            allowed = [("Bash", {"command": c}) for c in ("git commit -m x", "git status && git add a", "cat a b > c",
                       "grep x a | head", "cat <<'E' > f\nhi\nE", "python -m unittest", "find . -name x -delete")]
            allowed += [("Read", {"file_path": __file__, "offset": 1, "limit": 40}), ("Read", {"file_path": "shot.png"}),
                        ("Grep", {"pattern": "def (main|run)"}), ("Glob", {"pattern": "src/{a,b}/*.ts"})]
            for tool, args in blocked:
                with self.subTest(tool=tool, **args):
                    self.assertTrue(self.denied(tool, up, **args))
            for tool, args in allowed:
                with self.subTest(tool=tool, **args):
                    self.assertFalse(self.denied(tool, up, **args))
            self.assertFalse(self.denied("Read", up, agent="claude-code-guide", file_path=__file__))
        self.assertFalse(self.denied("Bash", "1", command="git status"))  # actuator down: nothing is blocked


class PromptHookTests(unittest.TestCase):
    HOOK = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "icm_route.py"

    def run_hook(self, prompt: str, port: str) -> str:
        done = subprocess.run([sys.executable, str(self.HOOK)], input=json.dumps({"prompt": prompt}), text=True,
                              capture_output=True, env=dict(os.environ, DSM_PORT=port), timeout=30)
        return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout else ""

    def test_delegation_only_when_the_orchestrator_is_up(self) -> None:
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            port = str(server.getsockname()[1])
            if (Path.home() / ".dsm-orchestrator" / "app" / "run.py").is_file():
                self.assertIn("[DSM]", self.run_hook("hello", port))
        self.assertNotIn("[DSM]", self.run_hook("hello", port))

    def test_big_requests_get_the_steps_and_small_ones_do_not(self) -> None:
        if not (Path.home() / ".dsm-orchestrator" / "app" / "run.py").is_file():
            self.skipTest("orchestrator not released on this computer")
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            port = str(server.getsockname()[1])
            self.assertIn("[DSM BIG TASK]", self.run_hook("Build me a tool that turns voice memos into notes", port))
            self.assertNotIn("[DSM BIG TASK]", self.run_hook("what does this function do", port))

    def test_every_follow_up_still_names_the_tools(self) -> None:
        session = f"test-{os.getpid()}-follow-up"
        seen = Path.home() / ".dsm-orchestrator" / "hinted" / session
        self.addCleanup(seen.unlink, missing_ok=True)
        with socket.socket() as server, tempfile.TemporaryDirectory() as tmp:
            server.bind(("127.0.0.1", 0))
            server.listen()
            up = str(server.getsockname()[1])
            for port in (up, up, up, "1"):  # later messages of one chat, then with the dashboard down
                done = subprocess.run([sys.executable, str(self.HOOK)], text=True, capture_output=True, timeout=30,
                                      input=json.dumps({"prompt": "ok now make it blue", "session_id": session, "cwd": tmp}),
                                      env=dict(os.environ, DSM_PORT=port))
                for tool in ("toolkit_actuator", "toolkit_find"):
                    self.assertIn(tool, done.stdout)

    def test_the_rules_come_in_order_and_fit_the_size_of_the_job(self) -> None:
        quick = self.run_hook("what does this function do", "1")
        task = self.run_hook("fix the broken save button", "1")
        big = self.run_hook("Build me a tool that turns voice memos into notes", "1")
        for note, level in ((quick, "QUICK"), (task, "TASK"), (big, "BIG")):
            self.assertIn(f"level {level}", note)
            self.assertLess(note.index("1 Safety"), note.index("2 Newest words"))
            self.assertLess(note.index("2 Newest words"), note.index("3 Tools"))
        self.assertNotIn("4 Hand off", quick)
        self.assertIn("4 Hand off", task)
        self.assertLess(big.index("BIG-TASK.md"), big.index("4 Hand off"))

    def test_long_prompts_get_no_keyword_hints(self) -> None:
        self.assertNotIn("Matched local tools", self.run_hook("read the file and open it " * 30, "1"))


class NightlyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.home, self.root = Path(self.dir.name) / "home", Path(self.dir.name) / "root"
        (self.root / "proj").mkdir(parents=True)
        self.home.mkdir()
        self.now = datetime.datetime(2026, 12, 23, 3, 0)

    def tearDown(self) -> None:
        self.dir.cleanup()

    def jobs(self, *jobs, **extra) -> None:
        (self.home / "nightly.json").write_text(json.dumps({"jobs": list(jobs), **extra}), encoding="utf-8")

    def report(self) -> str:
        return nightly.run(self.home, self.root, self.now).read_text(encoding="utf-8")

    def test_due_once_a_day_from_two_or_at_the_next_start(self) -> None:
        self.assertFalse(nightly.due(self.home, self.now.replace(hour=1, minute=59)))
        self.assertTrue(nightly.due(self.home, self.now.replace(hour=2, minute=0)))
        self.assertTrue(nightly.due(self.home, self.now.replace(hour=17)))
        self.jobs()
        self.report()
        self.assertFalse(nightly.due(self.home, self.now.replace(hour=17)))
        self.assertTrue(nightly.due(self.home, self.now + datetime.timedelta(days=1)))
        self.jobs(at="23:30")
        self.assertFalse(nightly.due(self.home, self.now + datetime.timedelta(days=1)))

    def test_default_list_is_written_once_and_hand_edits_are_kept(self) -> None:
        jobs = nightly.load(self.home)["jobs"]
        self.assertEqual([j["kind"] for j in jobs], ["tests", "git", "summary"])
        self.assertEqual(jobs[2]["path"], "WORKLOG.md")
        self.jobs()
        self.assertEqual(nightly.load(self.home)["jobs"], [])

    def test_runs_the_allowed_kinds_and_nothing_else(self) -> None:
        (self.root / "proj" / "notes.txt").write_text("the crew arrived", encoding="utf-8")
        self.jobs({"kind": "tests", "path": "proj", "command": ["python", "-c", "print('ran ' + 'fine')"]},
                  {"kind": "tests", "path": "proj", "command": ["python", "-c", "raise SystemExit(3)"]},
                  {"kind": "backup", "path": "proj"},
                  {"kind": "summary", "path": "proj/notes.txt"},
                  {"kind": "shell", "command": "dir"},
                  {"kind": "tests", "path": "..", "command": ["python", "-V"]})
        with mock.patch.object(caps, "_llm_local", return_value=caps._done(True, "a short summary")) as asked:
            text = self.report()
        self.assertEqual(asked.call_count, 1)
        self.assertIn("the crew arrived", asked.call_args[0][0]["prompt"])
        for wanted in ("ran fine", "a short summary", "hours old", "unknown kind: shell", "outside the workspace"):
            self.assertIn(wanted, text)
        self.assertEqual(text.count("FAILED"), 3)
        self.assertEqual(nightly.latest(self.home), {"date": "2026-12-23", "text": text})

    def test_git_status_and_a_broken_list_are_reported(self) -> None:
        subprocess.run(["git", "init", "-q", str(self.root / "proj")], check=True)
        (self.root / "proj" / "new.txt").write_text("x", encoding="utf-8")
        self.jobs({"kind": "git", "path": "proj"})
        self.assertIn("new.txt", self.report())
        (self.home / "nightly.json").write_text("{not json", encoding="utf-8")
        self.assertIn("could not be read", self.report())
        self.assertTrue(nightly.due(self.home, self.now + datetime.timedelta(days=1)))

    def test_no_report_yet(self) -> None:
        self.assertIsNone(nightly.latest(self.home))


class VisionTests(unittest.TestCase):
    def test_look_routes_to_the_vision_model_without_approval(self) -> None:
        self.assertEqual(router.route("look: shots/a.png what is wrong?")[:2],
                         ("llm.vision", {"path": "shots/a.png", "question": "what is wrong?"}))
        self.assertEqual(router.route('look: "my shots/a b.JPG" read the file list')[1],
                         {"path": "my shots/a b.JPG", "question": "read the file list"})
        self.assertEqual(router.route("look: my shots/a b.jpeg is it cut off")[1]["path"], "my shots/a b.jpeg")
        self.assertFalse(caps.CAPS["llm.vision"]["approval"])

    def test_needs_a_png_or_jpg_and_a_question(self) -> None:
        for text in ("look: notes.txt what is it", "look: a.png", "look: a.gif what"):
            cap, args, _ = router.route(text)
            self.assertEqual(cap, "llm.vision")
            self.assertTrue(caps.check_args(cap, args), text)

    def test_sends_the_image_to_the_model_and_refuses_what_it_should(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            root.mkdir()
            (root / "a.png").write_bytes(b"\x89PNG\r\n\x1a\nrest")
            (root / "fake.png").write_text("plain text", encoding="utf-8")
            (Path(tmp) / "out.png").write_bytes(b"\x89PNG\r\n\x1a\nrest")
            with mock.patch.object(caps, "_ollama", return_value="a red square") as asked:
                ask = lambda path: caps.run("llm.vision", {"path": path, "question": "what?"}, root)
                self.assertEqual(ask("a.png")["output"], "a red square")
                self.assertIn("outside the workspace", ask("../out.png")["error"])
                self.assertIn("not a PNG or JPG", ask("fake.png")["error"])
                self.assertFalse(ask("missing.png")["ok"])
            asked.assert_called_once()
            self.assertEqual(asked.call_args[0][:2], (caps.VISION, "what?"))
            self.assertEqual(base64.b64decode(asked.call_args[0][2][0]), (root / "a.png").read_bytes())


class WorkflowTests(unittest.TestCase):
    def test_passed_stage_is_skipped_until_its_inputs_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / "in.txt").write_text("one", encoding="utf-8")
            stage = {"id": "01_read", "cap": "file.read", "args": {"path": "in.txt"}, "inputs": ["in.txt"]}
            self.assertFalse(workflow.passed(project, stage))
            workflow.record(project, stage, True, "one")
            self.assertTrue(workflow.passed(project, stage))
            (project / "in.txt").write_text("two", encoding="utf-8")
            self.assertFalse(workflow.passed(project, stage))

    def test_failed_check_is_recorded_as_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stage = {"id": "01", "cap": "sys.info", "args": {}, "check": "MISSING"}
            self.assertFalse(workflow.record(Path(tmp), stage, True, "output"))


class ToolkitScreen(unittest.TestCase):
    def test_actions_run_inside_the_dashboard(self):
        root = Path(__file__).resolve().parents[2]
        code, data = apps.toolkit(root, {"name": "status"})
        self.assertEqual((code, data["exists"]), (200, True))
        self.assertEqual(apps.toolkit(root, {"name": "no-such"})[0], 404)

    @unittest.skipUnless(os.name == "nt", "Windows console windows")
    def test_programs_started_by_the_dashboard_open_no_window(self):
        with mock.patch.object(subprocess, "Popen", subprocess.Popen):
            controller.quiet_children()
            seen = []
            with mock.patch.object(subprocess.Popen.__mro__[1], "__init__", lambda self, *a, **k: seen.append(k)):
                subprocess.Popen(["x"])
                subprocess.Popen(["x"], creationflags=subprocess.DETACHED_PROCESS)
        self.assertEqual([k["creationflags"] for k in seen], [subprocess.CREATE_NO_WINDOW, subprocess.DETACHED_PROCESS])


if __name__ == "__main__":
    unittest.main()
