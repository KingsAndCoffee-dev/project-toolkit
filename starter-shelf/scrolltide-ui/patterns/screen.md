# A worked screen: revenue overview

One screen that uses every pattern: the shell, tokens, generated data whose totals are computed,
four KPIs with deltas and sparklines, a trend against the previous period, a channel split whose
shares sum to 100, a ranking and a sortable table. Every number on it comes from one seeded series.
The store, its products and its customers are placeholders.

```tsx
// src/screens/RevenueOverview.tsx
import '../ui/tokens.css';
import { AppShell } from '../ui/AppShell';
import { AreaChart } from '../ui/charts/AreaChart';
import { BarList } from '../ui/charts/BarList';
import { Donut } from '../ui/charts/Donut';
import { Sparkline } from '../ui/charts/Sparkline';
import { DataTable, type Column } from '../ui/DataTable';
import { change, rng, series, sum } from '../ui/data';
import { count, day, delta, money, percent } from '../ui/format';
import { SampleBadge } from '../ui/states';
import { useCountUp } from '../ui/useCountUp';
import './revenue-overview.css';

const DAYS = 90;
const END = new Date(2026, 11, 2); // fixed, so the screen and its screenshots never drift
const dateAt = (i: number) => new Date(END.getFullYear(), END.getMonth(), END.getDate() - (DAYS - 1 - i));

// Stable formatters: useCountUp re-runs when its formatter changes.
const fmtMoney = (v: number) => money(v);
const fmtMoneyCompact = (v: number) => money(v, true);
const fmtCount = (v: number) => count(Math.round(v));
const fmtRate = (v: number) => percent(v, 1);

interface Order extends Record<string, unknown> {
  id: string;
  customer: string;
  channel: string;
  date: Date;
  amount: number;
  status: string;
}

/** Everything on the screen, derived from two seeded series. Nothing is typed by hand. */
function buildData() {
  const revenueAll = series(7, { days: DAYS * 2, start: 4200, trend: 0.34, weekend: 0.24, noise: 0.11, startDay: 2 });
  const aovAll = series(11, { days: DAYS * 2, start: 61, trend: 0.06, weekend: 0, noise: 0.05, startDay: 2 });
  const prev = revenueAll.slice(0, DAYS);
  const cur = revenueAll.slice(DAYS);
  const orders = cur.map((v, i) => Math.round(v / aovAll[DAYS + i]));
  const prevOrders = prev.map((v, i) => Math.round(v / aovAll[i]));
  const revenue = sum(cur);
  const prevRevenue = sum(prev);
  const orderCount = sum(orders);
  const prevOrderCount = sum(prevOrders);
  // Refunds per day, from their own seed, so the rate and its sparkline come from the same numbers.
  const refundRand = rng(31);
  const refundsDaily = orders.map((o) => Math.round(o * 0.031 * (0.6 + refundRand() * 0.8)));
  const prevRefundsDaily = prevOrders.map((o) => Math.round(o * 0.036 * (0.6 + refundRand() * 0.8)));
  const refunds = sum(refundsDaily);
  const prevRefunds = sum(prevRefundsDaily);

  // Channels split the period's revenue exactly: the last one takes the remainder.
  const rand = rng(23);
  const weights = [0.41, 0.27, 0.19, 0.13].map((w) => w * (0.94 + rand() * 0.12));
  const wsum = sum(weights);
  const names = ['Online store', 'Marketplace', 'Wholesale', 'Pop-ups'];
  const amounts = weights.slice(0, -1).map((w) => Math.round((revenue * w) / wsum));
  amounts.push(Math.round(revenue) - sum(amounts));
  const channels = names.map((label, i) => ({ label, value: amounts[i], color: `var(--ux-s${i + 1})` }));

  const productNames = ['Linen overshirt', 'Field jacket', 'Wool beanie', 'Canvas tote', 'Merino crew', 'Cord trousers', 'Rain shell', 'Twill cap'];
  const products = productNames
    .map((label, i) => ({ label, value: Math.round(revenue * (0.114 - i * 0.011) * (0.9 + rand() * 0.2)) }))
    .sort((a, b) => b.value - a.value);

  const people = ['Mara L.', 'Theo B.', 'Priya S.', 'Jonas K.', 'Ines M.', 'Wen Z.', 'Ade O.', 'Clara V.'];
  const statuses = ['Paid', 'Paid', 'Paid', 'Refunded', 'Paid', 'Pending', 'Paid', 'Paid'];
  const recent: Order[] = people.map((customer, i) => ({
    id: `#${48213 - i * 7 - Math.floor(rand() * 5)}`,
    customer,
    channel: names[Math.floor(rand() * names.length)],
    date: dateAt(DAYS - 1 - Math.floor(i / 3)),
    amount: Math.round((24 + rand() * 280) * 100) / 100,
    status: statuses[i],
  }));

  return {
    series: cur.map((value, i) => ({ date: dateAt(i), value })),
    prev,
    orders,
    revenue,
    prevRevenue,
    orderCount,
    prevOrderCount,
    aov: revenue / orderCount,
    prevAov: prevRevenue / prevOrderCount,
    refundRate: refunds / orderCount,
    prevRefundRate: prevRefunds / prevOrderCount,
    refundRates: refundsDaily.map((r, i) => r / orders[i]),
    channels,
    products,
    recent,
  };
}

