# Keyboard and screen readers

Every Scrolltide component has `aria-*` attributes and 78% have a visible keyboard focus. The
target for new work is all of them. Motion is extra; the control underneath must work without it.

## Pick the element first

| You're building | Use | Keyboard | Announce |
|---|---|---|---|
| Something that does an action | `<button type="button">` | Enter, Space (free) | Its text |
| Something that goes somewhere | `<a href>` | Enter (free) | Its text |
| An on/off control | `<button aria-pressed>` or `role="switch"` + `aria-checked` | Space | "on" / "off" |
| A value on a range | `<input type="range">`, or `role="slider"` + `aria-valuenow/min/max/valuetext` | Arrows, Home, End, Page Up/Down | `aria-valuetext` in words |
| A carousel | `<section aria-roledescription="carousel" aria-label>`; slides `role="group" aria-roledescription="slide" aria-label="2 of 5"` | Arrows on a focusable viewport, plus real previous and next buttons | `aria-live="polite"` count |
| Tabs | `role="tablist"`, `tab` (`aria-selected`, `aria-controls`), `tabpanel` | Arrows move between tabs; Tab goes into the panel | The selected tab |
| A disclosure (accordion row) | `<button aria-expanded aria-controls>` | Enter, Space | Expanded / collapsed |
| A menu of actions | `<button aria-haspopup="menu" aria-expanded>` + `role="menu"` / `menuitem` | Arrows, Escape closes and returns focus | The open menu |
| Decoration (a field, a glow) | Anything, with `aria-hidden="true"` | Not focusable | Nothing |

A `<div onClick>` is none of these. If you catch yourself adding `role="button"` and key handlers to
a div, use a `<button>` and reset its styles instead.

## Focus

```css
.xx__control:focus-visible {
  outline: 2px solid var(--xx-ring, #46b7ff);
  outline-offset: 3px;
}
```

- **`:focus-visible`, not `:focus`**, so mouse clicks don't draw a ring but keyboards always do.
- **The ring must be visible on every background the component sits on.** Two pixels, offset, in a
  colour with at least 3:1 contrast against its surroundings.
- **Never `outline: none` without a replacement.** `componentcheck` fails a control whose focus
  changes nothing on screen.
- **Return focus** when something closes: a menu or a sheet hands focus back to the button that
  opened it.

## Labels and live updates

- **Every control has an accessible name:** its visible text, or `aria-label` when it's an icon.
- **Visible text and the accessible name should match**, so voice control ("click Start a project") works.
- **Announce results, not motion:** `aria-live="polite"` on a count or a status ("Added to bag"),
  never on something that changes every frame.
- **Split text keeps one readable copy** (see `text.md`).

## Size

Touch targets at least **44 × 44 px** where you can, never under the WCAG 2.2 minimum of 24 × 24.
A small visual dot can sit inside a larger hit area: pad the button, not the dot.

## Motion

- `prefers-reduced-motion: reduce` → springs jump, ambient loops stop, entrances show their final
  state. 93% of the shelf does this. What the visitor drives (a drag, a slider) still follows them.
- Nothing flashes more than three times a second.
- A component that moves on its own for more than five seconds needs a way to pause it.
