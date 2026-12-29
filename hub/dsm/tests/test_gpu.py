import tempfile
import unittest
from pathlib import Path

from dsm import gpu


class GuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.did, self.load, self.heat = Path(tmp.name), [], 95, 50

    def guard(self, pids=(7,)):
        note = lambda what: lambda p: self.did.append((what, list(p)))
        return gpu.Guard(self.home, usage=lambda: self.load, runners=lambda: list(pids), freeze=note("freeze"),
                         wake=note("wake"), stop=note("stop"), sleep=lambda s: self.did.append(("sleep", s)),
                         temp=lambda: self.heat)

    def test_over_the_limit_freezes_then_always_wakes(self):
        gpu.change(self.home, limit=60)
        guard = self.guard()
        guard.step()
        self.assertEqual([d[0] for d in self.did if d[0] != "sleep"], ["freeze", "wake"])
        self.assertTrue(guard.status()["slowed"])
        for _ in range(20):
            guard.step()
        self.assertGreaterEqual(guard.run_share, 0.19)  # never frozen for the whole cycle
        self.load = 10
        for _ in range(5):
            guard.step()
        self.assertFalse(guard.slowed)

    def test_under_the_limit_or_other_apps_are_left_alone(self):
        self.load = 40
        self.guard().step()
        self.load = 99
        self.guard(pids=()).step()
        self.assertEqual(self.did, [])

    def test_off_switch_stops_model_runners(self):
        gpu.change(self.home, off=True)
        self.load = 0
        self.guard().step()
        self.assertEqual(self.did, [("stop", [7])])
        self.assertEqual(gpu.change(self.home, off=False, limit=500), {"limit": 100, "temp": 80, "off": False})

    def test_full_use_while_cool_slows_when_hot_and_recovers(self):
        self.load = 100
        guard = self.guard()
        guard.step()
        self.assertEqual(self.did, [])
        self.heat = 82
        guard.step()
        self.assertEqual(guard.run_share, 0.9)
        self.heat = 89
        guard.step()
        self.assertAlmostEqual(guard.run_share, 0.2)
        self.heat = 78  # inside the gap: hold, do not flap
        guard.step()
        self.assertAlmostEqual(guard.run_share, 0.2)
        self.heat = 60
        for _ in range(10):
            guard.step()
        self.assertEqual((guard.run_share, guard.slowed), (1.0, False))

    def test_old_saved_limit_is_dropped(self):
        (self.home / "gpu.json").write_text('{"limit": 60, "off": false}', encoding="utf-8")
        self.assertEqual(gpu.settings(self.home)["limit"], 100)


if __name__ == "__main__":
    unittest.main()
