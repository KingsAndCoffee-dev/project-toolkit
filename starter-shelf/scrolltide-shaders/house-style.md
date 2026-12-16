# Scrolltide shader house style

Measured, not invented. On 3 December 2026 we read the source of all 177 published Scrolltide
shaders and counted what they do. Where a rule is a house decision rather than a measurement, it says so.

## The idea

**A picture, not an effect.** A Scrolltide shader is a background you'd be happy to see as a still
photograph: a calm palette, soft depth, film grain, and motion slow enough that it never competes
with the copy on top of it. It loops so cleanly that you can't find the seam.

## The families

| Family | On the shelf | What it is |
|---|---|---|
| Gradient | 31 | Domain-warped colour meshes and silk |
| Grain | 21 | Soft orbs and fields under heavy film grain |
| Lines | 15 | Contours, flow lines, isolines |
| Halftone | 15 | Dot screens over a moving field |
| 3D | 15 | Raymarched shapes: one fragment shader, no geometry |
| Light, Swirl, Aurora, Metal, Pattern, Voronoi | 10 each | Glows, vortices, curtains, chrome, tilings, cells |
| ASCII, Dither, Glass, Flame | 5 each | Glyph fields, 1-bit looks, fluted glass, fire |

The recipes in `patterns/recipes.md` cover the six families the shelf leans on most.

## The deliverable

- **One file, no dependency beyond React** (all 177). Raw WebGL2, TypeScript, `'use client'` so it
  drops into Next.js as well as Vite.
- **Four props and no more:** `className`, `style`, `speed` (default 1) and `maxDpr` (default 2).
  The look lives in constants: the palette and the dials. A new look is a new colourway, not a prop.
- **The parent sets the size.** The canvas fills it: `<HarbourMist className="absolute inset-0 -z-10" />`.

## Motion

- **Loop period:** 10 s on 102 shaders, 12 s on 45, 8 s on 15, 20–30 s on 15.
- **Seamless, always.** Noise travels a closed path through its own extra dimensions and everything
  else turns a whole number of times per loop (`patterns/loops.md`). No crossfades.
- **Slow.** House rule: if you can follow one feature across the screen in under two seconds, it's
  too fast for a background. Halve the travel before you shorten the period.

## Colour

- **Five palette stops** on 172 of 177 (four on the rest): ground, shadow, body, accent, highlight
  (`patterns/look.md`), blended in linear light.
- **Grain on 172 of 177**, at 0.02–0.05. **Vignette on 146.** A one-step dither before output, so
  nothing bands.
- **The ground colour is the page colour** of the site it sits on, so the edges disappear.
- House rule: one accent hue per shader. Multi-colour rainbows are for the Aurora family only.

## Robustness

| | Shelf |
|---|---|
| Integer-lattice hashing (no float-hash collapse) | 100% |
| `highp` float and int | 100% |
| Pauses off screen | 100% |
| One still frame under reduced motion | 100% |
| Pixel ratio capped (default 2) | 100% |
| Resizes with its box (`ResizeObserver`) | 100% |

New work adds context-loss recovery (the runtime in `patterns/runtime.md` has it).

## Never

- Motion on raw, unwrapped time.
- `fract(sin(x) * 43758.5453)` or `fract(p * 0.1031)` hashing.
- `smoothstep` with its edges reversed.
- A crossfade to hide a seam.
- A shader that keeps drawing off screen, in a hidden tab, or for someone who asked for reduced motion.
- Text drawn inside the shader. Copy goes on top, in HTML.
