# Springs

Motion that follows a pointer, settles after a release or answers a press should come from a
spring, not a timed transition. A spring can be retargeted mid-flight without a jump, and it
carries velocity from a flick into the settle.

**The house spring is stiffness 170, damping 20, mass 1.** Thirty of Scrolltide's components use
exactly those numbers. Its damping ratio is about 0.77: it arrives quickly and overshoots a touch,
which reads as physical without wobbling.

```ts
// src/lib/spring.ts
export interface SpringConfig {
  stiffness: number;
  damping: number;
  mass?: number;
}

/** The shelf's own default. Damping ratio ≈ 0.77: quick, one small overshoot. */
export const HOUSE: SpringConfig = { stiffness: 170, damping: 20 };
/** Presses and toggles. ≈ 0.89. */
export const SNAPPY: SpringConfig = { stiffness: 320, damping: 32 };
/** Large surfaces and slow follows. ≈ 0.95. */
export const SOFT: SpringConfig = { stiffness: 90, damping: 18 };
/** Playful pieces that should visibly bounce. ≈ 0.34. */
export const WOBBLY: SpringConfig = { stiffness: 220, damping: 10 };

/** 1 settles without overshoot; below 1 overshoots; above 1 creeps in. */
export const dampingRatio = ({ stiffness, damping, mass = 1 }: SpringConfig) =>
  damping / (2 * Math.sqrt(stiffness * mass));

/**
 * A spring from how it should feel: roughly how long one swing takes (seconds) and how much it
 * bounces (0 = none, 0.5 = lively). Useful when a designer gives you "300 ms, a little bounce".
 */
export function springFromFeel(duration: number, bounce = 0, mass = 1): SpringConfig {
  const omega = (2 * Math.PI) / duration;
  return { stiffness: omega * omega * mass, damping: (4 * Math.PI * (1 - bounce) * mass) / duration, mass };
}

const SUBSTEP = 1 / 240;

/** One animated number. Set target; call step(dt) each frame; read value. */
export class Spring {
  value: number;
  target: number;
  velocity = 0;
  config: SpringConfig;
  /** Settled when both the distance and the speed are under this. Use ~0.01 for px or degrees. */
  precision: number;

  constructor(value: number, config: SpringConfig = HOUSE, precision = 0.01) {
    this.value = value;
    this.target = value;
    this.config = config;
    this.precision = precision;
  }

  /** Advances dt seconds in fixed sub-steps, so it behaves the same at 30, 60 or 144 Hz. True while moving. */
  step(dt: number): boolean {
    const { stiffness: k, damping: c, mass: m = 1 } = this.config;
    let left = dt;
    while (left > 1e-9) {
      const h = Math.min(SUBSTEP, left);
      const force = -k * (this.value - this.target) - c * this.velocity;
      this.velocity += (force / m) * h;
      this.value += this.velocity * h;
      left -= h;
    }
    if (Math.abs(this.velocity) < this.precision && Math.abs(this.target - this.value) < this.precision) {
      this.value = this.target;
      this.velocity = 0;
      return false;
    }
    return true;
  }

  /** Skip the motion: reduced motion, or the first paint. */
  jump(to = this.target) {
    this.value = this.target = to;
    this.velocity = 0;
  }
}
```

## Using several at once

Step every spring, then return whether any moved. Don't short-circuit with `||`, or the springs
after the first moving one freeze for that frame:

```ts
const moving = [rx, ry, glow].map((s) => s.step(dt)).some(Boolean);
return moving; // the loop sleeps when this is false
```

## Picking one

| Feel | Config | Use for |
|---|---|---|
| House | `HOUSE` (170 / 20) | Tilts, follows, cards settling, most things |
| Snappy | `SNAPPY` (320 / 32) | Press feedback, toggles, small controls |
| Soft | `SOFT` (90 / 18) | Big panels, background drift, slow follows |
| Wobbly | `WOBBLY` (220 / 10) | Jelly, squash, deliberately playful pieces |

Carry velocity into a release: when a drag ends, set `spring.velocity` to the pointer's speed so the
settle continues the gesture instead of starting from rest.

## When a timed transition is right

Colour, opacity and anything that has a fixed start and end with nothing interrupting it: a
CSS transition is simpler and runs off the main thread. The shelf's most used curves are
`cubic-bezier(0.22, 1, 0.36, 1)` and `cubic-bezier(0.16, 1, 0.3, 1)`, at 200–300 ms for state
changes and around 700 ms for reveals.
