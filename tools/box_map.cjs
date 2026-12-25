#!/usr/bin/env node
// Box map for a screen: list every visible rectangle and how deep it sits inside others, and take a picture.
// CONTACTS: loads only the page you name (and what that page loads itself).
// Read-only: it never clicks or types, and every request that is not a plain read is blocked.
// Uses the Chrome already on the computer (or its path in CHROME) with a throwaway profile, never your own. No installs.
// Usage: node box_map.cjs OUT_DIR URL [URL...] [--keep CSS] [--max-depth N]
//   --keep       boxes that are meant to be there, such as ".btn, video" (default: none)
//   --max-depth  fail when a box sits inside more than N others (default 0: no box inside a box)
const { spawn } = require('child_process'), fs = require('fs'), os = require('os'), path = require('path');
const USE = 'Usage: node box_map.cjs OUT_DIR URL [URL...] [--keep CSS] [--max-depth N]';
const ARGS = process.argv.slice(2);
if (ARGS.some(a => a === '-h' || a === '--help')) { console.log(USE); process.exit(0); }
const take = (name, fallback) => { const i = ARGS.indexOf(name); return i < 0 ? fallback : ARGS.splice(i, 2)[1]; };
const KEEP = take('--keep', ''), MAX = Number(take('--max-depth', 0));
const [OUT, ...URLS] = ARGS;
if (!URLS.length || !Number.isInteger(MAX) || KEEP === undefined) { console.error(USE); process.exit(2); }
const CHROME = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'].find(p => p && fs.existsSync(p));
if (!CHROME) { console.error('Status: fail: Chrome not found (put its path in CHROME)'); process.exit(2); }
const wait = ms => new Promise(r => setTimeout(r, ms));
// A hidden window freezes entrance animations at their first frame, so the picture comes out blank: jump them to the end.
const SETTLE = `document.getAnimations().filter(a => isFinite(a.effect.getComputedTiming().endTime)).forEach(a => a.finish())`;
const PROBE = `(() => {
  const keep = ${JSON.stringify(KEEP)};
  const shows = c => { const m = c.match(/[\\d.]+/g) || []; return m.length >= 3 && (m.length < 4 || +m[3] > .03); };
  const box = e => { const s = getComputedStyle(e), r = e.getBoundingClientRect();
    if (e instanceof SVGElement || r.width < 24 || r.height < 20 || (r.width >= innerWidth && r.height >= innerHeight) || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    return shows(s.backgroundColor) || ['Top', 'Left', 'Right', 'Bottom'].filter(k => parseFloat(s['border' + k + 'Width']) > 0 && shows(s['border' + k + 'Color'])).length >= 3; };
  const name = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + [...e.classList].map(c => '.' + c).join('');
  const found = new Map([...document.body.querySelectorAll('*')].filter(box).map(e => [e, 0]));
  for (const e of found.keys()) for (let p = e.parentElement; p; p = p.parentElement) if (found.has(p)) found.set(e, found.get(e) + 1);
  return [...found].map(([e, depth]) => { const r = e.getBoundingClientRect(); return { name: name(e), depth, kept: !!keep && e.matches(keep), x: Math.round(r.x), y: Math.round(r.y + scrollY), w: Math.round(r.width), h: Math.round(r.height) }; });
})()`;
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'box-map-'));
  const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-pipe', `--user-data-dir=${profile}`, '--no-first-run', '--hide-scrollbars', 'about:blank'],
    { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  const gone = new Promise(r => chrome.once('exit', r)), waiting = new Map(), hooks = [];
  let id = 0, buffer = '';
  const send = (method, params = {}, sessionId) => new Promise((ok, no) => { waiting.set(++id, { ok, no }); chrome.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0'); });
  chrome.stdio[4].setEncoding('utf8').on('data', d => {
    const parts = (buffer + d).split('\0'); buffer = parts.pop();
    for (const m of parts.map(p => JSON.parse(p))) {
      if (m.id) { const w = waiting.get(m.id); waiting.delete(m.id); m.error ? w.no(new Error(m.error.message)) : w.ok(m.result); } else hooks.forEach(h => h(m));
    }
  });
  const look = async (url, i) => {
    const name = `${i + 1}-${new URL(url).pathname.split('/').pop().replace(/\W+/g, '-').replace(/^-|-$/g, '') || 'home'}`.slice(0, 40);
    try {
      const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
      const page = (method, params) => send(method, params, sessionId);
      const run = async expression => { const r = await page('Runtime.evaluate', { expression, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || 'script error'); return r.result.value; };
      const loaded = new Promise(r => hooks.push(m => { if (m.sessionId === sessionId && m.method === 'Page.loadEventFired') r(); }));
      hooks.push(m => { if (m.sessionId === sessionId && m.method === 'Fetch.requestPaused') { const ok = ['GET', 'HEAD', 'OPTIONS'].includes(m.params.request.method);
        page(ok ? 'Fetch.continueRequest' : 'Fetch.failRequest', { requestId: m.params.requestId, ...(ok ? {} : { errorReason: 'BlockedByClient' }) }).catch(() => {}); } });
      await page('Page.enable'); await page('Fetch.enable');
      await page('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
      const { errorText } = await page('Page.navigate', { url }); if (errorText) throw new Error(errorText);
      await Promise.race([loaded, wait(30000).then(() => { throw new Error('took over 30 seconds to load'); })]);
      await wait(1500); await run(SETTLE); await wait(300);
      const boxes = await run(PROBE);
      fs.writeFileSync(path.join(OUT, `${name}.png`), Buffer.from((await page('Page.captureScreenshot')).data, 'base64'));
      return { url, name, boxes };
    } catch (e) { return { url, name, error: e.message, boxes: [] }; }
  };
  let pages;
  try { pages = await Promise.race([Promise.all(URLS.map(look)), gone.then(() => { throw new Error('Chrome closed early'); })]); }
  finally {
    chrome.stdio[3].on('error', () => {}); send('Browser.close').catch(() => {});
    if (await Promise.race([gone.then(() => false), wait(5000).then(() => true)])) { chrome.kill('SIGKILL'); await gone; }
    // Chrome's helpers can still write here for a moment after it exits, and rmSync's own retries miss that.
    for (let left = 50; ; left--) {
      try { fs.rmSync(profile, { recursive: true, force: true }); break; }
      catch (e) { if (!left) { console.error(`left behind: ${profile} (${e.code})`); break; } await wait(200); }
    }
  }
  fs.writeFileSync(path.join(OUT, 'boxes.json'), JSON.stringify(pages, null, 1));
  let bad = 0;
  for (const p of pages) {
    if (p.error) { bad++; console.log(`${p.name}\tdid not load: ${p.error}`); continue; }
    const rest = p.boxes.filter(b => !b.kept), deep = rest.filter(b => b.depth > MAX);
    bad += deep.length;
    console.log(`${p.name}\t${rest.length} boxes, ${p.boxes.length - rest.length} kept on purpose, ${deep.length} too deep`);
    for (const b of rest) console.log(`  ${b.depth > MAX ? 'NESTED' : 'box   '} depth ${b.depth}  ${b.name}  ${b.w}x${b.h} at ${b.x},${b.y}`);
  }
  console.log(`Status: ${bad ? `fail: ${bad} problem(s)` : 'pass'}`);
  process.exit(bad ? 1 : 0);
})().catch(e => { console.error('Status: fail: ' + e.message); process.exit(2); });
