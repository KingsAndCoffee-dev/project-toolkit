#!/usr/bin/env node
// uicheck: reviews an application screen the way its users will meet it. At 1440, 1024, 768 and 390
// wide it looks for sideways scroll and text cut off mid-word; at full width it reads every text
// element's contrast (SVG chart text included), checks numbers use tabular figures, walks the
// keyboard focus, and reads the rendered numbers back to confirm that totals equal their parts and
// that shares sum to 100.
//
//   node uicheck.mjs <url | demo.html | folder> [out-dir]
//
//   Mark the arithmetic on the screen:  data-total-of="key" on a total, data-part-of="key" on each
//   part, data-share-of="key" on each displayed percentage of the same whole.
//
// Needs Playwright in the project (npm i -D playwright && npx playwright install chromium);
// with only playwright-core installed it drives an installed Chrome or Edge.
// Exit code 1 when something blocking turned up.
import { createReadStream, existsSync, mkdirSync, statSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { basename, dirname, extname, join, resolve, sep } from 'node:path';
import { pathToFileURL } from 'node:url';

/* ------------------------------------------------------------ arguments */

const argv = process.argv.slice(2);
const positional = argv.filter((a) => !a.startsWith('--'));
if (!positional[0]) {
  console.log('usage: node uicheck.mjs <url | demo.html | folder> [out-dir]');
  process.exit(2);
}
const target = positional[0];
const outDir = resolve(positional[1] ?? 'ui-shots');

/* ------------------------------------------------------------ browser + server */

async function loadChromium() {
  for (const base of [join(process.cwd(), 'noop.js'), import.meta.url]) {
    for (const name of ['playwright', 'playwright-core']) {
      try {
        const mod = await import(pathToFileURL(createRequire(base).resolve(name)).href);
        const chromium = mod.chromium ?? mod.default?.chromium;
        if (chromium) return chromium;
      } catch {}
    }
  }
  return null;
}

async function launch(chromium) {
  const args = ['--enable-gpu', '--ignore-gpu-blocklist'];
  let last;
  for (const opts of [{ args }, { channel: 'chrome', args }, { channel: 'msedge', args }]) {
    try {
      return await chromium.launch(opts);
    } catch (e) {
      last = e;
    }
  }
  throw last;
}

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp',
  '.woff2': 'font/woff2', '.woff': 'font/woff',
};

function serve(root) {
  const base = resolve(root);
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://local').pathname);
    let file = resolve(base, '.' + path);
    if (file !== base && !file.startsWith(base + sep)) return res.writeHead(403).end();
    if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
    if (!existsSync(file) && !extname(path)) file = join(base, 'index.html');
    if (!existsSync(file)) return res.writeHead(404).end();
    res.writeHead(200, { 'Content-Type': TYPES[extname(file).toLowerCase()] ?? 'application/octet-stream' });
    createReadStream(file).pipe(res);
  });
  return new Promise((ok) => server.listen(0, '127.0.0.1', () => ok(server)));
}

async function resolveTarget(t) {
  if (/^https?:\/\//.test(t)) return { url: t, server: null };
  const p = resolve(t);
  if (!existsSync(p)) throw new Error(`not found: ${t}`);
  const isDir = statSync(p).isDirectory();
  const server = await serve(isDir ? p : dirname(p));
  return { url: `http://127.0.0.1:${server.address().port}/${isDir ? '' : encodeURIComponent(basename(p))}`, server };
}

const pause = (ms) => new Promise((r) => setTimeout(r, ms));

/* ------------------------------------------------------------ in-page audits */

const SIDEWAYS = () => {
  window.scrollTo(99999, window.scrollY);
  const x = window.scrollX;
  window.scrollTo(0, window.scrollY);
  if (!x) return null;
  const vw = document.documentElement.clientWidth;
  const clipped = (el) => {
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) if (getComputedStyle(a).overflowX !== 'visible') return true;
    return false;
  };
  return [...document.querySelectorAll('body *')]
    .filter((el) => el.getBoundingClientRect().right > vw + 1 && !clipped(el))
    .slice(0, 4)
    .map((el) => `<${el.tagName.toLowerCase()}${typeof el.className === 'string' && el.className ? '.' + el.className.split(' ')[0] : ''}>`);
};

