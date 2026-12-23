"""TOOLKIT WINDOW: only reachable through its secret link, only runs fixed actions, readable by everyone."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import toolkit_ui
from support import run, write


def call(url: str, data: dict | None = None, headers: dict | None = None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=headers or {},
                                 method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


class UiServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.proj = Path(cls._tmp.name) / "p"
        write(cls.proj, "AGENTS.md", "# Rules\n")
        cls.server = toolkit_ui.make_server(str(cls.proj))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{toolkit_ui.Handler.port}"
        cls.token = toolkit_ui.Handler.token

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls._tmp.cleanup()

    def api(self, name: str, data: dict | None = None, token: str | None = None, **headers):
        return call(f"{self.base}/api/{name}", data or {}, {"X-Token": self.token if token is None else token, "Content-Type": "application/json", **headers})

    def test_the_settings_window_lists_switches_and_toggles_one(self) -> None:
        subprocess.run(["git", "init", "-q", str(self.proj)], check=True)
        code, body = self.api("settings", {"folder": str(self.proj)})
        self.assertEqual(code, 200)
        self.assertTrue(any(s["id"] == "prompt_hook" for s in json.loads(body)["switches"]))
        code, body = self.api("toggle", {"folder": str(self.proj), "id": "prompt_hook", "on": False})
        self.assertFalse(next(s for s in json.loads(body)["switches"] if s["id"] == "prompt_hook")["on"])
        self.assertEqual(self.api("toggle", {"folder": str(self.proj), "id": "prompt_hook", "on": False}, token="bad")[0], 403)

    def test_the_prefs_window_reads_settings_and_refuses_unknown_keys(self) -> None:
        code, body = self.api("prefs")
        self.assertEqual(code, 200, body)
        self.assertIn("choices", json.loads(body))
        self.assertEqual(self.api("prefs_set", {"key": "no.such_key", "value": 1})[0], 400)  # refused before any write

    def test_the_feature_index_and_read_only_design_actions(self) -> None:
        code, body = self.api("features")
        feats = json.loads(body)["features"]
        self.assertEqual(code, 200)
        self.assertTrue(all(f["command"] and f["name"] for f in feats))
        runnable = {f["action"] for f in feats if f["action"]}
        self.assertTrue(runnable <= set(toolkit_ui.toolkit.ACTIONS), runnable)  # every Open button maps to a real, fixed action
        code, body = self.api("design", {"folder": str(self.proj), "name": "no-such-project"})
        self.assertIn(json.loads(body)["status"], ("bad", "warn"))
        code, body = self.api("materials", {"folder": str(self.proj), "name": "velvet"})
        res = json.loads(body)
        self.assertEqual(res["swatch"], "#4A2A5C")
        self.assertIn("css", res["files"])
        code, body = self.api("materials", {"folder": str(self.proj), "name": "../../etc/passwd"})
        self.assertEqual(json.loads(body)["status"], "bad")
        self.assertEqual(self.api("design", token="bad")[0], 403)

    def test_only_the_secret_link_opens_the_page(self) -> None:
        self.assertEqual(call(self.base + "/")[0], 403)
        self.assertEqual(call(self.base + "/?t=wrong")[0], 403)
        code, body = call(f"{self.base}/?t={self.token}")
        self.assertEqual(code, 200)
        self.assertIn(self.token, body)
        self.assertNotIn("__TOKEN__", body)

    def test_actions_need_the_token_and_the_right_host(self) -> None:
        self.assertEqual(self.api("check", {"folder": str(self.proj)}, token="nope")[0], 403)
        self.assertEqual(self.api("check", {"folder": str(self.proj)}, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.api("check", {"folder": str(self.proj)}, Host="evil.example")[0], 403)

    def test_only_the_fixed_actions_exist(self) -> None:
        for name in ("shell", "run", "../etc/passwd", "gate"):
            self.assertEqual(self.api(name, {"folder": str(self.proj)})[0], 404, name)

    def test_full_walkthrough_over_http(self) -> None:
        code, body = self.api("status", {"folder": str(self.proj)})
        self.assertFalse(json.loads(body)["gate"])
        code, body = self.api("setup", {"folder": str(self.proj), "confirmed": True})
        self.assertEqual(code, 200)
        self.assertIn("set up", json.loads(body)["headline"])
        code, body = self.api("check", {"folder": str(self.proj)})
        self.assertEqual(json.loads(body)["status"], "good", body)
        code, body = self.api("review", {"folder": str(self.proj)})
        self.assertIn("AGENTS.md", json.loads(body)["files"])

    def test_folder_names_with_quotes_and_backslashes_cannot_break_the_page(self) -> None:
        old = toolkit_ui.Handler.default_folder
        toolkit_ui.Handler.default_folder = 'C:\\Users\\Sam"><script>x</script>'
        try:
            body = call(f"{self.base}/?t={self.token}")[1]
        finally:
            toolkit_ui.Handler.default_folder = old
        self.assertNotIn("<script>x</script>", body)
        self.assertIn("C:\\Users\\Sam&quot;&gt;", body)  # shown once, not doubled

    def test_oversized_or_broken_requests_do_not_crash_it(self) -> None:
        req = urllib.request.Request(f"{self.base}/api/check", data=b"{not json", headers={"X-Token": self.token}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req, timeout=10)
        self.assertEqual(caught.exception.code, 400)

    def test_the_page_itself_passes_the_roast_and_loads_nothing_external(self) -> None:
        html = toolkit_ui.PAGE.read_text(encoding="utf-8")
        self.assertNotRegex(html, r"https?://")
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp), "src/page.html", html)
            done = run("ui_check.py", "src", "--list", cwd=Path(tmp))
            self.assertIn("Status: pass: 0 known findings", done.stdout, done.stdout)  # held to the toolkit's own UI rules


if __name__ == "__main__":
    unittest.main()
