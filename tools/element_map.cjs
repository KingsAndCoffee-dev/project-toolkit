#!/usr/bin/env node
// ELEMENT MAP: records what a page really is, element by element: where each piece sits, how big it is, and its key styles.
// A screenshot shows how a page looks; this records the code-level facts to build it exactly and to compare a build against it.
// CONTACTS: loads only the page you name (and what that page loads itself) in a local headless browser. Read-only: never clicks or types.
// Usage: node path/to/element_map.cjs <html-file-or-url> [--width 1440] [--height 900] [--out spec.json]
// Needs Playwright (same as ui_render.cjs). Output feeds: python3 tools/design_spec.py summary|compare
const fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch { console.error('Status: fail: Playwright is not installed (npm i -D playwright)'); process.exit(2); }

const args = process.argv.slice(2).filter(a => a !== '--');
const take = name => { const i = args.indexOf(name); return i < 0 ? null : args.splice(i, 2)[1]; };
const width = Number(take('--width') || 1440), height = Number(take('--height') || 900), out = take('--out');
const target = args[0];
if (!target) { console.error('Usage: node element_map.cjs <html-file-or-url> [--width N] [--height N] [--out spec.json]'); process.exit(2); }
const url = /^https?:|^file:/.test(target) ? target : 'file://' + path.resolve(target);
const MAX = 500;

const PROBE = max => {
  const KEEP = new Set(['H1','H2','H3','H4','H5','H6','P','LI','A','BUTTON','INPUT','SELECT','TEXTAREA','LABEL','IMG','SVG','NAV','HEADER','FOOTER','MAIN','ASIDE','SECTION','SUMMARY','FORM','VIDEO','CANVAS']);
  const clear = c => !c || c === 'rgba(0, 0, 0, 0)' || c === 'transparent';
  const ownText = el => [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').replace(/\s+/g, ' ').trim();
  const label = el => el.id ? el.tagName.toLowerCase() + '#' + el.id : el.tagName.toLowerCase() + [...el.classList].slice(0, 2).map(c => '.' + c).join('');
  const rows = [], index = new Map();
  const visit = (el, parent) => {
    if (rows.length >= max) return;
    const s = getComputedStyle(el), r = el.getBoundingClientRect();
    if (s.display === 'none') return;
    const shown = s.visibility !== 'hidden' && r.width >= 2 && r.height >= 2;  // a zero-height wrapper can still hold visible children
    const text = ownText(el);
    const boxed = !clear(s.backgroundColor) || parseFloat(s.borderTopWidth) > 0 || (s.boxShadow && s.boxShadow !== 'none') || s.backgroundImage !== 'none';
    const keep = shown && (el.tagName === 'BODY' || KEEP.has(el.tagName.toUpperCase()) || text || (boxed && r.width >= 12 && r.height >= 12) || el.hasAttribute('data-design-slot'));
    let me = parent;
    if (keep) {
      const row = {
        id: rows.length, parent, el: label(el), tag: el.tagName.toLowerCase(), role: el.getAttribute('role') || '', text: text.slice(0, 80),
        x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height),
        style: {
          color: s.color, bg: clear(s.backgroundColor) ? '' : s.backgroundColor, font: s.fontFamily.split(',')[0].replace(/["']/g, '').trim(),
          size: s.fontSize, weight: s.fontWeight, line: s.lineHeight, radius: s.borderTopLeftRadius, padding: s.padding, gap: s.gap === 'normal' ? '' : s.gap,
          display: s.display, border: parseFloat(s.borderTopWidth) > 0 ? s.borderTopWidth + ' ' + s.borderTopStyle + ' ' + s.borderTopColor : '',
          shadow: s.boxShadow === 'none' ? '' : s.boxShadow.slice(0, 60), opacity: s.opacity === '1' ? '' : s.opacity,
        },
      };
      rows.push(row); me = row.id;
    }
    for (const child of el.children) visit(child, me);
  };
  visit(document.body, -1);
  return { page: { w: Math.round(document.documentElement.scrollWidth), h: Math.round(document.documentElement.scrollHeight) }, elements: rows, truncated: rows.length >= max };
};

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.goto(url, { waitUntil: 'load' });
    await page.addStyleTag({ content: '*,*::before,*::after{animation:none!important;transition:none!important}' });
    await page.waitForTimeout(300);
    const data = await page.evaluate(PROBE, MAX);
    const spec = { source: path.basename(target), viewport: { width, height }, ...data };
    const text = JSON.stringify(spec, null, 1);
    if (out) { fs.writeFileSync(out, text + '\n'); console.log(`Status: pass: ${spec.elements.length} elements recorded in ${out}` + (spec.truncated ? ' (truncated)' : '')); }
    else console.log(text);
  } finally { await browser.close(); }
})().catch(e => { console.error('Status: fail: ' + e.message); process.exit(1); });
