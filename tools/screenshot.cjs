#!/usr/bin/env node
/* SCREENSHOT: take pictures of a running page, after each click, or of every menu and button it can reach.

CONTACTS: only the page you name, in a headless copy of the Chrome or Edge already on this PC, with a throwaway profile.

    node screenshot.cjs http://localhost:3000                                 one picture
    node screenshot.cjs http://localhost:3000 --steps "Play then Settings"    one picture at the start and after every click
    node screenshot.cjs http://localhost:3000 --all                           click through every button and menu, one picture each
    --fit also lists covered, cut-off and spilling buttons and text on every picture (fit.json); --sizes 375x667,1920x1080 repeats it all per screen size.
    --screens FILE (default ui-screens.json here, used with --fit) names the screens to check and how to reach each one:
      {"store": {"key": "value"}, "screens": {"home": [], "lobby": ["Play", "until=#lobby"], "first": {"store": {}, "steps": []}}}
    Extra steps: until=CSS (wait until it shows), wait=MS, show=CSS and hide=CSS (for screens that are hard to reach). store sets localStorage.
    options: --out DIR (inside this folder; default .toolkit/shots/<time>)  --size 1280x720  --wait MS  --depth 2  --max 40  --full

A step is a button's words, a CSS selector (css=#id), a key (key=Escape) or a point (xy=640,360, for things drawn on a canvas).
Clicking is for local pages only (localhost, 127.0.0.1, file://): on a live site a click can really do something. --all also
leaves alone buttons that delete, pay, send or sign out. index.json lists each picture and how it was reached. No installs. */
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');
const { spawn } = require('child_process');

const RISKY = /\b(delete|remove|erase|reset|buy|pay|purchase|checkout|send|submit|publish|deploy|log ?out|sign ?out|uninstall)\b/i;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const fail = (why) => { console.log(`Status: fail: ${why}`); process.exitCode = 1; };

function options(args) {
  const argv = args.flatMap((a) => { const m = /^(--[a-z]+)=(.*)$/s.exec(a); return m ? [m[1], m[2]] : [a]; });
  const o = { size: '1280x720', wait: 800, depth: 2, max: 40, steps: '', out: '', sizes: '', screens: '', fit: false, all: false, full: false, url: '' };
  for (let i = 0; i < argv.length; i++) {
    const key = argv[i].replace(/^--/, '');
    if (!argv[i].startsWith('--')) o.url = o.url || argv[i];
    else if (key === 'all' || key === 'full' || key === 'fit') o[key] = true;
    else if (key in o && key !== 'url' && i + 1 < argv.length) o[key] = typeof o[key] === 'number' ? Number(argv[++i]) : argv[++i];
    else throw new Error(`unknown option --${key}`);
  }
  if (!/^\d{2,4}x\d{2,4}$/.test(o.size)) throw new Error('--size looks like 1280x720');
  for (const k of ['wait', 'depth', 'max']) if (!Number.isFinite(o[k]) || o[k] < 0) throw new Error(`--${k} needs a number`);
  o.max = Math.min(o.max, 200);
  return o;
}

const isLocal = (u) => u.protocol === 'file:' || ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname) || u.hostname.endsWith('.localhost');
const parseSteps = (text) => text.split(/\s*;\s*|\s+then\s+/i).map((s) => s.trim()).filter(Boolean);

function browserPath() {
  const pf = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA].filter(Boolean);
  const all = [process.env.CHROME_PATH, ...pf.flatMap((d) => [path.join(d, 'Google/Chrome/Application/chrome.exe'), path.join(d, 'Microsoft/Edge/Application/msedge.exe')]),
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'];
  return all.find((p) => p && fs.existsSync(p));
}

