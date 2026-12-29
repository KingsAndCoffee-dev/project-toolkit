#!/usr/bin/env python3
"""Image Batch: draw many images with GPT (Codex) from one prompt file, then clean their edges.

Use when a prompt asks to generate images, a UI kit, concept sheets, sprites, icons or assets with GPT or
ChatGPT, many at once, with transparent backgrounds and reference pictures. Uses the person's ChatGPT plan:
--start only after they asked for the images. Shows each image on the dashboard's Live view.

    python image_batch.py PROMPTS.md [--check | --start] [--out images] [--no-clean]

PROMPTS.md: an optional "## Style" section added to every prompt, then one "### name" section per image.
A line "Ref: path.png" (relative to the file) attaches a picture; put it under Style to attach it to all.
Images already in --out are skipped, so running it again continues. Writes log.txt, gallery.html and DONE.
"""
import argparse
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODEX_HOME = Path.home() / ".codex"
GENERATED = CODEX_HOME / "generated_images"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "icm-actuator")]
try:
    from icm_actuator import activity  # the dashboard's Live view
except ImportError:
    activity = None


def find_codex():
    """The desktop app's copy ships the helper image generation needs."""
    if sys.platform == "win32":
        app = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-AppxPackage OpenAI.Codex).InstallLocation"],
                             capture_output=True, text=True, creationflags=NO_WINDOW).stdout.strip()
        for exe in ([Path(app) / "app/resources/codex.exe"] if app else []) + [CODEX_HOME / ".sandbox-bin/codex.exe"]:
            if exe.exists():
                return str(exe)
    return shutil.which("codex")


def jobs(path):
    """[(name, prompt, [reference files])] from the prompt file."""
    text = path.read_text(encoding="utf-8")

    def split(body):
        refs = [path.parent / r.strip() for r in re.findall(r"^Ref: *(.+)$", body, re.M)]
        return re.sub(r"^Ref:.*\n?", "", body, flags=re.M).strip(), refs

    found = re.search(r"^## +Style[^\n]*\n(.*?)(?=^##|\Z)", text, re.M | re.S)
    style, shared = split(found.group(1)) if found else ("", [])
    out = []
    for title, body in re.findall(r"^### +([^\n]+)\n(.*?)(?=^##|\Z)", text, re.M | re.S):
        name = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        detail, refs = split(body)
        out.append((name, "\n\n".join(p for p in (style, detail) if p), shared + refs))
    return out


def draw(codex, out, name, prompt, refs):
    target = out / f"{name}.png"
    before = set(GENERATED.rglob("*.png"))
    ask = ("Use your image generation tool to make exactly one image from the brief below, using any attached "
           "images as references. Ask for a transparent background. Do not draw it with code and do not ask "
           f"questions. Then copy the PNG into the current folder as {target.name}.\n\n{prompt}")
    with open(out / f"{name}.codex.log", "w", encoding="utf-8") as log:
        done = subprocess.run([codex, "exec", *[f"--image={r}" for r in refs], "--skip-git-repo-check",
                               "-s", "workspace-write", "-C", str(out), "-"], input=ask, text=True,
                              encoding="utf-8", stdout=log, stderr=subprocess.STDOUT, timeout=900,
                              creationflags=NO_WINDOW)
    if not target.exists():  # the sandbox refused the copy: take the new image ourselves
        new = sorted(set(GENERATED.rglob("*.png")) - before, key=lambda p: p.stat().st_mtime)
        if new:
            shutil.copy2(new[-1], target)
    if not target.exists():
        raise RuntimeError(f"no image (codex exit {done.returncode}), see {name}.codex.log")
    return target


def gallery(out):
    cards = "".join(f'<figure><figcaption>{p.stem}</figcaption><a href="{p.name}"><img src="{p.name}"></a></figure>'
                    for p in sorted(out.glob("*.png")) if (p.stem.endswith("-clean") or not
                    (out / f"{p.stem}-clean.png").exists()) and not p.stem.endswith("-preview"))
    (out / "gallery.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Images</title><style>body{margin:0;padding:20px;'
        'background:#23364c;color:#ffeed7;font:16px system-ui}img{width:100%;background:repeating-conic-gradient('
        '#2c4058 0 25%,#1c2b3d 0 50%) 0 0/32px 32px}</style>' + cards, encoding="utf-8")


def work(codex, out, todo, clean):
    def log(line):
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {line}\n")

    log(f"start: {len(todo)} to make")
    failed = 0
    for name, prompt, refs in todo:
        shown = None
        try:
            log(f"sending {name} with {len(refs)} reference(s)")
            shown = activity.start(f"GPT image: {name}", "llm.codex") if activity else None
            png = draw(codex, out, name, prompt, refs)
            log(f"saved {png.name}")
            if shown:
                activity.finish(shown, True, png.name)
            failed = 0
            if clean:
                try:
                    import edge_clean
                    edge_clean.clean(png)
                except (ImportError, ValueError) as error:  # no numpy, or no transparency
                    log(f"not cleaned {png.name}: {error}")
        except Exception as error:
            log(f"FAILED {name}: {error}")
            if shown:
                activity.finish(shown, False, str(error))
            failed += 1
            if failed == 2:  # do not burn the plan on a broken setup
                log("stopped after two failures in a row")
                break
    gallery(out)
    (out / "DONE").write_text("done\n", encoding="utf-8")


def main(argv):
    ap = argparse.ArgumentParser(prog="image_batch.py", description=__doc__.split("\n")[0])
    ap.add_argument("prompts", type=Path)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="list what would be sent (default)")
    mode.add_argument("--start", action="store_true", help="send, in the background")
    mode.add_argument("--work", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--no-clean", action="store_true")
    a = ap.parse_args(argv)
    prompts = a.prompts.resolve()
    out = (a.out or prompts.parent / "images").resolve()
    every = jobs(prompts)
    missing = sorted({str(r) for _, _, refs in every for r in refs if not r.is_file()})
    todo = [j for j in every if not (out / f"{j[0]}.png").exists()]
    codex = find_codex()
    print(f"{len(every)} images in the file, {len(todo)} to make, codex found: {bool(codex)}")
    if not every or missing:
        print("FAIL " + (f"missing reference: {', '.join(missing)}" if missing else "no '### name' sections"))
        return 1
    if not (a.start or a.work):
        print(", ".join(f"{n}({len(r)})" for n, _, r in todo))
        return 0
    if not codex:
        print("FAIL Codex is not installed")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    if a.work:
        work(codex, out, todo, not a.no_clean)
        return 0
    (out / "DONE").unlink(missing_ok=True)
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), str(prompts), "--work", "--out", str(out),
                      *(["--no-clean"] if a.no_clean else [])], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=NO_WINDOW | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                     start_new_session=sys.platform != "win32")
    print(f"started; progress in {out / 'log.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
