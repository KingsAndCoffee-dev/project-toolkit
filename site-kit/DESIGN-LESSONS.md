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

## Glow, not boxes (dark screens)
Starter: `patterns/glow-not-boxes.html`. Learned taking the boxes out of a whole desktop app.
- **Ask of every filled rectangle: must people notice this button?** If not, it loses the box. Then the few left really stand out.
- **Count before and after** with `tools/box_map.cjs`; nested boxes hide in rows, fields and chips you stop seeing.
- **Lists of choices stay dark until you point at one.** Light on all of them just draws the boxes again.
- **Warm the light toward the brand.** Plain white at low strength reads as grey smudge.
- **A bar over a textured page needs the color you see there,** measured from a picture, or it shows as a slab.
- **A button floating over content still needs a backing.** Feather it in the page color, or words tangle underneath.
- **Show looks on real screens, side by side** (`template/compare-looks.html`). People choose in seconds.

## Images and characters
- **Don't trap characters in circles.** Circles crop feet and heads and look like avatars. Let them stand free.
- **Render stills with a transparent background** so they sit on any section color, on phones too.
- **Light softly.** Bright, flat key light washes out whites. Lower exposure, warm key, cool rim, soft room light
  (the defaults in `live3d`).
- **Keep a picture fallback for every 3D scene.** It shows first, and stays for reduced motion, data saver and low battery.

## Layout
- **Check phones for empty gaps.** Pinned (sticky) sections often leave a screen of blank space on phones:
  use `height:100svh` on the hero and start pinned content at the top on small screens.
- **Nothing overflows its box** at 375, 768, 1280 and 1440 wide. Use `minmax(0,1fr)` and `min-width:0` in grids.
- **No pill shapes;** colors come from named tokens (the toolkit's ROAST check enforces both).
- **Sliding word bands must end with the last word fully visible** (`patterns/word-band.js`).

## Forms that convert
See the checklist in `README.md`. In short: taps first, save the lead early, everything else optional.
