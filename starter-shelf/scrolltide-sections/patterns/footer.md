# A worked footer

Footers are 20 of the shelf's 31 sections, and the section people ask for most. This one carries
the usual anatomy (a sign-up, link columns, a wordmark, a legal row) and follows the drop-in
contract (`scoping.md`) line by line. The brand is a placeholder.

```ts
// src/sections/SiteFooter/content.ts
/** Every word and link in the footer. "Quillmere" is a placeholder brand: replace it before shipping. */
export const footer = {
  brand: 'Quillmere',
  newsletter: {
    title: 'Field notes, monthly',
    body: 'One email a month: what we shipped, what broke, and what we learned fixing it.',
    button: 'Subscribe',
  },
  columns: [
    { title: 'Studio', links: [['Work', '#work'], ['Process', '#process'], ['Journal', '#journal']] },
    { title: 'Services', links: [['Product design', '#design'], ['Front-end', '#front-end'], ['Audits', '#audits']] },
    { title: 'Contact', links: [['hello@quillmere.example', 'mailto:hello@quillmere.example'], ['Book a call', '#call']] },
  ] as { title: string; links: [string, string][] }[],
  legal: {
    copyright: '© 2026 Quillmere Studio',
    links: [['Privacy', '#privacy'], ['Terms', '#terms']] as [string, string][],
    top: 'Back to top',
  },
};
```

```tsx
// src/sections/SiteFooter/SiteFooter.tsx
'use client';

import { NewsletterForm } from '../lib/NewsletterForm';
import { footer } from './content';
import './site-footer.css';

export interface SiteFooterProps {
  /** Connects the sign-up. Without it (or `subscribeAction`), the form says it isn't connected. */
  onSubscribe?: (email: string) => Promise<void>;
  subscribeAction?: string;
  /** Where "Back to top" goes: an id on the host page, or "#" for the page top. */
  topHref?: string;
}

export function SiteFooter({ onSubscribe, subscribeAction, topHref = '#' }: SiteFooterProps) {
  return (
    <footer className="sf">
      <div className="sf__inner">
        <div className="sf__top">
          <div className="sf__signup sf__reveal">
            <h2 className="sf__eyebrow">{footer.newsletter.title}</h2>
            <p className="sf__lede">{footer.newsletter.body}</p>
            <NewsletterForm prefix="sf" onSubscribe={onSubscribe} action={subscribeAction} button={footer.newsletter.button} />
          </div>
          <nav className="sf__cols" aria-label="Footer">
            {footer.columns.map((col) => (
              <div key={col.title} className="sf__col sf__reveal">
                <h2 className="sf__col-title">{col.title}</h2>
                <ul className="sf__list">
                  {col.links.map(([label, href]) => (
                    <li key={label}>
                      <a className="sf__link" href={href}>
                        {label}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </div>

        <p className="sf__mark sf__reveal" aria-hidden="true">
          {footer.brand}
        </p>

        <div className="sf__legal">
          <p className="sf__copy">{footer.legal.copyright}</p>
          <ul className="sf__legal-links">
            {footer.legal.links.map(([label, href]) => (
              <li key={label}>
                <a className="sf__link" href={href}>
                  {label}
                </a>
              </li>
            ))}
          </ul>
          <a className="sf__link sf__to-top" href={topHref}>
            {footer.legal.top}{' '}
            <span aria-hidden="true">{'↑'}</span>
          </a>
        </div>
      </div>
    </footer>
  );
}
```

