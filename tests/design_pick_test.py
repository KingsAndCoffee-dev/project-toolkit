"""DESIGN PICK: prompts and new projects are pointed at one DESIGN.md, and an existing one is never replaced."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import design_pick  # noqa: E402


def write(folder: Path, name: str, description: str) -> None:
    (folder / name).mkdir(parents=True)
    (folder / name / "DESIGN.md").write_text(f'---\nname: {name}\ndescription: "{description}"\n---\n## Overview\n', encoding="utf-8")


class DesignPickTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.designs = Path(temp.name) / "design-md"
        write(self.designs, "linear.app", "A dark dense product tool for software teams with lavender accent")
        write(self.designs, "airbnb", "A warm travel marketplace with photo cards and coral accent")
        write(self.designs, "together.ai", "Bright research cloud")
        self.project = Path(temp.name) / "project"
        self.project.mkdir()
        before = os.environ.get("DSM_DESIGNS")
        os.environ["DSM_DESIGNS"] = str(self.designs)
        self.addCleanup(lambda: os.environ.pop("DSM_DESIGNS") if before is None else os.environ.update(DSM_DESIGNS=before))

    def test_a_named_brand_wins(self) -> None:
        self.assertEqual(design_pick.pick("build the page like Linear please"), ["linear.app"])

    def test_an_ordinary_word_is_not_a_brand(self) -> None:
        self.assertNotIn("together.ai", design_pick.pick("put the buttons together on the page"))

    def test_description_words_rank_the_rest(self) -> None:
        self.assertEqual(design_pick.pick("a travel booking screen with photo cards")[0], "airbnb")

    def test_note_only_for_screen_work(self) -> None:
        self.assertIsNone(design_pick.note("fix the failing database migration", self.project))
        text = design_pick.note("design a travel booking page", self.project)
        self.assertIn("airbnb", text)
        self.assertIn(str(self.designs / "airbnb" / "DESIGN.md"), text)

    def test_a_project_design_file_is_the_only_one_pointed_at(self) -> None:
        (self.project / "DESIGN.md").write_text("mine", encoding="utf-8")
        text = design_pick.note("design a travel booking page", self.project)
        self.assertIn("DESIGN.md", text)
        self.assertNotIn("airbnb", text)

    def test_use_copies_once_and_never_overwrites(self) -> None:
        self.assertEqual(design_pick.main(["use", "airbnb", "--root", str(self.project)]), 0)
        self.assertEqual(design_pick.main(["use", "linear.app", "--root", str(self.project)]), 1)
        self.assertIn("airbnb", (self.project / "DESIGN.md").read_text(encoding="utf-8"))

    def test_an_unknown_name_cannot_reach_other_files(self) -> None:
        self.assertEqual(design_pick.main(["use", "../secret", "--root", str(self.project)]), 1)

    def test_no_folder_means_silence(self) -> None:
        os.environ["DSM_DESIGNS"] = str(self.project / "nothing")
        self.assertIsNone(design_pick.note("design a travel booking page", self.project))


if __name__ == "__main__":
    unittest.main()
