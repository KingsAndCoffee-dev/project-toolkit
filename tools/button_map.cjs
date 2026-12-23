// Button map for a website: list every button and link (where it goes, size) and flag problems.
// CONTACTS: loads the website you name, then requests each http(s) link it finds (GET only) to check status.
// Read-only: it never clicks or types, and every non-GET request is blocked (no bookings, forms or visit beacons).
// Use: electron button_map.cjs OUT_DIR URL [URL...]
const USE = 'Use: electron button_map.cjs OUT_DIR URL [URL...]';
const ARGS = process.argv.slice(2).filter(a => a !== '--');
if (ARGS.some(a => a === '-h' || a === '--help')) { console.log(USE); process.exit(0); }
if (!process.versions.electron) { console.error(`Status: fail: needs Electron (npm i -D electron). ${USE}`); process.exit(2); }
if (ARGS.length < 2) { console.error(USE); process.exit(2); }
const { app, BrowserWindow, session } = require('electron'), fs = require('fs'), path = require('path');
const [OUT, ...URLS] = ARGS;
const SIZES = { desktop: [1280, 800], phone: [390, 844] };
const wait = ms => new Promise(r => setTimeout(r, ms));
const PROBE = `(() => {
  // checkVisibility() drops links inside a closed <details> menu: they keep a box but are not shown.
  const seen = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && +s.opacity > 0 && el.checkVisibility(); };
  const fixed = el => !!el && (getComputedStyle(el).position === 'fixed' || fixed(el.parentElement));
  return { room: document.documentElement.scrollHeight - innerHeight, controls: [...document.querySelectorAll('a[href], button, [role=button], input[type=submit], select, summary')].filter(seen).map(el => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return { label: (el.innerText || el.getAttribute('aria-label') || el.value || el.querySelector('img')?.alt || '').trim().replace(/\\s+/g, ' ').slice(0, 60),
      to: el.href || (el.type === 'submit' ? '(submits a form)' : '(script action)'), tag: el.tagName.toLowerCase(), inline: s.display === 'inline' && !el.querySelector('img,svg'), fixed: fixed(el),
      x: Math.round(r.x), y: Math.round(r.y + scrollY), w: Math.round(r.width), h: Math.round(r.height) };
  }) };
})()`;
app.commandLine.appendSwitch('force-device-scale-factor', '1');
app.on('window-all-closed', () => {});
app.whenReady().then(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  session.defaultSession.webRequest.onBeforeRequest((d, cb) => cb({ cancel: d.method !== 'GET' && d.method !== 'OPTIONS' && d.method !== 'HEAD' }));
  const pages = [];
  for (const [size, [width, height]] of Object.entries(SIZES)) for (const url of URLS) {
    const w = new BrowserWindow({ width, height, useContentSize: true, show: false, webPreferences: { offscreen: true } });
    if (size === 'phone') w.webContents.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1');
    const name = (new URL(url).pathname.replace(/\W+/g, '-').replace(/^-|-$/g, '') || 'home').slice(0, 40);
    try {
      await Promise.race([w.loadURL(url), wait(30000)]); await wait(5000);
      await w.webContents.executeJavaScript('(async()=>{for(let y=0;y<document.body.scrollHeight;y+=500){scrollTo(0,y);await new Promise(r=>setTimeout(r,150))}scrollTo(0,0)})()'); await wait(1500);
      pages.push({ size, url, name, ...await w.webContents.executeJavaScript(PROBE) });
      fs.writeFileSync(path.join(OUT, `${name}-${size}.png`), (await w.webContents.capturePage()).toPNG());
    } catch (e) { pages.push({ size, url, name, error: e.message, controls: [] }); }
    w.destroy();
  }
  const status = {};
  for (const to of new Set(pages.flatMap(p => p.controls.map(c => c.to.split('#')[0])).filter(t => /^https?:/.test(t)))) {
    // Cancel the unread body: left open, it stalls later requests to the same server, and the timeout never fires.
    try { const r = await fetch(to, { signal: AbortSignal.timeout(20000) }); status[to] = r.status; await r.body?.cancel(); } catch { status[to] ??= 0; }
  }
  const faults = new Map();
  const add = (kind, what, where) => { const k = kind + '|' + what; (faults.get(k) || faults.set(k, new Set()).get(k)).add(where); };
  for (const p of pages) {
    const where = `${p.name}/${p.size}`, [width, height] = SIZES[p.size];
    if (p.error) add('page did not load', p.error, where);
    const labels = {};
    p.controls.forEach((c, i) => {
      const s = status[c.to.split('#')[0]], what = `"${c.label || '(no label)'}" → ${c.to}`;
      if (s !== undefined && (s === 404 || s === 410 || s >= 500 || s === 0)) add('link fails (' + s + ')', what, where);
      if (!c.label) add('no label', what, where);
      if (!c.inline && (c.w < 44 || c.h < 44)) add('under 44px', `"${c.label}" ${c.w}x${c.h}`, where);
      if (c.x + c.w > width + 4 || c.x < -4) add('off the screen', what, where);
      if (c.label && /^https?:/.test(c.to)) (labels[c.label.toLowerCase()] ||= new Set()).add(c.to.replace(/\/$/, ''));
      for (const d of p.controls.slice(i + 1)) {
        const ox = Math.min(c.x + c.w, d.x + d.w) - Math.max(c.x, d.x), oy = Math.min(c.y + c.h, d.y + d.h) - Math.max(c.y, d.y);
        // A fixed bar low on the screen floats over content that scrolls out from under it: not a fault.
        // shortcut: measured at the top of the page only, so a fixed bar hiding the last controls is missed; add a bottom-of-page probe if that matters.
        const floats = c.fixed !== d.fixed && (c.fixed ? c : d).y > height / 2 && p.room >= oy;
        if (ox > 6 && oy > 6 && c.to !== d.to && !floats && ox * oy > 0.3 * Math.min(c.w * c.h, d.w * d.h)) add('overlap', `"${c.label}" and "${d.label}"`, where);
      }
    });
    for (const [l, t] of Object.entries(labels)) if (t.size > 1) add('same label, different places', `"${l}": ${[...t].join(' , ')}`, where);
  }
  const rows = [...faults].map(([k, v]) => { const [kind, what] = k.split('|'); return `| ${kind} | ${what.replace(/\|/g, '/')} | ${[...v].join(', ')} |`; }).sort();
  fs.writeFileSync(path.join(OUT, 'map.json'), JSON.stringify({ pages, status }, null, 1));
  fs.writeFileSync(path.join(OUT, 'PROBLEMS.md'), ['# Button map: problems only', '', '| Problem | Button | Pages |', '|---|---|---|', ...rows].join('\n') + '\n');
  const n = {}; for (const r of rows) { const k = r.split('|')[1].trim(); n[k] = (n[k] || 0) + 1; }
  console.log('RESULT', pages.length, 'views,', pages.reduce((a, p) => a + p.controls.length, 0), 'controls', JSON.stringify(n));
  app.exit(0);
});
