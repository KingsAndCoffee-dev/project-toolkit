#!/usr/bin/env python3
"""MATERIAL MAP: describe a surface once (colour, metal, roughness, ...) and get the same look for the web, glTF and Blender.

CONTACTS: nothing. It only turns numbers into other numbers.

    python3 tools/material_map.py --list                              the built-in starting points
    python3 tools/material_map.py --preset brushed-brass              print every format
    python3 tools/material_map.py --spec mine.json --format three     one format: three | gltf | blender | css | json
    python3 tools/material_map.py --preset ceramic-glaze --set baseColor=#E8A33D --set roughness=0.2

A spec uses the standard physically based names: baseColor (#RRGGBB, as seen on screen), metallic, roughness, specular,
specularTint, emission (#RRGGBB), emissionStrength, opacity, clearcoat, clearcoatGloss, sheen, sheenTint, anisotropic,
anisotropicRotation (0 to 1 = 0 to 360 degrees), ior. Numbers run 0 to 1 unless noted. The CSS output is an approximation
for flat pages; only WebGL (three.js) shows roughness, anisotropy and refraction for real. Read design-library/MATERIALS.md.
Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

DEFAULTS = {"baseColor": "#808080", "metallic": 0.0, "roughness": 0.5, "specular": 0.5, "specularTint": 0.0, "emission": "#000000",
            "emissionStrength": 0.0, "opacity": 1.0, "clearcoat": 0.0, "clearcoatGloss": 1.0, "sheen": 0.0, "sheenTint": 0.5,
            "anisotropic": 0.0, "anisotropicRotation": 0.0, "ior": 1.5}
COLOURS = {"baseColor", "emission"}
LIMITS = {"ior": (1.0, 3.0), "emissionStrength": (0.0, 100.0)}
PRESETS = {
    "matte-plastic": {"baseColor": "#3A6FB0", "roughness": 0.8, "specular": 0.4},
    "ceramic-glaze": {"baseColor": "#F0E4D2", "roughness": 0.25, "clearcoat": 0.6, "clearcoatGloss": 0.9},
    "brushed-brass": {"baseColor": "#C9A227", "metallic": 1.0, "roughness": 0.4, "anisotropic": 0.7},
    "car-paint": {"baseColor": "#A3201A", "metallic": 0.6, "roughness": 0.35, "clearcoat": 1.0, "clearcoatGloss": 0.95},
    "velvet": {"baseColor": "#4A2A5C", "roughness": 0.9, "sheen": 1.0, "sheenTint": 0.6},
    "glowing-amber": {"baseColor": "#2A211B", "roughness": 0.6, "emission": "#E8A33D", "emissionStrength": 1.5},
}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def validate(raw: dict) -> dict:
    """Merge with defaults and refuse anything unknown or out of range, so a typo never silently does nothing."""
    unknown = sorted(set(raw) - set(DEFAULTS))
    if unknown:
        raise ValueError(f"unknown setting(s): {', '.join(unknown)}. Known: {', '.join(DEFAULTS)}")
    spec = {**DEFAULTS, **raw}
    for key, value in spec.items():
        if key in COLOURS:
            if not isinstance(value, str) or not HEX.match(value):
                raise ValueError(f"{key} must look like #RRGGBB, not {value!r}")
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be a number, not {value!r}")
            low, high = LIMITS.get(key, (0.0, 1.0))
            if not low <= value <= high:
                raise ValueError(f"{key} must be between {low:g} and {high:g}, not {value:g}")
    return spec


def rgb(hex_: str) -> tuple[float, float, float]:
    return tuple(int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear(hex_: str) -> list[float]:
    return [round(to_linear(c), 4) for c in rgb(hex_)]


def mix(a: str, b: str, t: float) -> str:
    """Blend two screen colours (in the colour space they were chosen in)."""
    ra, rb = rgb(a), rgb(b)
    return "#" + "".join(f"{round((x + (y - x) * t) * 255):02X}" for x, y in zip(ra, rb))


def three(s: dict) -> dict:
    out = {"color": s["baseColor"].upper(), "metalness": s["metallic"], "roughness": s["roughness"],
           "ior": s["ior"], "specularIntensity": round(min(1.0, s["specular"] / 0.5), 3),
           "specularColor": mix("#FFFFFF", s["baseColor"], s["specularTint"])}
    if s["emissionStrength"] > 0 and s["emission"] != "#000000":
        out.update(emissive=s["emission"].upper(), emissiveIntensity=s["emissionStrength"])
    if s["opacity"] < 1:
        out.update(transparent=True, opacity=s["opacity"])
    if s["clearcoat"] > 0:
        out.update(clearcoat=s["clearcoat"], clearcoatRoughness=round(1 - s["clearcoatGloss"], 4))  # gloss and roughness run opposite ways
    if s["sheen"] > 0:
        out.update(sheen=s["sheen"], sheenColor=mix("#FFFFFF", s["baseColor"], s["sheenTint"]))
    if s["anisotropic"] > 0:
        out.update(anisotropy=s["anisotropic"], anisotropyRotation=round(s["anisotropicRotation"] * 2 * math.pi, 4))
    return out


def gltf(s: dict) -> dict:
    pbr = {"baseColorFactor": [*linear(s["baseColor"]), s["opacity"]], "metallicFactor": s["metallic"], "roughnessFactor": s["roughness"]}
    mat: dict = {"pbrMetallicRoughness": pbr}
    ext: dict = {"KHR_materials_ior": {"ior": s["ior"]},
                 "KHR_materials_specular": {"specularFactor": round(min(1.0, s["specular"] / 0.5), 3),
                                            "specularColorFactor": linear(mix("#FFFFFF", s["baseColor"], s["specularTint"]))}}
    if s["opacity"] < 1:
        mat["alphaMode"] = "BLEND"
    if s["emissionStrength"] > 0 and s["emission"] != "#000000":
        mat["emissiveFactor"] = [min(1.0, c) for c in linear(s["emission"])]
        if s["emissionStrength"] > 1:
            ext["KHR_materials_emissive_strength"] = {"emissiveStrength": s["emissionStrength"]}
    if s["clearcoat"] > 0:
        ext["KHR_materials_clearcoat"] = {"clearcoatFactor": s["clearcoat"], "clearcoatRoughnessFactor": round(1 - s["clearcoatGloss"], 4)}
    if s["sheen"] > 0:
        ext["KHR_materials_sheen"] = {"sheenColorFactor": linear(mix("#FFFFFF", s["baseColor"], s["sheenTint"])), "sheenRoughnessFactor": s["roughness"]}
    if s["anisotropic"] > 0:
        ext["KHR_materials_anisotropy"] = {"anisotropyStrength": s["anisotropic"], "anisotropyRotation": round(s["anisotropicRotation"] * 2 * math.pi, 4)}
    mat["extensions"] = ext
    return mat


def blender(s: dict) -> str:
    """Python to paste into Blender's Scripting tab. Input names are Blender 4.x; 3.x called some of them differently."""
    lin = linear(s["baseColor"])
    emit = linear(s["emission"])
    rows = [("Base Color", f"({lin[0]}, {lin[1]}, {lin[2]}, 1.0)"), ("Metallic", s["metallic"]), ("Roughness", s["roughness"]),
            ("IOR", s["ior"]), ("Alpha", s["opacity"]), ("Specular IOR Level", s["specular"]),
            ("Specular Tint", "(" + ", ".join(str(c) for c in linear(mix("#FFFFFF", s["baseColor"], s["specularTint"]))) + ", 1.0)"),
            ("Coat Weight", s["clearcoat"]), ("Coat Roughness", round(1 - s["clearcoatGloss"], 4)),
            ("Sheen Weight", s["sheen"]), ("Sheen Tint", "(" + ", ".join(str(c) for c in linear(mix("#FFFFFF", s["baseColor"], s["sheenTint"]))) + ", 1.0)"),
            ("Anisotropic", s["anisotropic"]), ("Anisotropic Rotation", s["anisotropicRotation"]),
            ("Emission Color", f"({emit[0]}, {emit[1]}, {emit[2]}, 1.0)"), ("Emission Strength", s["emissionStrength"])]
    lines = ["import bpy", "mat = bpy.data.materials.new('material-map'); mat.use_nodes = True",
             "bsdf = mat.node_tree.nodes['Principled BSDF']"]
    lines += [f"bsdf.inputs['{name}'].default_value = {value}" for name, value in rows]
    return "\n".join(lines)


