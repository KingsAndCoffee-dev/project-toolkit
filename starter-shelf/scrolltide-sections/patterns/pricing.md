# A worked pricing section

Pricing is where a section stops being decoration and starts making claims: numbers, plans, what's
included. It has to be exact (prices come from the content file, computed, never typed twice), it
has to compare plans honestly, and the billing switch has to be a real control.

```ts
// src/sections/PricingPlans/content.ts
/** "Fernlow" and every price here are placeholders: replace them with the real product's. */
export const pricing = {
  product: 'Fernlow',
  title: 'Pick the plan that fits the team you have today',
  currency: 'USD',
  /** Yearly billing takes this much off the monthly price. */
  yearlyDiscount: 0.2,
  plans: [
    {
      id: 'solo',
      name: 'Solo',
      monthly: 0,
      blurb: 'For one person finding out if it fits.',
      features: ['3 active projects', 'Shared links', 'Community support'],
      cta: 'Start free',
    },
    {
      id: 'team',
      name: 'Team',
      monthly: 24,
      blurb: 'For a small team shipping every week.',
      features: ['Unlimited projects', 'Roles and permissions', 'Version history, 90 days', 'Email support, one business day'],
      cta: 'Start a 14-day trial',
      featured: 'Most teams pick this',
    },
    {
      id: 'studio',
      name: 'Studio',
      monthly: 64,
      blurb: 'For agencies running client work.',
      features: ['Everything in Team', 'Client workspaces', 'Version history, unlimited', 'Priority support'],
      cta: 'Talk to us',
    },
  ],
};
```

```tsx
// src/sections/PricingPlans/PricingPlans.tsx
'use client';

import { useId, useState } from 'react';
import { pricing } from './content';
import './pricing-plans.css';

type Period = 'monthly' | 'yearly';

export function PricingPlans({ onChoose }: { onChoose?: (planId: string, period: Period) => void }) {
  const [period, setPeriod] = useState<Period>('yearly');
  const name = useId();
  const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: pricing.currency, maximumFractionDigits: 0 });
  const perMonth = (monthly: number) => (period === 'yearly' ? Math.round(monthly * (1 - pricing.yearlyDiscount)) : monthly);

  return (
    <section className="pp" aria-labelledby={`${name}-title`}>
      <div className="pp__inner">
        <header className="pp__head">
          <p className="pp__eyebrow">Pricing</p>
          <h2 id={`${name}-title`} className="pp__title">
            {pricing.title}
          </h2>
          <fieldset className="pp__switch">
            <legend className="pp__sr">Billing period</legend>
            {(['monthly', 'yearly'] as const).map((p) => (
              <label key={p} className="pp__option">
                <input type="radio" name={name} value={p} checked={period === p} onChange={() => setPeriod(p)} className="pp__radio" />
                <span className="pp__option-text">
                  {p === 'monthly' ? 'Monthly' : `Yearly, save ${Math.round(pricing.yearlyDiscount * 100)}%`}
                </span>
              </label>
            ))}
          </fieldset>
        </header>

        <ul className="pp__plans">
          {pricing.plans.map((plan) => {
            const price = perMonth(plan.monthly);
            return (
              <li key={plan.id} className="pp__plan" data-featured={plan.featured ? '' : undefined}>
                {plan.featured && <p className="pp__badge">{plan.featured}</p>}
                <h3 className="pp__name">{plan.name}</h3>
                <p className="pp__blurb">{plan.blurb}</p>
                <p className="pp__price">
                  <span className="pp__amount">{price === 0 ? 'Free' : money.format(price)}</span>
                  {price > 0 && <span className="pp__per"> per seat / month</span>}
                </p>
                <p className="pp__billing">
                  {price === 0 ? 'No card needed' : period === 'yearly' ? `Billed ${money.format(price * 12)} a year per seat` : 'Billed monthly'}
                </p>
                <button type="button" className="pp__cta" onClick={() => onChoose?.(plan.id, period)}>
                  {plan.cta}
                </button>
                <ul className="pp__features" aria-label={`${plan.name} includes`}>
                  {plan.features.map((f) => (
                    <li key={f} className="pp__feature">
                      <svg className="pp__tick" viewBox="0 0 16 16" aria-hidden="true">
                        <path d="M3 8.5l3 3 7-7" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                      {f}
                    </li>
                  ))}
                </ul>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
```

