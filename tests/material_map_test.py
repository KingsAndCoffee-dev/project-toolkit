"""MATERIAL MAP: one description, the right numbers for every platform, and loud refusals for typos."""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from support import TOOLS, write  # noqa: E402
import material_map as mm  # noqa: E402


def cli(*args: str):
    return subprocess.run([sys.executable, str(TOOLS / "material_map.py"), *args], capture_output=True, text=True)


class Conversions(unittest.TestCase):
    def test_gloss_becomes_roughness_the_other_way_round(self) -> None:
        out = mm.three(mm.validate({"clearcoat": 1, "clearcoatGloss": 0.9}))
        self.assertEqual((out["clearcoat"], out["clearcoatRoughness"]), (1, 0.1))
        self.assertNotIn("clearcoat", mm.three(mm.validate({})))

    def test_gltf_colours_are_linear_and_screen_colours_are_not(self) -> None:
        mid = mm.gltf(mm.validate({"baseColor": "#808080"}))["pbrMetallicRoughness"]["baseColorFactor"]
        self.assertAlmostEqual(mid[0], 0.2158, places=3)  # 50% grey on screen is about 21.6% linear light
        self.assertEqual(mm.three(mm.validate({"baseColor": "#808080"}))["color"], "#808080")

    def test_default_specular_maps_to_the_standard_default(self) -> None:
        self.assertEqual(mm.three(mm.validate({}))["specularIntensity"], 1.0)
        self.assertEqual(mm.three(mm.validate({"specular": 0.25}))["specularIntensity"], 0.5)

    def test_rotation_runs_zero_to_one_around_a_full_turn(self) -> None:
        out = mm.three(mm.validate({"anisotropic": 1, "anisotropicRotation": 0.25}))
        self.assertAlmostEqual(out["anisotropyRotation"], math.pi / 2, places=3)

    def test_opacity_emission_and_sheen_only_appear_when_used(self) -> None:
        plain = mm.three(mm.validate({}))
        for key in ("transparent", "emissive", "sheen", "anisotropy"):
            self.assertNotIn(key, plain)
        used = mm.three(mm.validate({"opacity": 0.5, "emission": "#FF0000", "emissionStrength": 2, "sheen": 1}))
        self.assertTrue(used["transparent"] and used["emissive"] == "#FF0000" and "sheenColor" in used)

    def test_blender_script_names_the_inputs_and_compiles(self) -> None:
        text = mm.blender(mm.validate(mm.PRESETS["car-paint"]))
        compile(text, "blender", "exec")
        for name in ("Base Color", "Coat Weight", "Specular IOR Level", "Emission Strength"):
            self.assertIn(f"'{name}'", text)

    def test_css_stays_a_flat_approximation_with_a_glow_for_emission(self) -> None:
        text = mm.css(mm.validate(mm.PRESETS["glowing-amber"]))
        self.assertIn("box-shadow", text)
        self.assertIn("Approximation", text)
        self.assertIn("linear-gradient", mm.css(mm.validate(mm.PRESETS["brushed-brass"])))

    def test_every_preset_is_valid_and_every_format_runs(self) -> None:
        for name, preset in mm.PRESETS.items():
            spec = mm.validate(preset)
            for fmt, fn in mm.FORMATS.items():
                self.assertTrue(fn(spec), (name, fmt))


class Refusals(unittest.TestCase):
    def test_typos_bad_ranges_and_bad_colours_are_refused_loudly(self) -> None:
        for bad in ({"roughnes": 1}, {"roughness": 3}, {"baseColor": "red"}, {"metallic": True}, {"ior": 0.5}):
            with self.assertRaises(ValueError, msg=str(bad)):
                mm.validate(bad)

    def test_the_command_line(self) -> None:
        ok = cli("--preset", "velvet", "--format", "gltf")
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("KHR_materials_sheen", ok.stdout)
        self.assertEqual(cli().returncode, 1)
        self.assertEqual(cli("--set", "roughnes=1").returncode, 1)
        self.assertEqual(cli("--preset", "velvet", "--set", "roughness=0.2", "--format", "json").stdout.count('"roughness": 0.2'), 1)
        with tempfile.TemporaryDirectory() as tmp:
            spec = write(Path(tmp), "m.json", json.dumps({"metallic": 1}))
            self.assertIn('"metalness": 1', cli("--spec", str(spec), "--format", "three").stdout)


class ReferencePicture(unittest.TestCase):
    def test_the_shipped_picture_chart_and_note_are_all_there_and_in_step_with_the_tool(self) -> None:
        folder = TOOLS.parent / "design-library" / "materials"
        if not folder.exists():
            self.skipTest("design-library/materials not shipped")
        self.assertGreater((folder / "material-reference.png").stat().st_size, 50_000)
        self.assertTrue((TOOLS.parent / "design-library" / "MATERIALS.md").is_file())
        page = (folder / "chart.html").read_text(encoding="utf-8")
        data = json.loads(page.split("const DATA = ", 1)[1].split(";\n", 1)[0])
        self.assertTrue(all("p" in it and "label" in it for row in data for it in row["items"]))
        first = data[0]["items"][0]["p"]
        self.assertEqual(first, mm.three(mm.validate({"baseColor": "#C9A227", "roughness": 0.35, "metallic": 0})))


if __name__ == "__main__":
    unittest.main()
