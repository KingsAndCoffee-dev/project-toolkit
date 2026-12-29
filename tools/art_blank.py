#!/usr/bin/env python3
"""Art Blanker: turn labelled UI art into blank frames and bare icons, offline, no model, no tokens.

Use when a prompt asks to remove or erase the baked-in text or label from a button, panel or tile so the
program can write its own text, to make blank button frames, to strip the name plate under an icon, or to
recolour a piece. Needs numpy.

    python art_blank.py SPEC.json

SPEC.json is a list; paths are relative to the spec file:
    {"src": "a.png", "out": "b.png", "blank": [left, top, right, bottom], "tint": "#rrggbb", "icon": true}
blank  fractions of the size; each row inside is repainted with the face colour just left of it
icon   cut the name plate off the bottom (the plate is the piece's widest part)
tint   recolour, keeping light and shade
"""
import json
import sys
from pathlib import Path

import numpy as np

from edge_clean import read, write


def blank(image, box):
    h, w = image.shape[:2]
    x0, y0, x1, y1 = (int(round(f * n)) for f, n in zip(box, (w, h, w, h)))
    out = image.copy()
    face = np.median(image[y0:y1, max(x0 - 5, 0):x0].astype(np.float32), axis=1)
    out[y0:y1, x0:x1] = face.astype(np.uint8)[:, None, :]
    return out


def unplate(image):
    solid = image[..., 3] > 128
    h = solid.shape[0]
    span = np.array([np.ptp(np.flatnonzero(r)) + 1 if r.any() else 0 for r in solid])
    wide = [y for y in range(int(h * 0.4), h) if span[y] >= 0.94 * span.max()]
    cut = image[:max((wide[0] if wide else h) - 14, 1)]
    ys, xs = np.nonzero(cut[..., 3] > 8)
    return cut[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def tint(image, colour):
    want = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    rgb = image[..., :3].astype(np.float32)
    light = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    face = np.median(light[(image[..., 3] > 200) & (light > 60)])
    out = image.copy()
    mixed = np.clip(want * (light / face)[..., None], 0, 255)
    paint = light > 60  # the ink outline and dark shade stay as they are
    out[..., :3][paint] = mixed[paint].astype(np.uint8)
    return out


def main(argv):
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__)
        return 0 if argv in (["-h"], ["--help"]) else 2
    spec = Path(argv[0])
    items = json.loads(spec.read_text(encoding="utf-8"))
    for item in items:
        image = read(spec.parent / item["src"])
        if item.get("icon"):
            image = unplate(image)
        if item.get("blank"):
            image = blank(image, item["blank"])
        if item.get("tint"):
            image = tint(image, item["tint"])
        out = spec.parent / item["out"]
        out.parent.mkdir(parents=True, exist_ok=True)
        write(out, image)
        print(out.name, f"{image.shape[1]}x{image.shape[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
