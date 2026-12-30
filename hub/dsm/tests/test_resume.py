"""Updating pauses leads at a safe point and they carry on afterwards; a restart does the same. Never a loop."""
from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import controller, lead, setup, spend  # noqa: E402
from test_ask import wants  # noqa: E402
from test_lead import Fake  # noqa: E402


class Restarting(Fake):
    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(lead.release)
        self.addCleanup(lead._NEEDS.clear)

    def built(self, who="claude", name="shop"):
        first = self.begin(who)
        self.lead_act("go", name=first, folder_name=name)
        self.finish()
        return name

    def until(self, check, what="it never happened"):
        end = time.time() + 20
        while not check():
            self.assertLess(time.time(), end, what)
            time.sleep(0.02)

    def mark(self, name):
        return Path(str(self.log) + name)

    def reboot(self):
        """The dashboard dies under its leads, and starts again."""
        lead.stop_all()
        self.finish()
        lead._NEEDS.clear()
        return lead.resume_all(self.home, self.root)


class ResumeTests(Restarting):
    def test_pause_lets_the_step_finish_then_it_carries_on_with_the_same_go(self):
        for who, name in (("claude", "shop"), ("codex", "deli")):
            name = self.built(who, name)
            self.lead_act("say", name=name, text="BUSYSTEP")
            self.until(lambda: self.mark(".started").exists())
            lead.pause_all(self.home)
            self.assertTrue(self.mark(".wrote").exists(), "ended in the middle of a tool")
            self.assertFalse(lead.busy())
            self.assertIn("Paused", self.texts(name, "note")[-1])
            self.assertEqual(lead.paused(self.home), [name])
            with self.assertRaises(ValueError):
                self.lead_act("say", name=name, text="hello")  # nothing new starts while updating
            lead.release()
            before = len(self.runs())
            report = lead.resume_all(self.home, self.root)
            self.finish()
            self.assertEqual((report["resumed"], report["held"]), ([name], []))
            self.assertEqual(len(self.runs()), before + 1)
            run = self.runs()[-1]
            for part in ("PLAN.md", "WORKLOG.md", "half-done"):
                self.assertIn(part, run["stdin"])
            self.assertIn("resume", " ".join(run["argv"]))
            self.assertIn("auto" if who == "claude" else "sandbox_mode=workspace-write", run["argv"])
            self.assertEqual(lead.resume_all(self.home, self.root)["resumed"], [], "once per interruption")
            self.mark(".started").unlink()
            self.mark(".wrote").unlink()

    def test_while_updating_a_new_tool_is_held_back_not_answered(self):
        name = self.built()
        turn, sent = lead.Turn(), []
        turn.reply = lambda *a: sent.append(a)
        lead.hold()
        lead._question(self.home, name, turn, {"type": "control_request", "request_id": "r1", "request": {
            "subtype": "hook_callback", "input": {"tool_name": "Bash", "tool_use_id": "u7", "tool_input": {"command": "git status"}}}},
            self.root / name, True)
        self.assertEqual((sent, turn.blocked), ([], {"u7"}))

    def test_one_the_person_stopped_stays_stopped(self):
        name = self.built()
        self.lead_act("say", name=name, text="SLEEP")
        self.lead_act("stop", name=name)
        before = len(self.runs())
        self.assertEqual(self.reboot()["resumed"], [])
        self.assertEqual(len(self.runs()), before)

    def test_stop_during_the_wait_is_honoured(self):
        name = self.built()
        self.lead_act("say", name=name, text="SLEEP")
        lead.pause_all(self.home)
        self.lead_act("stop", name=name)
        self.assertEqual(lead.paused(self.home), [])
        lead.release()
        self.assertEqual(lead.resume_all(self.home, self.root)["resumed"], [])

    def test_a_lead_cut_off_again_as_soon_as_it_resumes_is_left_alone(self):
        name = self.built()
        with mock.patch.object(lead, "RESUME", "SLEEP " + lead.RESUME):
            self.lead_act("say", name=name, text="SLEEP")
            self.assertEqual(self.reboot()["resumed"], [name])
            report = self.reboot()
        self.assertEqual(report["resumed"], [])
        self.assertIn("already", report["held"][0]["why"])
        self.assertFalse(lead.busy())
        self.assertEqual(lead.report(self.home)["held"][0]["name"], name)

    def test_one_waiting_on_a_card_shows_the_card_again_and_runs_nothing(self):
        name = self.built()
        command = "git push -f origin main"
        self.lead_act("say", name=name, text=wants("Bash", command=command))
        self.until(lambda: self.state(name)["asks"])
        old = self.state(name)["asks"][0]["id"]
        before = len(self.runs())
        report = self.reboot()
        self.assertEqual((report["resumed"], len(self.runs())), ([], before))
        ask = self.state(name)["asks"][0]
        self.assertEqual(ask["exact"], command)
        self.assertNotEqual(ask["id"], old)
        self.assertFalse(self.mark(".ran").exists())
        with mock.patch.object(lead, "RESUME", wants("Bash", command=command) + " " + lead.RESUME):
            self.lead_act("answer", name=name, id=ask["id"], choice="once")
            self.finish()
        self.assertIn(command, self.mark(".ran").read_text(encoding="utf-8"))
        self.assertEqual(self.state(name)["asks"], [], "the yes covered that command once")

    def test_a_codex_card_survives_a_restart(self):
        name = self.built("codex")
        self.lead_act("say", name=name, text="NEEDSNET")
        self.finish()
        self.assertEqual(self.reboot()["resumed"], [])
        self.assertIn("push the work", self.state(name)["asks"][0]["exact"])

    def test_one_at_its_limit_is_not_resumed(self):
        name = self.built()
        self.lead_act("say", name=name, text="SLEEP")
        lead.stop_all()
        self.finish()
        spend.remember(self.home, {"five_hour": [0.97, time.time() + 3600]})
        before = len(self.runs())
        report = lead.resume_all(self.home, self.root)
        self.assertEqual(len(self.runs()), before)
        self.assertIn("limit", report["held"][0]["why"])


