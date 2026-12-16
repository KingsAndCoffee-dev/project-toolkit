# WebGL2 inside a component

43% of Scrolltide's components draw with raw WebGL2: no three.js, no library, one fragment shader
over a full-screen triangle. That keeps a component to one small file with no dependency, and the
shader can do things CSS can't: liquid edges, refraction, light that follows the pointer.

Use three.js only for real geometry (models, 3D text, a mesh that folds). Two percent of the shelf
needs it.

## The helper

It compiles against a full-screen triangle made from `gl_VertexID` (no buffers to set up or lose),
caps the pixel ratio, and **rebuilds everything after a context loss**. Browsers drop WebGL contexts
on GPU resets, driver updates and backgrounded phone tabs, and they cap how many a page may hold
(often 16). Only a third of the shelf handles the loss today; the rest go blank until reload.

```ts
// src/lib/gl.ts
export interface Program {
  use(): void;
  uniform(name: string): WebGLUniformLocation | null;
}

export interface GLTools {
  gl: WebGL2RenderingContext;
  /** Compiles a fragment shader against the full-screen triangle. Throws with numbered lines on error. */
  program(fragment: string): Program;
  /** Draws the full-screen triangle with the current program. */
  draw(): void;
}

export interface Scene {
  render(time: number, width: number, height: number): void;
}

export interface GLMount {
  render(time: number): void;
  resize(): void;
  stop(): void;
}

const VERTEX = `#version 300 es
void main() {
  // One triangle that covers the viewport, built from the vertex index alone.
  vec2 p = vec2(float((gl_VertexID & 1) << 2), float((gl_VertexID & 2) << 1)) - 1.0;
  gl_Position = vec4(p, 0.0, 1.0);
}`;

function numbered(src: string, log: string) {
  return `${log}\n${src.split('\n').map((line, i) => `${String(i + 1).padStart(3)}| ${line}`).join('\n')}`;
}

function compile(gl: WebGL2RenderingContext, fragment: string): Program {
  const make = (type: number, src: string) => {
    const s = gl.createShader(type)!;
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) {
      throw new Error(numbered(src, gl.getShaderInfoLog(s) ?? 'shader failed to compile'));
    }
    return s;
  };
  const p = gl.createProgram()!;
  gl.attachShader(p, make(gl.VERTEX_SHADER, VERTEX));
  gl.attachShader(p, make(gl.FRAGMENT_SHADER, fragment));
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) {
    throw new Error(gl.getProgramInfoLog(p) ?? 'program failed to link');
  }
  const cache = new Map<string, WebGLUniformLocation | null>();
  return {
    use: () => gl.useProgram(p),
    uniform: (name) => {
      if (!cache.has(name)) cache.set(name, gl.getUniformLocation(p, name));
      return cache.get(name) ?? null;
    },
  };
}

/**
 * Mounts a scene on a canvas. build() runs now and again after every context restore, so it must
 * create everything the scene needs (programs, textures) from scratch. Returns null without WebGL2:
 * the component should then show its CSS fallback.
 */
export function mountGL(
  canvas: HTMLCanvasElement,
  build: (tools: GLTools) => Scene,
  { maxDpr = 2, onRestore }: { maxDpr?: number; onRestore?: () => void } = {},
): GLMount | null {
  const gl = canvas.getContext('webgl2', { antialias: false, premultipliedAlpha: true, powerPreference: 'low-power' });
  if (!gl) return null;
  const tools: GLTools = { gl, program: (fs) => compile(gl, fs), draw: () => gl.drawArrays(gl.TRIANGLES, 0, 3) };
  let scene: Scene | null = build(tools);

  const resize = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
    const w = Math.max(1, Math.round(canvas.clientWidth * dpr));
    const h = Math.max(1, Math.round(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    gl.viewport(0, 0, w, h);
  };
  const lost = (e: Event) => {
    e.preventDefault(); // without this the browser never offers the context back
    scene = null;
  };
  const restored = () => {
    scene = build(tools);
    resize();
    onRestore?.();
  };
  canvas.addEventListener('webglcontextlost', lost);
  canvas.addEventListener('webglcontextrestored', restored);
  resize();

  return {
    render(time) {
      if (scene && !gl.isContextLost()) scene.render(time, canvas.width, canvas.height);
    },
    resize,
    stop() {
      canvas.removeEventListener('webglcontextlost', lost);
      canvas.removeEventListener('webglcontextrestored', restored);
      scene = null;
    },
  };
}

/** Reads a CSS colour (hex or rgb) from a custom property as 0–1 floats, or the fallback if unset. */
export function readColor(el: Element, name: string, fallback: [number, number, number]): [number, number, number] {
  const probe = document.createElement('span');
  probe.style.display = 'none';
  probe.style.color = `var(${name}, transparent)`;
  el.appendChild(probe);
  const parts = getComputedStyle(probe).color.match(/[\d.]+/g)?.map(Number);
  probe.remove();
  if (!parts || parts.length < 3 || parts[3] === 0) return fallback;
  return [parts[0] / 255, parts[1] / 255, parts[2] / 255];
}
```

