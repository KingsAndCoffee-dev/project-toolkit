// LIVE 3D — swap pictures of 3D characters/products for the real, animated models.
//
// Markup (the <img> inside stays as the fallback for no-WebGL, reduced motion and data saver):
//   <div data-scene='{"cam":[0,1.3,5],"look":[0,0.9,0],"fov":30,
//        "cast":[{"id":"robot","clip":"Idle","at":[0,0,0],"ry":0.2},{"box":0.5,"at":[1,0.2,0]}]}'>
//     <img src="robot.png" alt="">
//   </div>
//
// Step scenes (e.g. a "How it works" list): one element, one scene per step, driven by your page:
//   <div data-steps='[ {scene}, {scene}, {scene} ]'>…</div>   then call  window.Live3D.steps(progress0to1)
// In a step scene, any cast member may add timed actions (lp = progress within that step, 0..1):
//   "enter":[a,b]          drop in from above between lp a and b
//   "path":[[x,y,z],…], "along":[a,b]   walk the points between lp a and b, facing the way it moves
//   "clipAt":[[lp,"Clip"],…]            switch animation clip at each lp
//   "showAt":[a,b]          visible only between lp a and b
//   "scaleIn":[a,b]         grow from 0 to full size between lp a and b (checkmarks, badges…)
//
// Config (optional, before this script):  window.LIVE3D_CONFIG = {
//   base:'assets/models/', height:1.7, models:{ robot:{ scale:0.9, matte:true } },
//   steps:[[0,0.33],[0.33,0.66],[0.66,1]] }
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

const CFG = Object.assign({ base: 'assets/models/', height: 1.7, models: {}, steps: [[0, 1 / 3], [1 / 3, 2 / 3], [2 / 3, 1]] }, window.LIVE3D_CONFIG);
const PHONE = matchMedia('(max-width: 760px)').matches;
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), cache = {};
const api = (window.Live3D = window.Live3D || {});

// Over http(s) fetch the .glb; opened straight from disk (file://), load the base64 copy made by compress.sh.
function source(id) {
  if (location.protocol !== 'file:') return Promise.resolve(CFG.base + id + '.glb');
  const url = () => 'data:model/gltf-binary;base64,' + window.LIVE3D_GLB[id];
  if (window.LIVE3D_GLB?.[id]) return Promise.resolve(url());
  return new Promise((ok, no) => { const s = document.createElement('script'); s.src = CFG.base + id + '.glb.js';
    s.onload = () => ok(url()); s.onerror = no; document.head.append(s); });
}
const load = id => (cache[id] ??= source(id).then(u => loader.loadAsync(u)));

function matte(m) { if (!m?.isMeshStandardMaterial) return; if (m.normalScale) m.normalScale.setScalar(0.18);
  m.roughness = 1; m.metalness = 0.04; m.roughnessMap = m.metalnessMap = null; }

export function box(s = 0.55, color = 0x8a5a2b) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(s, s * 0.8, s), new THREE.MeshStandardMaterial({ color, roughness: 0.95 }));
  m.add(new THREE.Mesh(new THREE.BoxGeometry(s * 0.22, s * 0.81, s * 1.01), new THREE.MeshStandardMaterial({ color: 0xb58a4c, roughness: 0.9 })));
  return m;
}

// A model standing on the ground at CFG.height tall, playing one clip. Returns {obj, play(name, t)}.
async function actor(c, mixers) {
  const g = await load(c.id), rig = clone(g.scene), opt = CFG.models[c.id] || {};
  rig.traverse(n => { if (n.isMesh) { n.material = n.material.clone(); if (opt.matte) matte(n.material); } });
  const mx = new THREE.AnimationMixer(rig); mixers.push(mx); let cur = null;
  const play = (name, t) => { const clip = g.animations.find(a => a.name === name) || g.animations.find(a => a.name === 'Idle') || g.animations[0];
    if (!clip) return; const a = mx.clipAction(clip); if (cur === a) return; a.reset().play(); if (cur) a.crossFadeFrom(cur, 0.25, false);
    if (t != null) a.time = t * clip.duration; cur = a; };
  play(c.clip || 'Idle', c.t ?? Math.random()); mx.update(0); rig.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(rig), s = (CFG.height / (b.max.y - b.min.y)) * (opt.scale || 1);
  rig.scale.setScalar(s); rig.position.y = -b.min.y * s;
  const obj = new THREE.Group(); obj.add(rig); return { obj, play };
}
async function build(c, mixers) {
  const o = c.box ? { obj: box(c.box, c.color) } : api.props?.[c.prop] ? { obj: api.props[c.prop](c) } : await actor(c, mixers);
  o.obj.position.fromArray(c.at || [0, 0, 0]); o.obj.rotation.y = c.ry || 0; o.def = c; o.home = o.obj.position.clone(); return o;
}