/** Text that is cut off: clipped mid-word, or truncated with no way to read the rest. */
const CLIPPED = () => {
  const cut = [];
  const silent = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!(el instanceof HTMLElement) || !el.textContent.trim() || el.children.length > 3) continue;
    if (el.scrollWidth <= el.clientWidth + 1 || el.clientWidth <= 1 || el.clientHeight <= 1) continue; // 1px boxes are visually hidden on purpose
    const cs = getComputedStyle(el);
    if (!/hidden|clip/.test(cs.overflowX)) continue;
    const name = `<${el.tagName.toLowerCase()}${el.className ? '.' + String(el.className).split(' ')[0] : ''}> "${el.textContent.trim().slice(0, 32)}"`;
    if (cs.textOverflow === 'ellipsis') {
      if (!el.closest('[title]') && !el.getAttribute('aria-label')) silent.push(name);
    } else if (el.closest('table, ul, ol, p, span, a, button, h1, h2, h3, td, th, label, dd, dt, li')) cut.push(name);
  }
  return { cut: cut.slice(0, 6), silent: silent.slice(0, 6) };
};

/** WCAG contrast for every visible text element, HTML and SVG. */
const CONTRAST = () => {
  // Computed colours come back as rgb(), but also as color(srgb 0.95 0.94 0.93 / 0.88) (from
  // color-mix) or oklch(). A 1px canvas turns any of them into 0-255 sRGB channels.
  const cx = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const parse = (c) => {
    if (!c || c === 'none' || c.startsWith('url') || !CSS.supports('color', c)) return null;
    cx.clearRect(0, 0, 1, 1);
    cx.fillStyle = c;
    cx.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = cx.getImageData(0, 0, 1, 1).data;
    return { r, g, b, a: a / 255 };
  };
  const lin = (v) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  const L = (c) => 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
  const over = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 });
  const background = (el) => {
    const layers = [];
    for (let a = el; a; a = a.parentElement) {
      if (a instanceof SVGElement && a.tagName !== 'svg') continue;
      const cs = getComputedStyle(a);
      if (cs.backgroundImage !== 'none' && !/gradient/.test(cs.backgroundImage)) return null; // a picture: can't know
      const c = parse(cs.backgroundColor);
      if (c && c.a > 0) {
        layers.push(c);
        if (c.a >= 1) break;
      }
    }
    let bg = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
    return bg;
  };
  const fails = [];
  const weak = [];
  let checked = 0;
  for (const el of document.querySelectorAll('body *')) {
    const direct = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!direct) continue;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (r.width === 0 || cs.visibility === 'hidden' || +cs.opacity === 0 || el.closest('[aria-hidden="true"]:not(svg *)') || el.closest(':disabled')) continue;
    if (r.width <= 1 || r.height <= 1) continue; // visually hidden text
    const fg = parse(el instanceof SVGElement ? cs.fill : cs.color);
    const bg = background(el);
    if (!fg || !bg) continue;
    const ink = over(fg, bg);
    const [hi, lo] = [L(ink), L(bg)].sort((a, b) => b - a);
    const ratio = (hi + 0.05) / (lo + 0.05);
    const size = parseFloat(cs.fontSize);
    const large = size >= 24 || (size >= 18.66 && +cs.fontWeight >= 700);
    checked++;
    const name = `<${el.tagName.toLowerCase()}> "${el.textContent.trim().slice(0, 24)}" ${ratio.toFixed(2)}:1 at ${Math.round(size)}px`;
    if (ratio < 3) fails.push(name);
    else if (!large && ratio < 4.5) weak.push(name);
  }
  return { checked, fails: fails.slice(0, 8), failCount: fails.length, weak: weak.slice(0, 6), weakCount: weak.length };
};

