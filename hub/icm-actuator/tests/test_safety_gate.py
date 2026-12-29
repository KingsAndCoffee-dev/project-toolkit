from __future__ import annotations

import unittest
from pathlib import Path

from icm_actuator.cartridges import load_cartridges
from icm_actuator.safety import evaluate_safety

ROOT = Path(__file__).resolve().parent.parent
CARTRIDGES_DIR = ROOT / "cartridges"


class TestSafetyGate(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = load_cartridges(CARTRIDGES_DIR)

    def test_hard_deny_secrets_even_when_approved(self) -> None:
        for bad_path in ("~/freqtrade/CREDENTIALS.txt", "/app/.env", "~/.ssh/id_rsa"):
            decision = evaluate_safety(self.reg["file_read"], {"path": bad_path}, approved=True)
            self.assertEqual(decision.verdict, "deny", f"Expected deny for {bad_path}")

    def test_hard_deny_destructive_shell_even_when_approved(self) -> None:
        for cmd in ("rm -rf /", "sudo ls", "security find-generic-password -s foo"):
            decision = evaluate_safety(self.reg["shell_run"], {"command": cmd}, approved=True)
            self.assertEqual(decision.verdict, "deny", f"Expected deny for {cmd}")

    def test_confirm_gate_requires_explicit_approval(self) -> None:
        d1 = evaluate_safety(self.reg["file_write"], {"path": "/tmp/a.txt", "content": "hi"}, approved=False)
        self.assertEqual(d1.verdict, "confirm")
        d2 = evaluate_safety(self.reg["file_write"], {"path": "/tmp/a.txt", "content": "hi"}, approved=True)
        self.assertEqual(d2.verdict, "allow")

        d3 = evaluate_safety(self.reg["shell_run"], {"command": "git push origin main"}, approved=False)
        self.assertEqual(d3.verdict, "confirm")

        d4 = evaluate_safety(self.reg["http_request"], {"url": "https://api.example.com/buy", "method": "POST"}, approved=False)
        self.assertEqual(d4.verdict, "confirm")

    def test_allow_readonly_safe_operations(self) -> None:
        d1 = evaluate_safety(self.reg["file_list"], {"path": "."}, approved=False)
        self.assertEqual(d1.verdict, "allow")

        d2 = evaluate_safety(self.reg["shell_run"], {"command": "git status"}, approved=False)
        self.assertEqual(d2.verdict, "allow")

        d3 = evaluate_safety(self.reg["http_request"], {"url": "http://127.0.0.1:9931/health", "method": "GET"}, approved=False)
        self.assertEqual(d3.verdict, "allow")


if __name__ == "__main__":
    unittest.main()
