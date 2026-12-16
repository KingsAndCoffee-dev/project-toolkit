# Checking a screen

An application screen fails in quiet ways a screenshot hides: grey text nobody can read, a number
cut off at a narrower width, a focus ring that isn't there, totals that don't match their rows.
Check for each of them directly.

## 1. Prepare the screen

- Render it as it ships: real fonts, generated or real data, the sample-data badge if it applies.
- **Mark the arithmetic:** `data-total-of="key"` on each total, `data-part-of="key"` on each of its
  parts, `data-share-of="key"` on each displayed percentage of the same whole. The script reads the
  rendered numbers back, compact formats like `$48.2K` included, and allows for the rounding each
  number shows.
- If the screen has a light and a dark theme, check both: render each (a query parameter or two demo
  pages) and run the script on each.

## 2. Run it

```bash
# a running dev server
node <skill>/scripts/uicheck.mjs http://localhost:5173 ui-shots
# a build output, served for you
node <skill>/scripts/uicheck.mjs dist ui-shots
```

Run it from the project folder so it finds the project's Playwright
(`npm i -D playwright && npx playwright install chromium` if needed). It writes full-page shots at
1440, 1024, 768 and 390 wide and `report.json`.

## 3. Blocking: fix all of these

- **Totals that aren't the sum of their parts; shares that don't sum to 100%.** Compute them from the
  same data (`patterns/data.md`), and round shares with `shares()`.
- **Text under 3:1 contrast.** Fails WCAG at every size.
- **Text cut off with no ellipsis**, at any width: give it room, wrap it, or truncate it properly.
- **A keyboard focus stop with no visible ring.**
- **Sideways scroll** at any width (the report names the widest element).
- Script errors.

## 4. Read the notes

- **Small text between 3:1 and 4.5:1.** WCAG AA asks 4.5:1 below 24px. Muted labels drift here; nudge
  the token, not each element.
- **Numbers without tabular figures.** Columns of them won't line up.
- **Truncated text with no way to read it.** Add a `title`, or make the row open.
- **Tap targets under 24px** on a phone.
- **A box that scrolls sideways** (usually a table on a phone). Allowed, but hide its least important
  columns first so the ones that matter stay in view.
- **Not exactly one `<h1>`; heading levels that skip.**
- **Custom properties on `:root`.** Scope the tokens to the screen's root (`patterns/tokens.md`).
- **Animations under reduced motion.**

## 5. Look

Open each width's shot full size:

- **1440:** does the screen answer its question in the first glance, top-left to bottom-right?
- **1024 and 768:** does the sidebar become a rail, and do cards reflow rather than squeeze?
- **390:** is the navigation at the bottom, the headline figures readable, the table showing its most
  important columns?
- **Everywhere:** do the numbers look real (no round figures), and does every chart start at zero?

A full-page shot draws a fixed bar (the phone's bottom navigation) where the first screen ended,
part-way down the image rather than at its foot. That's the screenshot, not the layout.

## What to report

The screen's files and how to mount it, what data it expects (or which sample data it generates),
the themes it supports, what the check found and what you changed, and anything that still needs
real data to be true.
