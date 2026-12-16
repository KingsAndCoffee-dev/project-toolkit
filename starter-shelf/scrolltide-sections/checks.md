# Checking a section

A section is only finished when it survives a page it's never seen. Check it that way.

## 1. The demo page

- Put each section on a page the way a host would: stacked, full width, one after another.
- Mark each section's root with `data-section="name"`. Its first class is taken as its prefix.
- Keep the demo's own stylesheet to `html`, `body` and demo-only classes. Anything else there shows
  up in the report as a global rule.

## 2. Run it

```bash
# a running dev server (best: each stylesheet stays a separate file, so the report can name it)
node <skill>/scripts/sectioncheck.mjs http://localhost:5173 section-shots
# a build output, served for you
node <skill>/scripts/sectioncheck.mjs dist section-shots
# one section
node <skill>/scripts/sectioncheck.mjs dist section-shots --only footer
```

Run it from the project folder, so it finds the project's Playwright
(`npm i -D playwright && npx playwright install chromium` if needed). It writes shots at 1440, 768
and 390 wide, one inside the hostile host, and `report.json`.

## 3. What it does

**In: a hostile host.** It records the computed style of every element inside each section, then
injects the kind of global CSS real sites ship (element styles for headings, paragraphs, links,
buttons and inputs; a `content-box` reset; a 20px root font size; `:root` tokens named `--bg`,
`--ink`, `--accent`, `--font-display`; `.container`, `.btn`, `.card`) and records them again. Any
change is listed, element by element.

**Out: rules that reach the host.** It puts a set of host elements on the page, outside every section,
and finds every stylesheet rule that matches them. A rule that matches both a host element and the
section's own elements is a leak. It also lists generic class names inside sections, unprefixed
`:root` custom properties and unprefixed keyframes.

**Around it:** sideways scroll at 768 and 390, the smallest rendered text on a phone (transform scale
included), tap targets under 24px, content still faded when it's on screen or at the end of the page,
and motion that keeps running under reduced motion.

## 4. Blocking: fix all of these

- **A hostile host restyles it.** Each listed property is something the section inherits or leaves
  to element defaults. Fix it in the scoped reset (`patterns/scoping.md`), not by adding `!important`.
- **It changes size inside a hostile host.**
- **A rule styles the host's own elements as well as the section's.** Scope it to the section's classes.
- **Text under 11px on a 390px phone**: a poster without a phone layout.
- **Content stays hidden under reduced motion.**
- Sideways scroll; script errors; failed requests.

## 5. Read the notes

- Global rules that reach host elements but no section: fine in the demo's stylesheet, a leak anywhere else.
- `:root` custom properties and keyframes without the section's prefix.
- Generic class names inside a section.
- Content still faded on screen or at the end of the page: a `cover` range that should be `entry`.
- Motion under reduced motion.

## 6. Look

Open the `-1440`, `-768`, `-390` and `-in-hostile-host` shots side by side. The hostile-host shot
should be indistinguishable from the clean one. At 390, does the section read as designed for a phone
rather than squeezed? Do the section's edges meet the sections above and below cleanly?

## What to report

The section's files, where it renders, its prefix and tokens (so the host can restyle it), what the
host must connect (forms), the fonts it expects, what the check found and what you changed.
