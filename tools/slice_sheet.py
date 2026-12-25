#!/usr/bin/env python3
"""Sheet Slicer: cut a transparent PNG sheet into one PNG per item, offline, no model, no tokens.

Use when a prompt asks to split, cut, slice or separate sheets, sprite sheets, UI kits or icon sets into
individual pieces, sprites, assets or files with transparent backgrounds. Needs numpy.

    python slice_sheet.py FILE_OR_FOLDER... [--out DIR] [--gap 0] [--smallest 150]

Writes DIR/<sheet>/<sheet>-001.png, numbered top to bottom, left to right. Default DIR is pieces/ beside the
sheet. A folder means its *-clean.png files if it has any. Parts closer than --gap pixels stay one item.
Items that touch each other stay one piece.
"""
import argparse
import sys
import zlib
from pathlib import Path

import numpy as np

from edge_clean import morph, read, write


def label(mask):
    """Number the touching blobs (corners count): 0 is background."""
    parent, runs, above = [], [], []

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for y in range(mask.shape[0]):
        ends = np.flatnonzero(np.diff(np.concatenate(([0], mask[y].view(np.int8), [0]))))
        here = []
        for x0, x1 in zip(ends[::2].tolist(), ends[1::2].tolist()):
            i = len(parent)
            parent.append(i)
            for u0, u1, j in above:
                if u0 <= x1 and u1 >= x0:
                    parent[root(j)] = root(i)
            here.append((x0, x1, i))
            runs.append((y, x0, x1, i))
        above = here
    out = np.zeros(mask.shape, np.int32)
    for y, x0, x1, i in runs:
        out[y, x0:x1] = root(i) + 1
    return out


def pieces(image, gap=0, smallest=150):
    """[(x, y, rgba)] for each item on the sheet, in reading order."""
    alpha = image[..., 3]
    solid = alpha > 128  # faint glow and shadow must not join neighbours
    groups = label(morph(solid, (gap + 1) // 2, False) if gap else solid)
    groups[~solid] = 0
    for _ in range(8):  # then hand each soft edge pixel back to the item next to it
        for to, frm in ((np.s_[1:], np.s_[:-1]), (np.s_[:-1], np.s_[1:]),
                        (np.s_[:, 1:], np.s_[:, :-1]), (np.s_[:, :-1], np.s_[:, 1:])):
            free = (groups[to] == 0) & (alpha[to] > 0)
            groups[to] = np.where(free, groups[frm], groups[to])
    ys, xs = np.nonzero(groups)
    ids = groups[ys, xs]
    order = np.argsort(ids, kind="stable")
    ys, xs, ids = ys[order], xs[order], ids[order]
    cuts = np.flatnonzero(np.diff(ids)) + 1
    boxes = [[x.min(), y.min(), x.max() + 1, y.max() + 1, {int(i[0])}]
             for y, x, i in zip(np.split(ys, cuts), np.split(xs, cuts), np.split(ids, cuts)) if len(i)]
    boxes.sort(key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
    kept = []
    for b in boxes:  # whatever sits inside a bigger item's box belongs to it
        for k in kept:
            if b[0] >= k[0] and b[1] >= k[1] and b[2] <= k[2] and b[3] <= k[3]:
                k[4] |= b[4]
                break
        else:
            kept.append(b)
    out = []
    for x0, y0, x1, y1, own in kept:
        cut = image[y0:y1, x0:x1].copy()
        cut[~np.isin(groups[y0:y1, x0:x1], list(own))] = 0  # a neighbour's corner stays out
        if (cut[..., 3] > 16).sum() >= smallest:
            out.append((int(x0), int(y0), cut))
    rows = []  # reading order: a row is everything starting above the middle of its first item
    for p in sorted(out, key=lambda p: p[1]):
        if rows and p[1] < rows[-1][0][1] + rows[-1][0][2].shape[0] / 2:
            rows[-1].append(p)
        else:
            rows.append([p])
    return [p for row in rows for p in sorted(row, key=lambda p: p[0])]


def main(argv):
    ap = argparse.ArgumentParser(prog="slice_sheet.py", description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--gap", type=int, default=0, help="pixels; closer parts stay together")
    ap.add_argument("--smallest", type=int, default=150, help="drop items with fewer solid pixels")
    a = ap.parse_args(argv)
    files = []
    for p in a.paths:
        if p.is_dir():
            files += sorted(p.glob("*-clean.png")) or sorted(p.glob("*.png"))
        else:
            files.append(p)
    failed = 0
    for f in files:
        try:
            name = f.stem.removesuffix("-clean")
            folder = (a.out or f.parent / "pieces") / name
            found = pieces(read(f), a.gap, a.smallest)
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob(f"{name}-[0-9][0-9][0-9].png"):
                old.unlink()  # our own numbered output from an earlier run
            for n, (_, _, cut) in enumerate(found, 1):
                write(folder / f"{name}-{n:03}.png", cut)
            print(f"{name}: {len(found)} pieces -> {folder}")
        except (OSError, ValueError, zlib.error) as error:
            failed += 1
            print(f"FAIL {f.name}: {error}")
    return 1 if failed or not files else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
