"""Template: run one check across a matrix of settings, on every OS. Copy into a test folder.

Pattern: a list of variations x a list of engines. An engine that is missing on this OS is
skipped, not failed (for example a Mac-only helper on Windows). No AI tokens, runs locally.
Needs numpy, opencv-python and pytest. Replace `make_engines` with your own readers.
"""

from __future__ import annotations

import sys

import pytest

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

VARIANTS = [
    pytest.param(dict(scale=1.6, thickness=3, fg=235, bg=20, noise=0), id="light-on-dark-large"),
    pytest.param(dict(scale=1.0, thickness=2, fg=235, bg=20, noise=0), id="light-on-dark-small"),
    pytest.param(dict(scale=1.6, thickness=3, fg=20, bg=235, noise=0), id="dark-on-light"),
    pytest.param(dict(scale=1.6, thickness=3, fg=200, bg=90, noise=0), id="low-contrast"),
    pytest.param(dict(scale=1.6, thickness=3, fg=235, bg=20, noise=25), id="noisy"),
]


def make_image(text: str, *, scale: float, thickness: int, fg: int, bg: int, noise: int):
    img = np.full((int(40 + 60 * scale), int(60 + 400 * scale)), bg, dtype=np.uint8)
    cv2.putText(img, text, (20, int(30 + 40 * scale)), cv2.FONT_HERSHEY_SIMPLEX, scale, fg, thickness)
    if noise:
        rng = np.random.default_rng(7)  # fixed seed: same picture every run
        img = np.clip(img.astype(int) + rng.integers(-noise, noise + 1, img.shape), 0, 255).astype(np.uint8)
    return img


def tesseract_engine():
    pytesseract = pytest.importorskip("pytesseract")
    import shutil

    if not shutil.which("tesseract"):
        pytest.skip("tesseract not installed")
    return lambda img: pytesseract.image_to_string(img, config="--psm 6")


def mac_only_engine():
    if sys.platform != "darwin":
        pytest.skip("Mac-only engine")
    pytest.skip("plug your Mac engine in here")


@pytest.mark.parametrize("engine", [pytest.param(tesseract_engine, id="tesseract"), pytest.param(mac_only_engine, id="mac")])
@pytest.mark.parametrize("variant", VARIANTS)
def test_reads_text_across_settings(engine, variant):
    read = engine()
    text = read(make_image("ELIMINATED 42", **variant))
    assert "42" in text, f"{variant}: read {text!r}"
