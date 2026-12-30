"""Stop really ends what it says it ends, and Home's plan use and suggestions come from real readings."""
from __future__ import annotations

import json
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_lead  # noqa: E402
import test_locks  # noqa: E402

from dsm import caps, controller, lead, orca, spend, working  # noqa: E402

TREE = '''
import os, subprocess, sys, time
where = WHERE
open(where + ".pid.0", "w").write(str(os.getpid()))
grand = "import os,sys,time; open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(60)"
middle = ("import os,subprocess,sys,time; open(sys.argv[1], 'w').write(str(os.getpid())); "
          "subprocess.Popen([sys.executable, '-c', sys.argv[3], sys.argv[2]]); time.sleep(60)")
subprocess.Popen([sys.executable, "-c", middle, where + ".pid.1", where + ".pid.2", grand])
time.sleep(60)
'''


def family(case, where: Path) -> list:
    """Wait for the program, its child and its grandchild to say who they are."""
    files = [Path(f"{where}.pid.{n}") for n in range(3)]
    until = time.time() + 20
    while time.time() < until and not all(f.is_file() and f.read_text() for f in files):
        time.sleep(0.05)
    pids = [int(f.read_text()) for f in files]
    case.assertTrue(all(test_lead.alive(p) for p in pids), "the three fake processes should be running")
    return pids


def all_gone(case, pids: list) -> None:
    until = time.time() + 15
    while time.time() < until and any(test_lead.alive(p) for p in pids):
        time.sleep(0.1)
    case.assertEqual([p for p in pids if test_lead.alive(p)], [], "left running after Stop")


