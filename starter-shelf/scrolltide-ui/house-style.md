# Scrolltide UI house style

Measured, not invented. On 3 December 2026 we read the source of all 14 published Scrolltide UI
screens (4 finance, 4 dashboards, and one each for commerce, property, projects, people, media and
health) and counted what they do. The set is small, but it's consistent: most of the numbers below
hold on every screen. Where a rule is a house decision rather than a measurement, it says so.

## The idea

**An application screen is an answer.** Each one answers one question at a glance ("how is revenue
doing?") and lets you dig into the detail without leaving it. It's dense because work is dense, but
quiet: neutral surfaces, one accent, numbers that agree with each other.

## The system

| | All 14 screens |
|---|---|
| Families | Inter (text), Inter Tight (big numbers), JetBrains Mono (labels, codes) |
| Tokens | 91 custom properties, scoped to the screen's root with `:where()`, never `:root` |
| Primitives | A shared card, number and pill (`.ux-card`, `.ux-num`, `.ux-chip` here) |
| Numbers | `font-variant-numeric: tabular-nums` and `Intl` formatting on every screen |
| Charts | Hand-built inline SVG: no chart library on any of them |
| Layout | CSS grid (10 of 14) |
| Accessibility | `:focus-visible` styles and a reduced-motion branch on every screen |

## Type

Small and exact. The most used sizes, in order: **11px** (labels, table cells, axis ticks), **12px**,
13px (body), 10px (micro), 14–15px (titles), and **22–34px** for a handful of headline figures.
Labels are mono and uppercase, tracked `+0.14em` (the shelf's label tracking); small body text runs
at `+0.02em`, the other common value.

## Motion

- **50–100 ms** for hover and press feedback: the most common durations on the shelf.
- **~1.3 s** for the two things worth waiting for: a number counting up and a chart drawing in, on first view.
- Curves: `cubic-bezier(0.16, 1, 0.3, 1)` for arrivals, `cubic-bezier(0.34, 1.56, 0.64, 1)` for small
  pops, `cubic-bezier(0.4, 0, 0.2, 1)` for state changes. All three on every screen.

## Shape and colour

- **Radii:** crisp 2–5px on chips and inputs, 10px on controls, 16px and up on cards.
- House rule: **one accent.** Charts lead with it and fall back to greys; red, green and amber are for
  meaning only, and never the only signal (a sign and an arrow too).
- **Dark and light from the same tokens.** Muted text stays at 4.5:1 or better on its surface.

## Data

House rule, and the thing that most separates a believable screen from a mock-up:

- **Every figure is computed** from one generated or real data set. Totals equal their parts; shares
  sum to 100; a KPI matches its chart; deltas compare like periods.
- **No round numbers in sample data.** 12,847, not 12,000.
- **Sample data says so** on screen.

## Never

- Tokens on `:root` in a screen meant to live inside another app.
- A chart library for three charts.
- A value axis that doesn't start at zero on an area or a bar chart.
- Colour as the only signal of good and bad.
- A blank card while loading, or a spinner where a skeleton would keep the layout.
- `outline: none` without a replacement focus style.
