# The shader library

Three pieces of GLSL that every recipe is built from, kept as strings so a shader is assembled in
script and still ships as one file: the header, the noise, and the colour finish.

## Why integer hashing

Nearly every GPU noise snippet hashes with floats: `fract(sin(x) * 43758.5453)` or
`fract(p * 0.1031)`. Those are fine in a small shader toy and fail here. fbm offsets and scales each
octave, so by the fourth or fifth octave the lattice coordinates are past 100, and the hash ends in
`fract` of a product in the tens of thousands: a 32-bit float has three decimal digits left.
Neighbouring cells collide, and noise with colliding corners draws hard-edged rectangles that
survive the warp into every frame. Hash the **integer** lattice coordinates with `uint`
arithmetic and the problem can't happen. All 177 shelf shaders hash on integers.

## Why the noise loops on its own

A loop must end exactly where it began. Drift noise along a line and it never comes back. Here the
noise is 3D and its third axis **repeats on the integer lattice**: cell `z` and cell `z + period` hash
to the same values. Run `z` from 0 to `period` over one loop and the last frame is the first, with
no crossfade and no ghosting. Each fbm octave doubles its period along with its frequency, so every
octave closes the loop together.

```ts
// src/shaders/glsl.ts
/** Version, precision, the uniforms the runtime sets, and the output. Every fragment starts with it. */
export const HEADER = `#version 300 es
precision highp float;
precision highp int;
uniform vec2 u_resolution;   // drawing buffer, device pixels
uniform float u_time;        // seconds into the loop
uniform float u_progress;    // 0-1 through the loop
uniform float u_period;      // seconds per loop
uniform int u_seed;
out vec4 fragColor;
#define TAU 6.28318530718
`;

export const NOISE = `
// A 32-bit integer finaliser (constants from Chris Wellons' hash-prospector, public domain).
uint st_mix(uint x) {
  x ^= x >> 16; x *= 0x7feb352du;
  x ^= x >> 15; x *= 0x846ca68bu;
  x ^= x >> 16;
  return x;
}

// Hashes an integer lattice point. Negative coordinates are fine: int to uint keeps the bits.
uint st_hash(ivec3 c) {
  uvec3 u = uvec3(c);
  return st_mix(u.x * 0x8da6b343u ^ st_mix(u.y * 0xd8163841u ^ st_mix(u.z * 0xcb1ab31fu ^ uint(u_seed))));
}

// 0-1, 24 bits of it.
float st_rand(ivec3 c) {
  return float(st_hash(c) >> 8) * (1.0 / 16777216.0);
}

vec3 st_grad(ivec3 c) {
  uint h = st_hash(c);
  return vec3(float(h & 1023u), float((h >> 10) & 1023u), float((h >> 20) & 1023u)) / 511.5 - 1.0;
}

// Gradient noise, roughly -1 to 1. Its z axis repeats every \`period\` cells; z must be >= 0.
float st_noise(vec3 p, int period) {
  ivec3 i = ivec3(floor(p));
  vec3 f = fract(p);
  vec3 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  int z0 = i.z % period;
  int z1 = (z0 + 1) % period;
  float a = dot(st_grad(ivec3(i.x,     i.y,     z0)), f - vec3(0.0, 0.0, 0.0));
  float b = dot(st_grad(ivec3(i.x + 1, i.y,     z0)), f - vec3(1.0, 0.0, 0.0));
  float c = dot(st_grad(ivec3(i.x,     i.y + 1, z0)), f - vec3(0.0, 1.0, 0.0));
  float d = dot(st_grad(ivec3(i.x + 1, i.y + 1, z0)), f - vec3(1.0, 1.0, 0.0));
  float e = dot(st_grad(ivec3(i.x,     i.y,     z1)), f - vec3(0.0, 0.0, 1.0));
  float g = dot(st_grad(ivec3(i.x + 1, i.y,     z1)), f - vec3(1.0, 0.0, 1.0));
  float h = dot(st_grad(ivec3(i.x,     i.y + 1, z1)), f - vec3(0.0, 1.0, 1.0));
  float k = dot(st_grad(ivec3(i.x + 1, i.y + 1, z1)), f - vec3(1.0, 1.0, 1.0));
  return 1.6 * mix(mix(mix(a, b, u.x), mix(c, d, u.x), u.y), mix(mix(e, g, u.x), mix(h, k, u.x), u.y), u.z);
}

