"""Preview, Log and Usage for one project. The preview is another origin that can reach nothing of the dashboard."""
from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsm import controller, lead, project  # noqa: E402
from test_ask import wants  # noqa: E402
from test_lead import Fake  # noqa: E402


def fetch(url, method="GET", headers=None):
    request = urllib.request.Request(url, method=method, headers=headers or {}, data=b"{}" if method == "POST" else None)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=10) as got:
            return got.status, got.read(), got.headers
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers


class ProjectTests(Fake):
    def built(self):
        first = self.begin()
        self.lead_act("go", name=first, folder_name="shop")
        self.finish()
        return self.root / "shop"

    def view(self, tab):
        return project.view("shop", tab, self.root, self.home)

    def test_the_log_says_what_was_done_and_hides_secrets(self):
        self.built()
        self.lead_act("say", name="shop", text=wants("Bash", command="git status"))
        self.finish()
        project.note(self.home, "shop", "Claude", "ran", "curl -H 'Authorization: Bearer abc.def-123' token=hunter2 ghp_" + "a" * 36)
        rows = self.view("log")["rows"]
        text = json.dumps(rows)
        for part in ("draw the menu", "You pressed Go"):
            self.assertIn(part, text)
        for secret in ("abc.def-123", "hunter2", "ghp_aaaa"):
            self.assertNotIn(secret, text)
        self.assertTrue(all(row["at"] and row["who"] and row["what"] for row in rows))

    def test_the_log_has_a_size_cap(self):
        self.built()
        with mock.patch.object(project, "LOG_BYTES", 4000):
            for number in range(200):
                project.note(self.home, "shop", "Claude", "ran", f"step {number} " + "x" * 50)
        rows = self.view("log")["rows"]
        self.assertIn("step 199", rows[-1]["text"])
        self.assertLess(sum(len(json.dumps(r)) for r in rows), 5000)

    def test_usage_is_per_turn_and_totalled_by_ai_and_model(self):
        self.built()
        out = self.view("usage")
        self.assertTrue(out["turns"] and all(t["how"] in ("measured", "estimate", "unknown") for t in out["turns"]))
        total = out["totals"][0]
        self.assertEqual((total["who"], total["turns"]), ("Claude", 2))
        self.assertGreater(total["tokens"], 0)
        self.assertIn("model", total)
        self.assertTrue(all(r["how"] in ("measured", "estimate", "unknown") for r in out["plan"]))

    def test_preview_serves_only_this_folders_plain_files_from_another_origin(self):
        folder = self.built()
        (folder / "index.html").write_text("<p>shop</p>", encoding="utf-8")
        (folder / "shot.png").write_bytes(b"\x89PNG")
        for hidden in (".env", "secrets.txt", "id_rsa"):
            (folder / hidden).write_text("key", encoding="utf-8")
        (self.root / "other.txt").write_text("no", encoding="utf-8")
        lead._change(self.home, "shop", [("lead", "see http://localhost:5173/app and http://evil.example/x and http://127.0.0.1:8770/"
                                          " and http://localhost.evil.example/y")])
        out = self.view("preview")
        self.assertEqual([p["name"] for p in out["pictures"]], ["shot.png"])
        self.assertEqual(out["links"], ["http://localhost:5173/app"])
        base = out["page"].rsplit("/", 1)[0]
        self.assertTrue(base.startswith("http://127.0.0.1:"))
        status, body, headers = fetch(out["page"])
        self.assertEqual((status, body), (200, b"<p>shop</p>"))
        self.assertIn("sandbox allow-scripts", headers["Content-Security-Policy"])
        self.assertNotIn("allow-same-origin", headers["Content-Security-Policy"])
        self.assertEqual(fetch(out["pictures"][0]["url"])[0], 200)
        for bad in (".env", "secrets.txt", "id_rsa", "../other.txt", "%2e%2e/other.txt", "..%5cother.txt", "C:/Windows/win.ini",
                    ".git/config", "CLAUDE.md::$DATA"):
            self.assertEqual(fetch(f"{base}/{bad}")[0], 404, bad)
        port = base.split("/")[2]
        self.assertEqual(fetch(f"http://{port}/wrong-key/index.html")[0], 404)
        self.assertNotEqual(fetch(out["page"], "POST")[0], 200)
        self.assertEqual(fetch(out["page"], headers={"Host": "evil.example"})[0], 404)

    def test_the_previewed_page_reaches_no_token_and_no_action(self):
        folder = self.built()
        (folder / "index.html").write_text("x", encoding="utf-8")
        page = self.view("preview")["page"]
        origin = "http://" + page.split("/")[2]
        for name, value in (("HOME", self.home), ("ROOT", self.root)):
            patch = mock.patch.object(controller, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        control = controller.Controller()
        self.addCleanup(control.store.db.close)
        with mock.patch.object(controller, "PORT", 0):
            server = controller.Server(("127.0.0.1", 0), controller.make_handler(control))
        server.server_close()
        with mock.patch.object(controller, "PORT", self.free_port()):
            server = controller.Server(("127.0.0.1", controller.PORT), controller.make_handler(control))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            dash = f"http://127.0.0.1:{controller.PORT}"
            for headers in ({"Origin": origin}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}, {}):
                self.assertEqual(fetch(dash + "/api/session", headers=headers)[0], 403, headers)
                self.assertEqual(fetch(dash + "/api/project?name=shop&tab=log", headers=headers)[0], 403, headers)
            for action in ("lead", "approve", "submit"):
                headers = {"Origin": origin, "X-DSM-Token": control.token, "Sec-Fetch-Site": "cross-site"}
                self.assertEqual(fetch(f"{dash}/api/{action}", "POST", headers)[0], 403, action)
            own = {"Sec-Fetch-Site": "same-origin"}
            self.assertEqual(fetch(dash + "/api/project?name=shop&tab=preview", headers=own)[0], 200)
            self.assertEqual(fetch(dash + "/shop/index.html")[0], 404, "project files are never on the dashboard's origin")

    @staticmethod
    def free_port():
        import socket
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]


if __name__ == "__main__":
    unittest.main()
