# States and motion

An application screen spends a surprising share of its life not showing data: loading it, finding
none, failing to fetch it, showing sample figures in a demo. Each of those is a designed state.
Motion in an app is small and fast, with two exceptions that earn their time: numbers counting
up the first time you see them, and a chart drawing in.

```tsx
// src/ui/states.tsx
import type { ReactNode } from 'react';
import './states.css';

/** A placeholder shaped like what's coming: lines for text, a block for a chart. */
export function Skeleton({ lines = 3, block }: { lines?: number; block?: number }) {
  return (
    <div className="ux-skel" aria-hidden="true">
      {block ? <span className="ux-skel__bar" style={{ height: block }} /> : null}
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="ux-skel__bar" style={{ width: `${92 - i * 17}%` }} />
      ))}
    </div>
  );
}

/** Nothing to show yet: say why, and the one thing to do about it. */
export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="ux-empty" role="status">
      <p className="ux-empty__title">{title}</p>
      <p className="ux-empty__body">{body}</p>
      {action}
    </div>
  );
}

/** Something failed: what, and a way to try again. */
export function ErrorState({ what, onRetry }: { what: string; onRetry?: () => void }) {
  return (
    <div className="ux-empty" role="alert">
      <p className="ux-empty__title">{what} didn{'’'}t load</p>
      <p className="ux-empty__body">Check your connection and try again. Nothing was lost.</p>
      {onRetry && (
        <button type="button" className="ux-button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

/** Says plainly when figures are illustrative, so a screenshot is never mistaken for live data. */
export function SampleBadge() {
  return <span className="ux-chip ux-sample">Sample data</span>;
}
```

```ts
// src/ui/useCountUp.ts
import { useEffect, useRef } from 'react';

/**
 * Counts a number up the first time it's on screen, writing straight to the element (no re-render
 * per frame). The element renders the real value first, so without JavaScript, under reduced motion
 * or to a screen reader, it's always the real number.
 */
export function useCountUp<T extends HTMLElement>(value: number, format: (v: number) => string, ms = 1300) {
  const ref = useRef<T>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.textContent = format(value);
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let raf = 0;
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      io.disconnect();
      const start = performance.now();
      const tick = (now: number) => {
        const t = Math.min(1, Math.max(0, (now - start) / ms));
        const eased = 1 - (1 - t) ** 4;
        el.textContent = format(t < 1 ? value * eased : value);
        if (t < 1) raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    });
    io.observe(el);
    return () => {
      io.disconnect();
      cancelAnimationFrame(raf);
      el.textContent = format(value);
    };
  }, [value, format, ms]);
  return ref;
}
```

```css
/* src/ui/states.css */
.ux-skel {
  display: grid;
  gap: 8px;
}

.ux-skel__bar {
  display: block;
  height: 10px;
  border-radius: 6px;
  background: linear-gradient(90deg, var(--ux-raise) 0%, var(--ux-surface-2) 50%, var(--ux-raise) 100%);
  background-size: 200% 100%;
  animation: ux-shimmer 1.4s linear infinite;
}

@keyframes ux-shimmer {
  to {
    background-position: -200% 0;
  }
}

.ux-empty {
  display: grid;
  justify-items: center;
  gap: 6px;
  padding: 32px 16px;
  text-align: center;
}

.ux-empty__title {
  font-weight: 600;
  color: var(--ux-ink);
}

.ux-empty__body {
  max-width: 36ch;
  color: var(--ux-ink-3);
}

/* The action, whichever button or link it is, sits a little apart from the words. */
.ux-empty > :not(p) {
  margin-top: 8px;
}

.ux-sample {
  font-family: var(--ux-font-mono);
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

@media (prefers-reduced-motion: reduce) {
  .ux-skel__bar {
    animation: none;
  }
}
```

## Rules

- **Skeletons shaped like the content**, never a centred spinner: the screen keeps its layout and
  nothing jumps when data arrives.
- **Empty states say why and what next** ("No orders in this range. Widen the dates."), with one action.
- **Errors say what failed and offer a retry**, inline, where the data would have been. Never a
  browser `alert()`, never a blank card.
- **Motion budget:** 50–100 ms for hover and press feedback (the shelf's most common durations),
  ~1.3 s for a count-up or a chart drawing in, once. Nothing animates again when data refreshes.
- **Reduced motion:** numbers appear at their value, charts appear drawn, skeletons stop shimmering.
- **Sample data is labelled** on screen whenever figures could be mistaken for real ones.
