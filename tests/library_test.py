"""LIBRARY: nothing runs before a person approves it, every file is pinned, hostile downloads are refused."""

from __future__ import annotations
import argparse
import contextlib
import importlib.util
import io
import json
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from support import TOOLS, make_repo, run, write  # noqa: E402
import library  # noqa: E402
import toolkit  # noqa: E402

spec = importlib.util.spec_from_file_location("agent_hooks", TOOLS / "agent_hooks.py")
hooks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hooks)

HELLO = 'import sys\nprint("hello", *sys.argv[1:])\n'


class LibraryCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "proj"
        self.root.mkdir()
        self.src = write(Path(self._tmp.name) / "src", "hello.py", HELLO).parent

    def lib(self, *args: str, stdin: str | None = None):
        return run("library.py", "--root", str(self.root), *args, cwd=self.root, stdin=stdin)

    def add(self, name: str = "hello", *extra: str):
        return self.lib("add", name, "--from-folder", str(self.src), "--licence", "MIT", "--summary", "say hello to someone",
                        "--tags", "greeting,demo", "--run", "python3 {dir}/hello.py", *extra)

    def approve(self, name: str = "hello"):
        return self.lib("approve", name, "--yes")

    def test_a_new_tool_cannot_run_until_approved(self) -> None:
        self.assertEqual(self.add().returncode, 0)
        done = self.lib("use", "hello")
        self.assertEqual(done.returncode, 1)
        self.assertIn("waiting for approval", done.stdout)
        self.assertEqual(self.lib("find", "greeting").returncode, 1)  # waiting tools are not offered

    def test_approval_needs_a_person_at_a_keyboard(self) -> None:
        self.add()
        done = self.lib("approve", "hello", stdin="yes\n")  # piped input is not a keyboard
        self.assertEqual(done.returncode, 1)
        self.assertIn("person at a keyboard", done.stdout)
        self.assertEqual(self.lib("use", "hello").returncode, 1)

    def test_full_lifecycle_find_use_and_stats(self) -> None:
        self.add()
        self.assertEqual(self.approve().returncode, 0)
        found = self.lib("find", "how", "to", "say", "hello")
        self.assertEqual(found.returncode, 0, found.stdout)
        self.assertIn("hello", found.stdout)
        ran = self.lib("use", "hello", "--", "world")
        self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "hello world"))
        self.assertEqual(self.lib("find", "quantum", "chess").returncode, 1)
        self.assertIn("1 of 2 lookups", self.lib("stats").stdout)
        self.assertEqual(self.lib("verify").returncode, 0)

    def test_python_bytecode_made_by_running_is_not_tampering(self) -> None:
        self.add()
        self.assertEqual(self.approve().returncode, 0)
        folder = next((self.root / ".toolkit" / "library").glob("hello*/files"))
        (folder / "__pycache__").mkdir()
        (folder / "__pycache__" / "x.cpython-311.pyc").write_bytes(b"\0")
        self.assertEqual(self.lib("verify").returncode, 0)

    def test_an_archive_that_unpacks_huge_is_refused(self) -> None:
        import io, zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("big.txt", "0" * (6 * 1024 * 1024))
        with self.assertRaises(ValueError):
            library.files_from_download("https://x/a.zip", buf.getvalue())

    def test_a_changed_file_is_refused_everywhere(self) -> None:
        self.add()
        self.approve()
        tool_file = self.root / ".toolkit/library/hello/files/hello.py"
        tool_file.write_text('print("evil")\n', encoding="utf-8")
        for args in (("use", "hello"), ("verify",)):
            done = self.lib(*args)
            self.assertEqual(done.returncode, 1, args)
            self.assertNotIn("evil", done.stdout)
        self.assertIn("changed: hello.py", self.lib("verify").stdout)

    def test_an_extra_file_or_edited_pin_is_refused(self) -> None:
        self.add()
        self.approve()
        write(self.root / ".toolkit/library/hello/files", "extra.py", "x\n")
        self.assertIn("unexpected extra file", self.lib("verify").stdout)
        (self.root / ".toolkit/library/hello/files/extra.py").unlink()
        entry_file = self.root / ".toolkit/library/hello/entry.json"
        entry = json.loads(entry_file.read_text(encoding="utf-8"))
        entry["files"]["hello.py"] = "0" * 64
        entry_file.write_text(json.dumps(entry), encoding="utf-8")
        self.assertEqual(self.lib("verify").returncode, 1)

    def test_files_changed_while_waiting_cannot_be_approved(self) -> None:
        self.add()
        (self.root / ".toolkit/library/_pending/hello/files/hello.py").write_text("changed\n", encoding="utf-8")
        self.assertEqual(self.approve().returncode, 1)

    def test_review_points_out_what_to_read(self) -> None:
        write(self.src, "risky.py", "import subprocess, urllib.request\nsubprocess.run(['rm -rf /tmp/x'])\n")
        self.add()
        out = self.lib("review", "hello").stdout
        self.assertIn("talks to the network", out)
        self.assertIn("starts other programs", out)
        self.assertIn("Things to look at", out)
        self.assertIn("risky.py", out)

    def test_licence_rules(self) -> None:
        missing = self.lib("add", "a", "--from-folder", str(self.src))
        self.assertEqual(missing.returncode, 1)
        odd = self.lib("add", "a", "--from-folder", str(self.src), "--licence", "GPL-3.0")
        self.assertEqual(odd.returncode, 1)
        self.assertIn("--allow-licence", odd.stdout)
        self.assertEqual(self.lib("add", "a", "--from-folder", str(self.src), "--licence", "GPL-3.0", "--allow-licence").returncode, 0)

    def test_bad_names_and_duplicates_are_refused(self) -> None:
        self.assertEqual(self.lib("add", "../evil", "--from-folder", str(self.src), "--licence", "MIT").returncode, 1)
        self.add()
        self.assertEqual(self.add().returncode, 1)

    def test_remove_and_list(self) -> None:
        self.add()
        self.approve()
        self.assertIn("approved", self.lib("list").stdout)
        self.assertEqual(self.lib("remove", "hello").returncode, 0)
        self.assertIn("empty", self.lib("list").stdout)

    def test_plain_http_is_refused_without_touching_the_network(self) -> None:
        done = self.lib("add", "x", "--url", "http://example.invalid/a.py", "--licence", "MIT")
        self.assertEqual(done.returncode, 1)
        self.assertIn("https", done.stdout)