/** Numbers that should line up in columns, set without tabular figures. */
const TABULAR = () => {
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    const text = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').trim();
    if (!/\d.*\d.*\d/.test(text) || !/^[\s$€£¥#%+\-−.,:/0-9KMBkmb]+$/.test(text)) continue;
    const r = el.getBoundingClientRect();
    if (!r.width) continue;
    if (!/tabular-nums/.test(getComputedStyle(el).fontVariantNumeric)) out.push(`<${el.tagName.toLowerCase()}> "${text.slice(0, 18)}"`);
  }
  return out;
};

/** Reads displayed numbers back and checks the marked arithmetic. */
const ARITHMETIC = () => {
  const read = (s) => {
    const t = s.replace(/−/g, '-').replace(/[^\d.,\-KMBkmb%]/g, '');
    const m = t.match(/(-?[\d,]*\.?\d+)([KMBkmb]?)/);
    if (!m) return null;
    const digits = m[1].replace(/,/g, '');
    const decimals = digits.includes('.') ? digits.split('.')[1].length : 0;
    const mult = { k: 1e3, m: 1e6, b: 1e9 }[m[2].toLowerCase()] ?? 1;
    return { value: parseFloat(digits) * mult, half: (10 ** -decimals * mult) / 2 };
  };
  const keys = new Set([...document.querySelectorAll('[data-total-of], [data-part-of], [data-share-of]')].map((e) => e.dataset.totalOf ?? e.dataset.partOf ?? e.dataset.shareOf));
  const results = [];
  for (const key of keys) {
    const total = document.querySelector(`[data-total-of="${key}"]`);
    const parts = [...document.querySelectorAll(`[data-part-of="${key}"]`)].map((e) => read(e.textContent)).filter(Boolean);
    const shares = [...document.querySelectorAll(`[data-share-of="${key}"]`)].map((e) => read(e.textContent)).filter(Boolean);
    if (total && parts.length) {
      const t = read(total.textContent);
      const s = parts.reduce((a, p) => a + p.value, 0);
      const slack = t.half + parts.reduce((a, p) => a + p.half, 0);
      results.push({ key, kind: 'total', shown: t.value, sum: +s.toFixed(4), ok: Math.abs(t.value - s) <= slack + 1e-9 });
    }
    if (shares.length) {
      const s = shares.reduce((a, p) => a + p.value, 0);
      results.push({ key, kind: 'shares', sum: +s.toFixed(4), ok: Math.abs(s - 100) < 1e-6 });
    }
  }
  return results;
};

/* ------------------------------------------------------------ main */

const chromium = await loadChromium();
if (!chromium) {
  console.error('Playwright is not installed. In the project folder run:\n  npm i -D playwright && npx playwright install chromium');
  process.exit(2);
}
mkdirSync(outDir, { recursive: true });
const { url, server } = await resolveTarget(target);
let browser;
try {
  browser = await launch(chromium);
} catch (e) {
  console.error(`Could not start a browser (${String(e.message).split('\n')[0]}). Run: npx playwright install chromium`);
  server?.close();
  process.exit(2);
}

const blocking = [];
const notes = [];
const report = { url, at: new Date().toISOString(), widths: {} };

async function open(options) {
  const context = await browser.newContext({ deviceScaleFactor: 1, ...options });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e.message).slice(0, 240)));
  page.on('console', (m) => m.type() === 'error' && !/favicon/.test(m.location()?.url ?? '') && errors.push(m.text().slice(0, 240)));
  await page.goto(url, { waitUntil: 'load', timeout: 45000 });
  await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
  await page.evaluate(() => document.fonts?.ready).catch(() => {});
  // Let count-ups and draw-ins finish: they run on first view.
  await page.evaluate(async () => {
    for (let y = 0; y <= document.documentElement.scrollHeight; y += innerHeight * 0.6) {
      window.scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 120));
    }
    window.scrollTo(0, 0);
  });
  await pause(1800);
  return { context, page, errors };
}

