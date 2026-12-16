#!/usr/bin/env node
// shadercheck: tests WebGL shaders on a page the way their loops will really be seen. It drives the
// page on a paused clock and pins each shader's progress uniform, so it can render the exact frames
// on either side of the loop's seam and compare that jump with an ordinary frame step.
//
//   node shadercheck.mjs <url | demo.html | folder> [out-dir] [options]
//
//   Each shader canvas should carry data-period="<seconds per loop>" (the Shader component sets it).
//   Wrap it in data-shader="name" to name it in the report; otherwise canvases are numbered.
//   --only name        check one shader
//   --frames N         also export N frames of one full loop (PNG) for an MP4, from the first or --only shader
//
// It finds the loop through a uniform whose name contains "progress" (0–1), or else "time" plus the
// period. Checks: compile/runtime errors, the seam, whether the picture repeats every period, banding,
// a still frame under reduced motion, no frames off screen, the pixel-ratio cap, and recovery after a
// WebGL context loss. Exit code 1 when something blocking turned up.
//
// Needs Playwright in the project (npm i -D playwright && npx playwright install chromium);
// with only playwright-core installed it drives an installed Chrome or Edge.
import { createReadStream, existsSync, mkdirSync, statSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { basename, dirname, extname, join, resolve, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import { inflateSync } from 'node:zlib';

/* ------------------------------------------------------------ arguments */

const argv = process.argv.slice(2);
const flag = (name, fallback) => {
  const i = argv.indexOf(`--${name}`);
  return i === -1 ? fallback : argv[i + 1];
};
const positional = argv.filter((a, i) => !a.startsWith('--') && !(i > 0 && argv[i - 1].startsWith('--')));
if (!positional[0]) {
  console.log('usage: node shadercheck.mjs <url | demo.html | folder> [out-dir] [--only name] [--frames N]');
  process.exit(2);
}
const target = positional[0];
const outDir = resolve(positional[1] ?? 'shader-shots');
const only = flag('only', '');
const frames = Number(flag('frames', 0));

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
  let last;
  // Without these flags Playwright's bundled browser draws WebGL in software (SwiftShader), which
  // is correct but tens of times slower, so frame times would mean nothing.
  const args = ['--enable-gpu', '--ignore-gpu-blocklist'];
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
  '.woff2': 'font/woff2', '.wasm': 'application/wasm', '.glsl': 'text/plain', '.frag': 'text/plain',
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

/* ------------------------------------------------------------ pixels */

function decodePNG(buf) {
  let pos = 8;
  let width = 0, height = 0, type = 0;
  const idat = [];
  while (pos < buf.length) {
    const len = buf.readUInt32BE(pos);
    const name = buf.toString('ascii', pos + 4, pos + 8);
    const data = buf.subarray(pos + 8, pos + 8 + len);
    if (name === 'IHDR') {
      width = data.readUInt32BE(0);
      height = data.readUInt32BE(4);
      type = data[9];
    } else if (name === 'IDAT') idat.push(data);
    pos += 12 + len;
  }
  const bpp = type === 6 ? 4 : 3;
  const raw = inflateSync(Buffer.concat(idat));
  const stride = width * bpp;
  const out = new Uint8Array(width * height * 4);
  const prev = new Uint8Array(stride);
  const cur = new Uint8Array(stride);
  for (let y = 0; y < height; y++) {
    const f = raw[y * (stride + 1)];
    const line = raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1));
    for (let i = 0; i < stride; i++) {
      const a = i >= bpp ? cur[i - bpp] : 0;
      const b = prev[i];
      const c = i >= bpp ? prev[i - bpp] : 0;
      let v = line[i];
      if (f === 1) v += a;
      else if (f === 2) v += b;
      else if (f === 3) v += (a + b) >> 1;
      else if (f === 4) {
        const p = a + b - c;
        const pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
        v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      }
      cur[i] = v & 255;
    }
    for (let x = 0; x < width; x++) {
      const o = (y * width + x) * 4;
      out[o] = cur[x * bpp];
      out[o + 1] = cur[x * bpp + 1];
      out[o + 2] = cur[x * bpp + 2];
      out[o + 3] = 255;
    }
    prev.set(cur);
  }
  return { width, height, data: out };
}

