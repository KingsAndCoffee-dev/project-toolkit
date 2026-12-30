#!/usr/bin/env python3
"""Put many pictures from a folder into one labelled contact sheet PNG, to check them all in one look.

    python3 contact_sheet.py FOLDER [out.png] [columns]
"""
import subprocess
import sys
from pathlib import Path

DRAW = r"""
param($out, [int]$cols)
Add-Type -AssemblyName System.Drawing
$files = @($input)
$w = 420; $h = 300; $rows = [math]::Ceiling($files.Count / $cols)
$sheet = New-Object Drawing.Bitmap ($w * $cols), ($h * $rows)
$g = [Drawing.Graphics]::FromImage($sheet); $g.Clear([Drawing.Color]::FromArgb(24, 24, 28))
$g.InterpolationMode = 'HighQualityBicubic'
$font = New-Object Drawing.Font 'Segoe UI', 11
for ($i = 0; $i -lt $files.Count; $i++) {
  $img = [Drawing.Image]::FromFile($files[$i])
  $s = [math]::Min(($w - 12) / $img.Width, ($h - 34) / $img.Height)
  $x = ($i % $cols) * $w; $y = [math]::Floor($i / $cols) * $h
  $g.DrawImage($img, [int]($x + 6), [int]($y + 6), [int]($img.Width * $s), [int]($img.Height * $s))
  $g.DrawString([IO.Path]::GetFileName($files[$i]), $font, [Drawing.Brushes]::White, ($x + 6), ($y + $h - 24))
  $img.Dispose()
}
$sheet.Save($out, [Drawing.Imaging.ImageFormat]::Png)
"""


def sheet(folder: Path, out: Path, cols: int = 4) -> int:
    files = sorted(p.resolve() for p in folder.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg") and p.resolve() != out.resolve())[:48]
    if not files:
        return 0
    script = out.with_suffix(".draw.ps1")
    script.write_text(DRAW, encoding="utf-8")
    try:
        subprocess.run(["pwsh", "-NoProfile", "-File", str(script), str(out.resolve()), str(max(1, min(cols, len(files))))],
                       input="\n".join(map(str, files)), text=True, check=True, timeout=200)
    finally:
        script.unlink()
    return len(files)


if __name__ == "__main__":
    if len(sys.argv) < 2 or any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__)
        sys.exit(0 if len(sys.argv) > 1 else 2)
    folder = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else folder / "contact-sheet.png"
    count = sheet(folder, out, int(sys.argv[3]) if len(sys.argv) > 3 else 4)
    print(f"{count} pictures -> {out}" if count else "No pictures there.")
