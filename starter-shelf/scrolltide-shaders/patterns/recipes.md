# Recipes

Six complete shaders, one per family the shelf leans on most: Gradient (31 on the shelf), Light and
Grain (31), Lines (15), Halftone (15), Voronoi (10) and 3D (15, raymarched). Each is one
`fragment()` call: five palette colours, the dials, and a `main()`. Change the palette and the dials
before you change the maths; that's how the shelf gets many colourways out of one shader.

Every one loops exactly at `u_progress = 1`: noise through `st_fbm`, everything else through
angles that turn a whole number of times per loop (`loops.md`).

```ts
// src/shaders/recipes.ts
import { fragment } from './glsl';

/**
 * Gradient: a mesh of colour, domain-warped once so it folds like silk. A second warp level folds it
 * into marble: busier, twice the cost, and too loud for a background.
 */
export const MESH = fragment(
  ['#06080d', '#0e1f3d', '#1f5fe0', '#7fdbe8', '#f1f5f8'],
  { SCALE: 0.85, WARP: 1.1, PERIOD_CELLS: 2, GRAIN: 0.035, VIGNETTE: 0.3 },
  `
void main() {
  vec2 frag = gl_FragCoord.xy;
  vec2 p = (frag - 0.5 * u_resolution) / u_resolution.y * SCALE;
  float t = u_progress;
  // The field is pushed along a second, slower field: that push is what makes it fold.
  vec2 q = vec2(st_fbm(p, t, PERIOD_CELLS, 3), st_fbm(p + vec2(5.2, 1.3), t, PERIOD_CELLS, 3));
  float n = st_fbm(p + WARP * q, t, PERIOD_CELLS, 4);
  float x = clamp(0.48 + 0.75 * n + 0.12 * p.y, 0.0, 1.0);
  fragColor = vec4(st_finish(st_ramp(x), frag, t), 1.0);
}`,
);

/** Light: three soft orbs on closed orbits, added in linear light and gently tone-mapped. */
export const ORBS = fragment(
  ['#050507', '#ff5a36', '#ffb347', '#6a5cff', '#fff4e6'],
  { RADIUS: 0.34, INTENSITY: 1.15, GRAIN: 0.05, VIGNETTE: 0.25 },
  `
vec3 orb(vec2 p, vec2 centre, vec3 colour) {
  vec2 d = p - centre;
  return st_toLinear(colour) * INTENSITY * exp(-dot(d, d) / (RADIUS * RADIUS));
}

void main() {
  vec2 frag = gl_FragCoord.xy;
  vec2 p = (frag - 0.5 * u_resolution) / u_resolution.y;
  float a = TAU * u_progress;            // one turn per loop; integer multiples keep it closed
  vec3 c = st_toLinear(PAL_0);
  c += orb(p, vec2(0.34 * cos(a), 0.2 * sin(2.0 * a)), PAL_1);
  c += orb(p, vec2(0.3 * cos(-a + 2.1), 0.24 * sin(-a + 2.1)), PAL_2);
  c += orb(p, vec2(0.36 * sin(2.0 * a + 4.2), 0.18 * cos(a + 4.2)), PAL_3);
  c = c / (1.0 + 0.55 * c);              // overlaps glow instead of clipping to white
  c = mix(c, st_toLinear(PAL_4), smoothstep(0.75, 1.4, max(c.r, max(c.g, c.b))) * 0.35);
  fragColor = vec4(st_finish(c, frag, u_progress), 1.0);
}`,
);

/** Lines: contour lines of a slow height field, a constant width in pixels at any scale. */
export const CONTOURS = fragment(
  ['#0a0b0d', '#1b2026', '#3b4652', '#c9f05a', '#f2f4ef'],
  { SCALE: 1.8, LINES: 9, WIDTH: 1.4, PERIOD_CELLS: 2, GRAIN: 0.02, VIGNETTE: 0.3 },
  `
void main() {
  vec2 frag = gl_FragCoord.xy;
  vec2 p = (frag - 0.5 * u_resolution) / u_resolution.y * SCALE;
  float n = st_fbm(p, u_progress, PERIOD_CELLS, 4);
  float h = n * LINES;
  // Distance to the nearest contour, in pixels: line-units divided by how fast h changes per pixel.
  float dist = abs(fract(h + 0.5) - 0.5) / max(fwidth(h), 1e-4);
  float line = 1.0 - smoothstep(WIDTH * 0.5 - 0.5, WIDTH * 0.5 + 0.5, dist);
  float level = n * 0.5 + 0.5;
  vec3 ground = st_ramp(0.1 + 0.3 * level);
  vec3 ink = st_ramp(0.55 + 0.45 * smoothstep(0.35, 0.8, level));
  fragColor = vec4(st_finish(mix(ground, ink, line), frag, u_progress), 1.0);
}`,
);

/** Halftone: a rotated grid of dots whose area follows a slow field underneath. */
export const HALFTONE = fragment(
  ['#f2ede3', '#e3d9c6', '#c84b31', '#2d3a4a', '#111418'],
  { CELL: 15, ANGLE: 0.42, SCALE: 1.3, PERIOD_CELLS: 2, GRAIN: 0.025, VIGNETTE: 0.08 },
  `