const luma = (d, o) => 0.2126 * d[o] + 0.7152 * d[o + 1] + 0.0722 * d[o + 2];

/** 8×8 block means of luma: grain averages out, the picture's actual motion stays. */
function blocks(img, n = 8) {
  const w = Math.floor(img.width / n), h = Math.floor(img.height / n);
  const out = new Float64Array(w * h);
  for (let by = 0; by < h; by++)
    for (let bx = 0; bx < w; bx++) {
      let s = 0;
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) s += luma(img.data, ((by * n + y) * img.width + bx * n + x) * 4);
      out[by * w + bx] = s / (n * n);
    }
  return out;
}
function motion(a, b) {
  if (a.width !== b.width || a.height !== b.height) return 255;
  const A = blocks(a), B = blocks(b);
  let s = 0;
  for (let i = 0; i < A.length; i++) s += Math.abs(A[i] - B[i]);
  return s / Math.max(1, A.length);
}
function stats(img) {
  let s = 0, s2 = 0, lo = 255, hi = 0;
  const n = img.width * img.height;
  for (let o = 0; o < img.data.length; o += 4) {
    const l = luma(img.data, o);
    s += l;
    s2 += l * l;
    if (l < lo) lo = l;
    if (l > hi) hi = l;
  }
  return { mean: s / n, spread: Math.sqrt(Math.max(0, s2 / n - (s / n) ** 2)), range: hi - lo };
}
/**
 * Banding: in a smooth gradient with no dither, several neighbouring pixels share one exact colour,
 * then the colour steps by a single 8-bit level, then holds again. That staircase is what the eye
 * reads as contour lines. Flat fills that end at a hard edge (halftone paper, a cell's interior) are
 * not bands, so only runs that end in a one- or two-level step count. Dithered output has runs of a
 * pixel or two. Returns the share of sampled pixels that sit in such runs, along rows and columns.
 */
function bandShare(img) {
  let banded = 0, total = 0;
  const scan = (len, step, at) => {
    for (let k = 0; k < len; k++) {
      let run = 1;
      for (let m = 1; m < step; m++) {
        const o = at(k, m), p = at(k, m - 1);
        const same = img.data[o] === img.data[p] && img.data[o + 1] === img.data[p + 1] && img.data[o + 2] === img.data[p + 2];
        if (same) run++;
        else {
          const jump = Math.max(Math.abs(img.data[o] - img.data[p]), Math.abs(img.data[o + 1] - img.data[p + 1]), Math.abs(img.data[o + 2] - img.data[p + 2]));
          if (run >= 6 && jump <= 2) banded += run;
          total += run;
          run = 1;
        }
      }
      total += run;
    }
  };
  const rows = Math.floor(img.height / 10), cols = Math.floor(img.width / 10);
  scan(rows, img.width, (k, m) => ((k * 10 + 4) * img.width + m) * 4);
  scan(cols, img.height, (k, m) => (m * img.width + k * 10 + 4) * 4);
  return total ? banded / total : 0;
}

const pause = (ms) => new Promise((r) => setTimeout(r, ms));

/* ------------------------------------------------------------ in-page instrumentation */