def css(s: dict) -> str:
    """A flat-page approximation. Gloss becomes a highlight, metal becomes a gradient, emission becomes a glow."""
    base = s["baseColor"].upper()
    light, dark = mix(base, "#FFFFFF", 0.45), mix(base, "#000000", 0.45)
    spread = round(18 + 60 * s["roughness"])  # rougher surfaces spread the highlight wider
    layers = []
    if s["clearcoat"] > 0:
        strength = round(0.45 * s["clearcoat"] * s["clearcoatGloss"], 2)
        layers.append(f"radial-gradient(ellipse at 28% 18%, rgb(255 255 255 / {strength}) 0%, rgb(255 255 255 / 0) {spread}%)")
    if s["metallic"] >= 0.5:
        layers.append(f"linear-gradient(135deg, {light} 0%, {base} {45 + round(10 * s['roughness'])}%, {dark} 100%)")
    else:
        layers.append(base)
    lines = ["/* Approximation for a flat page. Roughness, anisotropy and refraction need WebGL. */",
             ".material {", f"  background: {', '.join(layers)};"]
    if s["opacity"] < 1:
        lines.append(f"  opacity: {s['opacity']};")
    if s["emissionStrength"] > 0 and s["emission"] != "#000000":
        glow = round(8 + 14 * min(s["emissionStrength"], 3))
        lines.append(f"  box-shadow: 0 0 {glow}px {s['emission'].upper()};")
    if s["sheen"] > 0:
        lines.append(f"  box-shadow: inset 0 0 18px {mix('#FFFFFF', base, s['sheenTint'])}; /* sheen: a soft edge tint */")
    lines.append("}")
    return "\n".join(lines)


