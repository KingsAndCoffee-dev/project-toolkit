# Design lessons (site kit)

Learned building a real service-business site. Each one is a rule plus the reason.

## Calm, trustworthy hero
- **One message, two actions.** Headline + a primary and secondary button. Nothing else competes.
- **Add a calm line under the buttons** that answers the visitor's worry in plain words
  (e.g. "Free quote. Clear prices. Real people who answer."). Reduces anxiety, raises clicks.
- **Balance the weight.** One big image on one side needs a smaller partner on the other, placed higher
  (`patterns/float-hero.css`). Same motion direction for both: opposite motions feel busy.
- **Motion is gentle or none.** Slow bob (≈7 s), slow drift. Respect `prefers-reduced-motion`.
- **Cut counters and filler** ("01 / 03", decorative squiggles) unless they help someone decide.

## Images and characters
- **Don't trap characters in circles.** Circles crop feet and heads and look like avatars. Let them stand free.
- **Render stills with a transparent background** so they sit on any section color, on phones too.
- **Light softly.** Bright, flat key light washes out whites. Lower the exposure. Use a warm key, cool rim and soft room light
  (the defaults in `live3d`).
- **Keep a picture fallback for every 3D scene.** It shows first, and stays for reduced motion, data saver and low battery.

## Layout
- **Check phones for empty gaps.** Pinned (sticky) sections often leave a screen of blank space on phones:
  use `height:100svh` on the hero.
  On small screens, start pinned content at the top.
- **Nothing overflows its box** at 375, 768, 1280 and 1440 wide. Use `minmax(0,1fr)` and `min-width:0` in grids.
- **No pill shapes;** colors come from named tokens (the toolkit's ROAST check enforces both).
- **Sliding word bands must end with the last word fully visible** (`patterns/word-band.js`).

## Forms that convert
See the checklist in `README.md`. In short: taps first, save the lead early, everything else optional.
