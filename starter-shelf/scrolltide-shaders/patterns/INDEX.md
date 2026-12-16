# Patterns

Working, tested code for Scrolltide-style shaders. Every block with a `// src/...` path comment on its
first line compiles under strict TypeScript, compiles as GLSL in a real browser, and passes
`scripts/shadercheck.mjs` (seam, banding, reduced motion, context loss) in this skill's own test.

| Pattern | File | Reach for it when |
|---|---|---|
| The runtime and the React component | `runtime.md` | Always: every shader runs on it |
| The GLSL library: integer hashing, looping noise, the colour finish | `glsl.md` | Always: every recipe is built from it |
| Six recipes: mesh gradient, orbs, contours, halftone, cells, a raymarched blob | `recipes.md` | Starting a new shader: pick the nearest family |
| Seamless loops | `loops.md` | Anything that moves (so, always) |
| Palette, grain and banding | `look.md` | Choosing colours; when it looks flat, muddy or stepped |
| Capturing MP4s and stills | `capture.md` | When the shader also has to exist as a video or an image |
| Performance | `performance.md` | When it stutters, or before shipping something heavy |

## Starting a new shader

1. **Pick the family** from `recipes.md` closest to the brief: a calm silk background is `MESH`; glowing
   light is `ORBS`; a technical feel is `CONTOURS`; print is `HALFTONE`; cells are `CELLS`; an object is `BLOB`.
2. **Set the palette**, five stops, ground to highlight. Most of the brief is answered here.
3. **Turn the dials** (`SCALE`, `WARP`, `PERIOD_CELLS`, `GRAIN`, `VIGNETTE`) and the period.
4. **Only then change the maths**, keeping every moving term on `u_progress`.
5. **Check it** with `scripts/shadercheck.mjs` after each change.