class UpdateTests(Restarting):
    def setUp(self) -> None:
        super().setUp()
        for name, value in (("HOME", self.home), ("ROOT", self.root)):
            patch = mock.patch.object(controller, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.control = controller.Controller()
        self.addCleanup(self.control.store.db.close)

    def job(self, cap):
        jid = self.control.store.submit(cap, {"prompt": "x"})
        if cap != "llm.local":
            self.control.store.approve(jid)
        self.assertEqual(self.control.store.claim("main-pc", [cap])["id"], jid)
        return jid

    def test_a_free_job_is_requeued_and_a_paid_one_is_waited_for(self):
        free, paid = self.job("llm.local"), self.job("llm.claude")
        fence = self.control.store.get(paid)["fence"]
        waiting = threading.Thread(target=self.control.drain, args=(0,), daemon=True)
        waiting.start()
        self.until(lambda: self.control.store.get(free)["state"] == "ready")
        time.sleep(0.3)
        self.assertTrue(waiting.is_alive(), "the paid job was not waited for")
        self.assertEqual(self.control.store.get(paid)["state"], "running")
        self.control.store.finish(paid, fence, True, "done")
        waiting.join(10)
        self.assertFalse(waiting.is_alive())

    def test_nothing_is_claimed_while_updating(self):
        self.control.store.submit("llm.local", {"prompt": "x"})
        self.control.holding = True
        self.assertFalse(self.control.dispatch_once())

    def test_a_failed_test_run_pauses_nothing(self):
        name = self.built()
        self.lead_act("say", name=name, text="SLEEP")
        with mock.patch.object(setup, "update", side_effect=ValueError("Not updated: the tests failed.")):
            self.control.update_now(lambda: self.fail("restarted"))
        self.assertIn("tests failed", self.control.update["error"])
        self.assertTrue(lead.busy())
        self.assertFalse(self.control.holding)

    def test_update_pauses_installs_restarts_and_a_failed_install_resumes(self):
        name = self.built()
        self.lead_act("say", name=name, text="SLEEP")
        seen = []

        def install(root, home, before=None):
            before()
            seen.append((lead.busy(), lead.paused(self.home)))

        with mock.patch.object(setup, "update", install), mock.patch.object(setup, "restart", lambda home: seen.append("restart")):
            self.control.update_now(lambda: seen.append("shutdown"))
        self.assertEqual(seen, [(False, [name]), "restart", "shutdown"])

        def broken(root, home, before=None):
            before()
            raise OSError("disk full")

        lead.release()
        with mock.patch.object(setup, "update", broken):
            self.control.update_now(lambda: self.fail("restarted"))
        self.finish()
        self.assertEqual(lead.report(self.home)["resumed"], [name], "paused leads carry on if the install did not happen")


if __name__ == "__main__":
    unittest.main()
