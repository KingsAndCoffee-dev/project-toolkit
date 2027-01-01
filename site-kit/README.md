# LATTE ART — site kit

Pieces for building a marketing site mockup that converts and looks alive, then moving it to a host.
Everything is generic: rename the tokens, services and models for your project.
Bring your own 3D models (ones you made or have the rights to); the kit ships none.

| Piece | File | What it does |
| --- | --- | --- |
| **Live 3D** | `live3d/src/live3d.js` | Swaps pictures for real animated 3D models (`data-scene`), or plays one scene per step (`data-steps`) |
| **Squeeze** | `live3d/compress.sh` | Shrinks `.glb` models 5–10x and makes copies that load from a local file |
| **Stills** | `live3d/render/` | Renders the fallback pictures (transparent PNGs) from the same scene settings |
| **Auto-finish scroll** | `patterns/auto-finish-scroll.js` | Scroll-driven animation that plays itself out if the visitor stops, with optional pauses |
| **Lead-first form** | `patterns/lead-first-form.html` | Quick taps → name + phone (lead saved) → optional extras |
| **Wix hand-off** | `addons/wix-velo/` | Page code + backend that save form leads into a Wix collection |
| **Word band** | `patterns/word-band.js` | Big sliding row of words that always ends with the last word fully on screen |
| **Float hero** | `patterns/float-hero.css` | Gently bobbing hero images, balanced left/right, safe with scroll motion |
| **Glow, not boxes** | `patterns/glow-not-boxes.html` | Dark app controls without boxes: pools of light, sliding-line tabs, lit fields, glass knobs, feathered popups |
| **Compare looks** | `template/compare-looks.html` | Flip between design directions on the same real screens |
| **Design lessons** | `DESIGN-LESSONS.md` | Calm hero, balance, no circle crops, soft lighting, phone gaps |
| **Generic template** | `template/index.html` | Brand-free starter page with four brand presets (trust, playful, bold, premium); gallery `template/presets.html`. Rules: `python3 tools/design_library.py brief generic` |
| **Testing** | `TESTING.md` | Overflow/overlap checks and the gotchas that waste time |

## Setup (once)
```bash
cd toolkit/site-kit/live3d
npm install
```
Installs three.js, Vite and gltf-transform into this folder only.

## Live 3D, step by step
1. **Shrink models:** `sh compress.sh path/to/source-models your-site/assets/models`
2. **Build the script:** `npm run build` → copy `dist/live3d.js` into your site, e.g. `assets/vendor/`.
3. **Mark up** each picture you want live (keep the `<img>`: it is the fallback):
   ```html
   <div class="stage" data-scene='{"cam":[0,1.3,5],"look":[0,0.9,0],"fov":30,
        "cast":[{"id":"robot","clip":"Idle","at":[0,0,0]}]}'><img src="robot.png" alt=""></div>
   ```
4. **CSS:**
   ```css
   .stage{position:relative}
   canvas.live3d{position:absolute;inset:0;width:100%;height:100%}
   .is-3d>img{visibility:hidden}
   ```
5. **Add** `<script src="assets/vendor/live3d.js" defer></script>`, plus `window.LIVE3D_CONFIG` if models live elsewhere.
6. **Step scenes:** put `data-steps='[scene1,scene2,scene3]'` on one element and call
   `Live3D.steps(progress)` from your scroll code (works with `autoFinish`).
   Give cast members `enter`, `path`/`along`, `clipAt`, `showAt` or `scaleIn` so the action happens in time with each step.
7. **Fallback pictures:** list the same scenes in `render/shots.json`, run
   `python3 render/serve.py --models your-site/assets/models --out your-site/assets/stills`,
   then open http://127.0.0.1:8791/.

### Built-in guards
- Pictures stay for reduced motion, no WebGL2, data saver, or a battery under 20% that is not charging.
- Scenes load only when they scroll near, and draw only while on screen.
- Phones draw at a lower resolution without antialiasing.

### Budgets
- Aim for **under 5 MB of models per page**, and under 1 MB per character after `compress.sh`.
- Check the "Network" panel: the page should be usable before any `.glb` loads.

## Form checklist (sales)
- [ ] Step 1 is taps only and finishes in about 10 seconds.
- [ ] The lead (name + phone) is saved **before** any optional question.
- [ ] "Not sure / flexible" exists for dates.
- [ ] Consent sits by the button; no pre-ticked boxes.
- [ ] Every required field is marked, and errors say how to fix it.
- [ ] Optional fields say "(optional)".

## Moving to Wix
1. Create a **Leads** CMS collection with visitor access off.
   Fields: title, phone, email, service, timing, zip, notes, stage, source, consentToContact.
2. Backend: paste `addons/wix-velo/backend/leads.web.js`.
3. Page: add an **HTML embed** named `leadForm`, paste the form's HTML, and add `addons/wix-velo/page.js` as page code.
4. Alerts: Automations → "Leads item added" → email yourself.
5. Live 3D on Wix: upload the `.glb` files (Media Manager or a CDN), set `LIVE3D_CONFIG.base` to that URL, and use an HTML embed or custom element.

**Test in Wix preview before publishing.**