const DATA = buildData();

function Kpi(props: { label: string; value: number; previous: number; format: (v: number) => string; spark: number[]; lowerIsBetter?: boolean }) {
  const ref = useCountUp<HTMLParagraphElement>(props.value, props.format);
  const d = delta(change(props.value, props.previous));
  const tone = props.lowerIsBetter && d.tone !== 'neutral' ? (d.tone === 'positive' ? 'negative' : 'positive') : d.tone;
  return (
    <article className="ux-card ro-kpi">
      <h2 className="ux-label">{props.label}</h2>
      <div className="ro-kpi__body">
        <p ref={ref} className="ux-num ro-kpi__value">
          {props.format(props.value)}
        </p>
        <Sparkline values={props.spark} />
      </div>
      <p className="ro-kpi__foot">
        <span className="ux-chip" data-tone={tone}>
          {d.text}
        </span>
        <span className="ro-kpi__vs">vs prior 90 days</span>
      </p>
    </article>
  );
}

const icon = (d: string) => (
  <svg viewBox="0 0 24 24">
    <path d={d} strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const NAV = [
  { label: 'Overview', href: '#overview', icon: icon('M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-3H4zM14 7h6V4h-6z'), current: true },
  { label: 'Orders', href: '#orders', icon: icon('M6 7h12l-1 12H7zM9 7a3 3 0 0 1 6 0') },
  { label: 'Products', href: '#products', icon: icon('M4 8l8-4 8 4-8 4zM4 8v8l8 4 8-4V8') },
  { label: 'Customers', href: '#customers', icon: icon('M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20a6 6 0 0 1 12 0M16 11a3 3 0 1 0 0-6M21 20a6 6 0 0 0-4-5.6') },
  { label: 'Settings', href: '#settings', icon: icon('M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19 12h2M3 12h2M12 3v2M12 19v2') },
];

// Paid is the normal case, so it stays quiet; only the exceptions get a colour.
const TONE: Record<string, 'negative' | 'warning' | undefined> = { Refunded: 'negative', Pending: 'warning' };

const COLUMNS: Column<Order>[] = [
  // On a phone the table keeps who, what state and how much; the order number hides first.
  { key: 'id', label: 'Order', hideBelow: 420 },
  { key: 'customer', label: 'Customer' },
  { key: 'channel', label: 'Channel', hideBelow: 560 },
  { key: 'date', label: 'Date', render: (o) => day(o.date, END), hideBelow: 420 },
  { key: 'status', label: 'Status', render: (o) => <span className="ux-chip" data-tone={TONE[o.status]}>{o.status}</span> },
  { key: 'amount', label: 'Amount', numeric: true, render: (o) => <span data-part-of="recent">{money(o.amount)}</span> },
];

export function RevenueOverview({ theme = 'dark' }: { theme?: 'dark' | 'light' }) {
  const d = DATA;
  return (
    <AppShell product="Fernlow" nav={NAV} title="Revenue" tools={<SampleBadge />} user={{ name: 'Ines Moreau' }} theme={theme}>
      <div className="ro" data-ui="revenue-overview">
        <section className="ro-kpis" aria-label="Key figures, last 90 days">
          <Kpi label="Revenue" value={d.revenue} previous={d.prevRevenue} format={fmtMoney} spark={d.series.map((p) => p.value)} />
          <Kpi label="Orders" value={d.orderCount} previous={d.prevOrderCount} format={fmtCount} spark={d.orders} />
          <Kpi label="Average order" value={d.aov} previous={d.prevAov} format={fmtMoney} spark={d.series.map((p, i) => p.value / d.orders[i])} />
          <Kpi label="Refund rate" value={d.refundRate} previous={d.prevRefundRate} format={fmtRate} spark={d.refundRates} lowerIsBetter />
        </section>

        <section className="ux-card ro-trend">
          <header className="ro-head">
            <h2 className="ro-title">Daily revenue</h2>
            <p className="ro-sub ro-keys">
              <span className="ro-key">Last 90 days</span>
              <span className="ro-key ro-key--prev">Previous 90 days</span>
            </p>
          </header>
          <AreaChart data={d.series} compare={d.prev} format={fmtMoneyCompact} formatValue={fmtMoney} label="Daily revenue, last 90 days" />
        </section>

        <section className="ux-card ro-split">
          <header className="ro-head">
            <h2 className="ro-title">Revenue by channel</h2>
          </header>
          <Donut slices={d.channels} format={fmtMoneyCompact} totalLabel="Revenue" id="channels" />
        </section>

        <section className="ux-card ro-rank">
          <header className="ro-head">
            <h2 className="ro-title">Top products</h2>
          </header>
          <BarList rows={d.products} format={fmtMoneyCompact} />
        </section>

        <section className="ux-card ro-orders">
          <header className="ro-head">
            <h2 className="ro-title">Recent orders</h2>
            <p className="ro-sub">
              Total <span className="ux-num" data-total-of="recent">{money(sum(d.recent.map((o) => o.amount)))}</span>
            </p>
          </header>
          <DataTable rows={d.recent} columns={COLUMNS} caption="Recent orders" rowKey="id" initialSort={{ key: 'date', dir: 'desc' }} />
        </section>
      </div>
    </AppShell>
  );
}
```

```css
/* src/screens/revenue-overview.css */
/* The screen is its own container: its layout answers to the width it actually has (the window
   minus the sidebar or rail), not to the window. Its children's queries below measure it. */
.ro {
  container-type: inline-size;
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: var(--ux-gap);
  max-width: 1280px;
}

.ro-kpis {
  grid-column: 1 / -1;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--ux-gap);
}