Don't lose the context yourself in `stop()`. React's development double-mount re-runs the effect on
the same canvas, and a context lost on purpose comes back only if you also restore it.

## A worked example: a liquid button

A real `<button>` with real text for keyboards and screen readers. Behind the label, a canvas a
little larger than the button draws a pill as a signed distance field, and a drop that follows the
pointer melts into its edge. Springs carry the pointer, the hover and the press; the loop sleeps when
they settle. Without WebGL2 the button gets a flat CSS fill.

```tsx
// src/components/GooButton.tsx
import { useEffect, useRef, useState, type ButtonHTMLAttributes } from 'react';
import { mountGL, readColor, type GLMount } from '../lib/gl';
import { watchReducedMotion } from '../lib/loop';
import { localPoint } from '../lib/pointer';
import { HOUSE, SNAPPY, Spring } from '../lib/spring';
import { useLoop } from '../lib/useLoop';
import './goo-button.css';

const FRAGMENT = `#version 300 es
precision highp float;
uniform vec2 u_size;     // drawing buffer, device pixels
uniform vec2 u_pointer;  // 0-1 across the canvas, y down
uniform float u_hover;   // 0-1
uniform float u_press;   // 0-1
uniform vec3 u_fill;
uniform vec3 u_edge;
out vec4 color;

