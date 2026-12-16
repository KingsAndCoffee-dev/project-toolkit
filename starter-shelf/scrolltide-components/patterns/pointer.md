# Pointer, hover and touch

Three quarters of Scrolltide's components respond to the pointer. The common mistakes: hover
effects that fire on a phone's tap and stick, coordinates measured against the wrong box, a drag
that loses the pointer when it leaves the element, and a flick whose speed is thrown away.

```ts
// src/lib/pointer.ts
/** Where the pointer is inside an element, 0–1 on each axis (beyond 0–1 while captured outside). */
export function localPoint(el: Element, e: { clientX: number; clientY: number }) {
  const r = el.getBoundingClientRect();
  return { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height };
}

/**
 * Pointer speed in px/s from the last ~100 ms of samples, so a flick reads as a flick. Reports 0
 * if the pointer stopped before release: a drag that ended still must not fling.
 */
export class VelocityTracker {
  private samples: { t: number; x: number }[] = [];

  add(x: number, t = performance.now()) {
    this.samples.push({ t, x });
    while (this.samples.length > 2 && t - this.samples[0].t > 100) this.samples.shift();
  }

  reset() {
    this.samples.length = 0;
  }

  get(now = performance.now()): number {
    const s = this.samples;
    if (s.length < 2) return 0;
    const a = s[0];
    const b = s[s.length - 1];
    if (now - b.t > 60) return 0;
    const dt = (b.t - a.t) / 1000;
    return dt > 0 ? (b.x - a.x) / dt : 0;
  }
}
```

## A worked example: a card that tilts toward the pointer

Springs for rotation and glare, the frame loop that sleeps when settled, hover only on devices that
really hover, a press state for touch, and nothing global in its CSS.

```tsx
// src/components/TiltCard.tsx
import { useEffect, useRef, type ReactNode } from 'react';
import { canHover, watchReducedMotion } from '../lib/loop';
import { localPoint } from '../lib/pointer';
import { HOUSE, Spring } from '../lib/spring';
import { useLoop } from '../lib/useLoop';
import './tilt-card.css';

export interface TiltCardProps {
  children: ReactNode;
  /** Largest tilt, in degrees, at the card's edge. */
  maxTilt?: number;
}

export function TiltCard({ children, maxTilt = 10 }: TiltCardProps) {
  const root = useRef<HTMLDivElement>(null);
  const motion = useRef({
    rx: new Spring(0, HOUSE),
    ry: new Spring(0, HOUSE),
    glow: new Spring(0, HOUSE, 0.002),
    gx: 50,
    gy: 50,
    still: false,
  });

  const wake = useLoop(root, (dt) => {
    const m = motion.current;
    const el = root.current;
    if (!el) return false;
    const moving = [m.rx, m.ry, m.glow].map((s) => s.step(dt)).some(Boolean);
    el.style.setProperty('--tc-rx', `${m.rx.value.toFixed(2)}deg`);
    el.style.setProperty('--tc-ry', `${m.ry.value.toFixed(2)}deg`);
    el.style.setProperty('--tc-glow', m.glow.value.toFixed(3));
    el.style.setProperty('--tc-gx', `${m.gx.toFixed(1)}%`);
    el.style.setProperty('--tc-gy', `${m.gy.toFixed(1)}%`);
    return moving;
  });

  useEffect(() => watchReducedMotion((reduced) => (motion.current.still = reduced)), []);

  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const move = (e: PointerEvent) => {
      const m = motion.current;
      if (m.still || e.pointerType !== 'mouse' || !canHover()) return;
      const p = localPoint(el, e);
      m.ry.target = (p.x - 0.5) * 2 * maxTilt;
      m.rx.target = -(p.y - 0.5) * 2 * maxTilt;
      m.gx = p.x * 100;
      m.gy = p.y * 100;
      m.glow.target = 1;
      wake();
    };
    const leave = () => {
      const m = motion.current;
      m.rx.target = m.ry.target = m.glow.target = 0;
      wake();
    };
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerleave', leave);
    return () => {
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerleave', leave);
    };
  }, [maxTilt, wake]);

  return (
    <div ref={root} className="tc">
      <div className="tc__face">
        {children}
        <span className="tc__glare" aria-hidden="true" />
      </div>
    </div>
  );
}
```

```css
/* src/components/tilt-card.css */
.tc {
  --tc-rx: 0deg;
  --tc-ry: 0deg;
  --tc-glow: 0;
  --tc-gx: 50%;
  --tc-gy: 50%;
  display: block;
  perspective: 900px;
}

.tc__face {
  position: relative;
  overflow: hidden;
  padding: 28px;
  border-radius: 28px;
  background: var(--tc-surface, #15171c);
  color: var(--tc-ink, #f3f5f8);
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.06), 0 30px 60px -30px rgb(0 0 0 / 0.6);
  transform: rotateX(var(--tc-rx)) rotateY(var(--tc-ry));
  transition: scale 200ms cubic-bezier(0.22, 1, 0.36, 1);
}

/* Touch screens get a press instead of a tilt. */
.tc:active .tc__face {
  scale: 0.985;
}

.tc__glare {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  opacity: var(--tc-glow);
  background: radial-gradient(420px circle at var(--tc-gx) var(--tc-gy), rgb(255 255 255 / 0.14), transparent 60%);
}

@media (prefers-reduced-motion: reduce) {
  .tc__face {
    transform: none;
    transition: none;
  }
}
```

## Rules

- **Hover is for mice.** Gate hover effects on `canHover()` in script and
  `@media (hover: hover) and (pointer: fine)` in CSS. On a phone the first tap fires `:hover` and
  it sticks until the next tap elsewhere. Only 1% of the shelf guards this today; all new work must.
- **Give touch its own feedback**: a press scale (`:active`), a ripple, a squash. Never nothing.
- **Capture the pointer for drags** (`el.setPointerCapture(e.pointerId)` on `pointerdown`) so the
  drag survives leaving the element, and release it on `pointerup` and `pointercancel`.
- **Set `touch-action`** on anything draggable: `pan-y` for a horizontal drag so the page still
  scrolls vertically, `none` only for a full 2D canvas.
- **Measure against the box that draws.** If a canvas bleeds past its button, take `localPoint`
  from the canvas, not the button.
- **Magnetic pull** (an element leaning toward the pointer) is a spring with its target set to
  `(pointer − centre) × strength`, clamped to a radius, released to 0 on `pointerleave`. Mouse only.