try {
  for (const [width, height, phone] of [
    [1440, 900, false],
    [1024, 768, false],
    [768, 1024, true],
    [390, 844, true],
  ]) {
    const v = await open({ viewport: { width, height }, isMobile: phone, hasTouch: phone });
    const w = (report.widths[width] = {});
    await v.page.screenshot({ path: join(outDir, `ui-${width}.png`), fullPage: true });
    const sideways = await v.page.evaluate(SIDEWAYS);
    if (sideways) blocking.push(`[${width}px] the screen scrolls sideways; wider than the viewport: ${sideways.join(', ') || 'unknown'}`);
    const clipped = await v.page.evaluate(CLIPPED);
    if (clipped.cut.length) blocking.push(`[${width}px] text cut off with no ellipsis: ${clipped.cut.join('; ')}`);
    if (clipped.silent.length) notes.push(`[${width}px] truncated with no way to read the full value (add a title): ${clipped.silent.join('; ')}`);
    // Allowed (a box that scrolls sideways is better than a page that does), but a table that has to
    // usually means a column should hide first.
    const inner = await v.page.evaluate(() =>
      [...document.querySelectorAll('body *')]
        .filter((el) => /auto|scroll/.test(getComputedStyle(el).overflowX) && el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 1)
        .map((el) => `<${el.tagName.toLowerCase()}${typeof el.className === 'string' && el.className ? '.' + el.className.split(' ')[0] : ''}> ${el.scrollWidth - el.clientWidth}px more`),
    );
    if (inner.length) notes.push(`[${width}px] scrolls sideways inside its own box (hide its least important columns first?): ${inner.slice(0, 4).join(', ')}`);
    if (phone) {
      const small = await v.page.evaluate(() =>
        [...document.querySelectorAll('a[href], button, input, select, [role="button"], [tabindex="0"]')]
          .map((el) => ({ el, r: el.getBoundingClientRect() }))
          .filter(({ r }) => r.width > 0 && (r.width < 24 || r.height < 24))
          .map(({ el, r }) => `<${el.tagName.toLowerCase()}> ${Math.round(r.width)}×${Math.round(r.height)}`),
      );
      w.smallTargets = small.length;
      if (small.length) notes.push(`[${width}px] ${small.length} tap target(s) under 24×24px: ${small.slice(0, 5).join(', ')}`);
    }

    if (width === 1440) {
      const contrast = await v.page.evaluate(CONTRAST);
      w.contrast = contrast;
      if (contrast.failCount) blocking.push(`${contrast.failCount} text element(s) under 3:1 contrast: ${contrast.fails.join('; ')}`);
      if (contrast.weakCount) notes.push(`${contrast.weakCount} small text element(s) between 3:1 and 4.5:1 (WCAG AA wants 4.5 below 24px): ${contrast.weak.join('; ')}`);

      const tab = await v.page.evaluate(TABULAR);
      if (tab.length) notes.push(`${tab.length} number(s) without tabular figures, so digits won't line up: ${tab.slice(0, 6).join(', ')}`);

      const sums = await v.page.evaluate(ARITHMETIC);
      report.arithmetic = sums;
      for (const s of sums.filter((s) => !s.ok)) blocking.push(s.kind === 'total' ? `"${s.key}": the total shown (${s.shown}) isn't the sum of its parts (${s.sum})` : `"${s.key}": the shares shown sum to ${s.sum}%, not 100%`);
      if (!sums.length) notes.push('no data-total-of / data-part-of / data-share-of marks, so nothing was added up: mark the screen\'s totals and shares');

      const struct = await v.page.evaluate(() => {
        const hs = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6')].map((h) => +h.tagName[1]);
        const skips = hs.filter((n, i) => i > 0 && n > hs[i - 1] + 1).length;
        const rootVars = [];
        for (const sheet of document.styleSheets) {
          let rules;
          try {
            rules = sheet.cssRules;
          } catch {
            continue;
          }
          for (const r of rules) if (r.selectorText && /^(:root|html)$/.test(r.selectorText.trim())) rootVars.push(...[...r.style].filter((p) => p.startsWith('--')));
        }
        return { h1: hs.filter((n) => n === 1).length, skips, rootVars: rootVars.length };
      });
      if (struct.h1 !== 1) notes.push(`${struct.h1} <h1> elements: an app screen has exactly one, its title`);
      if (struct.skips) notes.push(`heading levels skip ${struct.skips} time(s) (an h2 followed by an h4)`);
      if (struct.rootVars) notes.push(`${struct.rootVars} custom properties on :root: scope the screen's tokens to its root class, or they redefine the host's`);

      // Keyboard: every focus stop must show where it is.
      await v.page.evaluate(() => {
        const s = document.createElement('button');
        s.id = '__ui_start';
        s.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0';
        document.body.prepend(s);
        s.focus();
      });
      const invisible = [];
      let stops = 0;
      for (let i = 0; i < 40; i++) {
        await v.page.keyboard.press('Tab');
        const f = await v.page.evaluate(() => {
          const a = document.activeElement;
          if (!a || a === document.body || a.id === '__ui_start') return null;
          const cs = getComputedStyle(a);
          const ring = (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== 'none';
          return { ring, name: `<${a.tagName.toLowerCase()}${a.className ? '.' + String(a.className).split(' ')[0] : ''}> "${(a.getAttribute('aria-label') || a.textContent || '').trim().slice(0, 24)}"` };
        });
        if (!f) break;
        stops++;
        if (!f.ring) invisible.push(f.name);
      }
      w.focusStops = stops;
      if (invisible.length) blocking.push(`${invisible.length} keyboard focus stop(s) show no focus ring: ${[...new Set(invisible)].slice(0, 5).join(', ')}`);
    }
    for (const e of v.errors) blocking.push(`[${width}px] ${e}`);
    await v.context.close();
  }

  const calm = await open({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const running = await calm.page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running').length);
  if (running) notes.push(`under prefers-reduced-motion ${running} animation(s) are still running`);
  await calm.context.close();
} finally {
  await browser.close();
  server?.close();
}

writeFileSync(join(outDir, 'report.json'), JSON.stringify({ ...report, blocking, notes }, null, 2));
console.log(`\nuicheck  ${url}\n`);
const c = report.widths[1440]?.contrast;
if (c) console.log(`  contrast: ${c.checked} text elements read, ${c.failCount} under 3:1, ${c.weakCount} small ones under 4.5:1`);
if (report.widths[1440]) console.log(`  keyboard: ${report.widths[1440].focusStops} focus stops`);
for (const s of report.arithmetic ?? []) console.log(`  adds up: "${s.key}" ${s.kind} ${s.ok ? 'ok' : 'WRONG'} (${s.kind === 'total' ? `${s.shown} vs ${s.sum}` : `${s.sum}%`})`);
console.log(`\nshots in ${outDir}`);
console.log(blocking.length ? `\nBLOCKING (${blocking.length})\n  ${blocking.join('\n  ')}` : '\nnothing blocking');
if (notes.length) console.log(`\nnotes\n  ${notes.join('\n  ')}`);
console.log('\nNow open the shots and look at them.');
process.exit(blocking.length ? 1 : 0);