.ro-kpi {
  display: grid;
  gap: 10px;
}

.ro-kpi__body {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
}

.ro-kpi__value {
  flex: none;
  font-size: 28px;
  font-weight: 600;
  line-height: 1.1;
}

/* The sparkline takes the room the figure leaves, and gives way first. */
.ro-kpi__body .ux-spark {
  flex: 0 1 96px;
  min-width: 40px;
}

.ro-kpi__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.ro-kpi__vs {
  font-size: 11px;
  color: var(--ux-ink-3);
}

.ro-trend {
  grid-column: span 8;
}

.ro-split {
  grid-column: span 4;
  display: grid;
  grid-template-rows: auto 1fr;
}

/* The donut sits in the middle of whatever height the trend beside it gives the row. */
.ro-split .ux-donut {
  align-content: center;
}

.ro-rank {
  grid-column: span 4;
}

.ro-orders {
  grid-column: span 8;
}

.ro-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 4px 12px;
  margin-bottom: 14px;
}

.ro-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ux-ink);
}

.ro-sub {
  font-size: 12px;
  color: var(--ux-ink-3);
}

.ro-keys {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
}

.ro-key::before {
  content: '';
  display: inline-block;
  width: 14px;
  margin-right: 6px;
  vertical-align: middle;
  border-top: 2px solid var(--ux-s1);
}

.ro-key--prev::before {
  border-top: 1.5px dashed var(--ux-s4);
}

/* Widths below are the screen's own (the content area), not the window's. */
@container (max-width: 1100px) {
  .ro-trend,
  .ro-orders {
    grid-column: 1 / -1;
  }

  .ro-split,
  .ro-rank {
    grid-column: span 6;
  }

  /* Half a row is narrow and tall: the ring goes above its legend. */
  .ro-split .ux-donut {
    grid-template-columns: minmax(0, 1fr);
    justify-items: center;
  }
}

@container (max-width: 960px) {
  .ro-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@container (max-width: 700px) {
  .ro-split,
  .ro-rank {
    grid-column: 1 / -1;
  }

  /* A full row is wide again: ring and legend side by side. */
  .ro-split .ux-donut {
    grid-template-columns: 132px minmax(0, 1fr);
    justify-items: stretch;
  }
}

@container (max-width: 520px) {
  .ro-kpis {
    grid-template-columns: minmax(0, 1fr);
  }
}

@container (max-width: 400px) {
  .ro-split .ux-donut {
    grid-template-columns: minmax(0, 1fr);
    justify-items: center;
  }
}
```

## What makes it believable

- **Every figure has a source.** Revenue is the sum of the plotted series; orders come from revenue
  and a separate average-order-value series, so the average order is exactly revenue ÷ orders; the
  channel split takes the remainder in its last channel so it sums to the revenue to the dollar.
- **Deltas compare like with like:** the same 90 days before, from the same generator.
- **Refund rate is a cost**, so its fall shows as good news (`lowerIsBetter`). Its headline, its
  delta and its sparkline all come from the same daily refunds.
- **Nothing is round**, and the badge in the top bar says plainly that it's sample data.
- **`data-total-of`, `data-part-of`, `data-share-of`** mark the arithmetic, so the check can read
  the rendered numbers back and confirm it.
