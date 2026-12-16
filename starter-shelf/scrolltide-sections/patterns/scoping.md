# The drop-in contract

A section is sold as "add this to the page you already have". That only works if two things hold:
the section can't restyle the host page, and the host page can't break the section. Every
Scrolltide section is written to that contract, and `scripts/sectioncheck.mjs` tests both directions
by dropping each section into a deliberately hostile host page.

## The trap: cascade layers

It's tempting to wrap a section's CSS in `@layer` to keep it tidy. Don't put the section's own rules
there. **A rule in a layer loses to every rule outside layers, whatever its specificity.** A host's
plain `p { margin: 2rem 0 }` would beat the section's layered `.sf :where(p) { margin: 0 }`, and the
section falls apart on any site that isn't built with Tailwind (where everything else is layered too,
so the bug stays hidden). Keep the section's rules unlayered and class-scoped: a class (0,1,0) beats
a host's element rules (0,0,1), in any project.

## The skeleton

```css
/* The top of every section stylesheet. This is the footer's (see footer.md). */

/* Tokens. :where() has zero specificity, so a host can restyle the whole section from one rule:
   .sf { --sf-accent: hotpink }. Every name carries the section's prefix. */
:where(.sf) {
  --sf-bg: #07080a;
  --sf-surface: #101318;
  --sf-ink: #f3f5f8;
  --sf-muted: #9aa2ad;
  --sf-line: rgb(255 255 255 / 0.1);
  --sf-accent: #46b7ff;
  --sf-font: Inter, system-ui, sans-serif;
  --sf-font-mono: 'JetBrains Mono', ui-monospace, monospace;
}

/* The root sets everything a host could otherwise leak in by inheritance. */
.sf {
  container-type: inline-size;
  isolation: isolate;
  position: relative;
  background: var(--sf-bg);
  color: var(--sf-ink);
  font-family: var(--sf-font);
  font-size: 15px;
  line-height: 1.5;
  letter-spacing: -0.01em;
  text-align: left;
}

/* Resets, scoped to this section only: (0,1,0) beats any host element rule. */
.sf,
.sf *,
.sf *::before,
.sf *::after {
  box-sizing: border-box;
}

.sf :where(h1, h2, h3, h4, h5, h6, p, ul, ol, li, figure, blockquote, dl, dt, dd, form, fieldset, legend, label) {
  margin: 0;
  padding: 0;
  border: 0;
  font: inherit;
  color: inherit;
  letter-spacing: inherit;
  text-transform: none;
  text-align: inherit;
}

.sf :where(ul, ol) {
  list-style: none;
}

.sf :where(a) {
  color: inherit;
  font: inherit;
  text-decoration: none;
  text-transform: none;
}

.sf :where(button, input, select, textarea) {
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: 0;
  background: none;
  font: inherit;
  color: inherit;
  letter-spacing: inherit;
  text-transform: none;
}

.sf :where(img, svg, video, canvas) {
  display: block;
  max-width: 100%;
}
```

## Names

- **One prefix per section**, two or three letters, on every class (`.sf`, `.sf__col`, `.sf__link`).
  Check it isn't already used in the host project. No generic classes (`.container`, `.btn`, `.card`,
  `.title`) inside a section: the host almost certainly has them.
- **Custom properties carry the prefix** and live on `:where(.sf)`, never on `:root`.
- **Fonts as tokens:** `--sf-font`, `--sf-font-mono`. The section names the families it expects; the
  host loads them. Never add to Tailwind's `@theme` with generic names (`--font-display`).
- **Keyframes carry the prefix** (`@keyframes sf-rise`): keyframe names are global.

## Behaviour

- **No global side effects.** No `scroll-snap` on `html`, no listeners on `window` that outlive the
  section, no `body` classes, no `overflow: hidden` on the page.
- **Fill the width you're given.** A section spans its container; never `100vw` (a horizontal
  scrollbar on Windows) and never a fixed pixel width.
- **Anchors are the host's.** Link to `#top` only if the host has it; prefer passing hrefs in from
  the content file.
- **`'use client'`** at the top of any section file that uses state or effects, so it drops into a
  Next.js App Router page as well as Vite.

## Files

```
src/sections/SiteFooter/
  SiteFooter.tsx       ← the section
  site-footer.css      ← its styles: tokens, resets, rules, all prefixed
  content.ts           ← every word and link, so a rebrand is one file
src/sections/lib/      ← helpers shared by sections (forms); copy only what's used
```

Adding a section to a project means adding these files and one line where it renders. It never
means changing `index.html`, the global stylesheet, `tailwind.config` or the router.