void main() {
  vec2 frag = gl_FragCoord.xy;
  float cell = CELL * u_resolution.y / 900.0;          // dot pitch scales with the canvas, not the screen
  mat2 turn = mat2(cos(ANGLE), sin(ANGLE), -sin(ANGLE), cos(ANGLE));
  vec2 g = turn * frag / cell;
  vec2 centre = transpose(turn) * ((floor(g) + 0.5) * cell);   // the dot's centre, back in pixels
  vec2 p = (centre - 0.5 * u_resolution) / u_resolution.y * SCALE;
  float v = smoothstep(0.2, 0.8, 0.5 + 0.5 * st_fbm(p, u_progress, PERIOD_CELLS, 4));
  float radius = 0.5 * sqrt(v);                         // the dot's area, not its radius, follows the value
  float d = length(fract(g) - 0.5) - radius;            // in cell units
  float aa = 1.2 / cell;
  float ink = 1.0 - smoothstep(-aa, aa, d);
  vec3 paper = st_toLinear(PAL_0);
  vec3 c = mix(paper, st_ramp(0.45 + 0.55 * v), ink);
  fragColor = vec4(st_finish(c, frag, u_progress), 1.0);
}`,
);

/** Voronoi: cells whose seeds each circle once per loop, with soft lit borders. */
export const CELLS = fragment(
  ['#0b0a10', '#2a1d4a', '#7a4dff', '#ff8fb1', '#fff5fa'],
  { SCALE: 3.2, ORBIT: 0.18, GRAIN: 0.03, VIGNETTE: 0.3 },
  `
void main() {
  vec2 frag = gl_FragCoord.xy;
  vec2 p = (frag - 0.5 * u_resolution) / u_resolution.y * SCALE;
  ivec2 ip = ivec2(floor(p));
  vec2 fp = fract(p);
  float d1 = 9.0;
  float d2 = 9.0;
  float tone = 0.0;
  for (int j = -1; j <= 1; j++) {
    for (int i = -1; i <= 1; i++) {
      ivec2 c = ip + ivec2(i, j);
      float r = st_rand(ivec3(c, 0));
      vec2 jitter = vec2(st_rand(ivec3(c, 1)), st_rand(ivec3(c, 2))) - 0.5;
      float phase = TAU * (u_progress + r);
      vec2 seed = vec2(float(i), float(j)) + 0.5 + 0.4 * jitter + ORBIT * vec2(cos(phase), sin(phase));
      float d = length(seed - fp);
      if (d < d1) { d2 = d1; d1 = d; tone = r; }
      else if (d < d2) { d2 = d; }
    }
  }
  float gap = d2 - d1;                                   // 0 on the border between two cells
  float border = 1.0 - smoothstep(0.0, 0.04 + 2.0 * fwidth(gap), gap);
  vec3 fill = st_ramp(0.15 + 0.55 * tone) * (0.55 + 0.45 * smoothstep(0.0, 0.45, gap));
  vec3 c = mix(fill, st_toLinear(PAL_4), border * 0.45);
  fragColor = vec4(st_finish(c, frag, u_progress), 1.0);
}`,
);

/** 3D: a soft blob, sphere-traced from one distance function, its skin rippling with looping noise. */
export const BLOB = fragment(
  ['#06070a', '#1a2230', '#3d6bff', '#9fe7ff', '#ffffff'],
  { RIPPLE: 0.11, STEPS: 64, GRAIN: 0.03, VIGNETTE: 0.35 },
  `
float scene(vec3 p) {
  float n = st_noise(vec3(p.xy * 1.6 + vec2(4.0) + p.z * 0.6, u_progress * 3.0), 3);
  return length(p) - 0.95 - RIPPLE * n;
}

vec3 normalAt(vec3 p) {
  vec2 e = vec2(0.002, 0.0);
  return normalize(vec3(
    scene(p + e.xyy) - scene(p - e.xyy),
    scene(p + e.yxy) - scene(p - e.yxy),
    scene(p + e.yyx) - scene(p - e.yyx)));
}

void main() {
  vec2 frag = gl_FragCoord.xy;
  vec2 uv = (frag - 0.5 * u_resolution) / u_resolution.y;
  vec3 ro = vec3(0.0, 0.0, 3.2);
  vec3 rd = normalize(vec3(uv, -1.55));
  float t = 0.0;
  bool hit = false;
  for (int i = 0; i < STEPS; i++) {
    float d = scene(ro + rd * t);
    if (d < 0.001) { hit = true; break; }
    t += d * 0.8;                                        // under-step: noise makes the distance inexact
    if (t > 6.0) break;
  }
  vec3 c = st_ramp(0.06 + 0.14 * (1.0 - smoothstep(0.0, 0.9, length(uv))));
  if (hit) {
    vec3 p = ro + rd * t;
    vec3 n = normalAt(p);
    float key = max(dot(n, normalize(vec3(-0.6, 0.7, 0.6))), 0.0);
    float fill = max(dot(n, normalize(vec3(0.8, -0.35, 0.4))), 0.0);
    float rim = pow(1.0 - max(dot(n, -rd), 0.0), 3.0);
    c = st_ramp(0.22 + 0.5 * key) + st_toLinear(PAL_3) * fill * 0.3 + st_toLinear(PAL_4) * rim * 0.55;
  }
  fragColor = vec4(st_finish(c, frag, u_progress), 1.0);
}`,
);
```

## Making it yours

- **Palette first.** Five stops, darkest to brightest: the ground, two body colours, the accent, the
  highlight. Mid-luminance saturated colours glow; very pale ones blow out to white when lights add,
  and olive tones go muddy.
- **Then the dials:** `SCALE` (how big the features are), `WARP` (how much it folds), `GRAIN`,
  `VIGNETTE`, `PERIOD_CELLS` (how far the noise travels per loop: 2 is a slow drift, 4 is restless).
- **Then the period.** Ten seconds is the shelf's default (102 of 177), 12 for slower moods, 8
  for energetic ones. Calm backgrounds want long loops.
- **Change the maths last**, and run `scripts/shadercheck.mjs` after every change: a new term that
  uses raw time instead of `u_progress` breaks the loop, and the check will say so.
