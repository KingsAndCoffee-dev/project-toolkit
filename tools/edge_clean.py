#!/usr/bin/env python3
"""Edge Cleaner: crisp, clean edges on transparent PNG artwork, offline, no model, no tokens.

Use when a prompt asks to clean up edges, outlines or borders of images, sprites, icons, buttons or a UI kit:
remove halo, colour fringe, glow, shadow haze, specks, stray dots and marks; give every plate one smooth,
single-colour outline; check a cut-out has a truly clear (transparent) background. Needs numpy.

    python edge_clean.py FILE_OR_FOLDER... [--ink "#101b28"] [--border 4] [--preview]

Writes <name>-clean.png and leaves the original alone. --preview also writes <name>-preview.png on magenta,
so leftover marks and holes are easy to see.
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

INK = np.array([0x10, 0x1B, 0x28], dtype=np.float32)  # the kit's one border colour
BORDER = 4  # pixels of solid ink at a 1672 wide sheet


def read(path):
    data, at, idat = path.read_bytes(), 8, b""
    while at < len(data):
        size, kind = struct.unpack(">I", data[at:at + 4])[0], data[at + 4:at + 8]
        if kind == b"IHDR":
            w, h, depth, colour = struct.unpack(">IIBB", data[at + 8:at + 18])
        if kind == b"IDAT":
            idat += data[at + 8:at + 8 + size]
        at += 12 + size
    if (depth, colour) != (8, 6):
        raise ValueError(f"{path.name} has no transparent channel")
    raw, stride, prev = zlib.decompress(idat), w * 4, bytearray(w * 4)
    rows = bytearray()
    for y in range(h):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if kind:
            for x in range(stride):
                a = line[x - 4] if x >= 4 else 0
                b, c = prev[x], prev[x - 4] if x >= 4 else 0
                if kind == 1:
                    p = a
                elif kind == 2:
                    p = b
                elif kind == 3:
                    p = (a + b) // 2
                else:
                    q = a + b - c
                    pa, pb, pc = abs(q - a), abs(q - b), abs(q - c)
                    p = a if pa <= pb and pa <= pc else b if pb <= pc else c
                line[x] = (line[x] + p) & 255
        prev = line
        rows += line
    return np.frombuffer(bytes(rows), np.uint8).reshape(h, w, 4)


def write(path, image):
    h, w = image.shape[:2]
    body = b"".join(b"\0" + image[y].tobytes() for y in range(h))

    def chunk(kind, part):
        return struct.pack(">I", len(part)) + kind + part + struct.pack(">I", zlib.crc32(kind + part))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(body, 6)) + chunk(b"IEND", b""))


def morph(mask, steps, shrink):
    """Erode or dilate, alternating 4 and 8 neighbours so corners stay true."""
    join = np.logical_and if shrink else np.logical_or
    for step in range(steps):
        p = np.pad(mask, 1)
        sides = [p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]
        if step % 2:
            sides += [p[:-2, :-2], p[:-2, 2:], p[2:, :-2], p[2:, 2:]]
        for side in sides:
            mask = join(mask, side)
    return mask


def blur(values, radius):
    size = 2 * radius + 1
    for axis in (0, 1):
        pad = [(radius + 1, radius) if a == axis else (0, 0) for a in (0, 1)]
        total = np.cumsum(np.pad(values, pad, mode="edge"), axis=axis, dtype=np.float64)
        n = values.shape[axis]
        values = ((total.take(range(size, size + n), axis) - total.take(range(n), axis)) / size).astype(np.float32)
    return values


def specks(mask, smallest=12):
    """The separate blobs under `smallest` pixels: stray dots and paint marks."""
    parent, runs = [], []

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    above = []
    for y in range(mask.shape[0]):
        ends = np.flatnonzero(np.diff(np.concatenate(([0], mask[y].view(np.int8), [0]))))
        here = []
        for x0, x1 in zip(ends[::2].tolist(), ends[1::2].tolist()):
            i = len(parent)
            parent.append(i)
            for u0, u1, j in above:
                if u0 <= x1 and u1 >= x0:  # touching, corners included
                    parent[root(j)] = root(i)
            here.append((x0, x1, i))
            runs.append((y, x0, x1, i))
        above = here
    size = [0] * len(parent)
    for _, x0, x1, i in runs:
        size[root(i)] += x1 - x0
    small = np.zeros_like(mask)
    for y, x0, x1, i in runs:
        if size[root(i)] < smallest:
            small[y, x0:x1] = True
    return small


def clean(path):
    image = read(path)
    a = image[..., 3].astype(np.float32) / 255
    solid = a >= 0.5
    a = np.where((a < 0.25) | specks(a >= 0.25), 0, np.clip((a - 0.25) / 0.6, 0, 1))  # haze, fringe, dots
    # Plates get a smoothed outline in ink. Text, underlines and thin outlines keep their own shape and colour.
    thick = morph(morph(solid, BORDER + 2, True), BORDER + 4, False)
    shape = blur(blur(solid.astype(np.float32), 2), 2)  # takes the jitter out of the outline
    smooth = np.clip((shape - 0.5) * 4 + 0.5, 0, 1)     # about two pixels of anti-aliasing
    alpha = np.where(thick, smooth, a)
    edge = thick & ~morph(shape >= 0.5, BORDER, True)
    ink = blur(edge.astype(np.float32), 1)[..., None]
    out = np.empty_like(image)
    out[..., :3] = np.rint(image[..., :3] + (INK - image[..., :3]) * ink)
    out[..., 3] = np.rint(alpha * 255)
    out[out[..., 3] == 0] = 0                           # nothing hides in clear pixels
    target = path.with_name(f"{path.stem}-clean.png")
    write(target, out)
    return target


def preview(path):
    """The sheet over magenta: anything that is not artwork or pure magenta is a leftover."""
    image = read(path).astype(np.float32)
    a = image[..., 3:] / 255
    out = np.full(image.shape, 255, np.uint8)
    out[..., :3] = np.rint(image[..., :3] * a + np.array([255, 0, 255]) * (1 - a))
    target = path.with_name(f"{path.stem.removesuffix('-clean')}-preview.png")
    write(target, out)
    return target


def main(argv):
    global INK, BORDER
    ap = argparse.ArgumentParser(prog="edge_clean.py", description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--ink", default="#101b28", help="outline colour")
    ap.add_argument("--border", type=int, default=4, help="outline width in pixels")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args(argv)
    INK = np.array([int(a.ink.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)
    BORDER = a.border
    files = [f for p in a.paths for f in (sorted(p.glob("*.png")) if p.is_dir() else [p])
             if not (p.is_dir() and f.stem.endswith(("-clean", "-preview")))]
    failed = 0
    for f in files:
        try:
            done = clean(f)
            print(f"{done}" + (f" ({preview(done).name})" if a.preview else ""))
        except (OSError, ValueError, zlib.error) as error:
            failed += 1
            print(f"FAIL {f.name}: {error}")
    return 1 if failed or not files else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
