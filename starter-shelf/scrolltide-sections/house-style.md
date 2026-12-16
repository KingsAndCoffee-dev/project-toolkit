# Scrolltide section house style

Measured, not invented. On 3 December 2026 we read the source of all 31 published Scrolltide
sections (20 footers, 4 contact, 4 features, 2 calls to action, 1 pricing) and counted what they do. Where a rule is a house decision rather than a measurement, it says so.

## The idea

**A section adds to a page; it never rearranges it.** It arrives as a few files and one line where
it renders. It doesn't scaffold, doesn't touch global styles, doesn't move the host's layout, and the
host's own CSS can't break it. Inside that box it can be as rich as it likes.

## Build

| | Shelf |
|---|---|
| Plain DOM and CSS | 81% |
| Raw WebGL2 or canvas for one moving part | 19% |
| Fluid layout | 42% |
| Fixed 1600 × 900 "poster", scaled to width | 58% |
| `:where()` scoping | 58% |
| Fonts as section-prefixed tokens (`--<prefix>-font-*`) | 23% |

House rule for new work: **fluid first** (`patterns/layout.md`); a poster only when the composition
is the point, and then with a phone layout. A poster scaled to a 390px phone takes 16px text to 4px.

## Type and space

- **Inter** in 26 of 31 sections. **Manrope** (8), **Geist** (4), **Inter Tight** (4); one display
  face where there's a moment (Instrument Serif, Playfair Display, Newsreader). One or two families
  in 74%.
- **Body copy at 13–15px**, the three most common sizes on the shelf, with large display moments
  (30–46px and up) for one headline or word.
- **Labels:** small mono or tracked uppercase, `letter-spacing` around `0.08em`.
- **Radii are small** on sections (2–14px for fields, chips and cards), with pills (999px) for
  buttons. Sections sit in other people's pages, so their shapes stay quiet.

## Motion

- **200 ms** is the shelf's transition: hover colour, underline, focus. It appears 37 times; nothing
  else comes close.
- **Entrances on scroll** with CSS scroll-driven animations on the `entry` range, so a reveal always
  finishes, even on the last section of a page (`patterns/motion.md`).
- **42% of sections move at all.** Most are calm by design: a footer is read, not watched.

## Colour

House rule: **one accent per section**, on small working parts (an eyebrow, a focus ring, a
status dot). A section's background reaches its own edges, and its colours are prefixed tokens with
defaults so a host can restyle it from one rule.

## Content

- Every word in a `content.ts`.
- **Invented brands are checked** against real companies before use, and marked as placeholders.
  On our own shelf, about half of one batch's mock brand names turned out to be real companies.
- **Placeholder emails and URLs use `.example`.**
- **No invented testimonials, logos, counts or prices for a real product.**

## Never

- A rule in a section's stylesheet that reaches outside it: `h2`, `p`, `button`, `:root`, `*`.
- The section's own rules inside `@layer`: they lose to every unlayered host rule.
- Generic class names inside a section (`.container`, `.btn`, `.card`, `.title`).
- `100vw`, `100vh` (use `100svh`), `scroll-snap` on the page, or a smooth-scroll library.
- A form that pretends to send.
- A reveal that can leave content invisible.