// Before the page's scripts: name every uniform location, record what each canvas last set, count
// animation frames, keep each WebGL context, and allow the loop position to be pinned from outside.
const INSTRUMENT = () => {
  const w = window;
  w.__sc = { frames: 0, contexts: [], force: null };
  const raf = w.requestAnimationFrame.bind(w);
  w.requestAnimationFrame = (cb) => raf((t) => {
    w.__sc.frames++;
    cb(t);
  });
  const names = new WeakMap();
  for (const Ctx of [w.WebGL2RenderingContext, w.WebGLRenderingContext].filter(Boolean)) {
    const proto = Ctx.prototype;
    const getLoc = proto.getUniformLocation;
    proto.getUniformLocation = function (program, name) {
      const loc = getLoc.call(this, program, name);
      if (loc) names.set(loc, name);
      return loc;
    };
    const set1f = proto.uniform1f;
    proto.uniform1f = function (loc, v) {
      const name = loc && names.get(loc);
      if (name) {
        const u = (this.canvas.__u ||= {});
        u[name] = v;
        if (w.__sc.force !== null) {
          const period = Number(this.canvas.dataset.period) || u.u_period || u.uPeriod || 10;
          if (/progress/i.test(name)) v = w.__sc.force;
          else if (/time/i.test(name)) v = w.__sc.force * period;
        }
      }
      return set1f.call(this, loc, v);
    };
  }
  const get = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type, ...rest) {
    const ctx = get.call(this, type, ...rest);
    if (ctx && /webgl/.test(type) && !w.__sc.contexts.includes(ctx)) w.__sc.contexts.push(ctx);
    return ctx;
  };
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

// Never hang: a GPU reset can take the browser down mid-run, and a stalled page can stop answering.
let closing = false;
browser.on('disconnected', () => {
  if (closing) return;
  console.error('\nThe browser closed unexpectedly, most likely a GPU driver reset under load. Run again with --only <name> to check one shader at a time.');
  process.exit(2);
});
setTimeout(() => {
  console.error('\nshadercheck timed out after 15 minutes. Run again with --only <name> to check one shader at a time.');
  process.exit(2);
}, 15 * 60 * 1000).unref();

const blocking = [];
const notes = [];
const report = { url, at: new Date().toISOString(), shaders: {} };

/** A page on a paused clock: nothing moves until step() advances it. */
async function openPaused(options = {}) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, ...options });
  await context.addInitScript(INSTRUMENT);
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e.message).split('\n').slice(0, 6).join(' | ').slice(0, 400)));
  page.on('console', (m) => m.type() === 'error' && !/favicon/.test(m.location()?.url ?? '') && errors.push(m.text().slice(0, 300)));
  await page.clock.install({ time: 0 });
  await page.clock.pauseAt(100);
  await page.goto(url, { waitUntil: 'load', timeout: 45000 });
  await page.evaluate(() => document.fonts?.ready).catch(() => {});
  await pause(600);
  await page.clock.runFor(100);
  return { context, page, errors, step: (ms) => page.clock.runFor(ms) };
}

const canvasSel = (i) => `[data-sc-canvas="${i}"]`;

