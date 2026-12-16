# Data that adds up

The fastest way to make a dashboard look fake is numbers that don't agree with each other: a revenue
card that doesn't match the chart, channel shares that sum to 98%, a table whose rows don't add up to
its total, every figure a round number. Real data has texture and arithmetic. Generate it, compute
every total from it, and never type a derived number by hand.

## A seeded generator

Seeded, so the same screen shows the same numbers on every render (and in every screenshot), with
trend, a weekly rhythm and noise.

```ts
// src/ui/data.ts
/** A small, fast, seeded PRNG (mulberry32). Same seed, same sequence, every time. */
export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface SeriesOptions {
  days: number;
  /** Typical value on day 0. */
  start: number;
  /** Growth over the whole period: 0.18 is +18%. */
  trend?: number;
  /** How much weekends dip (0.25 = 25% below weekdays). */
  weekend?: number;
  /** Day-to-day noise as a share of the value. */
  noise?: number;
  /** Day of the week the series starts on, 0 = Monday. */
  startDay?: number;
}

/** A daily series with a trend, a weekly rhythm and noise. Values are never round. */
export function series(seed: number, o: SeriesOptions): number[] {
  const rand = rng(seed);
  const { days, start, trend = 0.12, weekend = 0.22, noise = 0.08, startDay = 0 } = o;
  return Array.from({ length: days }, (_, i) => {
    const growth = 1 + trend * (i / Math.max(1, days - 1));
    const dow = (startDay + i) % 7;
    const week = dow >= 5 ? 1 - weekend : 1;
    const jitter = 1 + (rand() * 2 - 1) * noise;
    return Math.round(start * growth * week * jitter * 100) / 100;
  });
}

export const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

/** Relative change from `before` to `after`, or null when there was nothing before. */
export const change = (after: number, before: number) => (before === 0 ? null : (after - before) / before);

/**
 * Rounds parts so they still add up to the total they came from (largest remainder). Plain rounding
 * of 33.33 / 33.33 / 33.34 shows 33 + 33 + 33 = 99%. This shows 33 + 33 + 34.
 */
export function roundToTotal(parts: number[], total: number, decimals = 0): number[] {
  const unit = 10 ** decimals;
  const raw = parts.map((p) => p * unit);
  const floored = raw.map(Math.floor);
  let left = Math.round(total * unit) - sum(floored);
  const order = raw.map((v, i) => ({ i, rest: v - Math.floor(v) })).sort((a, b) => b.rest - a.rest);
  for (const { i } of order) {
    if (left <= 0) break;
    floored[i] += 1;
    left -= 1;
  }
  return floored.map((v) => v / unit);
}

/** Shares of a whole, as percentages that sum to exactly 100. */
export const shares = (parts: number[], decimals = 0) => {
  const total = sum(parts);
  return roundToTotal(parts.map((p) => (p / total) * 100), 100, decimals);
};
```

## Formatting

```ts
// src/ui/format.ts
/** One locale for every number and date on the screen, so "$1,278" never sits beside "2 Dec". */
export const LOCALE = 'en-US';

const cache = new Map<string, Intl.NumberFormat>();
const nf = (key: string, o: Intl.NumberFormatOptions) => {
  if (!cache.has(key)) cache.set(key, new Intl.NumberFormat(LOCALE, o));
  return cache.get(key)!;
};

/** $48,213 · or compact: $48.2K, $1.31M */
export const money = (v: number, compact = false, currency = 'USD') =>
  compact
    ? nf(`mc${currency}`, { style: 'currency', currency, notation: 'compact', maximumFractionDigits: 1 }).format(v)
    : nf(`m${currency}`, { style: 'currency', currency, maximumFractionDigits: v < 100 ? 2 : 0 }).format(v);

/** 12,847 · or compact: 12.8K */
export const count = (v: number, compact = false) =>
  compact ? nf('cc', { notation: 'compact', maximumFractionDigits: 1 }).format(v) : nf('c', { maximumFractionDigits: 0 }).format(v);

/** 4.2% */
export const percent = (share: number, digits = 1) => nf(`p${digits}`, { style: 'percent', minimumFractionDigits: digits, maximumFractionDigits: digits }).format(share);

/** +12.4% / −3.1% with a real minus sign, and a word for screen readers. */
export function delta(change: number | null, digits = 1) {
  if (change === null || !Number.isFinite(change)) return { text: 'New', tone: 'neutral' as const, label: 'new this period' };
  const v = Math.abs(change * 100).toFixed(digits);
  if (Number(v) === 0) return { text: '0.0%', tone: 'neutral' as const, label: 'no change' };
  return change > 0
    ? { text: `+${v}%`, tone: 'positive' as const, label: `up ${v} percent` }
    : { text: `−${v}%`, tone: 'negative' as const, label: `down ${v} percent` };
}

/** Dec 3 · or with the year when it isn't this year */
export const day = (d: Date, now = new Date()) =>
  d.toLocaleDateString(LOCALE, { day: 'numeric', month: 'short', ...(d.getFullYear() !== now.getFullYear() ? { year: 'numeric' } : {}) });

/** Sep, Oct: month names for a chart's axis */
export const month = (d: Date) => d.toLocaleDateString(LOCALE, { month: 'short' });

/** Wed, Dec 2: a single day in a tooltip */
export const weekday = (d: Date) => d.toLocaleDateString(LOCALE, { weekday: 'short', day: 'numeric', month: 'short' });
```

## Rules

- **Totals are computed** from the rows they total: `sum(rows.map(r => r.amount))`, never typed.
- **Shares sum to 100%** on screen: `shares()` rounds with the largest remainder.
- **A KPI agrees with its chart:** the headline revenue is the sum of the plotted series, and its
  change compares it with the previous period of the same length.
- **No round numbers in invented data.** 12,847 orders, $48,213, 3.7%. A wall of 10,000 and 50% reads
  as fake instantly. The generator's noise takes care of it.
- **Plausible ratios:** an average order value equals revenue ÷ orders; a refund rate is refunds ÷ orders.
- **Mark the arithmetic for the check:** put `data-total-of="key"` on a total, `data-part-of="key"`
  on each part, and `data-share-of="key"` on each displayed percentage. `scripts/uicheck.mjs` reads the
  rendered numbers back and fails the screen if they don't add up.
- **Real products use real numbers.** Generated data is for demos and design work; say so on screen
  ("Sample data") when it could be mistaken for live figures.
