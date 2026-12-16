# Tokens and primitives

An application screen is dense: dozens of numbers, labels, lines and states on one view. It holds
together because every colour, size and space comes from one small set of tokens. Every Scrolltide
UI screen ships 91 of them, and every one of those screens **scopes them to its own root** rather
than `:root`.

## Why not `:root`

Tokens named `--bg`, `--ink`, `--line` and `--surface` on `:root` silently redefine the same names in
any project the screen is added to. The host's buttons turn the screen's colours, or the screen
turns the host's. Put the tokens on the app's root class through `:where()`: zero specificity, so
the screen's own single-class rules still win, and nothing leaks out.

```css
/* src/ui/tokens.css */
:where(.ux) {
  /* surfaces, from the page up */
  --ux-bg: #0b0d10;
  --ux-surface: #12151a;
  --ux-surface-2: #181c22;
  --ux-raise: #1e232a;
  /* ink, from loudest to quietest */
  --ux-ink: #eef1f5;
  --ux-ink-2: #b7bec8;
  --ux-ink-3: #8b939e;
  --ux-line: rgb(255 255 255 / 0.08);
  --ux-line-2: rgb(255 255 255 / 0.14);
  /* one accent, plus meaning */
  --ux-accent: #46b7ff;
  --ux-on-accent: #0b0d10; /* text on an accent fill */
  --ux-positive: #3ccf8e;
  --ux-negative: #ff6b6b;
  --ux-warning: #f5b544;
  /* chart series: the accent first, then quieter companions */
  --ux-s1: #46b7ff;
  --ux-s2: #8bf3e6;
  --ux-s3: #7f8cff;
  --ux-s4: #5b6472;
  --ux-s5: #3a414c;
  /* type */
  --ux-font: Inter, system-ui, sans-serif;
  --ux-font-display: 'Inter Tight', Inter, system-ui, sans-serif;
  --ux-font-mono: 'JetBrains Mono', ui-monospace, monospace;
  /* shape and space */
  --ux-radius: 10px;
  --ux-radius-lg: 16px;
  --ux-gap: 12px;
  --ux-pad: 18px;
  /* motion */
  --ux-ease: cubic-bezier(0.16, 1, 0.3, 1);
  --ux-ease-pop: cubic-bezier(0.34, 1.56, 0.64, 1);
  --ux-ease-state: cubic-bezier(0.4, 0, 0.2, 1);
}

:where(.ux[data-theme='light']) {
  --ux-bg: #f4f2ee;
  --ux-surface: #ffffff;
  --ux-surface-2: #f8f7f4;
  --ux-raise: #efede8;
  --ux-ink: #14171c;
  --ux-ink-2: #4a515b;
  --ux-ink-3: #6b727c;
  --ux-line: rgb(20 23 28 / 0.08);
  --ux-line-2: rgb(20 23 28 / 0.16);
  --ux-accent: #1f6fe5;
  --ux-on-accent: #ffffff;
  --ux-positive: #0a7049;
  --ux-negative: #b0302a;
  --ux-warning: #87570a;
  --ux-s1: #1f6fe5;
  --ux-s2: #2bb3a3;
  --ux-s3: #6b5ce7;
  --ux-s4: #a3a9b3;
  --ux-s5: #d4d7dc;
}

.ux {
  container-type: inline-size;
  background: var(--ux-bg);
  color: var(--ux-ink);
  font-family: var(--ux-font);
  font-size: 13px;
  line-height: 1.45;
  letter-spacing: -0.005em;
  -webkit-font-smoothing: antialiased;
}

.ux,
.ux *,
.ux *::before,
.ux *::after {
  box-sizing: border-box;
}

/* The reset has zero specificity, so every component's class beats it whatever order the CSS
   files load in. (At .ux's specificity it would tie with them, and lose or win by load order.) */
:where(.ux) :where(h1, h2, h3, p, ul, ol, li, dl, dd, figure, table, th, td) {
  margin: 0;
  padding: 0;
  font: inherit;
  color: inherit;
}

:where(.ux) :where(ul, ol) {
  list-style: none;
}

:where(.ux) :where(button, input, select) {
  margin: 0;
  font: inherit;
  color: inherit;
}
/* Primitives every screen reuses. */
.ux-card {
  border: 1px solid var(--ux-line);
  border-radius: var(--ux-radius-lg);
  background: var(--ux-surface);
  padding: var(--ux-pad);
  min-width: 0;
}

.ux-label {
  font: 500 11px/1.2 var(--ux-font-mono);
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--ux-ink-3);
}

.ux-num {
  font-family: var(--ux-font-display);
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}

.ux-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: 999px;
  font: 500 11px/1.5 var(--ux-font);
  font-variant-numeric: tabular-nums;
  background: var(--ux-raise);
  color: var(--ux-ink-2);
}

.ux-chip[data-tone='positive'] {
  color: var(--ux-positive);
  background: color-mix(in srgb, var(--ux-positive) 14%, transparent);
}

.ux-chip[data-tone='negative'] {
  color: var(--ux-negative);
  background: color-mix(in srgb, var(--ux-negative) 14%, transparent);
}

.ux-chip[data-tone='warning'] {
  color: var(--ux-warning);
  background: color-mix(in srgb, var(--ux-warning) 14%, transparent);
}

/* One button, two weights: quiet by default, the accent for the one action that matters most. */
.ux-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 34px;
  padding: 0 14px;
  border: 1px solid var(--ux-line-2);
  border-radius: 8px;
  background: var(--ux-surface-2);
  color: var(--ux-ink);
  font: 500 12.5px/1 var(--ux-font);
  text-decoration: none;
  cursor: pointer;
  transition: background 100ms var(--ux-ease-state);
}

.ux-button:hover {
  background: var(--ux-raise);
}

.ux-button[data-variant='primary'] {
  border-color: transparent;
  background: var(--ux-accent);
  color: var(--ux-on-accent);
}

/* Mixing toward the ink lightens the accent on dark and deepens it on light. */
.ux-button[data-variant='primary']:hover {
  background: color-mix(in srgb, var(--ux-accent) 86%, var(--ux-ink));
}

.ux :focus-visible {
  outline: 2px solid var(--ux-accent);
  outline-offset: 2px;
  border-radius: 6px;
}
```

## The type scale

Application screens run small: across the shelf the most common sizes are **11px and 12px**
(labels, table cells, axis ticks), then 13px (body), 10px (micro labels), 14–15px (titles), and a
few large numbers at **22–34px** for the headline figures. Three families on every screen: Inter for
text, Inter Tight for big numbers, JetBrains Mono for labels and codes.

| Role | Size | Face |
|---|---|---|
| Headline figure (KPI) | 28–34px, `tabular-nums`, `-0.02em` | Inter Tight |
| Card title | 13–14px, 500 | Inter |
| Body, table cells | 12–13px | Inter |
| Labels, axis ticks, column heads | 11px, uppercase, `+0.14em` | JetBrains Mono |
| Micro (units, footnotes) | 10–11px | Inter |

## Rules

- **Every colour is a token.** A hex value in a component is a bug waiting for the light theme.
- **One accent.** Charts lead with it and fade to greys (`--ux-s1` … `--ux-s5`); meaning colours
  (positive, negative, warning) are for meaning only.
- **Never colour alone:** a negative change carries a minus sign and a down arrow as well as red.
- **Light and dark from the same tokens**, switched by `data-theme` on the root. Check both: the
  shelf's muted inks are tuned to keep body text at 4.5:1 or better on each surface.