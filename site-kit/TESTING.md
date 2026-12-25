# Testing a site mockup

Paste these into the browser console (or an automated browser) on the page under test.

## Serve it, don't open it
Browsers block modules and model files on `file://`. Serve the folder:
`python3 -m http.server 8000 --bind 127.0.0.1` → http://127.0.0.1:8000/

## Nothing runs off the screen
```js
[...document.querySelectorAll('main *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1)
  .map(e => e.tagName + '.' + e.className).slice(0, 10)          // expect []
document.scrollingElement.scrollWidth === innerWidth             // expect true
```
Run at 375×812, 768×1024, 1280×800 and 1440×900.

## Two things don't overlap
```js
const a = document.querySelector('.float--lg').getBoundingClientRect(), b = document.querySelector('#form').getBoundingClientRect();
a.bottom <= b.top || a.top >= b.bottom || a.right <= b.left || a.left >= b.right   // expect true
```

## Gotchas
- **Smooth-scroll libraries (Lenis etc.) ignore `scrollIntoView`/`scrollTo`.** Use the library:
  `window.__lenis.scrollTo(el, { offset: -80 })` (expose the instance on `window` in mockups).
- **Hidden or background tabs slow timers to a crawl.** Bring the tab to the front before timing animations.
- **Screenshots taken right after load catch fade-ins half done.** Wait 1–2 s, or check computed opacity.
- **Hidden windows freeze entrance animations on frame one,** so pictures come out blank. Jump them to the end first:
  `document.getAnimations().filter(a => isFinite(a.effect.getComputedTiming().endTime)).forEach(a => a.finish())`
- **Test at the real address.** `/page.html` can lay out differently from `/page` when the app reads its own path.
- **Rebuilding replaces the output folder,** so a server started inside the old one hangs. Restart it after each build.
- **Browsers cache images.** After re-rendering a picture, add `?v=2` or hard-reload before judging it.
- **`[hidden]` loses to `display:grid/flex` rules.** Add `[hidden]{display:none!important}`.
- **Auto-play animations:** test both scrolling through and stopping mid-way (it should finish on its own).

## Forms
Click through every path: empty submit (clear error), bad phone/ZIP/email, back button, optional step skipped,
optional step filled. Confirm the lead is sent at the step-2 button, before any optional question.
