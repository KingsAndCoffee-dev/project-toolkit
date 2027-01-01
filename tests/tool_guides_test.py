import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

import ai_router  # noqa: E402
import mcp_server  # noqa: E402
import registry  # noqa: E402
import tool_guides  # noqa: E402


class ToolGuidesTest(unittest.TestCase):
    def test_check_passes_for_all_active_tools(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = tool_guides.cmd_check()
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertIn("Status: pass:", buf.getvalue())

    def test_show_and_registry_guide_return_sections(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = registry.main(["guide", "T01"])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("## ICM Actuator", out)
        self.assertIn("## Direct Run", out)

    def test_mcp_toolkit_guide(self) -> None:
        text, is_err = mcp_server.call("toolkit_guide", {"tool": "T78"}, ROOT)
        self.assertFalse(is_err, text)
        self.assertIn("tk_tool_guides", text)
        self.assertIn("## ICM Actuator", text)

    def test_single_ai_router_optional_multi_ai(self) -> None:
        res_gem = ai_router.route_task("refactor auth module", single_ai="gemini")
        self.assertEqual(res_gem["tier"], "tier1-gemini")
        self.assertTrue(res_gem["single_ai"])
        self.assertIn("single-AI mode", str(res_gem["reviewer"]))

        res_local = ai_router.route_task("check git status", single_ai="local")
        self.assertEqual(res_local["tier"], "tier0-local")

        res_avail = ai_router.route_task("write unit test", available="local,codex")
        self.assertEqual(res_avail["tier"], "tier3-codex")

    def test_sync_actuator_skips_when_missing(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = tool_guides.cmd_sync_actuator("/nonexistent/icm-actuator-missing")
        self.assertEqual(rc, 0)
        self.assertIn("SKIP", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
