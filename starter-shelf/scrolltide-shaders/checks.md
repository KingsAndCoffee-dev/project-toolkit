# Checking a shader

A shader can look perfect in one screenshot and still jump at its seam, band in the dark corners,
burn a phone's battery off screen, or go black after the GPU resets. Check it running.

## 1. The demo page

Put each shader on a page at the size it will really be used: a full-width hero, a card, a tile.
Each canvas carries `data-period="<seconds>"` (the `Shader` component sets it) and sits inside an
element with `data-shader="name"`, which names it in the report.

## 2. Run it

```bash
# a running dev server
node <skill>/scripts/shadercheck.mjs http://localhost:5173 shader-shots
# a build output, served for you
node <skill>/scripts/shadercheck.mjs dist shader-shots
# one shader, and export one exact loop as 300 PNG frames for an MP4
node <skill>/scripts/shadercheck.mjs dist shader-shots --only hero --frames 300
```

Run it from the project folder so it finds the project's Playwright
(`npm i -D playwright && npx playwright install chromium` if needed). It drives the page on a paused
clock, so every result is exact and repeatable, and it pins each shader's progress uniform to render
the frames on both sides of the loop's seam.

## 3. Blocking: fix all of these

- Script or compile errors (the report prints the GLSL log).
- **The loop jumps at its seam**: the change across progress 1 → 0 is more than twice an ordinary
  frame step. Something moves on time that doesn't come back (`patterns/loops.md`).
- **The running picture doesn't repeat after its period**: the runtime's clock or `data-period` is off.
- **It keeps moving under reduced motion.**
- **It doesn't draw again after a WebGL context loss.**
- A flat, blank canvas.

## 4. Read the notes

- **May band**: long runs of identical pixels in a wide tonal range. Add the one-step dither
  (`st_finish` has it) or more grain.
- **Frames off screen**: something keeps drawing with nothing visible. Pause the loop.
- **Renders above 2× on a 3× phone**: cap the pixel ratio.
- **No progress or time uniform / no `data-period`**: the seam couldn't be checked. Fix that first.

## 5. Look at the pictures

Open them full size, not as thumbnails:

- **`-frame`**: is it a picture you'd keep as a still? Is the palette clean in the mixes, not grey?
- **`-seam-before` and `-seam-after`**: side by side, could you tell which comes first?
- **Dark corners and skies**: any contour lines? Any blocky rectangles (a float hash collapsing)?
- **`-reduced`**: is the still frame a good one? It's what some visitors see forever. Change
  `still` in the runtime options if it isn't.
- **Under the copy**: put the real headline on top. If the text fights the picture, calm that area
  (lower contrast, a softer palette stop), don't add a dark overlay.

## What to report

The shader's file, its period and palette, the frame you'd use as its still, the seam and step
numbers, anything the check noted and what you changed, and the frame time on a real device if you
measured one. If you exported frames, the ffmpeg line you used.
