#!/usr/bin/env node
// ROAST RENDER: checks the page a browser really draws, which regex cannot see.
// CONTACTS: loads only the page you name (and what that page loads itself) in a local headless browser.
// Finds: low text contrast, tap targets under 44px, horizontal overflow, controls with no visible keyboard focus, text under 14px, text cut off,
// controls off the screen, pill-shaped buttons, one word alone on the last line, and a box inside a box (layout probes).
// Usage: node path/to/ui_render.cjs <url-or-html-file> [--shots DIR] [--json]
// Needs Playwright: npm i -D playwright && npx playwright install chromium. Read-only: it loads the page, tabs through
// controls and never clicks or types. Loads only the page you name (and whatever that page itself loads).
const fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch { console.error('Status: fail: Playwright is not installed (npm i -D playwright)'); process.exit(2); }

const args = process.argv.slice(2).filter(a => a !== '--');
const flag = name => { const i = args.indexOf(name); return i < 0 ? null : (args.splice(i, 1), true); };
const shotsAt = args.indexOf('--shots') >= 0 ? args.splice(args.indexOf('--shots'), 2)[1] : null;
const asJson = flag('--json');
const target = args[0];
if (!target) { console.error('Usage: node ui_render.cjs <url-or-html-file> [--shots DIR] [--json]'); process.exit(2); }
const url = /^https?:|^file:/.test(target) ? target : 'file://' + path.resolve(target);
const WIDTHS = [[375, 812], [768, 1024], [1280, 800]];

const PROBE = () => {
  const lum = ([r, g, b]) => { const f = v => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const parse = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { rgb: p.slice(0, 3), a: p.length > 3 ? p[3] : 1 }; };
  const backdrop = el => { for (let n = el; n; n = n.parentElement) { const c = parse(getComputedStyle(n).backgroundColor); if (c && c.a > 0.95) return c.rgb; if (getComputedStyle(n).backgroundImage !== 'none') return null; } return [255, 255, 255]; };
  const label = el => (el.innerText || el.getAttribute('aria-label') || el.value || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 40);
  const out = [];
  const seen = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0; };
  for (const el of document.querySelectorAll('a[href], button, [role=button], input:not([type=hidden]), select, textarea, summary')) {
    if (!seen(el)) continue;
    const r = el.getBoundingClientRect(), inline = getComputedStyle(el).display === 'inline' && el.tagName === 'A' && !el.querySelector('img,svg');
    if (!inline && (r.width < 44 || r.height < 44)) out.push({ rule: 'TAP_TARGET', sev: 'HIGH', what: label(el), detail: `${Math.round(r.width)}x${Math.round(r.height)}px, under 44px` });
  }
  for (const el of document.querySelectorAll('body *')) {
    if (!seen(el) || ![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(el), fg = parse(s.color), bg = backdrop(el);
    if (!fg || !bg) continue;
    const mix = fg.rgb.map((v, i) => v * fg.a + bg[i] * (1 - fg.a)), a = lum(mix), b = lum(bg);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05), big = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && +s.fontWeight >= 700);
    if (ratio < (big ? 3 : 4.5)) out.push({ rule: 'CONTRAST', sev: 'HIGH', what: label(el), detail: `${ratio.toFixed(2)}:1, needs ${big ? 3 : 4.5}:1` });
  }
  const own = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const onScreen = el => { const r = el.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; };
  let layout = 0;
  for (const el of document.querySelectorAll('body *')) {
    if (layout >= 60) break;
    if (!seen(el) || el.closest('[hidden],[aria-hidden=true]')) continue;
    const s = getComputedStyle(el), r = el.getBoundingClientRect(), text = own(el);
    const control = el.matches('button, a[href], select, input:not([type=hidden]), summary');
    if (text && s.overflow !== 'visible' && !/(auto|scroll)/.test(s.overflow) && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2)) { out.push({ rule: 'TEXT_CUT_OFF', sev: 'MED', what: label(el), detail: 'text runs past its box' }); layout++; }
    const scroller = control && (() => { for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) { if (/(auto|scroll)/.test(getComputedStyle(n).overflowX) && n.scrollWidth > n.clientWidth) return true; } return false; })();
    if (control && !scroller && (r.right > innerWidth + 2 || r.left < -2)) { out.push({ rule: 'OFF_SCREEN', sev: 'HIGH', what: label(el), detail: 'control sticks out past the window edge' }); layout++; }
    if (control && el.tagName !== 'A' && parseFloat(s.borderTopLeftRadius) >= r.height / 2 - 1 && r.width > r.height * 1.4) { out.push({ rule: 'PILL', sev: 'LOW', what: label(el), detail: `radius ${s.borderTopLeftRadius}; the design rules use a small radius` }); layout++; }
    if (text && onScreen(el)) {
      const size = parseFloat(s.fontSize);
      if (size > 0 && size < 13.9) { out.push({ rule: 'TEXT_SMALL', sev: 'MED', what: label(el), detail: `${size}px, under 14px` }); layout++; }
      const node = [...el.childNodes].find(n => n.nodeType === 3 && n.textContent.trim()), words = node.textContent.trim().split(/ +/);
      if (words.length > 2 && size >= 13.9) {
        const range = document.createRange(), at = node.textContent.lastIndexOf(words[words.length - 1]);
        range.setStart(node, at); range.setEnd(node, at + words[words.length - 1].length);
        const last = range.getBoundingClientRect(); range.setStart(node, 0); range.setEnd(node, at);
        const rects = [...range.getClientRects()], before = rects[rects.length - 1];
        if (before && last.top > before.top + 4 && el.getBoundingClientRect().height < 400) { out.push({ rule: 'ORPHAN_WORD', sev: 'LOW', what: label(el), detail: 'one word alone on the last line' }); layout++; }
      }
    }
  }
  const cardLike = el => { const s = getComputedStyle(el), r = el.getBoundingClientRect(), pad = parseFloat(s.paddingLeft) + parseFloat(s.paddingTop);
    const edge = (parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none') || (s.boxShadow !== 'none');
    const fill = parse(s.backgroundColor); return edge && fill && fill.a > 0.5 && pad >= 12 && r.width > 120 && r.height > 60 && !el.matches('button, a, input, select, textarea, summary, table, tr, td, th, li'); };
  let nested = 0;
  for (const el of document.querySelectorAll('body *')) {
    if (nested >= 8) break;
    if (!seen(el) || !cardLike(el)) continue;
    const parent = [...(function* () { for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) yield n; })()].find(cardLike);
    if (parent) { out.push({ rule: 'CARD_IN_CARD', sev: 'LOW', what: label(el), detail: 'a bordered or shadowed box inside another one; the design rules say no card-in-card' }); nested++; }
  }
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push({ rule: 'OVERFLOW', sev: 'HIGH', what: 'page', detail: `content is ${document.documentElement.scrollWidth}px wide in a ${innerWidth}px window` });
  return out;
};