async function openBrowser() {
  const exe = browserPath();
  if (!exe) throw new Error('no Chrome or Edge found (set CHROME_PATH)');
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'shots-'));
  const proc = spawn(exe, ['--headless=new', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--remote-debugging-port=0',
    `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check', '--mute-audio', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
  const close = async () => {
    const gone = new Promise((r) => proc.once('exit', r));
    if (proc.exitCode === null) { proc.kill(); const t = setTimeout(() => proc.emit('exit'), 3000); await gone; clearTimeout(t); }
    try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* the browser may still hold a file; it is in temp */ }
  };
  try {
    const file = path.join(profile, 'DevToolsActivePort');
    for (let i = 0; i < 100 && !(fs.existsSync(file) && fs.readFileSync(file, 'utf8').includes('\n')); i++) await sleep(100);
    const [port, where] = fs.readFileSync(file, 'utf8').trim().split('\n');
    const ws = new WebSocket(`ws://127.0.0.1:${port}${where.trim()}`);
    await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('the browser did not answer')); });
    let id = 0; const waiting = new Map(), hooks = [];
    ws.onmessage = (m) => {
      const d = JSON.parse(m.data);
      if (d.id) { const w = waiting.get(d.id); waiting.delete(d.id); if (w) (d.error ? w.no(new Error(d.error.message)) : w.ok(d.result)); } else hooks.forEach((h) => h(d));
    };
    const send = (method, params = {}, sessionId) => new Promise((ok, no) => {
      const n = ++id; const t = setTimeout(() => { waiting.delete(n); no(new Error(`${method} took too long`)); }, 30000);
      waiting.set(n, { ok: (r) => { clearTimeout(t); ok(r); }, no: (e) => { clearTimeout(t); no(e); } });
      ws.send(JSON.stringify({ id: n, method, params, sessionId }));
    });
    return { send, hooks, close };
  } catch (e) { await close(); throw e; }
}

/* Runs in the page: the visible clickable things, looking inside shadow roots too. */
const PAGE = `(() => {
  const all = (r, o = []) => { for (const e of r.querySelectorAll('*')) { o.push(e); if (e.shadowRoot) all(e.shadowRoot, o); } return o; };
  const seen = (e) => { const b = e.getBoundingClientRect(), s = getComputedStyle(e); if (b.width < 4 || b.height < 4 || s.visibility === 'hidden' || s.display === 'none' || +s.opacity === 0) return false;
    const x = Math.min(innerWidth - 1, Math.max(0, b.x + b.width / 2)), y = Math.min(innerHeight - 1, Math.max(0, b.y + b.height / 2));
    let top = document.elementFromPoint(x, y); while (top && top.shadowRoot && top.shadowRoot.elementFromPoint(x, y) && top.shadowRoot.elementFromPoint(x, y) !== top) top = top.shadowRoot.elementFromPoint(x, y);
    const under = b.y > innerHeight || b.bottom < 0; return under || (top && (e.contains(top) || top.contains(e))); };
  const name = (e) => (e.getAttribute('aria-label') || e.innerText || e.value || e.title || e.id || '').trim().replace(/\\s+/g, ' ').slice(0, 60);
  const can = (e) => e.matches('button,[role=button],[role=tab],[role=menuitem],summary,a[href],input[type=button],input[type=submit],[onclick]') && !e.disabled;
  const list = () => all(document).filter((e) => can(e) && seen(e));
  return { list, name, find(t) { if (t.startsWith('css=')) return all(document).find((e) => e.matches(t.slice(4)) && seen(e));
      const w = t.replace(/^text=/, '').toLowerCase(), l = list(); return l.find((e) => name(e).toLowerCase() === w) || l.find((e) => name(e).toLowerCase().includes(w)); } };
})()`;