```css
/* src/sections/SiteFooter/site-footer.css */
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

.sf__inner {
  max-width: 1280px;
  margin: 0 auto;
  padding: 72px clamp(20px, 5cqi, 64px) 28px;
}

.sf__top {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.4fr);
  gap: 48px;
  padding-bottom: 56px;
  border-bottom: 1px solid var(--sf-line);
}

.sf__eyebrow,
.sf__col-title {
  font: 500 13px/1 var(--sf-font-mono);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--sf-muted);
}

.sf__eyebrow {
  margin-bottom: 14px;
  color: var(--sf-accent);
}

.sf__lede {
  max-width: 34ch;
  margin-bottom: 22px;
  font-size: 17px;
  line-height: 1.45;
}

.sf__cols {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}

.sf__col-title {
  margin-bottom: 16px;
}

.sf__list {
  display: grid;
  gap: 2px;
}

.sf__link {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  overflow-wrap: anywhere; /* a long email address must wrap, not widen the page */
  color: var(--sf-ink);
  transition: color 200ms cubic-bezier(0.22, 1, 0.36, 1);
}

.sf__link:hover {
  color: var(--sf-accent);
}

.sf__link:focus-visible,
.sf__submit:focus-visible,
.sf__input:focus-visible {
  outline: 2px solid var(--sf-accent);
  outline-offset: 3px;
  border-radius: 4px;
}

/* The wordmark: sized in container units, so it spans the footer at any width. */
.sf__mark {
  margin: 40px 0 8px;
  font-weight: 600;
  font-size: 19.5cqi;
  line-height: 0.8;
  letter-spacing: -0.055em;
  white-space: nowrap;
  color: rgb(255 255 255 / 0.07);
  user-select: none;
}

.sf__legal {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 24px;
  padding-top: 20px;
  border-top: 1px solid var(--sf-line);
  font-size: 13px;
  color: var(--sf-muted);
}

.sf__legal-links {
  display: flex;
  gap: 20px;
}

/* The link is a flex box, and a flex box drops whitespace-only text between its children:
   the gap is what keeps "Back to top" and its arrow apart. */
.sf__to-top {
  margin-left: auto;
  gap: 0.35em;
}

/* The form (src/sections/lib/NewsletterForm.tsx renders these classes) */
.sf__label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.sf__field {
  display: flex;
  gap: 8px;
  max-width: 440px;
  padding: 6px;
  border: 1px solid var(--sf-line);
  border-radius: 999px;
  background: var(--sf-surface);
}

.sf__input {
  flex: 1;
  min-width: 0;
  padding: 0 14px;
  border: 0;
  background: transparent;
  outline: none;
}

.sf__input::placeholder {
  color: var(--sf-muted);
}

.sf__submit {
  min-height: 44px;
  padding: 0 20px;
  border: 0;
  border-radius: 999px;
  background: var(--sf-ink);
  color: var(--sf-bg);
  font-weight: 500;
  cursor: pointer;
}

.sf__submit:disabled {
  opacity: 0.6;
  cursor: progress;
}

.sf__trap {
  position: absolute;
  left: -9999px;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.sf__status {
  min-height: 1.5em;
  margin-top: 10px;
  font-size: 13px;
  color: var(--sf-muted);
}

.sf__status[data-state='error'] {
  color: #ff8a7a;
}

/* Entrance: each block rises as it scrolls in. Its range is the element's own entry into the
   viewport, which always completes, even for the last thing on the page. A range that needs the
   element to scroll on and out (cover) never finishes on a footer, because a footer never leaves. */
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .sf__reveal {
      animation: sf-rise linear both;
      animation-timeline: view();
      animation-range: entry 0% entry 85%;
    }
  }
}

@keyframes sf-rise {
  from {
    opacity: 0;
    translate: 0 28px;
  }
}

@container (max-width: 900px) {
  .sf__top {
    grid-template-columns: minmax(0, 1fr);
    gap: 40px;
  }
}

@container (max-width: 460px) {
  .sf__cols {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  /* The contact column carries an email address: give it the full width. */
  .sf__col:last-child {
    grid-column: 1 / -1;
  }

  .sf__to-top {
    margin-left: 0;
  }
}
```

## Notes

- **The wordmark is decoration** (`aria-hidden`): the brand is already named in the copyright line.
  It's a quiet solid fill, not an outline: `-webkit-text-stroke` on a variable font like Inter traces
  the overlapping contours inside each glyph and draws seams through letters like Q and m.
  Its size, `19.5cqi`, fits a nine-letter word in this font; tune it per word (fewer letters, larger
  number) so the word spans the container with a little air.
- **Without scroll-driven animation support**, the `@supports` block is skipped and everything shows
  at once. Progressive enhancement, no JavaScript, nothing ever stuck invisible.
- **The sign-up isn't connected** until the host passes `onSubscribe` or `subscribeAction`. Say so in
  the hand-over.
