# The runtime

Every Scrolltide shader ships the same way: one React component, no dependency beyond React, that
fills its parent with a looping WebGL2 picture. All 177 on the shelf take the same four props
(`className`, `style`, `speed`, `maxDpr`), keep their look in constants rather than props, pause
off screen, and hold a still frame for visitors who ask for reduced motion.

This runtime does the part every shader shares. The shader-specific part is one fragment-shader
string (`glsl.md`, `recipes.md`).

```ts
// src/shaders/runtime.ts
export interface ShaderOptions {
  /** The whole fragment shader, starting with #version 300 es. */
  fragment: string;
  /** Seconds per loop at speed 1. The shelf uses 10 for most, 12 or 8 for some. */
  period: number;
  /** Picks a different arrangement of the same pattern. */
  seed?: number;
  /** Multiplier on the loop speed. */
  speed?: number;
  /** Caps the render resolution: 2 matches a retina display, 1 halves the work. */
  maxDpr?: number;
  /** The loop position (0–1) shown under reduced motion. */
  still?: number;
}

export interface ShaderHandle {
  setSpeed(speed: number): void;
  /** Pin the picture to one loop position (0–1), or pass null to play. For captures and scrubbing. */
  setProgress(progress: number | null): void;
  stop(): void;
}

const VERTEX = `#version 300 es
void main() {
  vec2 p = vec2(float((gl_VertexID & 1) << 2), float((gl_VertexID & 2) << 1)) - 1.0;
  gl_Position = vec4(p, 0.0, 1.0);
}`;

function build(gl: WebGL2RenderingContext, fragment: string) {
  const shader = (type: number, src: string) => {
    const s = gl.createShader(type)!;
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) {
      const lines = src.split('\n').map((l, i) => `${String(i + 1).padStart(4)}| ${l}`).join('\n');
      throw new Error(`${gl.getShaderInfoLog(s)}\n${lines}`);
    }
    return s;
  };
  const program = gl.createProgram()!;
  gl.attachShader(program, shader(gl.VERTEX_SHADER, VERTEX));
  gl.attachShader(program, shader(gl.FRAGMENT_SHADER, fragment));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS) && !gl.isContextLost()) {
    throw new Error(gl.getProgramInfoLog(program) ?? 'shader program failed to link');
  }
  const at = (name: string) => gl.getUniformLocation(program, name);
  return {
    program,
    resolution: at('u_resolution'),
    time: at('u_time'),
    progress: at('u_progress'),
    period: at('u_period'),
    seed: at('u_seed'),
  };
}

/** Starts a shader on a canvas. Returns null when WebGL2 isn't available: show a CSS fallback. */
export function mountShader(canvas: HTMLCanvasElement, options: ShaderOptions): ShaderHandle | null {
  const gl = canvas.getContext('webgl2', {
    alpha: false,
    antialias: false,
    depth: false,
    stencil: false,
    powerPreference: 'low-power',
  });
  if (!gl) return null;

  const { fragment, period, seed = 1, maxDpr = 2, still = 0.18 } = options;
  let speed = options.speed ?? 1;
  let pinned: number | null = null;
  // Compiled the first time the canvas is on screen, not at mount. Compiling a noise shader can take
  // a second or more on Windows (it's translated to Direct3D), so a page of six shaders that compiled
  // them all at load would stall for seconds on shaders nobody has scrolled to yet.
  let prog: ReturnType<typeof build> | null = null;
  let elapsed = 0;
  let last = -1;
  let raf = 0;
  let onScreen = false;
  let stopped = false;
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');

  const resize = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
    const w = Math.max(1, Math.round(canvas.clientWidth * dpr));
    const h = Math.max(1, Math.round(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
  };

  const draw = (progress: number) => {
    if (!prog || gl.isContextLost()) return;
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.useProgram(prog.program);
    gl.uniform2f(prog.resolution, canvas.width, canvas.height);
    gl.uniform1f(prog.time, progress * period);
    gl.uniform1f(prog.progress, progress);
    gl.uniform1f(prog.period, period);
    gl.uniform1i(prog.seed, seed);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };

  const animating = () => !stopped && onScreen && !document.hidden && pinned === null && !reduced.matches;

  const frame = (now: number) => {
    raf = 0;
    const dt = last < 0 ? 0 : Math.min(0.1, Math.max(0, (now - last) / 1000));
    last = now;
    elapsed = (elapsed + dt * speed) % period;
    draw(elapsed / period);
    if (animating()) raf = requestAnimationFrame(frame);
  };

  // Decide what to show right now: a playing loop, a pinned frame, or the still.
  const refresh = () => {
    cancelAnimationFrame(raf);
    raf = 0;
    last = -1;
    if (stopped) return;
    if (!prog && onScreen && !gl.isContextLost()) prog = build(gl, fragment);
    resize();
    if (pinned !== null) draw(pinned);
    else if (reduced.matches) draw(still);
    else if (animating()) raf = requestAnimationFrame(frame);
    else draw(elapsed / period); // paused: keep the last picture correct after a resize
  };

  const io = new IntersectionObserver((entries) => {
    onScreen = entries[entries.length - 1].isIntersecting;
    refresh();
  });
  io.observe(canvas);
  const ro = new ResizeObserver(refresh);
  ro.observe(canvas);
  document.addEventListener('visibilitychange', refresh);
  reduced.addEventListener('change', refresh);

  const lost = (e: Event) => {
    e.preventDefault(); // without this the browser never offers the context back
    prog = null;
    cancelAnimationFrame(raf);
    raf = 0;
  };
  const restored = () => {
    prog = null; // rebuilt by refresh(), now or when it's next on screen
    refresh();
  };
  canvas.addEventListener('webglcontextlost', lost);
  canvas.addEventListener('webglcontextrestored', restored);

  refresh();

  return {
    setSpeed(s) {
      speed = s;
    },
    setProgress(p) {
      pinned = p === null ? null : ((p % 1) + 1) % 1;
      refresh();
    },
    stop() {
      stopped = true;
      cancelAnimationFrame(raf);
      io.disconnect();
      ro.disconnect();
      document.removeEventListener('visibilitychange', refresh);
      reduced.removeEventListener('change', refresh);
      canvas.removeEventListener('webglcontextlost', lost);
      canvas.removeEventListener('webglcontextrestored', restored);
    },
  };
}
```

