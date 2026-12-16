# Scrolltide component house style

Measured, not invented. On 3 December 2026 we read the source of all 134 published Scrolltide
components (57 cards, 23 3D pieces, 19 buttons, 10 inputs, 10 backgrounds, 6 navigation, 5 text, 4
loaders) and counted what they actually do. Where a rule is a house decision rather than a
measurement, it says so. Where the shelf falls short of a rule, the rule wins.

## The idea

**One interaction, done physically.** A Scrolltide component does one thing when you touch it (it
tilts, melts, peels, snaps, counts) and does that one thing with real weight: springs, inertia,
light that follows the pointer. Everything else about it is quiet and conventional, so it drops
into any page.

Name the interaction in one sentence before you build: "the card leans toward the cursor and its
glare follows". If it takes two sentences, it's two components.

## Technique

| Technique | Share of the shelf | When |
|---|---|---|
| DOM + CSS (+ a little JS) | 43% | Cards, toggles, menus, text, most controls |
| Raw WebGL2, one fragment shader | 43% | Liquid, glass, distortion, light |
| Canvas 2D | 9% | Particles, strokes, grids |
| three.js | 2% | Real geometry only |

No animation library is needed: 9% of the shelf uses Motion, the rest run their own springs. Vite and
React in 97%; TypeScript in 45%; Tailwind v4 in 40%. Match the host project's stack over these.

## Motion

- **The house spring: stiffness 170, damping 20, mass 1.** Thirty components use exactly this
  (damping ratio ≈ 0.77). Start there; reach for `SNAPPY` (320/32) on small controls and `SOFT`
  (90/18) on big surfaces. See `patterns/springs.md`.
- **Timed curves** for colour and opacity: `cubic-bezier(0.22, 1, 0.36, 1)` (the most used, 24
  components), `cubic-bezier(0.2, 0.8, 0.2, 1)` and `cubic-bezier(0.16, 1, 0.3, 1)` (14 each). Overshoot
  for pops: `cubic-bezier(0.34, 1.56, 0.64, 1)`.
- **Durations:** 200–300 ms for state changes, about **700 ms** for reveals (the single most common
  duration, 38 components).
- **`dt` clamped** to `[0, 1/20]` (72% of the shelf; all new work). See `patterns/loop.md`.

## Shape and type

- **Pills for actions** (`border-radius: 999px`, the most used radius) and **28px corners for
  cards** (the second). Crisp 2–8px for chips, tags and technical frames.
- **Inter** for text in 87% of components that load a font; **Satoshi** for display in 31%;
  **JetBrains Mono** for labels in 17%; **Instrument Serif** italic for one expressive word in 13%.
  One or two families per component (73%).
- **Labels:** 13px (the most common font size on the shelf), mono, uppercase, `letter-spacing: 0.08em`.
- **Tracking:** `-0.01em` on UI text, `-0.04em` on display.
- **Numbers that change** use `font-variant-numeric: tabular-nums`.

## Colour

House rule, not a measurement: **one accent per component**, on the small working parts (a ring, a
dot, a label, the active state). Surfaces stay neutral: graphite on dark, stone on light. Never give
each card its own coloured glow. Colours come from prefixed custom properties with defaults, so a
host restyles a component from one place.

## Rendering

- **Pixel ratio capped at 2** (58 of 64 components that cap it use 2).
- **Pause off screen** (`IntersectionObserver`) and in hidden tabs. The shelf does it in 60%; all
  new work must.
- **Recover from WebGL context loss.** The shelf does it in 32%; all new WebGL work must.
- **`ResizeObserver`** on the element, not `window.resize` (71% of the shelf).

## The floor

Every component ships with all of these. The percentage is how much of the shelf already does:

| | Shelf |
|---|---|
| `aria-*` naming on everything interactive | 100% |
| Reduced-motion branch | 93% |
| Visible `:focus-visible` style | 78% |
| Pointer events, with `touch-action` set on anything draggable | 76% / 55% |
| Keyboard parity for anything the pointer can do | 54% |
| Hover effects off on touch screens (`hover: hover`) | **1%** |
| WebGL context-loss recovery | **32%** |

## Never

- A `setState` per animation frame.
- A global selector in a component's stylesheet (`button`, `h2`, `:root`, `*`).
- A label that exists only inside a canvas.
- `outline: none` without a replacement focus style.
- Hover effects that stick on a phone after a tap.
- Two GPU-heavy layers for one effect.