class JobStopTests(test_locks.Base):
    post = test_locks.RouteTests.post

    def setUp(self):
        super().setUp()
        self.root = self.home / "work"
        self.root.mkdir()
        patch = mock.patch.object(controller, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.server = controller.Server(("127.0.0.1", 0), controller.make_handler(self.control))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.host = f"127.0.0.1:{controller.PORT}"

    def run_job(self, cap: str, args: dict) -> tuple:
        jid = self.store.submit(cap, args)
        job = self.store.claim("main-pc", [cap])
        self.assertEqual(job["id"], jid)
        self.control.busy["main-pc"][caps.CAPS[cap]["slot"]] += 1
        thread = threading.Thread(target=self.control._work, args=("main-pc", job), daemon=True)
        thread.start()
        return jid, thread

    def test_stop_ends_the_program_its_child_and_its_grandchild(self):
        where = self.home / "gate"
        tools = self.root / "project-toolkit" / "tools"
        tools.mkdir(parents=True)
        (tools / "gate.py").write_text(TREE.replace("WHERE", repr(str(where))), encoding="utf-8")
        jid, thread = self.run_job("gate.fast", {"path": "."})
        pids = family(self, where)
        self.assertEqual(self.post("/api/cancel", {"id": jid}, own=False)[0], 403)
        self.assertTrue(all(test_lead.alive(p) for p in pids))
        self.assertEqual(self.post("/api/cancel", {"id": jid}), (200, {"ok": True}))
        all_gone(self, pids)
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(self.store.get(jid)["state"], "cancelled")

    def test_stop_hangs_up_on_the_local_model(self):
        heard, hung_up = threading.Event(), threading.Event()

        class Slow(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                heard.set()
                self.connection.settimeout(30)
                if not self.connection.recv(1):  # nothing more is sent, so this returns when the caller hangs up
                    hung_up.set()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with mock.patch.object(caps, "OLLAMA", f"http://127.0.0.1:{server.server_port}/api/generate"):
            jid, thread = self.run_job("llm.coder", {"prompt": "add two numbers"})
            job = self.store.get(jid)
            if job["state"] != "running":
                self.skipTest("llm.coder did not start")
            self.assertTrue(heard.wait(20), "the model was never asked")
            self.assertEqual(self.post("/api/cancel", {"id": jid})[0], 200)
            self.assertTrue(hung_up.wait(10), "the model server was not hung up on")
            thread.join(10)
        self.assertFalse(thread.is_alive())

    def test_what_cannot_be_stopped_says_so_instead(self):
        for cap, worker, word in (("llm.local", "main-pc", "finishes"), ("gate.fast", "msi", "other computer"),
                                  ("orca.agent", "main-pc", "window")):
            job = {"state": "running", "worker": worker, "cap": cap}
            self.assertIn(word, controller.cannot_stop(job))
            self.assertEqual(controller.cannot_stop(dict(job, state="queued")), "")
            row = working.view([{**job, "id": 7, "args": {"prompt": "x"}, "created": time.time()}], [],
                               self.home, cant=controller.cannot_stop)
            found = [r for p in row["projects"] for r in p["rows"] if r.get("cant")]
            self.assertTrue(found and "stop" not in found[0], row)

    def test_closing_an_agent_window_is_checked_not_assumed(self):
        still = lambda *a, **k: {"terminals": [{"handle": "term_a1", "connected": True}]}
        with mock.patch.object(orca, "call", still), mock.patch.object(orca, "SETTLE", 0.2):
            with self.assertRaisesRegex(ValueError, "still running"):
                orca.act({"do": "close", "handle": "term_a1"})


class LeadStopTests(test_lead.Fake):
    def wait_for(self, check, what):
        until = time.time() + 20
        while time.time() < until and not check():
            time.sleep(0.05)
        self.assertTrue(check(), what)

    def test_stop_ends_the_lead_and_everything_it_started(self):
        name = self.lead_act("begin", idea="TREE bakery", answers={}, lead="claude")["name"]
        pids = family(self, self.log)
        self.wait_for(lambda: lead.live(self.home, self.root)[0]["helpers"] == ["draw the menu"], "helper not shown")
        self.lead_act("stop", name=name)
        all_gone(self, pids)
        self.finish()

    def test_helpers_that_cannot_be_seen_are_said_to_be_unseen(self):
        self.begin("codex")
        row = lead.live(self.home, self.root)[0]
        self.assertIsNone(row["helpers"])
        self.assertIn("cannot be seen", row["cant_see"])
        rows = working.leading([row])
        self.assertIn("cannot be seen", rows[0]["note"])
        self.assertNotIn("stop", rows[0])

    def test_antigravity_keeps_its_work_in_the_program_that_stop_ends(self):
        self.begin("antigravity")
        self.assertIn("--no-server", self.runs()[-1]["argv"])


def log(folder: Path, five: float, week: float, resets: float) -> None:
    path = folder / "2026" / "12" / "30"
    path.mkdir(parents=True, exist_ok=True)
    limits = {name: {"used_percent": used, "window_minutes": minutes, "resets_at": resets}
              for name, used, minutes in (("primary", five, 300), ("secondary", week, 10080))}
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    (path / "x.jsonl").write_text(json.dumps({"payload": {"text": "private words"}}) + "\n"
                                  + json.dumps({"timestamp": stamp, "payload": {"rate_limits": limits}}) + "\n", encoding="utf-8")


class SpendTests(test_lead.Fake):
    def rows(self) -> dict:
        return {r["label"]: r for r in spend.view(self.home, self.store)["rows"]}

    def test_each_number_is_a_reading_or_says_it_is_not_there(self):
        rows = self.rows()
        self.assertEqual(rows["Claude: plan left"]["how"], "unknown")
        self.assertEqual(rows["Codex: plan left"]["how"], "unknown")
        self.assertEqual(rows["Antigravity: last 5 hours"]["value"], "0% used")
        self.assertEqual(rows["Antigravity: this week (Claude and GPT models)"]["value"], "10% used")
        log(self.codex_logs, 41.0, 12.0, time.time() + 3600)
        for who in ("claude", "codex", "antigravity"):
            self.begin(who, idea=f"a {who} page")
        rows = self.rows()
        self.assertEqual((rows["Claude: last 5 hours"]["value"], rows["Claude: this week"]["value"]), ("30% used", "80% used"))
        self.assertEqual((rows["Codex: last 5 hours"]["value"], rows["Codex: last 5 hours"]["how"]), ("41% used", "measured"))
        self.assertIn("As of", rows["Codex: this week"]["note"])
        self.assertNotIn("private words", json.dumps(spend.view(self.home, self.store)))
        for name, total in (("Claude", "1,115"), ("Codex", "2,030"), ("Antigravity", "21,754")):
            row = rows[f"{name}: tokens, last 7 days"]
            self.assertEqual((row["value"], row["how"]), (f"{total} tokens in 1 answer.", "measured"))

    def test_a_turn_without_a_number_is_unknown(self):
        self.begin(idea="BREAK it")
        self.assertIsNone(spend.turns(self.home)[0]["tokens"])
        self.assertEqual(spend.turns(self.home)[0]["how"], "unknown")

    def test_a_window_that_has_reset_is_not_counted(self):
        log(self.codex_logs, 99.0, 99.0, time.time() - 5)
        self.assertEqual(spend.share(self.home, "codex")[0], None)
        self.assertIn("reset since", self.rows()["Codex: last 5 hours"]["value"])


class SuggestTests(test_lead.Fake):
    def setUp(self):
        super().setUp()
        self.bake = self.begin(idea="bake shop page")
        self.games = self.begin("codex", idea="puzzle game")
        self.lead_act("go", name=self.bake)
        self.finish()
        (self.root / self.bake / "PLAN.md").write_text(
            "## Tasks\n- [ ] Draft the menu words (free AI)\n- [ ] Write the text for the about page\n"
            "- [ ] Fix the cart\n- [x] Draft the title\n", encoding="utf-8")

    def suggestion(self, name, codex=10.0):
        lead._remember(self.home, {"five_hour": [0.83, time.time() + 3600], "seven_day": [0.2, time.time() + 9000]})
        log(self.codex_logs, codex, codex, time.time() + 3600)
        return self.state(name)["suggest"]

    def test_each_project_gets_its_own(self):
        bake = self.suggestion(self.bake)
        self.assertEqual(bake["text"], f"{self.bake}: Claude is at 83%.")
        moves = [t["do"]["to"] for t in bake["tips"] if t.get("do", {}).get("kind") == "switch"]
        self.assertEqual(moves, ["antigravity", "codex"])
        self.assertTrue(all(t["do"]["name"] == self.bake for t in bake["tips"] if t.get("do", {}).get("kind") == "switch"))
        drafts = [t["text"] for t in bake["tips"] if "drafting step" in t["text"]][0]
        self.assertIn("these 2 drafting steps", drafts)
        self.assertNotIn("Fix the cart", drafts)
        self.assertIsNone(self.suggestion(self.games))
        games = self.suggestion(self.games, codex=90.0)
        self.assertIn("Codex is at 90%", games["text"])
        self.assertEqual([t["do"]["to"] for t in games["tips"] if t.get("do", {}).get("kind") == "switch"], ["antigravity"])

    def test_one_press_moves_that_project_only_and_keeps_its_go(self):
        self.suggestion(self.bake)
        runs = len(self.runs())
        self.lead_act("switch", name=self.bake, to="antigravity")
        self.assertEqual((self.state(self.bake)["lead"], self.state(self.bake)["go"]), ("antigravity", True))
        self.assertEqual((self.state(self.games)["lead"], len(self.runs())), ("codex", runs))
        self.assertIn("Antigravity is now leading", self.texts(self.bake, "divider"))
        log(self.codex_logs, 96.0, 10.0, time.time() + 3600)
        with self.assertRaisesRegex(ValueError, "near its limit"):
            self.lead_act("switch", name=self.bake, to="codex")

    def test_the_hand_over_skips_a_program_that_is_full(self):
        lead._remember(self.home, {"five_hour": [0.96, time.time() + 3600]})
        log(self.codex_logs, 97.0, 10.0, time.time() + 3600)
        self.lead_act("say", name=self.bake, text="hello")
        self.finish()
        self.assertEqual(self.state(self.bake)["lead"], "antigravity")

    def test_warnings_start_at_80(self):
        log(self.codex_logs, 79.0, 10.0, time.time() + 3600)
        self.assertEqual([w for w in spend.warnings(spend.readings(self.home)) if w.startswith("Codex")], [])
        log(self.codex_logs, 80.0, 10.0, time.time() + 3600)
        self.assertTrue([w for w in spend.warnings(spend.readings(self.home)) if "80%" in w])


if __name__ == "__main__":
    unittest.main()