## The React component

```tsx
// src/shaders/Shader.tsx
'use client';

import { useEffect, useRef, type CSSProperties } from 'react';
import { mountShader, type ShaderHandle } from './runtime';

export interface ShaderProps {
  fragment: string;
  period?: number;
  seed?: number;
  /** Multiplier on the loop speed. 1 is the speed it was designed at. */
  speed?: number;
  /** Caps the render resolution. 2 matches a retina display; 1 halves the work. */
  maxDpr?: number;
  /** Pin the picture to one loop position (0–1) instead of playing. */
  progress?: number;
  /** Shown if WebGL2 isn't available: any CSS background. */
  fallback?: string;
  /** Describe the picture if it carries meaning; leave empty for decoration. */
  label?: string;
  className?: string;
  style?: CSSProperties;
}

export function Shader({ fragment, period = 10, seed = 1, speed = 1, maxDpr = 2, progress, fallback, label, className, style }: ShaderProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const handle = useRef<ShaderHandle | null>(null);

  useEffect(() => {
    const el = canvas.current;
    if (!el) return;
    const h = mountShader(el, { fragment, period, seed, maxDpr });
    handle.current = h;
    return () => {
      h?.stop();
      handle.current = null;
    };
  }, [fragment, period, seed, maxDpr]);

  useEffect(() => handle.current?.setSpeed(speed), [speed]);
  useEffect(() => handle.current?.setProgress(progress ?? null), [progress]);

  return (
    <canvas
      ref={canvas}
      className={className}
      data-period={period / speed}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      style={{ display: 'block', width: '100%', height: '100%', background: fallback, ...style }}
    />
  );
}
```

## Delivering one file

The shelf ships each shader as a single file, so it drops into any project with nothing to
install. When you hand over a shader: paste `runtime.ts` and `Shader.tsx` into one file, put the
fragment string at the top, and export a named component with the house props:

```tsx
export default function HarbourMist({ className, style, speed = 1, maxDpr = 2 }: HarbourMistProps) {
  return <Shader fragment={FRAGMENT} period={10} speed={speed} maxDpr={maxDpr} className={className} style={style} />;
}
```

The parent decides the size: `<HarbourMist className="absolute inset-0 -z-10" />` fills a
positioned hero. A canvas with no height draws nothing.

## Rules

- **Time comes from `u_progress`, never wall-clock seconds.** Everything that moves must return to
  where it started at progress 1, or the loop jumps (`loops.md`).
- **Opaque canvas** (`alpha: false`) for backgrounds: cheaper to composite, no dark fringes.
- **Pixel ratio capped at 2** by default. On a 3× phone that's 56% fewer pixels for no visible loss.
- **Off screen, hidden tab, reduced motion: no frames.** Under reduced motion it draws one frame at
  `still` and stops. All 177 shelf shaders do this.
- **Context loss rebuilds the program.** Phones drop WebGL contexts when a tab is backgrounded.
- **Compile on first sight.** A shader compiles when its canvas first comes on screen, so a page of
  many shaders doesn't stall at load compiling ones below the fold.
- **`data-period`** on the canvas tells `scripts/shadercheck.mjs` how long a loop is.
