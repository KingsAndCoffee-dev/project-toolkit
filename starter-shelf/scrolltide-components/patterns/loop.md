# The frame loop

Every moving component needs the same loop, and most hand-rolled ones get the same three things
wrong: they keep running off screen, they hand the first frame a negative `dt`, and they never go to
sleep. This one runs only while its element is on screen and the tab is visible, clamps `dt` both
ways, and sleeps when the tick says nothing is moving until something wakes it.

The `dt` clamp is not theoretical. The first timestamp `requestAnimationFrame` hands over can be
**earlier** than a `performance.now()` taken during setup. A component on our own shelf started its
intro at `t = -0.016` from that and never advanced: every card stayed invisible. 72% of the shelf
clamps `dt`; all new work must.

```ts
// src/lib/loop.ts
/**
 * A frame loop for one component. It runs only while its element is on screen and the tab is
 * visible, hands each tick a clamped dt in seconds, and goes to sleep when tick returns false,
 * until wake() is called by whatever starts motion again (a pointer event, a prop change).
 */
export type Tick = (dt: number, time: number) => boolean | void;

export interface Loop {
  wake(): void;
  stop(): void;
}

export function createLoop(el: Element, tick: Tick, maxDt = 1 / 20): Loop {
  let raf = 0;
  let last = -1;
  let time = 0;
  let onScreen = false;
  let awake = true;
  let stopped = false;

  const frame = (now: number) => {
    raf = 0;
    // Clamp both ways: never negative (see above), never longer than maxDt, so a tab switch
    // or a breakpoint doesn't fling a spring across the screen.
    const dt = last < 0 ? 0 : Math.min(maxDt, Math.max(0, (now - last) / 1000));
    last = now;
    time += dt;
    if (tick(dt, time) === false) {
      awake = false;
      last = -1;
      return;
    }
    schedule();
  };

  const schedule = () => {
    if (raf || stopped || !onScreen || !awake || document.hidden) return;
    raf = requestAnimationFrame(frame);
  };

  const halt = () => {
    cancelAnimationFrame(raf);
    raf = 0;
    last = -1;
  };

  const io = new IntersectionObserver(
    (entries) => {
      onScreen = entries[entries.length - 1].isIntersecting;
      if (onScreen) schedule();
      else halt();
    },
    { rootMargin: '64px' },
  );
  io.observe(el);

  const onVisibility = () => (document.hidden ? halt() : schedule());
  document.addEventListener('visibilitychange', onVisibility);

  return {
    wake() {
      awake = true;
      schedule();
    },
    stop() {
      stopped = true;
      halt();
      io.disconnect();
      document.removeEventListener('visibilitychange', onVisibility);
    },
  };
}

/** Calls back now, and again whenever the visitor's reduced-motion setting changes. */
export function watchReducedMotion(cb: (reduced: boolean) => void): () => void {
  const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  const on = () => cb(mq.matches);
  on();
  mq.addEventListener('change', on);
  return () => mq.removeEventListener('change', on);
}

/** True for a mouse or trackpad. Touch screens report no hover, so hover effects stay off there. */
export const canHover = () => window.matchMedia('(hover: hover) and (pointer: fine)').matches;
```

## In React

```ts
// src/lib/useLoop.ts
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react';
import { createLoop, watchReducedMotion, type Loop, type Tick } from './loop';

/**
 * Runs tick every frame while the element is on screen. Returns wake(): call it from any event
 * that starts motion. The tick always sees the latest props without restarting the loop.
 */
export function useLoop(ref: RefObject<Element | null>, tick: Tick): () => void {
  const latest = useRef(tick);
  useLayoutEffect(() => {
    latest.current = tick;
  });
  const loop = useRef<Loop | null>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const l = createLoop(el, (dt, time) => latest.current(dt, time));
    loop.current = l;
    return () => {
      l.stop();
      loop.current = null;
    };
  }, [ref]);
  return useCallback(() => loop.current?.wake(), []);
}

export function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => watchReducedMotion(setReduced), []);
  return reduced;
}
```

## Rules

- **Write to the DOM, not to state.** Per-frame values go into CSS custom properties or `style`
  on a ref (`el.style.setProperty('--tc-rx', …)`). A `setState` per frame re-renders the tree 60
  times a second.
- **Sleep when settled.** Return `false` from the tick once every spring has stopped. A hover card
  that idles at 60 fps drains a laptop battery for nothing.
- **Ambient motion is allowed to run, but only on screen.** A particle field never sleeps, so it
  relies on the `IntersectionObserver` half of the loop.
- **Reduced motion:** springs jump to their targets, ambient motion stops, and anything the visitor
  drives directly (a drag, a slider) still follows the pointer, without overshoot.
