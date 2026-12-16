# Motion in a section

A section's motion has one job: help the reader arrive. It shouldn't scroll-jack, shouldn't need a
library, and must never leave content stuck invisible. CSS scroll-driven animations do this with no
JavaScript at all, and fall back to "just visible" where they aren't supported.

## Entering on scroll

```css
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .xx__reveal {
      animation: xx-rise linear both;
      animation-timeline: view();
      animation-range: entry 0% entry 85%;
    }
  }
}

@keyframes xx-rise {
  from {
    opacity: 0;
    translate: 0 28px;
  }
}
```

- **Use the `entry` range** (the element's own arrival into the viewport). It always completes. A
  `cover` range waits for the element to travel across and out of the viewport; the last section on a
  page never leaves, so its content stops half-faded. On phones, where the small viewport height is
  shorter than the layout viewport, it can stop even earlier. Our own shelf shipped this once and had
  to remap three footers.
- **`linear` on the animation, easing in the keyframes** if you need it: with a scroll timeline the
  scroll position is the clock.
- **Unsupported browsers skip the whole block** and show everything at once. No JavaScript
  fallback is needed, and nothing can stay hidden.
- **Reduced motion skips it too**, by being inside `prefers-reduced-motion: no-preference`.

## A worked call-to-action band

A large statement whose words rise into place line by line as the band scrolls in: each word has its
own view timeline, so words on the same line arrive together and lower lines follow. Then a button.

```tsx
// src/sections/CtaBand/CtaBand.tsx
'use client';

import './cta-band.css';

export interface CtaBandProps {
  statement: string;
  action: { label: string; href: string };
  secondary?: { label: string; href: string };
}

export function CtaBand({ statement, action, secondary }: CtaBandProps) {
  const words = statement.split(/\s+/);
  return (
    <section className="cb">
      <div className="cb__inner">
        <h2 className="cb__statement">
          <span className="cb__read">{statement}</span>
          <span aria-hidden="true">
            {words.map((w, i) => (
              <span key={i} className="cb__word">
                {w}{' '}
              </span>
            ))}
          </span>
        </h2>
        <div className="cb__actions">
          <a className="cb__btn" href={action.href}>
            {action.label}
          </a>
          {secondary && (
            <a className="cb__link" href={secondary.href}>
              {secondary.label}
            </a>
          )}
        </div>
      </div>
    </section>
  );
}
```

```css
/* src/sections/CtaBand/cta-band.css */
:where(.cb) {
  --cb-bg: #0b0d10;
  --cb-ink: #f3f5f8;
  --cb-muted: #9aa2ad;
  --cb-accent: #8bf3e6;
  --cb-font: Inter, system-ui, sans-serif;
}

.cb {
  container-type: inline-size;
  isolation: isolate;
  background: var(--cb-bg);
  color: var(--cb-ink);
  font-family: var(--cb-font);
  font-size: 15px;
  line-height: 1.5;
  letter-spacing: -0.01em;
  text-align: left;
}

.cb,
.cb *,
.cb *::before,
.cb *::after {
  box-sizing: border-box;
}

.cb :where(h1, h2, h3, h4, h5, h6, p, ul, ol, li, figure, blockquote, dl, dt, dd, form, fieldset, legend, label) {
  margin: 0;
  padding: 0;
  border: 0;
  font: inherit;
  color: inherit;
  letter-spacing: inherit;
  text-transform: none;
  text-align: inherit;
}

.cb :where(a) {
  color: inherit;
  font: inherit;
  text-decoration: none;
  text-transform: none;
}

.cb :where(button, input, select, textarea) {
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

.cb__inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: clamp(80px, 12cqi, 160px) clamp(20px, 5cqi, 56px);
}

.cb__statement {
  max-width: 16ch;
  font-size: clamp(36px, 7cqi, 96px);
  font-weight: 600;
  line-height: 0.98;
  letter-spacing: -0.045em;
}

.cb__read {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.cb__word {
  display: inline-block;
  white-space: pre;
}

.cb__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px 24px;
  margin-top: 40px;
}

.cb__btn {
  display: inline-flex;
  align-items: center;
  min-height: 52px;
  padding: 0 28px;
  border-radius: 999px;
  background: var(--cb-accent);
  color: var(--cb-bg);
  font-weight: 500;
  transition: scale 200ms cubic-bezier(0.22, 1, 0.36, 1);
}

.cb__btn:active {
  scale: 0.97;
}

.cb__link {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  color: var(--cb-muted);
  text-decoration: underline;
  text-underline-offset: 4px;
}

.cb__btn:focus-visible,
.cb__link:focus-visible {
  outline: 2px solid var(--cb-accent);
  outline-offset: 4px;
}

@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .cb__word {
      animation: cb-rise linear both;
      animation-timeline: view();
      animation-range: entry 10% entry 100%;
    }

    .cb__actions {
      animation: cb-rise linear both;
      animation-timeline: view();
      animation-range: entry 20% entry 100%;
    }
  }
}

@keyframes cb-rise {
  from {
    opacity: 0;
    translate: 0 0.5em;
  }
}
```

## Rules

- **No scroll-jacking.** A section never changes how the page scrolls: no wheel listeners, no
  smooth-scroll library, no `scroll-snap` on the page.
- **Motion budget:** one entrance per block, finished within the first 15–30% of the section's travel
  into view. Content you have to wait for is content people skip.
- **Ambient motion** (a looping video, a drifting field) pauses off screen and stops under reduced
  motion. 42% of the shelf's sections move at all; the rest are calm by design.
- **Interactive motion** (hover, press) follows the component rules: 200 ms colour changes, a press
  scale of 0.97, `:focus-visible` rings.
