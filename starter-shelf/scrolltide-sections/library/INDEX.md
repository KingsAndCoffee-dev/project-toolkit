# The free section

One section from the Scrolltide library ships with this skill: the **complete source of a real,
shipped section**, written as a rebuild prompt and byte-identical to the library's copy. It's both a
section you can use and the clearest example of the format every library section follows: it adds
to an existing project without scaffolding anything, and namespaces everything it touches.

| File | Section | What it is | Stack |
|---|---|---|---|
| `drop-a-line.md` | Drop a Line · footer | A contact footer for a small studio: a light column with a pulsing availability pill, a headline with one italic serif word, a magnetic "Commission a button" pill, link columns; beside it a dark panel of drifting WebGL2 mesh-gradient light, a postcard sign-up and a giant word measured glyph by glyph | React 19, TypeScript, Tailwind v4, raw WebGL2; drops into Vite or Next.js |

## Using it

- **Follow the prompt as written.** It says "Add this to the project I already have": it adds files
  under `src/sections/SmallMachines/` and one `@import` line, and stops rather than overwrite anything.
- **Every class, token, keyframe and SVG id is namespaced `machines-`**, so it can't overwrite a host's
  `ink`, `font-display` or `.rise`. Keep the names.
- **The brand, email and links are placeholders** in its `content.ts`. Replace them before shipping.
- **Run `scripts/sectioncheck.mjs`** on the page you added it to, like any section.

Page: https://www.scrolltide.co/sections#s-drop-a-line
