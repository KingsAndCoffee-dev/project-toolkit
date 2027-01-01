from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import answer_cache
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

    def test_context_pack_cross_domain_enrichment_and_opt_out(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root, db = self._make_workspace(Path(td))
            repo = root / "alpha"
            (repo / "src" / "helpers.py").write_text("def normalize_item(x):\n    return x.lower()\n", encoding="utf-8")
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
                        },
                        {
                            "id": "src_helpers_normalize_item",
                            "label": "normalize_item",
                            "norm_label": "normalize_item",
                            "community_name": "WorkerCore",
                            "source_file": "src/helpers.py",
                            "source_location": "L1",
                        },
                    ],
                    "links": [
                        {
                            "source": "src_worker_process_clip",
                            "target": "src_helpers_normalize_item",
                            "relation": "calls",
                        }
                    ],
                }),
                encoding="utf-8",
            )
            context_index.build_index(root=root, db_path=db, include_home=False)

            # Seed answer cache under repo/.toolkit/answers
            store = answer_cache.store_dir(repo)
            answer_cache.save(
                repo,
                store,
                kind="ask",
                question="how does process_clip work",
                answer="process_clip strips whitespace before delegating to normalize_item.",
            )

            # Seed 4 lessons in repo/.toolkit/lessons.jsonl (real lessons.py if present, else mock)
            lessons_file = repo / ".toolkit" / "lessons.jsonl"
            lessons_file.parent.mkdir(parents=True, exist_ok=True)
            lessons_file.write_text(
                "\n".join(
                    json.dumps({
                        "ts": 1700000000 + i,
                        "kind": "failure",
                        "task": f"Lesson {i} process_clip",
                        "failure": f"Failed case {i} in process_clip",
                        "fix": f"Apply fix {i}",
                        "tags": ["process_clip"],
                    })
                    for i in range(1, 5)
                ) + "\n",
                encoding="utf-8",
            )

            prev_lessons = sys.modules.get("lessons")
            mocked_lessons = False
            try:
                import lessons as _real_lessons  # noqa: F401
            except ImportError:
                fake_lessons = types.ModuleType("lessons")
                fake_lessons.find_lessons = lambda q, path=None, limit=3: [  # type: ignore[attr-defined]
                    {"task": f"Lesson {i} {q}", "failure": f"Failed case {i}", "fix": f"Apply fix {i}"}
                    for i in range(4, 0, -1)
                ][:limit]
                sys.modules["lessons"] = fake_lessons
                mocked_lessons = True

            try:
                code, out = context_pack.pack_query(
                    "process_clip",
                    db_path=db,
                    radius=3,
                    max_bytes=8000,
                    include_extra=True,
                    root=repo,
                )
                self.assertEqual(code, 0)
                self.assertIn("## Cached Answers", out)
                self.assertIn("strips whitespace", out)
                self.assertIn("## Past Lessons", out)
                # Top 3 lessons capped (4 seeded, most recent 4, 3, 2 returned)
                self.assertIn("Lesson 4", out)
                self.assertIn("Lesson 3", out)
                self.assertIn("Lesson 2", out)
                self.assertNotIn("Lesson 1", out)
                self.assertIn("## Graph Neighbors", out)
                self.assertIn("normalize_item", out)
                self.assertIn("src/helpers.py", out)
                self.assertTrue(out.splitlines()[-1].startswith("Status: pass: packed "))

                # Opt-out via include_extra=False
                code_no, out_no = context_pack.pack_query(
                    "process_clip",
                    db_path=db,
                    radius=3,
                    max_bytes=8000,
                    include_extra=False,
                    root=repo,
                )
                self.assertEqual(code_no, 0)
                self.assertNotIn("## Cached Answers", out_no)
                self.assertNotIn("## Past Lessons", out_no)
                self.assertNotIn("## Graph Neighbors", out_no)
                self.assertTrue(out_no.splitlines()[-1].startswith("Status: pass: packed "))

                # Tight max_bytes skips extras that do not fit while preserving Status line
                code_tight, out_tight = context_pack.pack_query(
                    "process_clip",
                    db_path=db,
                    radius=3,
                    max_bytes=260,
                    include_extra=True,
                    root=repo,
                )
                self.assertEqual(code_tight, 0)
                self.assertTrue(out_tight.splitlines()[-1].startswith("Status: pass: packed "))
                self.assertNotIn("## Cached Answers", out_tight)
            finally:
                if mocked_lessons:
                    if prev_lessons is None:
                        sys.modules.pop("lessons", None)
                    else:
                        sys.modules["lessons"] = prev_lessons


    def test_safe_home_survives_missing_home_directory(self) -> None:
        # Normal case is unchanged.
        self.assertEqual(context_index._safe_home(), Path.home())
        # Windows raises RuntimeError from Path.home() when HOME and USERPROFILE are unset.
        code = """
import os, sys, tempfile
from pathlib import Path
def boom(*a, **k):
    raise RuntimeError('Could not determine home directory.')
Path.home = classmethod(boom)
sys.path.insert(0, sys.argv[1])
import mcp_server, context_index
assert context_index._safe_home() == Path(tempfile.gettempdir()), context_index._safe_home()
os.environ['USERPROFILE'] = sys.argv[2]
assert context_index._safe_home() == Path(sys.argv[2])
print('ok')
"""
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run(
                [sys.executable, "-c", code, str(TOOLS_DIR), tmp],
                capture_output=True, text=True,
                env={k: v for k, v in os.environ.items() if k not in ("HOME", "USERPROFILE")},
            )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("ok", done.stdout)

if __name__ == "__main__":
    unittest.main()