FORMATS = {"three": lambda s: "// three.js: new THREE.MeshPhysicalMaterial(...)\n" + json.dumps(three(s), indent=2),
           "gltf": lambda s: "// glTF 2.0 material (colours are linear here, as glTF requires)\n" + json.dumps(gltf(s), indent=2),
           "blender": blender, "css": css, "json": lambda s: json.dumps(s, indent=2)}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--preset", choices=sorted(PRESETS))
    parser.add_argument("--spec", type=Path, help="a JSON file of settings")
    parser.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="change one setting (repeatable)")
    parser.add_argument("--format", choices=["all", *FORMATS], default="all")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)
    if args.list:
        for name, spec in PRESETS.items():
            print(f"{name:<16} {json.dumps(spec)}")
        return 0
    raw: dict = dict(PRESETS.get(args.preset or "", {}))
    try:
        if args.spec:
            raw.update(json.loads(args.spec.read_text(encoding="utf-8")))
        for pair in args.set:
            key, _, value = pair.partition("=")
            raw[key] = value if key in COLOURS else float(value)
        spec = validate(raw)
    except (OSError, ValueError) as exc:
        print(f"Status: fail: {exc}")
        return 1
    if not (args.preset or args.spec or args.set):
        print("Status: fail: give --preset NAME, --spec FILE or --set NAME=VALUE (see --list)")
        return 1
    for name in (FORMATS if args.format == "all" else [args.format]):
        print(f"\n=== {name} ===\n{FORMATS[name](spec)}")
    print("\nStatus: pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
