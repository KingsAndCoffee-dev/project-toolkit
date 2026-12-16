# Canvas 2D

Canvas 2D sits between CSS and WebGL: thousands of small things (particles, trails, grids, ink)
without writing a shader. Nine percent of the shelf uses it. The traps are blurry output on retina
screens, garbage-collection stutter from allocating per frame, and fields that keep animating
while nobody can see them.

```ts
// src/lib/canvas2d.ts
/** Sizes a canvas to its CSS box at a capped pixel ratio and returns a context in CSS pixels. */
export function fitCanvas(canvas: HTMLCanvasElement, maxDpr = 2) {
  const dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  canvas.width = Math.max(1, Math.round(width * dpr));
  canvas.height = Math.max(1, Math.round(height * dpr));
  const ctx = canvas.getContext('2d')!;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, width, height };
}

/** Reads a CSS custom property's value from an element, trimmed, or the fallback. */
export const cssVar = (el: Element, name: string, fallback: string) =>
  getComputedStyle(el).getPropertyValue(name).trim() || fallback;
```

## A worked example: a field of dust that parts around the pointer

Every particle lives in typed arrays, so a frame allocates nothing. Each one is held to its home
by a soft spring, drifts on a slow wave and is pushed away by the pointer. It's ambient, so its loop
never sleeps, but the frame loop still stops it off screen and in a hidden tab. Under reduced motion
it draws one still frame and only the pointer moves it.

```tsx
// src/components/DustField.tsx
import { useEffect, useRef } from 'react';
import { cssVar, fitCanvas } from '../lib/canvas2d';
import { watchReducedMotion } from '../lib/loop';
import { useLoop } from '../lib/useLoop';
import './dust-field.css';

export interface DustFieldProps {
  /** Particles per 10,000 square CSS pixels. */
  density?: number;
  className?: string;
}

export function DustField({ density = 11, className }: DustFieldProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const state = useRef({
    ctx: null as CanvasRenderingContext2D | null,
    w: 0,
    h: 0,
    n: 0,
    x: new Float32Array(0),
    y: new Float32Array(0),
    vx: new Float32Array(0),
    vy: new Float32Array(0),
    hx: new Float32Array(0),
    hy: new Float32Array(0),
    size: new Float32Array(0),
    px: -1e4,
    py: -1e4,
    color: '#cfd6df',
    still: false,
  });

  const wake = useLoop(canvas, (dt, time) => {
    const s = state.current;
    if (!s.ctx) return true;
    const reach = 110;
    let fastest = 0;
    for (let i = 0; i < s.n; i++) {
      const sway = s.still ? 0 : 6;
      const tx = s.hx[i] + Math.sin(time * 0.6 + s.hy[i] * 0.02) * sway;
      const ty = s.hy[i] + Math.cos(time * 0.5 + s.hx[i] * 0.02) * sway;
      let ax = (tx - s.x[i]) * 14;
      let ay = (ty - s.y[i]) * 14;
      const dx = s.x[i] - s.px;
      const dy = s.y[i] - s.py;
      const d2 = dx * dx + dy * dy;
      if (d2 < reach * reach && d2 > 0.01) {
        const push = (1 - Math.sqrt(d2) / reach) * 2600;
        const inv = 1 / Math.sqrt(d2);
        ax += dx * inv * push;
        ay += dy * inv * push;
      }
      s.vx[i] = (s.vx[i] + ax * dt) * Math.exp(-6 * dt);
      s.vy[i] = (s.vy[i] + ay * dt) * Math.exp(-6 * dt);
      s.x[i] += s.vx[i] * dt;
      s.y[i] += s.vy[i] * dt;
      fastest = Math.max(fastest, Math.abs(s.vx[i]) + Math.abs(s.vy[i]));
    }
    s.ctx.clearRect(0, 0, s.w, s.h);
    s.ctx.fillStyle = s.color;
    for (let i = 0; i < s.n; i++) s.ctx.fillRect(s.x[i], s.y[i], s.size[i], s.size[i]);
    // Ambient: always running on screen. Reduced motion: only until the pointer's wake settles.
    return !s.still || fastest > 0.5;
  });

  useEffect(() => watchReducedMotion((r) => (state.current.still = r)), []);

  useEffect(() => {
    const el = canvas.current;
    if (!el) return;
    const s = state.current;
    const seed = () => {
      const { ctx, width, height } = fitCanvas(el);
      s.ctx = ctx;
      s.w = width;
      s.h = height;
      s.color = cssVar(el, '--df-dot', '#cfd6df');
      s.n = Math.min(2400, Math.round(((width * height) / 10000) * density));
      for (const key of ['x', 'y', 'vx', 'vy', 'hx', 'hy', 'size'] as const) s[key] = new Float32Array(s.n);
      for (let i = 0; i < s.n; i++) {
        s.hx[i] = s.x[i] = Math.random() * width;
        s.hy[i] = s.y[i] = Math.random() * height;
        s.size[i] = Math.random() < 0.85 ? 1.2 : 2.2;
      }
      wake();
    };
    seed();
    const ro = new ResizeObserver(seed);
    ro.observe(el);
    const move = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      s.px = e.clientX - r.left;
      s.py = e.clientY - r.top;
      wake();
    };
    const leave = () => {
      s.px = s.py = -1e4;
      wake();
    };
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerleave', leave);
    return () => {
      ro.disconnect();
      el.removeEventListener('pointermove', move);
      el.removeEventListener('pointerleave', leave);
    };
  }, [density, wake]);

  return <canvas ref={canvas} className={['df', className ?? ''].join(' ').trim()} aria-hidden="true" />;
}
```

```css
/* src/components/dust-field.css */
.df {
  display: block;
  width: 100%;
  height: 100%;
  min-height: 240px;
  touch-action: pan-y;
}
```

## Rules

- **Typed arrays, allocated on resize, never per frame.** Objects in a hot loop trigger garbage
  collection pauses you can see as a hitch.
- **Batch draws by style.** Set `fillStyle` once, then many `fillRect`s. Changing style per particle
  is the slowest thing a 2D canvas does. Rectangles are cheaper than `arc` for dots this small.
- **Scale with area, cap the count.** A field sized for a laptop must not put 20,000 particles on
  a 4K monitor.
- **Re-seed on resize**, from a `ResizeObserver` on the canvas, not `window.resize`.
- **Decorative canvases are `aria-hidden`.** If the field carries meaning, describe it in text
  next to it.
- **Damp with `exp(-k·dt)`,** not a fixed multiplier per frame, or the motion changes with the
  display's refresh rate.
