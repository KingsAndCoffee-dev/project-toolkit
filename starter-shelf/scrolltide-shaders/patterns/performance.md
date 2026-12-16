# Performance

A background shader runs a fragment program for every pixel, every frame. A 1440 × 900 hero at a
pixel ratio of 2 is 5.2 million pixels sixty times a second. What costs is per-pixel work multiplied
by pixel count, so the levers are those two.

## Pixel count

- **Cap the pixel ratio at 2** (the runtime's default, and every shelf shader's). A 3× phone renders
  2.25× the pixels of 2× for no difference you can see in soft, noisy imagery.
- **Soft imagery can go lower.** Mesh gradients, orbs and aurora light have no sharp detail: `maxDpr`
  1 or even 0.75 halves or quarters the work with no visible change, especially under grain. Keep
  2 for lines, halftone dots, ASCII and anything with crisp edges.
- **Size to the visible area.** A shader behind a hero only needs the hero's height, not the page's.

## Per-pixel work

| Piece | Cost | Notes |
|---|---|---|
| One `st_noise` | 8 hashes, 8 dot products | The unit of cost |
| `st_fbm` with 4–5 octaves | 4–5 noises | The shelf's usual |
| Domain warping | Two extra fbm calls per warp level | `MESH` warps once: 10 noise evaluations a pixel (a second warp level would take it to 21) |
| Raymarching | Steps × the scene's cost | `BLOB`: up to 64 steps × one noise, plus 6 for the normal |
| Voronoi, 3 × 3 | 9 hashes | Cheap |

- **Count noise evaluations** when you design: they are the cost. When a shader stutters on the
  slowest device you support, lower `maxDpr` first (it scales the whole bill), then cut warp levels,
  then octaves.
- **Stop early.** In loops, `break` on the octave count or when a raymarch hits; GPUs handle uniform
  early exits well.
- **No texture lookups you don't need.** Noise from hashing is cheaper than sampling a noise texture
  on most mobile GPUs, and needs no loading.

## Frames you don't draw

The cheapest frame is the one you skip: off screen, in a hidden tab and under reduced motion the
runtime draws nothing (`runtime.md`). `scripts/shadercheck.mjs` counts frames with everything
scrolled away; it should be zero.

## Measuring

The check reports a p95 frame time, but headless browsers use different GPU paths from real ones:
treat it as a relative number between versions of your shader, not a promise. For the real figure,
open the page in Chrome's Performance panel on the slowest device you support.
