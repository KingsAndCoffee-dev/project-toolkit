import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dsm import controller, local, usage
from icm_actuator import activity


class ActivityTest(unittest.TestCase):
    def test_a_run_appears_then_finishes(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"DSM_HOME": home}):
            path = activity.start("git status")
            self.assertEqual(controller.activity(Path(home))[0]["state"], "running")
            activity.finish(path, True, "clean")
            entry = controller.activity(Path(home))[0]
            self.assertEqual((entry["state"], entry["title"], entry["cap"]), ("done", "git status", "actuator"))

    def test_a_cut_off_run_is_not_shown_running(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"DSM_HOME": home}):
            path = activity.start("long job")
            with mock.patch("time.time", return_value=path.stat().st_mtime + 5000):
                self.assertEqual(controller.activity(Path(home))[0]["state"], "failed")

    def test_a_chat_tab_reply_shows_as_local_model_work(self):
        reply = mock.MagicMock()
        reply.__iter__.return_value = iter([b'{"message": {"content": "hi"}}'])
        opener = mock.Mock(**{"open.return_value": reply})
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"DSM_HOME": home}), \
                mock.patch.object(local, "installed", return_value=["m"]), \
                mock.patch.object(local, "_server", return_value="http://127.0.0.1:1"), \
                mock.patch("urllib.request.build_opener", return_value=opener):
            pieces = local.chat(Path(home), Path(home), "m", [{"role": "user", "content": "say hi"}])
            self.assertEqual(next(pieces), "hi")
            entry = controller.activity(Path(home))[0]
            self.assertEqual((entry["state"], entry["cap"], entry["title"]), ("running", "llm.local", "Chat (m): say hi"))
            self.assertEqual(list(pieces), [])
            self.assertEqual(controller.activity(Path(home))[0]["state"], "done")

    def test_a_claude_chat_shows_from_prompt_to_stop(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"DSM_HOME": home}):
            activity.chat_started("abc12345-long", "fix the bug")
            entry = controller.activity(Path(home))[0]
            self.assertEqual((entry["state"], entry["cap"], entry["title"]), ("running", "llm.claude", "Claude: fix the bug"))
            usage.stop({"session_id": "abc12345-long"})
            self.assertEqual(controller.activity(Path(home))[0]["state"], "done")


if __name__ == "__main__":
    unittest.main()
