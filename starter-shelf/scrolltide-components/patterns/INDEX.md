# Patterns

Working, tested code for the things Scrolltide's components are made of. Every file with a
`// src/...` path comment on its first line compiles under strict TypeScript, runs in a real browser
and passes `scripts/componentcheck.mjs` as part of this skill's own test. Copy the helpers a
component actually imports, not the whole folder.

| Pattern | File | Reach for it when | Worked example |
|---|---|---|---|
| A frame loop that sleeps | `loop.md` | Anything that moves | Used by every example |
| Springs | `springs.md` | Motion that follows, settles or answers a press | Tilt, button, rail |
| Pointer, hover and touch | `pointer.md` | Anything that reacts to the pointer | Tilt card |
| WebGL2 in a component | `webgl.md` | Liquid edges, refraction, light: what CSS can't draw | Liquid (goo) button |
| Canvas 2D | `canvas.md` | Thousands of small things: dust, trails, grids | Dust field |
| Drag, fling and snap | `drag.md` | Carousels, sliders, sheets, reels | Snapping rail |
| Text that moves | `text.md` | Letter and word entrances that stay readable | Rising headline |
| The drop-in contract | `dropin.md` | Always: naming, scoping, sizing, fonts | All of them |
| Keyboard and screen readers | `access.md` | Always: the right element, focus, labels | All of them |

## Choosing a technique

Use the lightest one that can draw it. Across the shelf: 43% plain DOM and CSS, 43% raw WebGL2,
9% canvas 2D, 2% three.js.

1. **DOM and CSS:** cards, toggles, menus, most text. Springs drive CSS custom properties.
2. **Canvas 2D:** many small particles or strokes; no lighting.
3. **WebGL2, one fragment shader:** liquid or glassy surfaces, distortion, light, anything per-pixel.
4. **three.js:** only for real geometry (a model, 3D type, a folding mesh).

One component, one technique where you can: a WebGL button whose card also runs a canvas
field is two GPU-heavy layers for one effect.
