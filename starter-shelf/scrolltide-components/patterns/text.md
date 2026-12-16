# Text that moves

Splitting a headline into letters or words is the oldest trick in motion design and the easiest
way to make a page unreadable to a screen reader: each letter becomes its own "word", spelled out
one at a time. Keep one readable copy of the text, hide the pieces, and never break a word across lines.

```tsx
// src/components/RiseText.tsx
import { useEffect, useRef, type CSSProperties } from 'react';
import './rise-text.css';

export interface RiseTextProps {
  text: string;
  as?: 'h1' | 'h2' | 'h3' | 'p' | 'span';
  className?: string;
  /** Milliseconds between letters. The whole line still finishes within about a second. */
  stagger?: number;
}

/** Splits into graphemes, so emoji and accented letters stay whole. */
const graphemes = (s: string) =>
  typeof Intl !== 'undefined' && 'Segmenter' in Intl
    ? [...new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(s)].map((g) => g.segment)
    : Array.from(s);

export function RiseText({ text, as: Tag = 'h2', className, stagger = 22 }: RiseTextProps) {
  const root = useRef<HTMLElement | null>(null);
  const letters = graphemes(text.replace(/\s+/g, '')).length;
  const step = Math.min(stagger, 900 / Math.max(1, letters));

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          el.classList.add('rt--in');
          io.disconnect();
        }
      },
      { rootMargin: '0px 0px -10% 0px' },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  let i = 0;
  return (
    <Tag
      ref={(el: HTMLElement | null) => {
        root.current = el;
      }}
      className={['rt', className ?? ''].join(' ').trim()} style={{ '--rt-step': `${step}ms` } as CSSProperties}>
      <span className="rt__read">{text}</span>
      <span aria-hidden="true">
        {text.split(/(\s+)/).map((word, w) =>
          /^\s+$/.test(word) ? (
            ' '
          ) : (
            <span key={w} className="rt__word">
              {graphemes(word).map((g) => (
                <span key={i} className="rt__char" style={{ '--i': i++ } as CSSProperties}>
                  {g}
                </span>
              ))}
            </span>
          ),
        )}
      </span>
    </Tag>
  );
}
```

```css
/* src/components/rise-text.css */
.rt {
  --rt-ease: cubic-bezier(0.22, 1, 0.36, 1);
}

/* The readable copy: present for screen readers and translation, invisible on screen. */
.rt__read {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

/* Words never break in the middle. */
.rt__word {
  display: inline-block;
  white-space: nowrap;
}

.rt__char {
  display: inline-block;
  opacity: 0;
  translate: 0 0.55em;
  transition:
    opacity 600ms var(--rt-ease),
    translate 700ms var(--rt-ease);
  transition-delay: calc(var(--i) * var(--rt-step, 22ms));
}

.rt--in .rt__char {
  opacity: 1;
  translate: 0 0;
}

@media (prefers-reduced-motion: reduce) {
  .rt__char {
    opacity: 1;
    translate: none;
    transition: none;
  }
}
```

## Rules

- **One readable copy.** The visually hidden span holds the real sentence; the split letters are
  `aria-hidden`. Search engines, translators and screen readers all see a normal headline.
- **Wrap words, not letters.** Each word is `inline-block` and `nowrap`, so lines break between words.
- **Cap the total.** Long lines shrink the stagger so the last letter lands within about a second.
- **Graphemes, not characters.** `Array.from` splits 👩‍🎨 into four pieces; `Intl.Segmenter` doesn't.
- **Animate `translate` and `opacity` only,** never `top` or `margin`, so the line never reflows.
- **Without JavaScript the text must still show.** If the reveal class never arrives, consider
  starting visible and hiding only after hydration (`.js .rt__char { opacity: 0 }`).