(async () => {
  const browser = await chromium.launch();
  const findings = [];
  try {
    for (const [w, h] of WIDTHS) {
      const page = await browser.newPage({ viewport: { width: w, height: h } });
      await page.goto(url, { waitUntil: 'load' });
      for (const f of await page.evaluate(PROBE)) findings.push({ ...f, width: w });
      if (w === 1280) {
        const count = await page.evaluate(() => [...document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea')].filter(e => e.tabIndex >= 0).length);
        for (let i = 0; i < Math.min(count, 40); i++) {
          await page.keyboard.press('Tab');
          const bad = await page.evaluate(() => {
            const el = document.activeElement; if (!el || el === document.body) return null;
            const s = getComputedStyle(el), outline = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0, shadow = s.boxShadow !== 'none';
            return outline || shadow ? null : (el.innerText || el.getAttribute('aria-label') || el.tagName).trim().slice(0, 40);
          });
          if (bad) findings.push({ rule: 'FOCUS_RING', sev: 'HIGH', what: bad, detail: 'no outline or ring when focused by keyboard', width: w });
        }
      }
      if (shotsAt) { fs.mkdirSync(shotsAt, { recursive: true }); await page.screenshot({ path: path.join(shotsAt, `${w}.png`), fullPage: true }); }
      await page.close();
    }
  } finally { await browser.close(); }
  const unique = [...new Map(findings.map(f => [`${f.rule}|${f.what}|${f.detail}`, f])).values()];
  if (asJson) console.log(JSON.stringify(unique, null, 2));
  else for (const f of unique) console.log(`${f.sev}\t${f.rule}\t${f.width}px\t${f.what}\t${f.detail}`);
  console.log(`Status: ${unique.length ? `fail: ${unique.length} finding(s)` : 'pass'}`);
  process.exit(unique.length ? 1 : 0);
})().catch(e => { console.error('Status: fail: ' + e.message); process.exit(2); });