```css
/* src/sections/PricingPlans/pricing-plans.css */
:where(.pp) {
  --pp-bg: #f2eee6;
  --pp-surface: #fbf9f5;
  --pp-ink: #15171c;
  --pp-muted: #5f646c;
  --pp-line: rgb(21 23 28 / 0.12);
  --pp-accent: #2e7dff;
  --pp-font: Inter, system-ui, sans-serif;
  --pp-font-mono: 'JetBrains Mono', ui-monospace, monospace;
}

.pp {
  container-type: inline-size;
  isolation: isolate;
  background: var(--pp-bg);
  color: var(--pp-ink);
  font-family: var(--pp-font);
  font-size: 15px;
  line-height: 1.5;
  letter-spacing: -0.01em;
  text-align: left;
}

.pp,
.pp *,
.pp *::before,
.pp *::after {
  box-sizing: border-box;
}

.pp :where(h1, h2, h3, h4, h5, h6, p, ul, ol, li, figure, blockquote, dl, dt, dd, form, fieldset, legend, label) {
  margin: 0;
  padding: 0;
  border: 0;
  font: inherit;
  color: inherit;
  letter-spacing: inherit;
  text-transform: none;
  text-align: inherit;
}

.pp :where(ul) {
  list-style: none;
}

.pp :where(a) {
  color: inherit;
  font: inherit;
  text-decoration: none;
  text-transform: none;
}

.pp :where(button, input, select, textarea) {
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: 0;
  background: none;
  font: inherit;
  color: inherit;
  letter-spacing: inherit;
  text-transform: none;
}

.pp__inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 96px clamp(20px, 5cqi, 56px);
}

.pp__head {
  display: grid;
  justify-items: start;
  gap: 18px;
  margin-bottom: 48px;
}

.pp__eyebrow {
  font: 500 13px/1 var(--pp-font-mono);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--pp-accent);
}

.pp__title {
  max-width: 20ch;
  font-size: clamp(30px, 4.6cqi, 52px);
  font-weight: 600;
  line-height: 1.02;
  letter-spacing: -0.035em;
}

.pp__sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

/* The billing switch: two real radio buttons styled as one segmented control. */
.pp__switch {
  display: inline-flex;
  padding: 4px;
  border: 1px solid var(--pp-line);
  border-radius: 999px;
  background: var(--pp-surface);
}

.pp__option {
  position: relative;
}

.pp__radio {
  position: absolute;
  inset: 0;
  margin: 0;
  opacity: 0;
  cursor: pointer;
}

.pp__option-text {
  display: inline-flex;
  align-items: center;
  min-height: 40px;
  padding: 0 18px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 500;
  color: var(--pp-muted);
  transition:
    background 250ms cubic-bezier(0.22, 1, 0.36, 1),
    color 250ms cubic-bezier(0.22, 1, 0.36, 1);
}

.pp__radio:checked + .pp__option-text {
  background: var(--pp-ink);
  color: var(--pp-surface);
}

.pp__radio:focus-visible + .pp__option-text {
  outline: 2px solid var(--pp-accent);
  outline-offset: 2px;
}

.pp__plans {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  align-items: start;
}

.pp__plan {
  position: relative;
  display: grid;
  gap: 12px;
  padding: 28px;
  border: 1px solid var(--pp-line);
  border-radius: 28px;
  background: var(--pp-surface);
}

.pp__plan[data-featured] {
  border-color: var(--pp-ink);
  box-shadow: 0 24px 48px -28px rgb(21 23 28 / 0.35);
}

.pp__badge {
  justify-self: start;
  padding: 6px 10px;
  border-radius: 999px;
  background: var(--pp-ink);
  color: var(--pp-surface);
  font: 500 11px/1 var(--pp-font-mono);
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.pp__name {
  font-size: 19px;
  font-weight: 600;
  letter-spacing: -0.02em;
}

.pp__blurb,
.pp__billing,
.pp__per {
  color: var(--pp-muted);
  font-size: 14px;
}

.pp__price {
  margin-top: 8px;
}

.pp__amount {
  font-size: 44px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.04em;
  font-variant-numeric: tabular-nums;
}

.pp__cta {
  min-height: 48px;
  margin-top: 6px;
  padding: 0 20px;
  border: 1px solid var(--pp-ink);
  border-radius: 999px;
  background: transparent;
  font-weight: 500;
  cursor: pointer;
  transition:
    background 200ms cubic-bezier(0.22, 1, 0.36, 1),
    color 200ms cubic-bezier(0.22, 1, 0.36, 1);
}

.pp__plan[data-featured] .pp__cta,
.pp__cta:hover {
  background: var(--pp-ink);
  color: var(--pp-surface);
}

.pp__cta:focus-visible {
  outline: 2px solid var(--pp-accent);
  outline-offset: 3px;
}

.pp__features {
  display: grid;
  gap: 10px;
  margin-top: 10px;
  padding-top: 18px;
  border-top: 1px solid var(--pp-line);
  font-size: 14px;
}

.pp__feature {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.pp__tick {
  flex: none;
  width: 16px;
  height: 16px;
  margin-top: 3px;
  color: var(--pp-accent);
}

@container (max-width: 820px) {
  .pp__plans {
    grid-template-columns: minmax(0, 1fr);
    max-width: 480px;
  }
}
```

## Rules

- **Prices are computed**, from one monthly number and one discount. A yearly price typed by hand
  drifts from the monthly one the first time someone edits either.
- **Say what the number means**: per seat, per month, billed yearly. "$19" alone is a claim nobody
  can check.
- **The switch is two radio buttons** in a `fieldset` with a `legend`: keyboard arrows, screen
  readers and forms all understand it for free. Default to the period you'd rather sell, and say the
  saving in words.
- **One featured plan at most**, marked in words ("Most teams pick this"), not only by colour.
- **Real prices only.** On a real product's page, every number comes from the user. A demo uses
  placeholders and says so in the content file.