try {
  /* ---------- real time first: frame pacing on a settled page, before the paused-clock tests below
     queue hundreds of frames that the GPU is still working through afterwards */
  const live = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const lp = await live.newPage();
  await lp.goto(url, { waitUntil: 'load' });
  report.renderer = await lp.evaluate(() => {
    const gl = document.createElement('canvas').getContext('webgl2');
    const ext = gl?.getExtension('WEBGL_debug_renderer_info');
    return gl ? String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER)) : 'no WebGL2';
  });
  const software = /swiftshader|llvmpipe|software|microsoft basic/i.test(report.renderer);
  if (software) notes.push(`WebGL is running in software here (${report.renderer.slice(0, 60)}): the checks are valid, frame times are not`);
  await pause(4000);
  const gaps = await lp.evaluate(
    () =>
      new Promise((res) => {
        const t = [];
        const f = (now) => {
          t.push(now);
          if (t.length < 121) requestAnimationFrame(f);
          else res(t.slice(1).map((v, i) => v - t[i]).sort((a, b) => a - b));
        };
        requestAnimationFrame(f);
      }),
  );
  report.medianFrameMs = +gaps[gaps.length >> 1].toFixed(1);
  report.p95FrameMs = +gaps[Math.floor(gaps.length * 0.95)].toFixed(1);
  if (!software && report.medianFrameMs > 20) notes.push(`frames take ${report.medianFrameMs} ms (median) with the first screen's shaders running: below 60 fps on this machine. Lower maxDpr, or cut warp levels (patterns/performance.md)`);
  await live.close();

  /* ---------- discover */
  const main = await openPaused();
  const found = await main.page.evaluate(() => {
    const out = [];
    window.__sc.contexts.forEach((ctx, i) => {
      const c = ctx.canvas;
      if (!c?.isConnected) return;
      c.setAttribute('data-sc-canvas', String(i));
      const host = c.closest('[data-shader]');
      out.push({ i, name: host?.getAttribute('data-shader') || `shader-${i + 1}`, period: Number(c.dataset.period) || null, uniforms: Object.keys(c.__u || {}) });
    });
    return out;
  });
  const shaders = found.filter((s) => !only || s.name === only);
  if (!shaders.length) blocking.push('no WebGL canvas found on the page');

  for (const s of shaders) {
    const r = (report.shaders[s.name] = { period: s.period, uniforms: s.uniforms });
    const p = main.page;
    const sel = canvasSel(s.i);
    await p.locator(sel).scrollIntoViewIfNeeded();
    await pause(250);
    await main.step(50);
    const shoot = async (name) => decodePNG(await p.locator(sel).screenshot(name ? { path: join(outDir, `${s.name}-${name}.png`) } : {}));
    const at = async (progress, name) => {
      await p.evaluate((v) => (window.__sc.force = v), progress);
      await main.step(34);
      return shoot(name);
    };

    const rest = await shoot('frame');
    const st = stats(rest);
    r.size = `${rest.width}x${rest.height}`;
    if (st.spread < 1) blocking.push(`[${s.name}] draws a flat, blank picture`);

    // Read the uniforms now that it's on screen: a lazily compiled shader has set none before.
    s.uniforms = await p.evaluate((i) => Object.keys(window.__sc.contexts[i].canvas.__u || {}), s.i);
    r.uniforms = s.uniforms;
    const loopName = s.uniforms.find((u) => /progress/i.test(u)) ?? s.uniforms.find((u) => /time/i.test(u));
    if (!s.period) notes.push(`[${s.name}] no data-period on its canvas, so the loop length is unknown: add data-period="<seconds>"`);
    if (!loopName) notes.push(`[${s.name}] no uniform named *progress* or *time*, so the seam couldn't be located`);

    if (loopName && s.period) {
      // The seam: the frame just before progress 1 against progress 0, judged against an ordinary
      // step of the same size in the middle of the loop. Block means so grain doesn't count.
      const d = 1 / (24 * s.period);
      const a = await at(0.5);
      const b = await at(0.5 + d);
      const before = await at(1 - d, 'seam-before');
      const after = await at(0, 'seam-after');
      await p.evaluate(() => (window.__sc.force = null));
      const step = motion(a, b);
      const seam = motion(before, after);
      r.loop = { step: +step.toFixed(3), seam: +seam.toFixed(3), via: loopName };
      if (step < 0.02 && seam < 0.02) r.loop.static = true;
      else if (seam > 2 * step + 0.3) blocking.push(`[${s.name}] the loop jumps at its seam (a change of ${seam.toFixed(2)} where one ordinary frame changes ${step.toFixed(2)}): something moves on time that doesn't come back at progress 1`);

      // Does the running page itself repeat every period? (A runtime that never wraps time fails here.)
      // A whole period is hundreds of frames, so run it on a postage stamp with every other shader
      // switched off, in one-second chunks: fired back to back at full size they can flood the GPU
      // into a driver reset.
      await p.evaluate((sel) => {
        const c = document.querySelector(sel);
        c.dataset.scStyle = c.getAttribute('style') ?? '';
        c.style.setProperty('width', '160px', 'important');
        c.style.setProperty('height', '100px', 'important');
        for (const ctx of window.__sc.contexts) {
          if (ctx.canvas === c || !ctx.canvas.isConnected) continue;
          ctx.canvas.dataset.scDisplay = ctx.canvas.style.display;
          ctx.canvas.style.setProperty('display', 'none', 'important');
        }
      }, sel);
      await pause(300);
      await main.step(50);
      const t0 = await shoot();
      for (let left = s.period * 1000; left > 0; left -= 1000) {
        await main.step(Math.min(1000, left));
        await pause(30);
      }
      const t1 = await shoot();
      await p.evaluate((sel) => {
        const c = document.querySelector(sel);
        c.setAttribute('style', c.dataset.scStyle ?? '');
        for (const ctx of window.__sc.contexts) {
          if (ctx.canvas.dataset.scDisplay === undefined) continue;
          ctx.canvas.style.display = ctx.canvas.dataset.scDisplay;
          delete ctx.canvas.dataset.scDisplay;
        }
      }, sel);
      await pause(300);
      await main.step(50);
      r.repeats = +motion(t0, t1).toFixed(3);
      if (r.repeats > Math.max(0.5, step)) blocking.push(`[${s.name}] the running picture doesn't repeat after data-period (${s.period} s): the period attribute or the time handling is off`);
    }

    const share = bandShare(rest);
    r.banding = +share.toFixed(3);
    if (share > 0.15) notes.push(`[${s.name}] ${Math.round(share * 100)}% of the picture sits in one-level staircases: smooth areas may band. Add a one-step dither before output (st_finish has one)`);

    // Context loss: lose, restore, then make sure the canvas draws again and keeps moving.
    const ext = await p.evaluate((i) => {
      const ctx = window.__sc.contexts[i];
      window.__sc.ext = ctx.getExtension('WEBGL_lose_context');
      return !!window.__sc.ext;
    }, s.i);
    if (ext) {
      await p.evaluate(() => window.__sc.ext.loseContext());
      await main.step(200);
      await p.evaluate(() => window.__sc.ext.restoreContext());
      await pause(300);
      await main.step(100);
      const back = await shoot('after-context-loss');
      const sb = stats(back);
      r.contextLoss = { spreadBefore: +st.spread.toFixed(2), spreadAfter: +sb.spread.toFixed(2), meanBefore: +st.mean.toFixed(1), meanAfter: +sb.mean.toFixed(1) };
      if (st.spread >= 1 && (sb.spread < 1 || Math.abs(sb.mean - st.mean) > 0.5 * st.mean + 20)) blocking.push(`[${s.name}] doesn't draw again after a WebGL context loss: rebuild the program on webglcontextrestored`);
    }
  }

  /* ---------- off screen: nothing should be drawing */
  await main.page.evaluate(() => {
    document.documentElement.style.paddingBottom = '400vh';
    window.scrollTo(0, document.documentElement.scrollHeight);
  });
  await pause(500);
  await main.step(200);
  const f0 = await main.page.evaluate(() => window.__sc.frames);
  await main.step(1000);
  const offscreen = (await main.page.evaluate(() => window.__sc.frames)) - f0;
  report.offscreenFramesPerSecond = offscreen;
  if (offscreen > 5) notes.push(`with every shader scrolled out of view the page still runs ${offscreen} frames a second: pause the loop off screen (IntersectionObserver)`);

  /* ---------- export frames */
  if (frames > 0 && shaders[0]?.period) {
    const s = shaders[0];
    const dir = join(outDir, `${s.name}-frames`);
    mkdirSync(dir, { recursive: true });
    await main.page.evaluate(() => {
      document.documentElement.style.paddingBottom = '';
      window.scrollTo(0, 0);
    });
    await main.page.locator(canvasSel(s.i)).scrollIntoViewIfNeeded();
    await pause(300);
    await main.step(200);
    for (let k = 0; k < frames; k++) {
      await main.page.evaluate((v) => (window.__sc.force = v), k / frames);
      await main.step(34);
      await main.page.locator(canvasSel(s.i)).screenshot({ path: join(dir, `frame-${String(k + 1).padStart(4, '0')}.png`) });
    }
    report.export = { dir, frames, fps: +(frames / s.period).toFixed(3) };
  }
  for (const e of main.errors) blocking.push(`[page] ${e}`);
  await main.context.close();

  /* ---------- reduced motion: one still frame */
  const calm = await openPaused({ reducedMotion: 'reduce' });
  for (const s of shaders) {
    const sel = canvasSel(s.i);
    const exists = await calm.page.evaluate((i) => {
      const c = window.__sc.contexts[i]?.canvas;
      if (c) c.setAttribute('data-sc-canvas', String(i));
      return !!c;
    }, s.i);
    if (!exists) continue;
    await calm.page.locator(sel).scrollIntoViewIfNeeded();
    await pause(250);
    await calm.step(300);
    const a = decodePNG(await calm.page.locator(sel).screenshot({ path: join(outDir, `${s.name}-reduced.png`) }));
    await calm.step(3000);
    const b = decodePNG(await calm.page.locator(sel).screenshot());
    const drift = motion(a, b);
    report.shaders[s.name].reducedMotionDrift = +drift.toFixed(3);
    if (drift > 0.3) blocking.push(`[${s.name}] keeps moving under prefers-reduced-motion: draw one frame and stop`);
  }
  await calm.context.close();

  /* ---------- a 3× phone: the pixel-ratio cap */
  const phone = await openPaused({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
  const ratios = await phone.page.evaluate(() => window.__sc.contexts.filter((c) => c.canvas?.isConnected && c.canvas.clientWidth).map((c) => c.canvas.width / c.canvas.clientWidth));
  const worst = Math.max(0, ...ratios);
  report.phonePixelRatio = +worst.toFixed(2);
  if (worst > 2.05) notes.push(`on a 3× phone a shader renders at ${worst.toFixed(2)}× its CSS size: cap the pixel ratio at 2 (half again fewer pixels for no visible loss)`);
  await phone.context.close();

} finally {
  closing = true;
  await browser.close();
  server?.close();
}

/* ------------------------------------------------------------ summary */

writeFileSync(join(outDir, 'report.json'), JSON.stringify({ ...report, blocking, notes }, null, 2));
console.log(`\nshadercheck  ${url}\n`);
for (const [name, r] of Object.entries(report.shaders)) {
  const bits = [
    r.size,
    r.period ? `${r.period}s loop` : 'no period',
    r.loop ? (r.loop.static ? 'static' : `seam ${r.loop.seam} vs step ${r.loop.step}`) : null,
    r.repeats !== undefined ? `repeats ${r.repeats}` : null,
    r.contextLoss ? 'recovers from context loss' : null,
    r.reducedMotionDrift !== undefined ? `reduced-motion drift ${r.reducedMotionDrift}` : null,
  ].filter(Boolean);
  console.log(`  ${name.padEnd(14)} ${bits.join(' · ')}`);
}
console.log(`\n  page: ${report.offscreenFramesPerSecond ?? '?'} frames/s off screen · ${report.phonePixelRatio ?? '?'}× on a 3× phone · frames ${report.medianFrameMs ?? '?'} ms median, ${report.p95FrameMs ?? '?'} ms p95`);
console.log(`  GPU:  ${report.renderer ?? '?'}`);
if (report.export) {
  console.log(`\nexported ${report.export.frames} frames to ${report.export.dir}. For a looping MP4:\n  ffmpeg -framerate ${report.export.fps} -i "${join(report.export.dir, 'frame-%04d.png')}" -c:v libx264 -crf 24 -pix_fmt yuv420p -movflags +faststart -an loop.mp4`);
}
console.log(`\nshots in ${outDir}`);
console.log(blocking.length ? `\nBLOCKING (${blocking.length})\n  ${blocking.join('\n  ')}` : '\nnothing blocking');
if (notes.length) console.log(`\nnotes\n  ${notes.join('\n  ')}`);
console.log('\nNow open the shots and look at them.');
process.exit(blocking.length ? 1 : 0);