// One renderer per element; it only draws while the element is on screen.
function view(el, def) {
  const canvas = document.createElement('canvas'); canvas.className = 'live3d'; canvas.setAttribute('aria-hidden', 'true');
  const r = new THREE.WebGLRenderer({ canvas, antialias: !PHONE, alpha: true });
  r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 0.9;
  r.setPixelRatio(Math.min(devicePixelRatio, PHONE ? 1.25 : 2));
  const scene = new THREE.Scene();
  scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.6;
  scene.add(new THREE.HemisphereLight(0xd6dcf5, 0x3a2a55, 0.85));
  const key = new THREE.DirectionalLight(0xfff0e0, 1.8); key.position.set(3, 6, 5); scene.add(key);
  const rim = new THREE.DirectionalLight(0x9fc8ff, 1.0); rim.position.set(-4, 3, -4); scene.add(rim);
  const cam = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
  const aim = d => { cam.fov = d.fov || 30; cam.position.fromArray(d.cam || [0, 1.3, 6]); cam.lookAt(...(d.look || [0, 0.95, 0])); cam.updateProjectionMatrix(); };
  aim(def);
  const fit = () => { const w = el.clientWidth, h = el.clientHeight || w; if (!w) return; r.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); };
  const world = new THREE.Group(); scene.add(world);
  const v = { world, aim, mixers: [], onFrame: null, ptr: 0 };
  v.start = () => {
    fit(); new ResizeObserver(fit).observe(el); el.append(canvas); el.classList.add('is-3d');
    let on = false, last = 0;
    const tick = now => { if (!on) return; const dt = Math.min((now - last) / 1000, 0.05); last = now;
      v.mixers.forEach(m => m.update(dt)); world.rotation.y += (v.ptr - world.rotation.y) * 0.05; v.onFrame?.(dt);
      r.render(scene, cam); requestAnimationFrame(tick); };
    new IntersectionObserver(([e]) => { const was = on; on = e.isIntersecting; if (on && !was) { last = performance.now(); requestAnimationFrame(tick); } }).observe(el);
    addEventListener('pointermove', e => { v.ptr = (e.clientX / innerWidth - 0.5) * 0.5; }, { passive: true });
  };
  return v;
}

async function stage(el) {
  const def = JSON.parse(el.dataset.scene), v = view(el, def);
  for (const c of def.cast) v.world.add((await build(c, v.mixers)).obj);
  v.start();
}

const ease = x => x * x * (3 - 2 * x), seg = (x, [a, b]) => ease(Math.min(1, Math.max(0, (x - a) / (b - a))));
function act(o, lp) {
  const d = o.def;
  if (d.enter) { const k = seg(lp, d.enter); o.obj.position.y = o.home.y + (1 - k) * 2.2; o.obj.visible = k > 0.001; }
  if (d.showAt) o.obj.visible = lp >= d.showAt[0] && lp <= d.showAt[1];
  if (d.scaleIn) o.obj.scale.setScalar(Math.max(0.001, seg(lp, d.scaleIn)));
  if (d.path) { const pts = d.path, n = pts.length - 1, f = Math.min(n - 1e-6, seg(lp, d.along || [0, 1]) * n), k = Math.floor(f);
    const p0 = new THREE.Vector3(...pts[k]), p1 = new THREE.Vector3(...pts[k + 1]);
    o.obj.position.copy(p0.clone().lerp(p1, f - k)); o.obj.rotation.y = Math.atan2(p1.x - p0.x, p1.z - p0.z); }
  if (d.clipAt && o.play) { let name = d.clip; for (const [at, c] of d.clipAt) if (lp >= at) name = c; o.play(name); }
}
async function stepsStage(el) {
  const defs = JSON.parse(el.dataset.steps), v = view(el, defs[0]), groups = [];
  for (const def of defs) { const g = new THREE.Group(), items = []; for (const c of def.cast) { const o = await build(c, v.mixers); items.push(o); g.add(o.obj); }
    g.userData.items = items; groups.push(g); v.world.add(g); }
  let idx = -1, p = 0; api.steps = x => { p = x; };
  v.onFrame = () => {
    let i = CFG.steps.findIndex(([a, b]) => p < b); if (i < 0) i = CFG.steps.length - 1; i = Math.min(i, groups.length - 1);
    const [a, b] = CFG.steps[i], lp = Math.min(1, Math.max(0, (p - a) / (b - a)));
    if (i !== idx) { idx = i; groups.forEach((g, k) => (g.visible = k === i)); v.aim(defs[i]); groups[i].scale.setScalar(0.92); }
    groups[i].scale.lerp(new THREE.Vector3(1, 1, 1), 0.12);
    groups[i].userData.items.forEach(o => act(o, lp));
  };
  v.start();
}

// Guards: no 3D for reduced motion, no WebGL2, data saver, or a low battery that is not charging.
const lowPower = async () => {
  if (navigator.connection?.saveData || matchMedia('(prefers-reduced-data: reduce)').matches) return true;
  try { const b = await navigator.getBattery?.(); return !!b && !b.charging && b.level < 0.2; } catch { return false; }
};
const ok = !matchMedia('(prefers-reduced-motion: reduce)').matches
  && (() => { try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; } })();
api.enabled = false;
if (ok) lowPower().then(low => { if (low) return; api.enabled = true;
  const io = new IntersectionObserver(es => es.forEach(e => { if (!e.isIntersecting) return; io.unobserve(e.target);
    (e.target.dataset.steps ? stepsStage : stage)(e.target).catch(err => console.warn('Live3D kept the picture:', err)); }), { rootMargin: '300px' });
  document.querySelectorAll('[data-scene],[data-steps]').forEach(el => io.observe(el)); });