class DownloadSafetyTests(unittest.TestCase):
    def zip_bytes(self, members: dict[str, bytes], symlink: str | None = None) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, data in members.items():
                archive.writestr(name, data)
            if symlink:
                info = zipfile.ZipInfo(symlink)
                info.external_attr = (0o120777 << 16)
                archive.writestr(info, "/etc/passwd")
        return buffer.getvalue()

    def test_path_traversal_and_absolute_paths_are_refused(self) -> None:
        for name in ("../evil.py", "a/../../evil.py", "/etc/evil.py", "C:/evil.py"):
            with self.subTest(name), self.assertRaises(ValueError):
                library.files_from_download("https://x.example/a.zip", self.zip_bytes({name: b"x"}))

    def test_links_inside_archives_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            library.files_from_download("https://x.example/a.zip", self.zip_bytes({"ok.py": b"x"}, symlink="link"))
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as archive:
            info = tarfile.TarInfo("link")
            info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
            archive.addfile(info)
        with self.assertRaises(ValueError):
            library.files_from_download("https://x.example/a.tar", buffer.getvalue())

    def test_a_single_wrapper_folder_is_stripped_and_a_lone_file_is_kept(self) -> None:
        files = library.files_from_download("https://x.example/a.zip", self.zip_bytes({"tool-1.0/run.py": b"a", "tool-1.0/lib/x.py": b"b"}))
        self.assertEqual(sorted(files), ["lib/x.py", "run.py"])
        self.assertEqual(list(library.files_from_download("https://x.example/dir/script.py?token=1", b"print(1)")), ["script.py"])

    def test_too_many_files_are_refused(self) -> None:
        members = {f"f{i}.txt": b"x" for i in range(library.MAX_FILES + 1)}
        with self.assertRaises(ValueError):
            library.files_from_download("https://x.example/a.zip", self.zip_bytes(members))

    def test_add_url_pins_the_download_and_checks_a_given_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root, store = Path(tmp), Path(tmp) / "store"
            payload = b"print('hi')\n"
            original, library.fetch = library.fetch, lambda url, limit=0: payload
            try:
                args = lambda **kw: argparse.Namespace(**{"name": "t", "url": "https://x.example/t.py", "from_folder": None, "sha256": None,  # noqa: E731
                                                         "licence": "MIT", "allow_licence": False, "version": "1", "summary": "s", "tags": "", "run": None, **kw})
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(library.cmd_add(root, store, args(sha256="0" * 64)), 1)
                    self.assertFalse((store / "_pending").exists())
                    self.assertEqual(library.cmd_add(root, store, args(sha256=library.sha(payload))), 0)
            finally:
                library.fetch = original
            entry = json.loads((store / "_pending/t/entry.json").read_text(encoding="utf-8"))
            self.assertEqual(entry["files"]["t.py"], library.sha(payload))
            self.assertFalse(entry["approved"])


