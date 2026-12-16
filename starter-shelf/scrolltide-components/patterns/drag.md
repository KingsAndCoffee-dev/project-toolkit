# Drag, fling and snap

Carousels, sliders, sheets and reels all share one gesture: the content follows the pointer
exactly while held, keeps the speed of the flick on release, and settles on a stop. Getting it
right means pointer capture, a velocity estimate, rubber-banding past the ends, and a spring that
inherits the release speed. It also means the same result from a keyboard.

## The projection

On release, project where the content would come to rest if it coasted, then snap to the nearest
stop to **that** point, not to where the pointer let go. A gentle release lands on the nearest card;
a hard flick skips several.

```ts
// src/lib/snap.ts
/** Where a release at `position` moving at `velocity` (px/s) would coast to. */
export const project = (position: number, velocity: number, coast = 0.18) => position + velocity * coast;

/** Index of the stop nearest to `value`, given stops spaced `step` apart starting at 0 and going negative. */
export const nearestStop = (value: number, step: number, count: number) =>
  Math.max(0, Math.min(count - 1, Math.round(-value / step)));

/** Past the ends, the content resists: it moves a third as far as the pointer. */
export function rubberBand(value: number, min: number, max: number, give = 0.35) {
  if (value > max) return max + (value - max) * give;
  if (value < min) return min + (value - min) * give;
  return value;
}
```

## A worked example: a snapping rail

```tsx
// src/components/SnapRail.tsx
import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { watchReducedMotion } from '../lib/loop';
import { VelocityTracker } from '../lib/pointer';
import { nearestStop, project, rubberBand } from '../lib/snap';
import { HOUSE, Spring } from '../lib/spring';
import { useLoop } from '../lib/useLoop';
import './snap-rail.css';

export interface Slide {
  title: string;
  body: string;
}

export interface SnapRailProps {
  slides: Slide[];
  /** What the carousel is, for screen readers: "Case studies". */
  label: string;
}

export function SnapRail({ slides, label }: SnapRailProps) {
  const root = useRef<HTMLElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const [index, setIndex] = useState(0);
  const s = useRef({
    x: new Spring(0, HOUSE, 0.05),
    step: 0,
    drag: null as null | { id: number; startX: number; from: number; moved: boolean },
    velocity: new VelocityTracker(),
    still: false,
    index: 0,
  });

  const wake = useLoop(root, (dt) => {
    const st = s.current;
    const moving = st.drag ? true : st.x.step(dt);
    if (track.current) track.current.style.transform = `translate3d(${st.x.value.toFixed(2)}px, 0, 0)`;
    return moving;
  });

  const goTo = (i: number, velocity = 0) => {
    const st = s.current;
    const next = Math.max(0, Math.min(slides.length - 1, i));
    st.index = next;
    setIndex(next);
    st.x.target = -next * st.step;
    st.x.velocity = velocity;
    if (st.still) st.x.jump();
    wake();
  };

  useEffect(() => watchReducedMotion((r) => (s.current.still = r)), []);

  useEffect(() => {
    const el = track.current;
    if (!el) return;
    const measure = () => {
      const first = el.children[0] as HTMLElement | undefined;
      const gap = parseFloat(getComputedStyle(el).columnGap) || 0;
      s.current.step = first ? first.getBoundingClientRect().width + gap : 0;
      s.current.x.jump(-s.current.index * s.current.step);
      wake();
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [wake]);

  useEffect(() => {
    const el = track.current;
    if (!el) return;
    const st = s.current;
    const down = (e: PointerEvent) => {
      if (e.button !== 0) return;
      el.setPointerCapture(e.pointerId);
      st.drag = { id: e.pointerId, startX: e.clientX, from: st.x.value, moved: false };
      st.velocity.reset();
      st.velocity.add(e.clientX);
      wake();
    };
    const move = (e: PointerEvent) => {
      const d = st.drag;
      if (!d || d.id !== e.pointerId) return;
      const dx = e.clientX - d.startX;
      if (Math.abs(dx) > 6) d.moved = true;
      const min = -(slides.length - 1) * st.step;
      st.x.value = rubberBand(d.from + dx, min, 0);
      st.x.velocity = 0;
      st.velocity.add(e.clientX);
    };
    const up = (e: PointerEvent) => {
      const d = st.drag;
      if (!d || d.id !== e.pointerId) return;
      st.drag = null;
      if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
      const v = st.velocity.get();
      goTo(nearestStop(project(st.x.value, v), st.step, slides.length), v);
      if (d.moved) {
        // A drag that ends over a link must not also click it.
        const swallow = (c: Event) => {
          c.stopPropagation();
          c.preventDefault();
        };
        el.addEventListener('click', swallow, { capture: true, once: true });
        setTimeout(() => el.removeEventListener('click', swallow, { capture: true }), 0);
      }
    };
    el.addEventListener('pointerdown', down);
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
    return () => {
      el.removeEventListener('pointerdown', down);
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerup', up);
      el.removeEventListener('pointercancel', up);
    };
    // goTo reads only refs and setState, so it's safe to leave out.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slides.length, wake]);

  const onKey = (e: KeyboardEvent) => {
    const keys: Record<string, number | undefined> = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: slides.length - 1 };
    const to = keys[e.key];
    if (to === undefined) return;
    e.preventDefault();
    goTo(to);
  };

  return (
    <section ref={root} className="sr" aria-roledescription="carousel" aria-label={label}>
      <div className="sr__viewport" tabIndex={0} onKeyDown={onKey} aria-label={`${label}: use the arrow keys`}>
        <div ref={track} className="sr__track">
          {slides.map((slide, i) => (
            <article
              key={slide.title}
              className="sr__slide"
              role="group"
              aria-roledescription="slide"
              aria-label={`${i + 1} of ${slides.length}`}
              data-current={i === index || undefined}
            >
              <h3 className="sr__title">{slide.title}</h3>
              <p className="sr__body">{slide.body}</p>
            </article>
          ))}
        </div>
      </div>
      <div className="sr__controls">
        <button type="button" className="sr__btn" onClick={() => goTo(index - 1)} disabled={index === 0} aria-label="Previous slide">
          ←
        </button>
        <span className="sr__count" aria-live="polite">
          {index + 1} / {slides.length}
        </span>
        <button type="button" className="sr__btn" onClick={() => goTo(index + 1)} disabled={index === slides.length - 1} aria-label="Next slide">
          →
        </button>
      </div>
    </section>
  );
}
```

