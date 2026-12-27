from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import context_index
import context_pack
import mcp_server


class ContextIndexTests(unittest.TestCase):
    def _make_workspace(self, tmp: Path) -> tuple[Path, Path]:
        root = tmp / "Developer"
        root.mkdir()
        db = tmp / "context-index.db"

        # Active repo 1
        repo = root / "alpha"
        (repo / ".git").mkdir(parents=True)
        (repo / "AGENTS.md").write_text(
            "# Alpha Agent\n\nRoute via icm/INDEX.md.\n\n## Verify\n\nRun pytest alpha_tests.\n",
            encoding="utf-8",
        )
        (repo / "src").mkdir()
        (repo / "src" / "worker.py").write_text(
            "\n".join(f"# line {i}" for i in range(1, 20))
            + "\ndef process_clip(item):\n    return item.strip()\n"
            + "\n".join(f"# tail {i}" for i in range(22, 45)),
            encoding="utf-8",
        )
        (repo / "graphify-out").mkdir()
        (repo / "graphify-out" / "graph.json").write_text(
            json.dumps({
                "nodes": [
                    {
                        "id": "src_worker_process_clip",
                        "label": "process_clip",
                        "norm_label": "process_clip",
                        "community_name": "WorkerCore",
                        "source_file": "src/worker.py",
                        "source_location": "L20",
                    }
                ]
            }),
            encoding="utf-8",
        )

        # Noise & worktree copies that must be skipped
        wt = root / "alpha-worktree"
        wt.mkdir()
        (wt / ".git").write_text("gitdir: ../alpha/.git/worktrees/wt\n", encoding="utf-8")
        (wt / "AGENTS.md").write_text("# Worktree should be skipped\n", encoding="utf-8")

        backup = root / "alpha-backup"
        backup.mkdir()
        (backup / "AGENTS.md").write_text("# Backup should be skipped\n", encoding="utf-8")

        shots = root / "alpha-shots"
        shots.mkdir()
        (shots / "AGENTS.md").write_text("# Shots should be skipped\n", encoding="utf-8")

        return root, db

    def test_build_incremental_and_skip_rules(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root, db = self._make_workspace(Path(td))
            st1 = context_index.build_index(root=root, db_path=db, include_home=False)
            self.assertEqual(st1["repos"], 1)
            self.assertEqual(st1["files_indexed"], 2)  # AGENTS.md + graph.json
            self.assertEqual(st1["doc_chunks"], 2)
            self.assertEqual(st1["symbols"], 1)

            # Second run skips unchanged files
            st2 = context_index.build_index(root=root, db_path=db, include_home=False)
            self.assertEqual(st2["files_indexed"], 0)
            self.assertEqual(st2["files_skipped"], 2)

            # Modifying AGENTS.md triggers re-index of just that file
            agents = root / "alpha" / "AGENTS.md"
            agents.write_text(agents.read_text(encoding="utf-8") + "\n## Extra\nNew section.\n", encoding="utf-8")
            st3 = context_index.build_index(root=root, db_path=db, include_home=False)
            self.assertEqual(st3["files_indexed"], 1)
            self.assertEqual(st3["files_skipped"], 1)

    def test_search_punctuation_and_filters(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root, db = self._make_workspace(Path(td))
            context_index.build_index(root=root, db_path=db, include_home=False)

            hits = context_index.search_index("process_clip?! (worker:20)", db_path=db, kind="symbol")
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["repo"], "alpha")
            self.assertEqual(hits[0]["start_line"], 20)

            doc_hits = context_index.search_index("pytest", db_path=db, repo="alpha", kind="doc")
            self.assertEqual(len(doc_hits), 1)
            self.assertEqual(doc_hits[0]["title"], "Verify")
            self.assertEqual(doc_hits[0]["start_line"], 5)

            empty = context_index.search_index("pytest", db_path=db, repo="beta")
            self.assertEqual(empty, [])

    def test_context_pack_query_and_manual_modes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root, db = self._make_workspace(Path(td))
            context_index.build_index(root=root, db_path=db, include_home=False)

            code, out = context_pack.pack_query("process_clip", db_path=db, radius=3, max_bytes=4000)
            self.assertEqual(code, 0)
            self.assertIn("def process_clip(item):", out)
            self.assertIn("Status: pass: packed 1 slice(s) from 1 file(s)", out)

            # Legacy positional file mode
            agents = root / "alpha" / "AGENTS.md"
            m_code, m_out, m_err = context_pack.pack_files([agents], max_bytes=60_000)
            self.assertEqual(m_code, 0)
            self.assertEqual(m_err, "")
            self.assertIn("Status: pass: packed 1 file(s)", m_out)

    def test_mcp_toolkit_context(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root, db = self._make_workspace(Path(td))
            context_index.build_index(root=root, db_path=db, include_home=False)
            orig_db = context_index.DEFAULT_DB
            context_index.DEFAULT_DB = db
            try:
                st_text, st_err = mcp_server.call("toolkit_context", {"action": "status"}, root)
                self.assertFalse(st_err)
                self.assertIn("repos=1", st_text)

                s_text, s_err = mcp_server.call("toolkit_context", {"action": "search", "query": "process_clip"}, root)
                self.assertFalse(s_err)
                self.assertIn("process_clip", s_text)

                p_text, p_err = mcp_server.call("toolkit_context", {"action": "pack", "query": "Verify"}, root)
                self.assertFalse(p_err)
                self.assertIn("Run pytest alpha_tests.", p_text)
            finally:
                context_index.DEFAULT_DB = orig_db


if __name__ == "__main__":
    unittest.main()
