# 100/100 Website Design & Revamp Best Practices

Standard for all new sites and local business revamps in `project-toolkit`.

## 1. First 5 Seconds (Above the Fold)
- **Say what you do + where** in the `<h1>` (e.g., *"Italian & Latin Bakery in West Tampa Since 1959"*).
- **Show real proof immediately:** street address, today's hours, and clickable `tel:` number.
- **Match the CTA to the trade** (never force a generic "Get a Quote" on every business):
  - **Food / Bakery:** *View Menu & Pre-Order* + *Call for Today's Case*
  - **24/7 Emergency (Towing, Locksmith):** *Call 24/7 Dispatch Now* + *ETA & Coverage*
  - **Drop-Off / Retail (Cleaners, Tailors):** *Drop-Off Hours & Turnaround*
  - **Home / Auto Trades (Plumbing, Appliance, Auto):** *Schedule Inspection / Fast Estimate*

## 2. Visual Craft & Brand Identity
- **Real logo mark** (custom SVG monogram or cleaned vector logo) using CSS color tokens (`var(--accent)`).
- **Trade-appropriate palette:** high-contrast surface/ink pairs, one primary accent, zero hardcoded hexes in components.
- **Zero pill/capsule shapes** (`border-radius: 6px` max on buttons, cards, and badges).
- **Real imagery & specifics:** name actual signature products, technicians, and neighborhood landmarks — never generic AI placeholder copy.

## 3. Trust, Proof & Objections
- **Local Google Reviews:** 3 specific, attributed review snippets mentioning real products/staff.
- **About Section:** Founded year, family/veteran/local ownership, and neighborhood roots.
- **FAQ Accordion:** Native `<details>` / `<summary>` answering the top 2–4 real buyer objections (turnaround, pricing, warranty, parking/pickup).

## 4. Motion, Speed & Technical 100/100
- **Scroll-tied polish:** GPU-only `transform` parallax + `IntersectionObserver` reveals, always wrapped in `@media (prefers-reduced-motion: reduce)`.
- **Performance:** Zero external bloat, `< 100 KB` initial payload, `loading="lazy"` on below-the-fold images.
- **SEO & Local Schema:** `<title>`, `<meta name="description">`, single `<h1>`, `viewport` meta, and `LocalBusiness` JSON-LD.
- **Toolkit Gate:** Must pass `ui_check.py` (0 hardcoded colors, 0 pill shapes, 0 overflow).
