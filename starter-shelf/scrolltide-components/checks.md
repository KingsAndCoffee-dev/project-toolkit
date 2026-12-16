# Checking a component

A component is checked in every state a visitor can put it in, not in the one screenshot that
looks good. Build a small demo page, mark each component's root, run the script, then look.

## 1. The demo page

The demo is a stage, separate from the component's files:

- Each component sits in a wrapper with `data-component="name"`. That's what the script finds.
- Put the component on the background it's designed for, at a realistic size.
- Global stage styles (`body`, fonts) live in the demo's own stylesheet, never the component's.
- If the component has variants (sizes, themes, disabled), show each one.

## 2. Run it

```bash
# a running dev server
node <skill>/scripts/componentcheck.mjs http://localhost:5173 component-shots
# a build output, served for you
node <skill>/scripts/componentcheck.mjs dist component-shots
# one component, slower settling, no drag gesture
node <skill>/scripts/componentcheck.mjs dist component-shots --only goo-button --wait 900 --no-drag
```

Run it from the project folder, so it finds the project's Playwright
(`npm i -D playwright && npx playwright install chromium` if it isn't there). Per component it
photographs: `rest`, `hover`, `press`, `drag`, `focus`, `phone` (after a tap), `reduced` and, for
WebGL, `after-context-loss`. It writes `report.json` and exits 1 when something is blocking.

No browser at all? Say so, and walk through the lists below by reading the code. Never report a
visual check you didn't do.

## 3. Blocking: fix all of these

- Script errors, console errors, failed requests.
- **Keyboard focus that lands but shows nothing** (no `:focus-visible` style).
- **A WebGL component that stays blank after a context loss.** The script loses and restores the
  context and compares the canvas before and after.
- A component wider than a 390px phone, or a demo page that scrolls sideways.
- No `data-component` on the page (nothing was checked).

## 4. Read the notes

They aren't failures, but each one needs a decision:

- **Global selectors.** In the demo's stylesheet that's fine; in the component's it's a leak. The
  report names the stylesheet.
- **Tab never reaches it.** Right for decoration (a field, a glow); wrong for anything you can use.
- **Still moves under reduced motion.** Stop ambient loops; keep only what the visitor drives.
- **Keeps animating off screen.** Pause the loop (`patterns/loop.md`).
- **Touch targets under 24px.** Pad the hit area.
- **Hover changes nothing.** Fine for a control whose answer is the press; odd for a card that
  should respond.

## 5. Look at every picture

For each component, put the shots side by side and ask:

- **Rest:** does it read as finished before anyone touches it?
- **Hover → press:** is the press clearly different from the hover, and does it feel like weight
  (squash, dip, darker) rather than just a colour swap?
- **Drag:** does the content follow the pointer, and does nothing else on the page move?
- **Focus:** is the ring obvious against this background?
- **Phone:** does the tap give feedback, and is nothing stuck in a hover state?
- **Reduced:** is the final state shown, complete, with nothing half-revealed?
- **After context loss:** identical to rest?

## 6. By hand, briefly

The script can't judge these; take a minute on each:

- **Keyboard flow.** Tab through it. Can you do everything a mouse can (arrows on a rail, Escape
  on a menu)? Does focus come back where it started when something closes?
- **Names.** Do icon buttons announce something useful ("Next slide", not "button")?
- **Fast input.** Flick hard, double-click, drag off the edge and release outside. Nothing should
  jump, stick or fire twice.

## What to report

The component's files and props, the shots that show it best (rest and its signature moment), what
the script flagged and what you changed, how far it bleeds past its box, and the fonts the host
must load.