async function openPage(b, o) {
  const { targetId } = await b.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await b.send('Target.attachToTarget', { targetId, flatten: true });
  const cdp = (m, p) => b.send(m, p, sessionId);
  let loaded = () => {};
  b.hooks.push((d) => {
    if (d.sessionId !== sessionId) return;
    if (d.method === 'Page.loadEventFired') loaded();
    if (d.method === 'Page.javascriptDialogOpening') cdp('Page.handleJavaScriptDialog', { accept: false }).catch(() => {});
  });
  await b.send('Browser.setDownloadBehavior', { behavior: 'deny' }).catch(() => {});
  await cdp('Page.enable'); await cdp('Runtime.enable');
  const [width, height] = o.size.split('x').map(Number);
  await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 600 });
  if (width < 900) await cdp('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 }); // phones and tablets hide or move controls on touch
  const js = async (code) => {
    const r = await cdp('Runtime.evaluate', { expression: code, returnByValue: true, awaitPromise: true, userGesture: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description?.split('\n')[0] || 'page script failed');
    return r.result.value;
  };
  const point = async (x, y) => { for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await cdp('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 }); };
  return {
    js,
    close: () => b.send('Target.closeTarget', { targetId }).catch(() => {}),
    async load() {
      const done = new Promise((r) => { loaded = r; });
      const nav = await cdp('Page.navigate', { url: o.url });
      if (nav.errorText) throw new Error(`the page did not open (${nav.errorText})`);
      const late = setTimeout(() => loaded(), 20000); await done; clearTimeout(late); await sleep(o.wait);
    },
    async step(s) {
      if (s.startsWith('key=')) { for (const type of ['keyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', { type, key: s.slice(4), code: s.slice(4), windowsVirtualKeyCode: { Enter: 13, Escape: 27, Tab: 9 }[s.slice(4)] || 0 }); }
      else if (s.startsWith('wait=')) await sleep(Number(s.slice(5)));
      else if (s.startsWith('until=')) {
        const q = `(() => { const f = (r) => r.querySelector(${JSON.stringify(s.slice(6))}) || [...r.querySelectorAll('*')].map((e) => e.shadowRoot && f(e.shadowRoot)).find(Boolean); const e = f(document); return !!e && e.checkVisibility(); })()`;
        const end = Date.now() + 60000;
        while (!(await js(q))) { if (Date.now() > end) throw new Error(`${s} never showed`); await sleep(500); }
      }
      else if (/^(show|hide)=/.test(s)) await js(`(() => { const e = document.querySelector(${JSON.stringify(s.slice(5))}); if (!e) throw new Error('nothing matches ${s.slice(0, 4)}'); const on = ${s.startsWith('show=')}; e.hidden = !on; e.classList.toggle('hidden', !on); })()`);
      else if (/^xy=\d+,\d+$/.test(s)) await point(...s.slice(3).split(',').map(Number));
      else {
        const at = await js(`(() => { const e = ${PAGE}.find(${JSON.stringify(s)}); if (!e) return null; e.scrollIntoView({ block: 'center', behavior: 'instant' }); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; })()`);
        if (!at) throw new Error(`nothing visible to click for "${s}"`);
        await point(...at);
      }
      await sleep(o.wait);
    },
    buttons: () => js(`(() => { const p = ${PAGE}; return [...new Set(p.list().filter((e) => !(e.tagName === 'A' && e.origin !== location.origin)).map(p.name).filter(Boolean))]; })()`),
    async store(values) {
      await cdp('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.clear(); sessionStorage.clear(); for (const [k, v] of Object.entries(${JSON.stringify(values)})) localStorage.setItem(k, v); } catch {}` });
    },
    async shoot(file) {
      const { data } = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: o.full, ...(o.full ? { clip: { ...(await cdp('Page.getLayoutMetrics')).cssContentSize, scale: 1 } } : {}) });
      fs.writeFileSync(file, Buffer.from(data, 'base64'));
    },
  };
}

async function main() {
  const o = options(process.argv.slice(2));
  if (!o.url) { console.log('Say which page: node screenshot.cjs http://localhost:3000'); return fail('no page given'); }
  const url = new URL(o.url);
  if (!['http:', 'https:', 'file:'].includes(url.protocol)) return fail('only http, https and file pages');
  if ((o.steps || o.all) && !isLocal(url)) return fail('clicking is for local pages only; a click on a live site can really do something');
  const here = process.cwd(), out = path.resolve(here, o.out || path.join('.toolkit', 'shots', new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')));
  if (path.relative(here, out).startsWith('..') || path.isAbsolute(path.relative(here, out))) return fail('--out must be inside this folder');
  const file = o.screens || (o.fit && !o.steps && !o.all && fs.existsSync('ui-screens.json') ? 'ui-screens.json' : '');
  const plan = file ? JSON.parse(fs.readFileSync(path.resolve(here, file), 'utf8')) : null;
  if (plan && !isLocal(url)) return fail('screen lists are for local pages only');
  const shots = [], problems = [], found = {};
  const checker = o.fit ? fs.readFileSync(path.join(__dirname, 'fit_check.js'), 'utf8') : '';
  const sizes = o.sizes ? o.sizes.split(',').map((s) => s.trim()).filter((s) => /^\d+x\d+$/.test(s)) : [o.size];
  const b = await openBrowser();
  process.once('SIGINT', () => b.close().then(() => process.exit(130)));
  try {
    for (const size of sizes) {
    const page = await openPage(b, { ...o, size });
    const tag = sizes.length > 1 ? `-${size}` : '';
    fs.mkdirSync(out, { recursive: true });
    const shot = async (trail) => {
      const file = `${String(shots.length + 1).padStart(2, '0')}-${(trail.at(-1) || 'start').toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 40).replace(/^-|-$/g, '') || 'step'}${tag}.png`;
      await page.shoot(path.join(out, file)); shots.push({ file, reached: ['start', ...trail].join(' > ') });
      if (checker) found[file] = await page.js(checker);
    };
    if (!plan) { await page.load(); await shot([]); }
    if (plan) {
      for (const [name, entry] of Object.entries(plan.screens)) {
        const screen = await openPage(b, { ...o, size });
        try {
          await screen.store(entry.store || plan.store || {});
          await screen.load();
          for (const s of entry.steps || entry) await screen.step(s);
          await screen.js(`(() => { const add = (r) => { const s = document.createElement('style'); s.textContent = '*,*::before,*::after{animation:none!important;transition:none!important}'; (r.head || r).appendChild(s); r.querySelectorAll('*').forEach((e) => e.shadowRoot && add(e.shadowRoot)); }; add(document); })()`);
          const file = `${String(shots.length + 1).padStart(2, '0')}-${name.replace(/[^a-z0-9]+/gi, '-')}${tag}.png`;
          await screen.shoot(path.join(out, file)); shots.push({ file, reached: name });
          if (checker) found[file] = await screen.js(checker);
        } catch (e) { problems.push(`${name} ${size}: ${e.message}`); }
        await screen.close();
      }
    } else if (o.all) {
      const taken = shots.length;
      const known = new Set(), queue = (await page.buttons()).map((n) => [n]);
      const sign = async () => JSON.stringify([await page.js('location.pathname + location.hash'), ...(await page.buttons())]);
      known.add(await sign());
      let left = 0;
      while (queue.length) {
        const trail = queue.shift();
        if (RISKY.test(trail.at(-1))) { problems.push(`left alone: ${trail.join(' > ')}`); continue; }
        if (shots.length - taken >= o.max - 1) { left += 1; continue; }
        try { await page.load(); for (const s of trail) await page.step(s); await shot(trail); } catch (e) { problems.push(`${trail.join(' > ')}: ${e.message}`); continue; }
        const now = await sign();  // only a screen not seen before is explored further
        if (!known.has(now)) { known.add(now); if (trail.length < o.depth) queue.push(...(await page.buttons()).filter((n) => !trail.includes(n)).map((n) => [...trail, n])); }
      }
      if (left) problems.push(`${left} more not taken (--max ${o.max})`);
    } else {
      const trail = [];
      for (const s of parseSteps(o.steps)) { await page.step(s); trail.push(s); await shot([...trail]); }
    }
    }
  } catch (e) { problems.push(e.message); if (!o.all || !shots.length) process.exitCode = 1; } finally { await b.close(); }
  if (shots.length) fs.writeFileSync(path.join(out, 'index.json'), JSON.stringify({ url: o.url, size: o.size, shots, problems }, null, 1));
  if (checker) {
    fs.writeFileSync(path.join(out, 'fit.json'), JSON.stringify(found, null, 1));
    const lines = Object.entries(found).flatMap(([f, l]) => l.map((x) => `${f}: ${x}`));
    lines.slice(0, 60).forEach((x) => console.log(`Fit: ${x}`));
    console.log(`Fit: ${lines.length} finding(s) in ${Object.values(found).filter((l) => l.length).length} of ${shots.length} picture(s), all in fit.json`);
  }
  shots.forEach((s) => console.log(`- ${s.file}  (${s.reached})`));
  problems.slice(0, 15).forEach((p) => console.log(`Note: ${p}`));
  console.log(`Folder: ${out}`);
  console.log(`Status: ${process.exitCode ? 'fail' : 'pass'}: ${shots.length} picture(s)${problems.length ? `, ${problems.length} note(s)` : ''}`);
}

if (require.main === module) main().catch((e) => fail(e.message));
module.exports = { parseSteps, isLocal, options, RISKY };
