# Charts without a chart library

Every Scrolltide UI screen draws its charts as plain SVG: no chart library on any of the 14. A
dashboard's charts are few and specific (a trend, a split, a ranking), and a library brings 100 KB,
its own look and its own idea of an axis. SVG with a scale function and nice ticks is a few dozen
lines, takes the screen's tokens directly, and stays sharp at any size.

## Scales and nice ticks

```ts
// src/ui/charts/scale.ts
/** Maps a value in [d0, d1] to a position in [r0, r1]. */
export const linear = (d0: number, d1: number, r0: number, r1: number) => (v: number) =>
  r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);

/** A step of 1, 2 or 5 times a power of ten, so an axis reads 0, 20K, 40K, not 0, 17,342, 34,684. */
export function niceStep(range: number, count = 4) {
  const raw = range / Math.max(1, count);
  const mag = 10 ** Math.floor(Math.log10(raw || 1));
  const r = raw / mag;
  return (r <= 1 ? 1 : r <= 2 ? 2 : r <= 5 ? 5 : 10) * mag;
}

/** Ticks covering [min, max] on nice steps, and the rounded-out domain they span. */
export function niceTicks(min: number, max: number, count = 4) {
  const step = niceStep(max - min || Math.abs(max) || 1, count);
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const ticks: number[] = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  return { ticks, lo, hi };
}
```

## A trend: area chart with a comparison and a tooltip

```tsx
// src/ui/charts/AreaChart.tsx
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { day, month, weekday } from '../format';
import { linear, niceTicks } from './scale';
import './charts.css';

export interface Point {
  date: Date;
  value: number;
}

export interface AreaChartProps {
  data: Point[];
  /** The previous period, same length, drawn as a quiet dashed line. */
  compare?: number[];
  /** Axis ticks: short, like $40K. */
  format: (v: number) => string;
  /** The tooltip and the screen-reader sentence: exact, like $41,286. Defaults to format. */
  formatValue?: (v: number) => string;
  /** What the chart shows, for screen readers: "Daily revenue, last 90 days". */
  label: string;
  height?: number;
}

const PAD = { top: 10, right: 8, bottom: 22, left: 46 };

export function AreaChart({ data, compare, format, formatValue = format, label, height = 220 }: AreaChartProps) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  const [active, setActive] = useState<number | null>(null);
  // useId() can contain characters (':', '«') that break an SVG url(#…) reference.
  const id = useId().replace(/[^a-zA-Z0-9_-]/g, '');

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(240, Math.round(entry.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const g = useMemo(() => {
    const max = Math.max(...data.map((d) => d.value), ...(compare ?? []));
    const { ticks, hi } = niceTicks(0, max, 4);
    const x = linear(0, data.length - 1, PAD.left, width - PAD.right);
    const y = linear(0, hi, height - PAD.bottom, PAD.top);
    const line = data.map((d, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(d.value).toFixed(1)}`).join('');
    const area = `${line}L${x(data.length - 1).toFixed(1)},${y(0)}L${x(0).toFixed(1)},${y(0)}Z`;
    const prev = compare?.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join('');
    // A label at the first day and at each month's start, dropped where the next one (or the edge)
    // is too close to fit it: two days of December at the right edge get no label.
    const marks = data.flatMap((d, i) => (i === 0 || d.date.getDate() === 1 ? [{ x: x(i), text: month(d.date) }] : []));
    const months = marks.filter((m, k) => (marks[k + 1]?.x ?? width - PAD.right) - m.x >= 36);
    return { ticks, x, y, line, area, prev, months };
  }, [data, compare, width, height]);

  const pick = (clientX: number) => {
    const r = box.current!.getBoundingClientRect();
    const i = Math.round(((clientX - r.left - PAD.left) / (width - PAD.left - PAD.right)) * (data.length - 1));
    setActive(Math.max(0, Math.min(data.length - 1, i)));
  };
  const onKey = (e: KeyboardEvent) => {
    const keys: Record<string, number | undefined> = { ArrowRight: 1, ArrowLeft: -1, PageUp: 7, PageDown: -7 };
    const step = keys[e.key];
    if (step === undefined) return;
    e.preventDefault();
    setActive((a) => Math.max(0, Math.min(data.length - 1, (a ?? data.length - 1) + step)));
  };

  const first = data[0];
  const last = data[data.length - 1];
  const summary = `${label}: from ${formatValue(first.value)} on ${day(first.date)} to ${formatValue(last.value)} on ${day(last.date)}.`;
  const a = active === null ? null : data[active];
  // The tooltip sits beside the crosshair, never over the point it describes: to the right, or to
  // the left once the point is past 60% of the width.
  const tipX = active === null ? 0 : g.x(active);
  const side = tipX > width * 0.6 ? 'left' : 'right';

  return (
    <div ref={box} className="ux-chart">
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={summary}
        tabIndex={0}
        onPointerMove={(e) => pick(e.clientX)}
        onPointerLeave={() => setActive(null)}
        onKeyDown={onKey}
        onBlur={() => setActive(null)}
      >
        <defs>
          <linearGradient id={`${id}-fill`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="var(--ux-s1)" stopOpacity="0.28" />
            <stop offset="1" stopColor="var(--ux-s1)" stopOpacity="0" />
          </linearGradient>
        </defs>
        {g.ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={width - PAD.right} y1={g.y(t)} y2={g.y(t)} className="ux-chart__grid" />
            <text x={PAD.left - 8} y={g.y(t)} dy="0.32em" textAnchor="end" className="ux-chart__tick">
              {format(t)}
            </text>
          </g>
        ))}
        {g.months.map((m) => (
          <text key={m.x} x={m.x} y={height - 6} className="ux-chart__tick">
            {m.text}
          </text>
        ))}
        {g.prev && <path d={g.prev} className="ux-chart__compare" />}
        <path d={g.area} fill={`url(#${id}-fill)`} />
        <path d={g.line} className="ux-chart__line" pathLength={1} />
        {a && active !== null && (
          <g>
            <line x1={g.x(active)} x2={g.x(active)} y1={PAD.top} y2={height - PAD.bottom} className="ux-chart__cross" />
            <circle cx={g.x(active)} cy={g.y(a.value)} r={4} className="ux-chart__dot" />
          </g>
        )}
      </svg>
      <div className="ux-chart__tip" aria-live="polite" hidden={!a} data-side={side} style={{ left: tipX + (side === 'right' ? 12 : -12) }}>
        {a && (
          <>
            <span className="ux-label">{weekday(a.date)}</span>
            <span className="ux-num ux-chart__tip-value">{formatValue(a.value)}</span>
            {compare && active !== null && <span className="ux-chart__tip-prev">Previous period {formatValue(compare[active])}</span>}
          </>
        )}
      </div>
    </div>
  );
}
```

## A split: donut with shares that sum to 100

```tsx
// src/ui/charts/Donut.tsx
import { shares, sum } from '../data';
import './charts.css';