// fbm that loops at progress 1: octave k runs its z through period * 2^k cells.
float st_fbm(vec2 p, float progress, int period, int octaves) {
  float sum = 0.0;
  float amp = 0.5;
  int per = period;
  mat2 turn = mat2(0.8, 0.6, -0.6, 0.8);
  for (int k = 0; k < 8; k++) {
    if (k >= octaves) break;
    sum += amp * st_noise(vec3(p, progress * float(per)), per);
    p = turn * p * 2.03 + vec2(13.1, 7.7);
    amp *= 0.5;
    per *= 2;
  }
  return sum;
}
`;

export const COLOR = `
#ifndef GRAIN
#define GRAIN 0.035
#endif
#ifndef VIGNETTE
#define VIGNETTE 0.35
#endif

vec3 st_toLinear(vec3 c) { return pow(c, vec3(2.2)); }
vec3 st_toSrgb(vec3 c) { return pow(max(c, 0.0), vec3(1.0 / 2.2)); }

// The five palette stops, PAL_0 (the ground, darkest) to PAL_4 (the highlight), blended in linear
// light so mixes between saturated colours don't go grey. Returns linear colour.
vec3 st_ramp(float x) {
  x = clamp(x, 0.0, 1.0) * 4.0;
  vec3 c = mix(st_toLinear(PAL_0), st_toLinear(PAL_1), smoothstep(0.0, 1.0, x));
  c = mix(c, st_toLinear(PAL_2), smoothstep(1.0, 2.0, x));
  c = mix(c, st_toLinear(PAL_3), smoothstep(2.0, 3.0, x));
  return mix(c, st_toLinear(PAL_4), smoothstep(3.0, 4.0, x));
}

// Linear colour in, display colour out: a vignette, film grain that loops with the picture
// (24 patterns a second, chosen by frame number within the loop), and a triangular dither of one
// 8-bit step so smooth gradients don't band.
vec3 st_finish(vec3 linear, vec2 frag, float progress) {
  vec2 uv = frag / u_resolution;
  // smoothstep(edge0, edge1, x) is undefined when edge0 >= edge1, so fade the other way round.
  float edge = 1.0 - smoothstep(0.2, 1.2, length((uv - 0.5) * vec2(u_resolution.x / u_resolution.y, 1.0)) * 1.1);
  linear *= mix(1.0 - VIGNETTE, 1.0, edge);
  int frame = int(progress * u_period * 24.0);
  ivec3 cell = ivec3(ivec2(frag), frame);
  vec3 c = st_toSrgb(linear);
  c += (st_rand(cell) - 0.5) * GRAIN;
  c += (st_rand(cell + ivec3(0, 0, 7919)) + st_rand(cell + ivec3(0, 0, 104729)) - 1.0) / 255.0;
  return clamp(c, 0.0, 1.0);
}
`;

/** Assembles a fragment shader: header, the palette and tunables, the library, then main(). */
export function fragment(palette: [string, string, string, string, string], defines: Record<string, number | string>, main: string) {
  const pal = palette.map((hex, i) => `#define PAL_${i} ${vec3(hex)}`).join('\n');
  const tune = Object.entries(defines)
    .map(([k, v]) => `#define ${k} ${typeof v === 'number' ? (Number.isInteger(v) && !/^(PERIOD_CELLS|OCTAVES|STEPS)$/.test(k) ? v.toFixed(1) : String(v)) : v}`)
    .join('\n');
  return `${HEADER}\n${pal}\n${tune}\n${NOISE}\n${COLOR}\n${main}`;
}

/** '#46b7ff' → 'vec3(0.275, 0.718, 1.000)' */
export function vec3(hex: string) {
  const n = parseInt(hex.replace('#', ''), 16);
  return `vec3(${[(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => (v / 255).toFixed(3)).join(', ')})`;
}
```

## Notes

- **`highp` everywhere.** Some mobile GPUs default fragments to `mediump`, which has 10 bits of
  mantissa: positions and noise collapse visibly. All 177 shelf shaders declare `highp`.
- **`%` on negative ints is undefined in GLSL ES.** That's why the noise's z must stay at or above 0;
  x and y never go through `%`.
- **Defines are the dials.** A shader's look lives in `#define`s (palette, scale, warp, grain), which
  is how the shelf ships 31 colourways of one gradient. Integer-valued dials that feed `int`
  maths (`PERIOD_CELLS`, `OCTAVES`, `STEPS`) stay integers; the rest are written as floats.
- **Grain is part of the look and of the loop.** It's chosen by frame number within the loop, so a
  recorded MP4 loops exactly, grain included. 172 of 177 shelf shaders carry grain.