```css
/* src/components/snap-rail.css */
.sr {
  display: grid;
  gap: 18px;
  color: var(--sr-ink, #f3f5f8);
}

.sr__viewport {
  overflow: hidden;
  border-radius: 28px;
  outline: none;
}

.sr__viewport:focus-visible {
  box-shadow: 0 0 0 2px var(--sr-ring, #46b7ff);
}

.sr__track {
  display: flex;
  gap: 14px;
  touch-action: pan-y;
  cursor: grab;
  user-select: none;
  will-change: transform;
}

.sr__track:active {
  cursor: grabbing;
}

.sr__slide {
  flex: 0 0 min(78%, 360px);
  min-height: 200px;
  padding: 24px;
  border-radius: 28px;
  background: var(--sr-surface, #15171c);
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.06);
  opacity: 0.55;
  transition: opacity 300ms cubic-bezier(0.22, 1, 0.36, 1);
}

.sr__slide[data-current] {
  opacity: 1;
}

.sr__title {
  margin: 0 0 8px;
  font-size: 19px;
  letter-spacing: -0.02em;
}

.sr__body {
  margin: 0;
  font-size: 14px;
  line-height: 1.5;
  color: var(--sr-muted, #9aa2ad);
}

.sr__controls {
  display: flex;
  align-items: center;
  gap: 14px;
  font: 13px/1 var(--sr-mono, ui-monospace, monospace);
  letter-spacing: 0.08em;
  font-variant-numeric: tabular-nums;
}

.sr__btn {
  width: 44px;
  height: 44px;
  border: 1px solid rgb(255 255 255 / 0.14);
  border-radius: 999px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.sr__btn:disabled {
  opacity: 0.35;
  cursor: default;
}

.sr__btn:focus-visible {
  outline: 2px solid var(--sr-ring, #46b7ff);
  outline-offset: 3px;
}
```

## Rules

- **Follow the pointer one to one while held.** Write the position directly; no spring during the
  drag, or it feels like dragging through syrup.
- **Inherit the release velocity** into the settle spring, so the motion continues the gesture.
- **Rubber-band, don't stop dead,** past the first and last stops.
- **A drag that ends over a link must not click it.** Swallow that one click when the pointer moved
  more than a few pixels.
- **Same result from the keyboard:** arrow keys, Home and End on a focusable viewport, plus real
  previous and next buttons, and a live region announcing "2 / 5".
- **`touch-action: pan-y`** on a horizontal drag, so vertical scrolling still works on phones.