export interface Slice {
  label: string;
  value: number;
  color: string;
}

/** A part-of-whole split. The legend's percentages come from shares(), so they add up to exactly 100. */
export function Donut({ slices, format, totalLabel, id }: { slices: Slice[]; format: (v: number) => string; totalLabel: string; id: string }) {
  const total = sum(slices.map((s) => s.value));
  const pct = shares(slices.map((s) => s.value));
  const r = 52;
  const c = 2 * Math.PI * r;
  const gap = slices.length > 1 ? 3 : 0;
  let offset = 0;
  return (
    <div className="ux-donut">
      <svg viewBox="0 0 120 120" className="ux-donut__ring" role="img" aria-label={`${totalLabel} ${format(total)}, split: ${slices.map((s, i) => `${s.label} ${pct[i]}%`).join(', ')}`}>
        <circle cx="60" cy="60" r={r} className="ux-donut__track" />
        {slices.map((s) => {
          const len = (s.value / total) * c;
          const el = (
            <circle
              key={s.label}
              cx="60"
              cy="60"
              r={r}
              fill="none"
              stroke={s.color}
              strokeWidth="13"
              strokeDasharray={`${Math.max(0, len - gap)} ${c}`}
              strokeDashoffset={-offset}
              transform="rotate(-90 60 60)"
            />
          );
          offset += len;
          return el;
        })}
        <text x="60" y="56" textAnchor="middle" className="ux-donut__total ux-num" data-total-of={id}>
          {format(total)}
        </text>
        <text x="60" y="74" textAnchor="middle" className="ux-donut__caption">
          {totalLabel}
        </text>
      </svg>
      <ul className="ux-donut__legend">
        {slices.map((s, i) => (
          <li key={s.label} className="ux-donut__row">
            <span className="ux-donut__swatch" style={{ background: s.color }} aria-hidden="true" />
            <span className="ux-donut__name">{s.label}</span>
            <span className="ux-num ux-donut__value" data-part-of={id}>
              {format(s.value)}
            </span>
            <span className="ux-num ux-donut__share" data-share-of={id}>
              {pct[i]}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
```

## A ranking: bars in plain HTML

A ranked list is easier to read, select and translate as HTML than as SVG. The name and the value
sit on a line of their own and the bar runs underneath, so no text ever sits on a fill whose
length changes with the data.

```tsx
// src/ui/charts/BarList.tsx
import './charts.css';

export function BarList({ rows, format }: { rows: { label: string; value: number }[]; format: (v: number) => string }) {
  const max = Math.max(...rows.map((r) => r.value));
  return (
    <ol className="ux-bars">
      {rows.map((r) => (
        <li key={r.label} className="ux-bars__row">
          <span className="ux-bars__label" title={r.label}>
            {r.label}
          </span>
          <span className="ux-num ux-bars__value">{format(r.value)}</span>
          <span className="ux-bars__track" aria-hidden="true">
            <span className="ux-bars__fill" style={{ width: `${(r.value / max) * 100}%` }} />
          </span>
        </li>
      ))}
    </ol>
  );
}
```

## A sparkline

```tsx
// src/ui/charts/Sparkline.tsx
import { linear } from './scale';

/**
 * A trend at a glance, inside a KPI card. Decorative: the card states the number in text.
 * It stretches to whatever width its box gives it, and the stroke stays 1.5px at any width.
 */
export function Sparkline({ values }: { values: number[] }) {
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const x = linear(0, values.length - 1, 0, 100);
  const y = linear(lo, hi, 26, 2);
  const d = values.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(2)},${y(v).toFixed(2)}`).join('');
  return (
    <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true" className="ux-spark">
      <path d={d} />
    </svg>
  );
}
```

```css
/* src/ui/charts/charts.css */
.ux-chart {
  position: relative;
  width: 100%;
}

.ux-chart svg {
  display: block;
  max-width: 100%;
  overflow: visible;
  touch-action: pan-y;
}

.ux-chart__grid {
  stroke: var(--ux-line);
  stroke-width: 1;
}

.ux-chart__tick {
  font: 400 11px var(--ux-font-mono);
  fill: var(--ux-ink-3);
  font-variant-numeric: tabular-nums;
}

.ux-chart__line {
  fill: none;
  stroke: var(--ux-s1);
  stroke-width: 2;
  stroke-linejoin: round;
  stroke-dasharray: 1;
  animation: ux-draw 1.3s var(--ux-ease) both;
}

.ux-chart__compare {
  fill: none;
  stroke: var(--ux-s4);
  stroke-width: 1.5;
  stroke-dasharray: 3 4;
}

.ux-chart__cross {
  stroke: var(--ux-line-2);
}

.ux-chart__dot {
  fill: var(--ux-bg);
  stroke: var(--ux-s1);
  stroke-width: 2;
}

.ux-chart__tip {
  position: absolute;
  top: 0;
  display: grid;
  gap: 2px;
  min-width: 140px;
  padding: 8px 10px;
  border: 1px solid var(--ux-line-2);
  border-radius: var(--ux-radius);
  background: var(--ux-raise);
  pointer-events: none;
}

/* display: grid above would otherwise override the hidden attribute. */
.ux-chart__tip[hidden] {
  display: none;
}

.ux-chart__tip[data-side='left'] {
  transform: translateX(-100%);
}

.ux-chart__tip-value {
  font-size: 15px;
}

.ux-chart__tip-prev {
  font-size: 11px;
  color: var(--ux-ink-3);
}

.ux-donut {
  display: grid;
  grid-template-columns: 132px 1fr;
  gap: 18px;
  align-items: center;
}

.ux-donut__ring {
  width: 132px;
  height: 132px;
}

.ux-donut__track {
  fill: none;
  stroke: var(--ux-raise);
  stroke-width: 13;
}

.ux-donut__total {
  font-size: 15px;
  font-weight: 600;
  fill: var(--ux-ink);
}

.ux-donut__caption {
  font: 400 8px var(--ux-font-mono);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  fill: var(--ux-ink-3);
}

.ux-donut__legend {
  display: grid;
  gap: 8px;
}

.ux-donut__row {
  display: grid;
  grid-template-columns: 10px 1fr auto 42px;
  gap: 8px;
  align-items: center;
}

.ux-donut__swatch {
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.ux-donut__value {
  color: var(--ux-ink-2);
}

.ux-donut__share {
  text-align: right;
  color: var(--ux-ink-3);
}

.ux-bars {
  display: grid;
  gap: 12px;
}

.ux-bars__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: baseline;
  gap: 7px 12px;
}

.ux-bars__label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--ux-ink-2);
}

.ux-bars__value {
  color: var(--ux-ink);
}

.ux-bars__track {
  grid-column: 1 / -1;
  height: 5px;
  border-radius: 999px;
  background: var(--ux-raise);
  overflow: hidden;
}

.ux-bars__fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--ux-s1);
}

.ux-spark {
  display: block;
  width: 96px;
  height: 28px;
  overflow: visible;
}

.ux-spark path {
  fill: none;
  stroke: var(--ux-s1);
  stroke-width: 1.5;
  stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}

@keyframes ux-draw {
  from {
    stroke-dashoffset: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ux-chart__line {
    animation: none;
  }
}
```

## Rules

- **Start the value axis at zero** for areas and bars. A truncated axis turns a 3% wobble into a cliff.
- **Nice ticks**, formatted like the data (`$40K`, not `40000`), in the mono face at 11px. The
  tooltip is where the exact figure lives: `$41,286`, not `$41.3K`.
- **One series in the accent; comparisons in grey.** The previous period is a dashed grey line, never
  a second bright colour.
- **Every chart has a sentence:** `role="img"` and an `aria-label` that states what it shows and the
  range. Interactive charts are focusable and answer to arrow keys, with the tooltip in an `aria-live` region.
- **Draw-in animation once**, on mount, and never under reduced motion.
- **Any element you hide with the `hidden` attribute and also give a `display`** needs a
  `[hidden] { display: none }` rule of its own: the author's `display` beats the browser's.
- **Mark totals and shares** with `data-total-of`, `data-part-of` and `data-share-of` so
  `scripts/uicheck.mjs` can confirm they add up.
