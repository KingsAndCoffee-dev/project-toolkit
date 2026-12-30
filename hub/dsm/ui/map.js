// Project map: project > prompt > tasks, subagents and jobs. Loaded by index.html, uses its el/add/token helpers.
// Everything from chats and jobs is drawn as canvas text or textContent: it is untrusted.
(() => {
  const root = $('mapframe');
  const css = el('style');
  css.textContent = `
  #mapframe{position:relative;min-height:420px}
  body[data-app="map"] #mapframe{display:block}
  #mapframe canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none;cursor:grab}
  .mhud{position:absolute;background:rgba(10,12,22,.82);border:1px solid var(--line);border-radius:14px;padding:12px;backdrop-filter:blur(14px);overflow:auto}
  #mleft{left:12px;top:12px;bottom:76px;width:230px} #mright{right:12px;top:12px;bottom:76px;width:310px}
  #mbar{left:12px;right:12px;bottom:12px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
  .mhud h3{margin:0 0 8px;font-size:13px;color:var(--dim)}
  .mhud label.proj{display:flex;gap:8px;align-items:center;min-height:32px;font-size:13px}
  .mhud label.proj input{width:auto;flex:none;margin:0}
  .mhud label.proj button{flex:1;text-align:left;background:none;border:0;padding:4px 0;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .mhud .row{display:block;width:100%;text-align:left;margin:0 0 6px;border-radius:10px;padding:8px 10px;font-size:13px}
  .mhud .row small{display:block;color:var(--dim);font-size:12px}
  .mhud input:not([type=checkbox]),.mhud textarea,.mhud select{width:100%;background:#0b0e18;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px;font:inherit;margin:2px 0 8px}
  #mbar input:not([type=checkbox]){width:260px;max-width:100%;margin:0}
  .mhud .acts{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
  .mhud p{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}
  @media (max-width:860px){#mleft{display:none}#mright{left:12px;width:auto;top:auto;height:38%}}
  @media (max-width:700px){#mright{bottom:150px;height:34%}}`;
  document.head.append(css);

  const canvas = el('canvas'); canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', 'Project map picture. Arrow keys move it, plus and minus zoom, 0 shows everything. The lists beside it say the same in words.');
  const left = el('div', 'mhud'); left.id = 'mleft';
  const right = el('div', 'mhud'); right.id = 'mright';
  const bar = el('div', 'mhud'); bar.id = 'mbar';
  const find = el('input'); find.placeholder = 'Search the map, then press Enter'; find.setAttribute('aria-label', 'Search the map for a request, step or job');
  const btn = (label, fn) => { const b = el('button', '', label); b.type = 'button'; b.onclick = fn; return b; };
  const status = el('span', 'dim', 'Reading your chats…');
  const hiddenBox = el('button', '', 'Show hidden dots'); hiddenBox.type = 'button'; hiddenBox.setAttribute('aria-pressed', 'false');
  add(bar, find, btn('Show everything', () => fit()), btn('Undo', () => edit({ op: 'undo' })), hiddenBox, status);
  root.append(canvas, left, right, bar);
  const g = canvas.getContext('2d');

  const PALETTE = ['#6fa8ff', '#ffb04d', '#7df0a0', '#ff8fb4', '#c9a0ff', '#7df0d0', '#ffe066', '#ff9a76'];
  const DOT = { done: '#7df0a0', running: '#6fd0ff', waiting: '#ffc766', failed: '#ff7d8b', completed: '#7df0a0', in_progress: '#6fd0ff', pending: '#59617d', cancelled: '#59617d', 'needs-approval': '#ffc766' };
  const AGENTS = ['None', 'Claude', 'Codex', 'Antigravity', 'Gemini', 'Local model', 'Script'];
  const KIND = { prompt: 'Something you asked', task: 'Step', subagent: 'Helper AI', job: 'Job', note: 'Your note' };
  const WORD = { done: 'done', completed: 'done', running: 'working', in_progress: 'working', waiting: 'waiting', pending: 'not started', failed: 'did not work', cancelled: 'stopped', 'needs-approval': 'needs your OK', ready: 'waiting its turn' };
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const stored = JSON.parse(localStorage.getItem('dsm-map') || '{}');
  let data = null, nodes = [], byId = new Map(), links = [], clusters = [];
  let view = { x: 0, y: 0, k: 1 }, sel = null, linking = false, showHidden = false, fitted = false, more = new Set();
  let shown = stored.shown || {}, clock = 0, last = 0, drag = null, pan = null, raw = '';

  const colour = name => PALETTE[[...name].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7) % PALETTE.length];
  const short = (s, n) => s.length > n ? s.slice(0, n - 1) + '…' : s;
  const when = at => at ? new Date(at * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
  const newest = p => p.prompts[p.prompts.length - 1].at;
  // New projects start visible only if used in the last three days; the person's tick wins after that.
  const visible = p => shown[p.path] ?? (Date.now() / 1000 - newest(p) < 3 * 86400);

  function node(id, kind, label, extra) {
    const e = data.edits.nodes[id] || {};
    const n = { id, kind, label: e.name || label, edit: e, ...extra };
    if (e.pos) { n.x = e.pos[0]; n.y = e.pos[1]; }
    nodes.push(n); byId.set(id, n);
    return n;
  }

  function build() {
    nodes = []; links = []; byId = new Map(); clusters = [];
    const list = data.projects.filter(visible);
    for (const p of list) {
      const prompts = p.prompts.slice(more.has(p.path) ? 0 : -12);
      // Oldest sits innermost, so earlier nodes stay put when a new prompt arrives.
      const spots = []; let ring = 170, at = 0;
      for (let i = 0; i < prompts.length; i++) {
        const room = Math.floor(2 * Math.PI * ring / 150);
        if (at >= room) { ring += 150; at = 0; }
        const count = Math.min(Math.floor(2 * Math.PI * ring / 150), prompts.length - i + at);
        spots.push([ring, at / count * 2 * Math.PI - Math.PI / 2 + ring / 300]); at++;
      }
      clusters.push({ p, prompts, spots, r: ring + 110, c: colour(p.name) });
    }
    // Pack clusters outward from the middle so projects never overlap.
    const placed = [];
    for (const c of [...clusters].sort((a, b) => b.r - a.r)) {
      for (let t = 0; ; t += .35) {
        const d = t * 26, x = Math.cos(t) * d * 1.5, y = Math.sin(t) * d;
        if (placed.every(o => Math.hypot(o.x - x, o.y - y) > o.r + c.r + 40)) { c.x = x; c.y = y; placed.push(c); break; }
      }
    }
    for (const c of clusters) {
      const hub = node('p:' + c.p.path, 'project', c.p.name, { c: c.c, project: c.p });
      hub.x ??= c.x; hub.y ??= c.y;
      c.prompts.forEach((q, i) => {
        const [r, a] = c.spots[i];
        const n = node('q:' + q.id, 'prompt', short(q.text, 34), { c: c.c, project: c.p, q, state: q.status, parent: hub });
        n.x ??= hub.x + Math.cos(a) * r; n.y ??= hub.y + Math.sin(a) * r;
        const kids = [
          ...q.tasks.map(t => ['t:' + q.id + ':' + t.name, 'task', t.name, t.status]),
          ...q.agents.map((s, j) => ['a:' + q.id + ':' + j, 'subagent', s.name, q.status === 'running' ? 'running' : 'done']),
          ...q.jobs.map(j => ['j:' + j.id, 'job', `#${j.id} ${j.text}`, j.state])];
        kids.forEach(([id, kind, label, state], j) => {
          const reach = 40 + Math.floor(j / 10) * 18, turn = a + (j % 10 - (Math.min(kids.length, 10) - 1) / 2) * .5;
          const k = node(id, kind, label, { c: c.c, project: c.p, q, state, parent: n });
          k.x ??= n.x + Math.cos(turn) * reach; k.y ??= n.y + Math.sin(turn) * reach;
        });
      });
    }
    for (const a of data.edits.added) {
      const parent = byId.get(a.parent);
      if (!parent) continue;
      const n = node(a.id, 'note', a.name, { c: parent.c, project: parent.project, parent });
      n.x ??= parent.x + 55; n.y ??= parent.y + 45;
    }
    if (!showHidden) {
      const gone = n => n && (n.edit.hidden || gone(n.parent));
      nodes = nodes.filter(n => !gone(n));
      byId = new Map(nodes.map(n => [n.id, n]));
    }
    for (const n of nodes) if (n.parent) links.push([n.parent, n]);
    for (const [a, b] of data.edits.links) if (byId.has(a) && byId.has(b)) links.push([byId.get(a), byId.get(b), true]);
    if (sel && !byId.has(sel)) sel = null;
  }

  function legend() {
    left.replaceChildren(el('h3', '', `Your projects (${data.projects.length})`), el('p', 'dim', 'Tick a project to show it. The number is how many things you asked.'));
    for (const p of data.projects) {
      const box = el('input'); box.type = 'checkbox'; box.checked = visible(p);
      box.setAttribute('aria-label', 'Show ' + p.name);
      box.onchange = () => { shown[p.path] = box.checked; localStorage.setItem('dsm-map', JSON.stringify({ shown })); build(); legend(); fit(); };
      const name = btn(`${p.name} · ${p.total}`, () => {
        if (!visible(p)) { box.checked = true; box.onchange(); }
        sel = 'p:' + p.path; panel(); focus(byId.get(sel), .75);
      });
      name.title = p.path || p.name; name.style.color = colour(p.name);
      left.append(add(el('label', 'proj'), box, name));
    }
  }

  const row = (title, sub, state, fn) => {
    const b = btn('', fn); b.className = 'row';
    add(b, el('span', '', title), el('small', '', sub));
    if (state) b.style.borderLeft = '3px solid ' + (DOT[state] || '#59617d');
    return b;
  };
  const go = id => () => { sel = id; const n = byId.get(id); if (n) focus(n, Math.max(view.k, 1)); panel(); };

  function panel() {
    right.replaceChildren();
    const n = sel && byId.get(sel);
    if (!n) {
      right.append(el('h3', '', 'The newest things you asked'), el('p', 'dim', 'Coloured edge: green is done, blue is working, orange is waiting.'));
      const all = nodes.filter(n => n.kind === 'prompt').sort((a, b) => b.q.at - a.q.at).slice(0, 14);
      for (const x of all) right.append(row(short(x.q.text, 70), `${x.project.name} · ${WORD[x.state] || x.state} · ${when(x.q.at)}`, x.state, go(x.id)));
      if (!all.length) right.append(el('p', 'dim', data.projects.length ? 'Tick a project on the left to see what you asked in it.' : 'No chats found yet. Use an AI chat in a project and it will show up here.'));
      return;
    }
    right.append(el('h3', '', n.kind === 'project' ? 'Project' : `${KIND[n.kind] || n.kind} in ${n.project.name}`));
    const field = (label, tag, value, key, options) => {
      const i = el(tag); i.id = 'mf-' + key;
      if (options) for (const o of options) i.append(el('option', '', o));
      i.value = value;
      i.onchange = () => edit({ op: 'set', id: n.id, [key]: i.value === 'None' ? '' : i.value });
      const l = el('label', 'dim', label); l.htmlFor = i.id;
      right.append(l, i);
    };
    if (n.kind === 'prompt') right.append(el('p', '', n.q.text), el('p', 'dim', `Chat: ${n.q.chat} · ${when(n.q.at)} · ${WORD[n.state] || n.state}`));
    else if (n.kind === 'project') right.append(el('p', 'dim', n.project.path || 'Jobs that could not be matched to a chat'));
    else right.append(el('p', '', n.label), el('p', 'dim', WORD[n.state] || n.state || 'You added this note'));
    if (n.q) {
      const group = (title, items) => { if (items.length) right.append(el('h3', '', title), ...items); };
      if (n.kind === 'prompt') {
        group('Steps', n.q.tasks.map(t => row(t.name, WORD[t.status] || t.status, t.status, go(`t:${n.q.id}:${t.name}`))));
        group('Helper AIs', n.q.agents.map((a, i) => row(a.name, a.type, 'done', go(`a:${n.q.id}:${i}`))));
        group('Jobs', n.q.jobs.map(j => row(`#${j.id} ${j.text}`, `${jobName(j.cap)} · ${WORD[j.state] || j.state}`, j.state, go('j:' + j.id))));
        if (n.q.files.length) right.append(el('h3', '', 'Files changed'), el('p', 'dim', n.q.files.join(', ')));
      }
      if (n.state === 'waiting' || n.state === 'needs-approval') right.append(btn('Go to Home to approve it', () => showApp('home')));
    }
    if (n.kind === 'project' && n.project.prompts.length > 12) right.append(btn(more.has(n.project.path) ? 'Show only the newest 12' : `Show all ${n.project.prompts.length}`, () => {
      more.has(n.project.path) ? more.delete(n.project.path) : more.add(n.project.path); build(); panel(); fit();
    }));
    field('Name', 'input', n.label, 'name');
    field('Note', 'textarea', n.edit.note || '', 'note');
    field('Status', 'select', n.edit.status || 'Active', 'status', ['Active', 'Blocked', 'Done']);
    field('Who is doing it', 'select', n.edit.agent || 'None', 'agent', AGENTS);
    const acts = el('div', 'acts');
    acts.append(btn('Add a note here', () => edit({ op: 'add', parent: n.id })),
      btn(linking ? 'Now click another dot' : 'Draw a line to…', () => { linking = !linking; panel(); }),
      n.kind === 'note' ? btn('Delete', () => { sel = null; edit({ op: 'delete', id: n.id }); })
        : btn(n.edit.hidden ? 'Show again' : 'Hide', () => edit({ op: 'set', id: n.id, hidden: !n.edit.hidden })),
      btn('Close', () => { sel = null; linking = false; panel(); }));
    right.append(acts);
  }

  async function edit(change) {
    const r = await fetch('/api/map-edit', { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify(change) });
    const answer = await r.json();
    if (!r.ok) { status.textContent = answer.error; return; }
    data.edits = answer; raw = ''; build(); panel();
  }

  async function load() {
    if (document.body.dataset.app !== 'map') return;
    try {
      const text = await (await fetch('/api/map')).text();
      if (text !== raw) {
        const next = JSON.parse(text);
        if (!next.projects) throw new Error(next.error || 'no data');
        raw = text; data = next; build(); legend();
        if (!right.contains(document.activeElement)) panel();
        if (!fitted && nodes.length) { fit(); fitted = true; }
      }
      const running = nodes.filter(n => n.kind === 'prompt' && n.state === 'running').length;
      const waiting = nodes.filter(n => n.kind === 'prompt' && n.state === 'waiting').length;
      status.textContent = `${running} working · ${waiting} waiting for you`;
    } catch (e) { status.textContent = 'Could not load the map: ' + e.message; }
  }

  const size = () => canvas.getBoundingClientRect();
  function fit() {
    const r = size();
    if (!nodes.length || !r.width) return;
    const xs = nodes.map(n => n.x), ys = nodes.map(n => n.y);
    const [a, b, c, d] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const wide = r.width > 860, l = wide ? 254 : 0, rt = wide ? 334 : 0, aw = r.width - l - rt, ah = r.height - 90;
    view.k = Math.min(1.4, aw / (b - a + 160), ah / (d - c + 100));
    view.x = l + aw / 2 - r.width / 2 - (a + b) / 2 * view.k;
    view.y = -38 - (c + d) / 2 * view.k;
  }
  function focus(n, k) {
    if (!n) return;
    view.k = k;
    view.x = -n.x * k + (size().width > 860 ? -40 : 0);
    view.y = -n.y * k;
  }

  const glows = new Map();
  function glow(c) {  // a pre-drawn halo is far cheaper than a blur per node
    if (!glows.has(c)) {
      const s = el('canvas'); s.width = s.height = 64;
      const x = s.getContext('2d'), grad = x.createRadialGradient(32, 32, 0, 32, 32, 32);
      grad.addColorStop(0, c + 'aa'); grad.addColorStop(.35, c + '33'); grad.addColorStop(1, c + '00');
      x.fillStyle = grad; x.fillRect(0, 0, 64, 64); glows.set(c, s);
    }
    return glows.get(c);
  }
  const RADIUS = { project: 15, prompt: 8, task: 4, subagent: 5, job: 4.5, note: 5 };

  function draw() {
    const r = size(), ratio = devicePixelRatio || 1;
    if (canvas.width !== Math.round(r.width * ratio) || canvas.height !== Math.round(r.height * ratio)) {
      canvas.width = Math.round(r.width * ratio); canvas.height = Math.round(r.height * ratio);
    }
    g.setTransform(ratio, 0, 0, ratio, 0, 0); g.clearRect(0, 0, r.width, r.height);
    const ox = r.width / 2 + view.x, oy = r.height / 2 + view.y, k = view.k;
    const at = n => [ox + n.x * k, oy + n.y * k];
    const q = find.value.trim().toLowerCase();
    for (const [a, b, mine] of links) {
      const [x, y] = at(a), [u, v] = at(b);
      const hot = b.state === 'running' || b.state === 'in_progress' || b.state === 'waiting' || b.state === 'needs-approval';
      g.strokeStyle = mine ? '#ffffff88' : b.c + (hot || b.id === sel || a.id === sel ? 'cc' : '44');
      g.lineWidth = hot ? 1.6 : 1; g.setLineDash(mine ? [5, 5] : []);
      g.beginPath(); g.moveTo(x, y); g.lineTo(u, v); g.stroke();
      if (hot && !still) { const p = (clock * .45 + b.x * .01) % 1; g.fillStyle = '#fff'; g.beginPath(); g.arc(x + (u - x) * p, y + (v - y) * p, 2, 0, 7); g.fill(); }
    }
    g.setLineDash([]); g.textAlign = 'center';
    for (const n of nodes) {
      const [x, y] = at(n);
      if (x < -120 || y < -120 || x > r.width + 120 || y > r.height + 120) continue;
      const rad = RADIUS[n.kind] * Math.min(1.5, Math.max(.55, k));
      const state = n.edit.status === 'Blocked' ? 'failed' : n.edit.status === 'Done' ? 'done' : n.state;
      const c = n.kind === 'project' ? n.c : DOT[state] || n.c;
      const live = state === 'running' || state === 'in_progress' || state === 'waiting' || state === 'needs-approval';
      g.globalAlpha = n.edit.hidden ? .3 : q && !n.label.toLowerCase().includes(q) ? .25 : 1;
      const halo = rad * (live && !still ? 3.6 + Math.sin(clock * 3) * .8 : 3);
      if (n.kind === 'project' || live || n.id === sel) g.drawImage(glow(c), x - halo, y - halo, halo * 2, halo * 2);
      g.fillStyle = n.kind === 'prompt' ? '#0b0e18' : c; g.strokeStyle = n.kind === 'prompt' ? c : n.c; g.lineWidth = 2;
      g.beginPath();
      if (n.kind === 'job') { g.moveTo(x, y - rad); g.lineTo(x + rad, y); g.lineTo(x, y + rad); g.lineTo(x - rad, y); g.closePath(); }
      else if (n.kind === 'subagent') g.rect(x - rad, y - rad, rad * 2, rad * 2);
      else g.arc(x, y, rad, 0, 7);
      g.fill(); if (n.kind === 'prompt' || n.kind === 'project') g.stroke();
      if (n.kind === 'project') for (let i = 0; i < 2; i++) {
        const spin = still ? i * 2 : clock * (i ? -.7 : 1);
        g.strokeStyle = n.c + '88'; g.lineWidth = 1.5; g.beginPath(); g.arc(x, y, rad + 7 + i * 6, spin, spin + 4); g.stroke();
      }
      if (n.id === sel) { g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.beginPath(); g.arc(x, y, rad + 6, 0, 7); g.stroke(); }
      const label = n.kind === 'project' || n.id === sel || (n.kind === 'prompt' ? k > .75 : k > 1.35);
      if (label) {
        g.font = (n.kind === 'project' ? '600 14px' : '12px') + ' system-ui,sans-serif';
        g.fillStyle = n.kind === 'project' ? '#fff' : '#b9c2e0';
        g.fillText(short(n.label, n.kind === 'project' ? 28 : 34), x, y + rad + (n.kind === 'project' ? 34 : 14));
      }
      if (n.edit.agent) { g.font = '11px system-ui,sans-serif'; g.fillStyle = '#7df0d0'; g.fillText(n.edit.agent, x, y - rad - 7); }
      g.globalAlpha = 1;
    }
  }

  function frame(now) {
    requestAnimationFrame(frame);
    if (document.body.dataset.app !== 'map' || document.hidden || now - last < 33) return;
    clock += Math.min(.1, (now - last) / 1000); last = now;
    draw();
  }

  const under = e => {
    const r = size(), x = (e.clientX - r.left - r.width / 2 - view.x) / view.k, y = (e.clientY - r.top - r.height / 2 - view.y) / view.k;
    for (let i = nodes.length - 1; i >= 0; i--) if (Math.hypot(nodes[i].x - x, nodes[i].y - y) < Math.max(RADIUS[nodes[i].kind] + 3, 9 / view.k)) return nodes[i];
  };
  canvas.onpointerdown = e => {
    const n = under(e);
    canvas.setPointerCapture(e.pointerId);
    if (n && linking && sel && n.id !== sel) { linking = false; return void edit({ op: 'link', a: sel, b: n.id }); }
    if (n) { sel = n.id; drag = { n, sx: e.clientX, sy: e.clientY, x: n.x, y: n.y, moved: false }; panel(); }
    else pan = { sx: e.clientX, sy: e.clientY, x: view.x, y: view.y, moved: false };
  };
  canvas.onpointermove = e => {
    const h = drag || pan;
    if (!h) return;
    const dx = e.clientX - h.sx, dy = e.clientY - h.sy;
    h.moved ||= Math.hypot(dx, dy) > 4;
    if (!h.moved) return;
    if (drag) {  // a node takes its children with it
      const mx = drag.x + dx / view.k - drag.n.x, my = drag.y + dy / view.k - drag.n.y;
      for (const n of nodes) for (let p = n; p; p = p.parent) if (p === drag.n) { n.x += mx; n.y += my; break; }
    } else { view.x = pan.x + dx; view.y = pan.y + dy; }
  };
  canvas.onpointerup = () => {
    if (drag?.moved) edit({ op: 'set', id: drag.n.id, pos: [drag.n.x, drag.n.y] });
    if (pan && !pan.moved && sel) { sel = null; linking = false; panel(); }
    drag = pan = null;
  };
  canvas.onwheel = e => {
    e.preventDefault();
    const r = size(), x = e.clientX - r.left - r.width / 2, y = e.clientY - r.top - r.height / 2;
    const k = Math.min(3, Math.max(.08, view.k * (e.deltaY < 0 ? 1.12 : 1 / 1.12)));
    view.x = x - (x - view.x) * k / view.k; view.y = y - (y - view.y) * k / view.k; view.k = k;
  };
  find.onkeydown = e => {
    if (e.key !== 'Enter') return;
    const q = find.value.trim().toLowerCase(), n = q && nodes.find(n => n.label.toLowerCase().includes(q));
    if (n) { sel = n.id; focus(n, Math.max(view.k, 1.4)); panel(); } else status.textContent = 'Nothing on the map has those words.';
  };
  canvas.onkeydown = e => {  // the map without a mouse
    const step = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
    if (step) { view.x += step[0]; view.y += step[1]; }
    else if (e.key === '+' || e.key === '=') view.k = Math.min(3, view.k * 1.2);
    else if (e.key === '-') view.k = Math.max(.08, view.k / 1.2);
    else if (e.key === '0') fit();
    else return;
    e.preventDefault();
  };
  hiddenBox.onclick = () => {
    showHidden = !showHidden; hiddenBox.setAttribute('aria-pressed', showHidden);
    hiddenBox.textContent = showHidden ? 'Stop showing hidden dots' : 'Show hidden dots';
    build(); panel();
  };

  window.showMap = () => { load(); };
  setInterval(() => { if (!document.hidden) load(); }, 6000);
  requestAnimationFrame(frame);
  if (location.hash === '#map') showApp('map');
})();
