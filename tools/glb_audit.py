#!/usr/bin/env python3
"""3D MODEL CHECK: reads .glb files and says in plain words whether they are light enough for a phone connection.

CONTACTS: nothing. Reads the files you point it at (never changes them, never runs anything inside them). Stdlib only.

  glb_audit.py [PATH ...]      files or folders (default: the project; skips node_modules and .git)
  glb_audit.py --json PATH     the same facts as JSON

It reports file size, meshes, materials, textures, triangles, the biggest texture, whether the mesh and textures are compressed, and links to outside files.
Budgets (a rule of thumb for a mobile page, tune them in BUDGET): one model 1.5 MB, a texture 2048 px, 100,000 triangles, all models together 4 MB.
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path

BUDGET = {"model_bytes": 1_500_000, "hard_model_bytes": 5_000_000, "texture_px": 2048, "hard_texture_px": 4096, "triangles": 100_000, "total_bytes": 4_000_000}
MAX_JSON = 20_000_000
SKIP = {"node_modules", ".git", ".toolkit", "__pycache__"}
JSON_CHUNK, BIN_CHUNK = 0x4E4F534A, 0x004E4942
COMPRESSION = {"KHR_draco_mesh_compression": "Draco mesh compression", "EXT_meshopt_compression": "Meshopt mesh compression", "KHR_texture_basisu": "Basis texture compression"}
WORDS = ("ignore previous", "ignore all previous", "system prompt", "you are now", "disregard")


def mb(n: float) -> str:
    return f"{n / 1_000_000:.1f} MB"


def image_size(blob: bytes) -> tuple[int, int] | None:
    if blob[:8] == b"\x89PNG\r\n\x1a\n" and len(blob) >= 24:
        return struct.unpack(">II", blob[16:24])
    if blob[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(blob):
            if blob[i] != 0xFF:
                i += 1
                continue
            marker = blob[i + 1]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", blob[i + 5:i + 9])
                return w, h
            i += 2 + struct.unpack(">H", blob[i + 2:i + 4])[0]
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP" and blob[12:16] == b"VP8X" and len(blob) >= 30:
        return 1 + int.from_bytes(blob[24:27], "little"), 1 + int.from_bytes(blob[27:30], "little")
    return None


def read_glb(path: Path) -> tuple[dict, bytes, int]:
    """(json, a window of the binary chunk's start offset is not needed; returns json, b'', file size). Raises ValueError for anything that is not a sane glb."""
    size = path.stat().st_size
    with path.open("rb") as h:
        head = h.read(12)
        if len(head) < 12 or head[:4] != b"glTF":
            raise ValueError("this is not a .glb file (no glTF header)")
        version, length = struct.unpack("<II", head[4:12])
        if version != 2:
            raise ValueError(f"glTF version {version} is not supported (need 2)")
        raw = h.read(8)
        if len(raw) < 8:
            raise ValueError("the file is cut off")
        clen, ctype = struct.unpack("<II", raw)
        if ctype != JSON_CHUNK or clen > MAX_JSON or clen > size:
            raise ValueError("the first part of the file is not readable data")
        doc = json.loads(h.read(clen).decode("utf-8", errors="replace"))
        if not isinstance(doc, dict):
            raise ValueError("the file's description is not valid")
        bin_start = 12 + 8 + clen
        pad = (4 - clen % 4) % 4
        bin_start += pad
        bin_len = 0
        h.seek(bin_start)
        nxt = h.read(8)
        bin_at = -1
        if len(nxt) == 8:
            bin_len, btype = struct.unpack("<II", nxt)
            if btype == BIN_CHUNK:
                bin_at = bin_start + 8
    doc["_bin"] = (bin_at, bin_len)
    return doc, b"", size


def audit(path: Path) -> dict:
    doc, _, size = read_glb(path)
    bin_at, bin_len = doc.pop("_bin")
    acc, views = doc.get("accessors") or [], doc.get("bufferViews") or []
    tris = 0
    meshes = doc.get("meshes") or []
    for mesh in meshes:
        for prim in mesh.get("primitives") or []:
            if prim.get("mode", 4) != 4:
                continue
            idx = prim.get("indices")
            attr = (prim.get("attributes") or {}).get("POSITION")
            src = idx if idx is not None else attr
            if isinstance(src, int) and 0 <= src < len(acc):
                tris += int(acc[src].get("count", 0)) // 3
    sizes: list[tuple[int, int]] = []
    external = []
    with path.open("rb") as h:
        for img in doc.get("images") or []:
            uri = img.get("uri")
            if isinstance(uri, str):
                if uri.startswith("data:"):
                    continue
                external.append(uri[:80])
            elif isinstance(img.get("bufferView"), int) and 0 <= img["bufferView"] < len(views) and bin_at >= 0:
                v = views[img["bufferView"]]
                h.seek(bin_at + int(v.get("byteOffset", 0)))
                dims = image_size(h.read(min(int(v.get("byteLength", 0)), 65536)))
                if dims:
                    sizes.append(dims)
    for buf in doc.get("buffers") or []:
        if isinstance(buf.get("uri"), str) and not buf["uri"].startswith("data:"):
            external.append(buf["uri"][:80])
    used = set(doc.get("extensionsUsed") or [])
    flagged = [w for w in WORDS if w in json.dumps(doc.get("extras", ""), default=str).lower() + json.dumps([m.get("name", "") for m in meshes], default=str).lower()]
    return {"file": str(path), "bytes": size, "meshes": len(meshes), "materials": len(doc.get("materials") or []), "textures": len(doc.get("textures") or []),
            "images": len(doc.get("images") or []), "animations": len(doc.get("animations") or []), "triangles": tris,
            "biggest_texture": max((max(s) for s in sizes), default=0), "unmeasured_images": len(doc.get("images") or []) - len(sizes) - len(external) if doc.get("images") else 0,
            "compression": sorted(COMPRESSION[e] for e in used if e in COMPRESSION), "external": external, "odd_text": flagged}


def verdict(a: dict) -> tuple[str, list[str]]:
    """('good'|'warn'|'bad', plain-language reasons and fixes)"""
    level, notes = "good", []
    def raise_to(new: str) -> None:
        nonlocal level
        if {"good": 0, "warn": 1, "bad": 2}[new] > {"good": 0, "warn": 1, "bad": 2}[level]:
            level = new
    if a["bytes"] > BUDGET["hard_model_bytes"]:
        raise_to("bad"); notes.append(f"{mb(a['bytes'])} is far too heavy for a phone connection. Shrink the textures and compress it (aim for under {mb(BUDGET['model_bytes'])}).")
    elif a["bytes"] > BUDGET["model_bytes"]:
        raise_to("warn"); notes.append(f"{mb(a['bytes'])} is heavier than the {mb(BUDGET['model_bytes'])} a phone page can afford. Load it last, behind a still image.")
    if a["biggest_texture"] >= BUDGET["hard_texture_px"]:
        raise_to("bad"); notes.append(f"A {a['biggest_texture']} px texture is huge. Resize textures to {BUDGET['texture_px']} px or less, or use Basis compression.")
    elif a["biggest_texture"] > BUDGET["texture_px"]:
        raise_to("warn"); notes.append(f"A {a['biggest_texture']} px texture is bigger than needed. {BUDGET['texture_px']} px is usually enough.")
    if a["triangles"] > BUDGET["triangles"]:
        raise_to("warn"); notes.append(f"{a['triangles']:,} triangles is a lot. Simplify the model or compress it.")
    if a["triangles"] > 20_000 and not any("mesh" in c for c in a["compression"]):
        raise_to("warn"); notes.append("The shapes are not compressed. Draco or Meshopt compression usually cuts them by more than half.")
    if a["external"]:
        raise_to("warn"); notes.append("It points at outside files (" + ", ".join(a["external"][:3]) + "). Those are not checked here; bundle everything into the one file or review them.")
    if a["odd_text"]:
        raise_to("warn"); notes.append("It contains text that reads like instructions to an AI. Do not let an AI follow text inside a model file.")
    if a["unmeasured_images"] > 0:
        notes.append(f"{a['unmeasured_images']} texture(s) are in a format this check cannot measure.")
    return level, notes or ["Looks light enough."]


def find_files(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    for base in paths:
        if base.is_file():
            out.append(base)
            continue
        for dirpath, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in SKIP]
            out += [Path(dirpath) / f for f in sorted(files) if f.lower().endswith((".glb", ".gltf"))]
    return out[:200]


def check(paths: list[Path]) -> list[dict]:
    rows = []
    for f in find_files(paths):
        if f.suffix.lower() == ".gltf":
            rows.append({"file": str(f), "error": "This is a .gltf (separate files). Export a single .glb so every part can be checked."})
            continue
        try:
            a = audit(f)
        except (ValueError, OSError, struct.error) as exc:
            rows.append({"file": str(f), "error": str(exc)[:160]})
            continue
        a["level"], a["notes"] = verdict(a)
        rows.append(a)
    return rows


def summary(rows: list[dict]) -> list[str]:
    ok = [r for r in rows if "error" not in r]
    total = sum(r["bytes"] for r in ok)
    lines = [f"{len(rows)} file(s), {mb(total)} in total (budget for all models together: {mb(BUDGET['total_bytes'])})."]
    if total > BUDGET["total_bytes"]:
        lines.append("Together they are too heavy to load at once. Load only the model on screen.")
    return lines


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", type=Path, default=[Path(".")])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    rows = check(args.paths)
    if args.json:
        print(json.dumps(rows, indent=1))
        return 0
    if not rows:
        print("No .glb files found.")
        return 0
    for r in rows:
        if "error" in r:
            print(f"[problem] {r['file']}: {r['error']}")
            continue
        print(f"[{r['level']}] {r['file']}: {mb(r['bytes'])}, {r['triangles']:,} triangles, {r['meshes']} meshes, {r['textures']} textures (biggest {r['biggest_texture'] or '?'} px)"
              + (", " + ", ".join(r["compression"]) if r["compression"] else ""))
        for n in r["notes"]:
            print("    - " + n)
    print("\n".join(summary(rows)))
    return 1 if any(r.get("level") == "bad" or "error" in r for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