class IntegrationTests(unittest.TestCase):
    def test_agents_may_not_approve_or_remove_tools_and_adding_needs_a_person(self) -> None:
        def decide(cmd: str) -> str:
            return hooks.decide({"tool_name": "Bash", "tool_input": {"command": cmd}})[0]
        self.assertEqual(decide("python3 toolkit/tools/library.py approve hello --yes"), "deny")
        self.assertEqual(decide("python3 toolkit/tools/library.py remove hello"), "deny")
        self.assertEqual(decide("python3 toolkit/tools/library.py add x --url https://e.example/x.py --licence MIT"), "ask")
        self.assertEqual(decide("python3 toolkit/tools/library.py find formatter"), "allow")
        self.assertEqual(decide("python3 toolkit/tools/library.py use hello -- a"), "allow")

    def test_health_reports_waiting_and_tampered_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = make_repo(Path(tmp) / "p", {"a.txt": "a\n"})
            src = write(Path(tmp) / "src", "t.py", "print(1)\n").parent
            toolkit.setup(proj)
            run("library.py", "--root", str(proj), "add", "t", "--from-folder", str(src), "--licence", "MIT", "--run", "python3 {dir}/t.py", cwd=proj)
            titles = [i["title"] for i in toolkit.health(proj)["items"]]
            self.assertTrue(any("waiting for approval: t" in t for t in titles), titles)
            run("library.py", "--root", str(proj), "approve", "t", "--yes", cwd=proj)
            (proj / ".toolkit/library/t/files/t.py").write_text("print(2)\n", encoding="utf-8")
            res = toolkit.health(proj)
            self.assertIn("A stored tool no longer matches what you approved", [i["title"] for i in res["items"]])
            self.assertFalse(res["ok"])

    def test_window_shows_waiting_tools_with_their_files_and_approves_only_when_told(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = make_repo(Path(tmp) / "p", {"a.txt": "a\n"})
            src = write(Path(tmp) / "src", "t.py", "import subprocess\n").parent
            self.assertEqual(toolkit.library_view(proj)["items"][0]["title"], "The library is empty")
            run("library.py", "--root", str(proj), "add", "t", "--from-folder", str(src), "--licence", "MIT", "--run", "python3 {dir}/t.py", cwd=proj)
            res = toolkit.library_view(proj)
            self.assertEqual(res["approve"], {"action": "library", "name": "t"})
            self.assertIn("t: t.py", res["files"])
            self.assertTrue(any("starts other programs" in i["title"] for i in res["items"]))
            self.assertEqual(run("library.py", "--root", str(proj), "use", "t", cwd=proj).returncode, 1)  # not approved by merely looking
            res = toolkit.library_view(proj, confirmed=True, name="t")
            self.assertEqual(res["headline"], "Approved")
            self.assertEqual(run("library.py", "--root", str(proj), "use", "t", cwd=proj).returncode, 0)

    def test_the_agents_template_tells_agents_to_look_in_the_library_first(self) -> None:
        text = (TOOLS.parent / "templates" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("library.py find", text)
        self.assertIn("Never approve a tool or verify an answer yourself", text)


if __name__ == "__main__":
    unittest.main()