// Distance to a horizontal pill (a box whose corner radius is half its height).
float pill(vec2 p, vec2 halfSize) {
  float r = halfSize.y;
  vec2 q = abs(p) - (halfSize - r);
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

// Smooth minimum: blends two shapes where they meet instead of cutting a crease.
float smin(float a, float b, float k) {
  float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
  return mix(b, a, h) - k * h * (1.0 - h);
}

void main() {
  vec2 px = vec2(gl_FragCoord.x, u_size.y - gl_FragCoord.y);
  vec2 centre = u_size * 0.5;
  float bleed = u_size.y * 0.2;                 // the canvas is larger than the button by this much
  vec2 halfSize = centre - bleed;
  halfSize *= vec2(1.0 + 0.02 * u_press, 1.0 - 0.07 * u_press);   // squash on press
  float d = pill(px - centre, halfSize);
  vec2 drop = u_pointer * u_size;
  d = smin(d, length(px - drop) - u_size.y * 0.15 * u_hover, u_size.y * 0.22);
  float fill = 1.0 - smoothstep(-1.0, 1.0, d);
  float rim = 1.0 - smoothstep(0.0, 2.5, abs(d + 1.5));
  vec3 c = mix(u_fill, u_edge, rim * 0.55);
  c += 0.1 * u_hover * (1.0 - smoothstep(0.0, u_size.y * 1.4, length(px - drop)));
  color = vec4(c * fill, fill);                // premultiplied
}`;

export function GooButton({ children, className, ...rest }: ButtonHTMLAttributes<HTMLButtonElement>) {
  const button = useRef<HTMLButtonElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const gl = useRef<GLMount | null>(null);
  const [flat, setFlat] = useState(false);
  const m = useRef({
    px: new Spring(0.5, HOUSE, 0.0005),
    py: new Spring(0.5, HOUSE, 0.0005),
    hover: new Spring(0, HOUSE, 0.001),
    press: new Spring(0, SNAPPY, 0.001),
    still: false,
  });

  const wake = useLoop(button, (dt) => {
    const s = m.current;
    const springs = [s.px, s.py, s.hover, s.press];
    if (s.still) springs.forEach((sp) => sp.jump());
    const moving = springs.map((sp) => sp.step(dt)).some(Boolean);
    gl.current?.render(0);
    return moving;
  });

  useEffect(() => watchReducedMotion((r) => (m.current.still = r)), []);

  useEffect(() => {
    const el = canvas.current;
    const host = button.current;
    if (!el || !host) return;
    const mount = mountGL(
      el,
      (t) => {
        const prog = t.program(FRAGMENT);
        const fill = readColor(host, '--gb-fill', [0.55, 0.95, 0.9]);
        const edge = readColor(host, '--gb-edge', [1, 1, 1]);
        return {
          render(_time, w, h) {
            const s = m.current;
            t.gl.clearColor(0, 0, 0, 0);
            t.gl.clear(t.gl.COLOR_BUFFER_BIT);
            prog.use();
            t.gl.uniform2f(prog.uniform('u_size'), w, h);
            t.gl.uniform2f(prog.uniform('u_pointer'), s.px.value, s.py.value);
            t.gl.uniform1f(prog.uniform('u_hover'), s.hover.value);
            t.gl.uniform1f(prog.uniform('u_press'), s.press.value);
            t.gl.uniform3f(prog.uniform('u_fill'), ...fill);
            t.gl.uniform3f(prog.uniform('u_edge'), ...edge);
            t.draw();
          },
        };
      },
      { onRestore: () => wake() },
    );
    if (!mount) {
      setFlat(true);
      return;
    }
    gl.current = mount;
    const ro = new ResizeObserver(() => {
      mount.resize();
      wake();
    });
    ro.observe(el);
    return () => {
      ro.disconnect();
      mount.stop();
      gl.current = null;
    };
  }, [wake]);

  useEffect(() => {
    const host = button.current;
    const el = canvas.current;
    if (!host || !el) return;
    const s = m.current;
    const move = (e: PointerEvent) => {
      const p = localPoint(el, e);
      s.px.target = p.x;
      s.py.target = p.y;
      s.hover.target = e.pointerType === 'mouse' ? 1 : 0.6;
      wake();
    };
    const leave = () => {
      s.px.target = s.py.target = 0.5;
      s.hover.target = 0;
      s.press.target = 0;
      wake();
    };
    const down = () => {
      s.press.target = 1;
      wake();
    };
    const up = () => {
      s.press.target = 0;
      wake();
    };
    host.addEventListener('pointermove', move);
    host.addEventListener('pointerleave', leave);
    host.addEventListener('pointerdown', down);
    host.addEventListener('pointerup', up);
    host.addEventListener('pointercancel', leave);
    return () => {
      host.removeEventListener('pointermove', move);
      host.removeEventListener('pointerleave', leave);
      host.removeEventListener('pointerdown', down);
      host.removeEventListener('pointerup', up);
      host.removeEventListener('pointercancel', leave);
    };
  }, [wake]);

  return (
    <button ref={button} className={['gb', flat ? 'gb--flat' : '', className ?? ''].join(' ').trim()} {...rest}>
      <canvas ref={canvas} className="gb__gl" aria-hidden="true" />
      <span className="gb__label">{children}</span>
    </button>
  );
}
```

```css
/* src/components/goo-button.css */
.gb {
  --gb-bleed: 14px;
  position: relative;
  isolation: isolate;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 52px;
  padding: 0 34px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--gb-ink, #07080a);
  font: 500 15px/1 var(--gb-font, inherit);
  letter-spacing: -0.01em;
  cursor: pointer;
  touch-action: manipulation;
}

/* The canvas is larger than the button so the drop can leave its edge. */
.gb__gl {
  position: absolute;
  inset: calc(var(--gb-bleed) * -1);
  z-index: -1;
  width: calc(100% + var(--gb-bleed) * 2);
  height: calc(100% + var(--gb-bleed) * 2);
  pointer-events: none;
}

.gb--flat {
  background: var(--gb-fill, #8bf3e6);
}

.gb--flat .gb__gl {
  display: none;
}

.gb:focus-visible {
  outline: 2px solid var(--gb-ring, #46b7ff);
  outline-offset: 4px;
}

.gb:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
```

## Rules

- **The control is DOM; the canvas is decoration.** Real `<button>`, real text, `aria-hidden` on
  the canvas. Never put the only copy of a label inside a shader.
- **Cap the pixel ratio at 2** (the shelf's cap in 58 of 64 components that cap it). A 3× phone
  otherwise renders 2.25× the pixels for no visible gain.
- **Premultiplied alpha** end to end (`premultipliedAlpha: true`, shader outputs `rgb * a`), or edges
  over light backgrounds get dark fringes.
- **Anti-alias in the shader** with `smoothstep` over about one device pixel of the distance field.
  The canvas `antialias` flag does nothing for a full-screen triangle.
- **Read colours from CSS custom properties** at build time, so the host restyles the component
  without touching GLSL. Rebuild on restore, since `build()` re-reads them.
- **Bleed is a contract.** If the canvas paints outside the component's box, say how far in the
  hand-over notes, so the host gives it room.
- **Write your own hash for noise.** The common `fract(sin(x) * 43758.5)` and `fract(p * 0.1031)`
  hashes collapse at large coordinates in 32-bit floats and draw hard-edged blocks. Hash integer
  lattice coordinates with `uint` arithmetic instead (see the Scrolltide Shaders skill's noise notes).
