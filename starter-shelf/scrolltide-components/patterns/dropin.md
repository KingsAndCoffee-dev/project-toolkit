# The drop-in contract

A component is only useful if it can be dropped into a page it has never seen without breaking
that page, and without that page breaking it. These rules are what make that true. The worked
examples in this folder all follow them, and `scripts/componentcheck.mjs` reports the first one
people break: global selectors.

## Names

- **One short class prefix per component**, BEM-style: `.tc`, `.tc__face`, `.tc--flat`. 123 of
  Scrolltide's 134 components use a 2–4 letter prefix. Check it against the host project before
  you ship: on our own shelf, two components arrived with prefixes another already used.
- **Custom properties carry the prefix too** (`--tc-rx`, `--gb-fill`) and are declared on the
  component's root, never on `:root`. A component that sets `--ink` on `:root` restyles the host.
- **Keyframes carry the prefix** (`@keyframes tc-settle`), since keyframe names are global.

## Selectors

- **Nothing bare.** No `button {…}`, `h2 {…}`, `* {…}`, `html`, `body` or `:root` in a
  component's stylesheet. Style the component's own classes.
- **Defaults the host can override** go inside `:where(.tc) …`, which has zero specificity, so a
  host's single class beats them.
- **Resets belong to the component's root only:** `.tc button { font: inherit }`, never global.
- **Tailwind v4 projects:** don't add tokens to the shared `@theme` with generic names. Prefix them
  (`--color-tc-surface`) or keep them as plain custom properties on the root.

## Size and space

- **Fill the parent; don't size the page.** A component takes `width: 100%` of its slot (or its
  intrinsic size for controls) and never sets `100vw`, which adds a horizontal scrollbar on
  Windows.
- **Container queries need a container above them.** Put `container-type: inline-size` on the
  component's root and query it from children. If an element is its own container, its `cqw`
  units resolve against the next container up or the viewport. On our own shelf this turned a row
  of cards into ovals.
- **Bleed is declared, not accidental.** If a canvas or a glow paints past the component's box,
  give it room on purpose (`.gb__gl { inset: -14px }`), and say how many pixels in the hand-over notes.
- **Stacking stays local:** `isolation: isolate` on the root, so `z-index` inside never fights the host's.

## Fonts and colours

- **The host loads fonts.** Use `font-family: var(--tc-font, inherit)` and list the families the
  design expects in the notes. A component that injects a Google Fonts link loads them twice.
- **Colours come from prefixed custom properties with defaults** (`var(--tc-surface, #15171c)`),
  so a host restyles it from one place. WebGL reads them through `readColor()` (see `webgl.md`).

## Files

Keep the component and its demo apart. Every Scrolltide component states which files are which:

```
src/components/TiltCard.tsx     ← the component
src/components/tilt-card.css    ← its styles, prefixed, nothing global
src/lib/…                       ← helpers it imports (copy only the ones it uses)
src/App.tsx, src/demo.css       ← the demo stage: may style body, must not ship with it
```
