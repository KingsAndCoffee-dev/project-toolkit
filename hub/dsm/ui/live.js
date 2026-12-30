// Live view: the jobs in flight, as they really are. Uses app.js's el/add/$ helpers and window.dsm.
// Job text is drawn as canvas text or textContent only: it is untrusted. No made-up progress numbers.
(() => {
  const root = $('liveframe');
  const canvas = el('canvas'); canvas.setAttribute('role', 'img'); canvas.setAttribute('aria-label', 'A picture of the jobs moving between DSM, the helpers and your computers. The same jobs are listed in words beside it.');
  const side = el('div', 'flight'), title = el('h2', '', 'Nothing is running'), list = el('div');
  const pause = el('button', '', 'Pause the movement'); pause.type = 'button';
  const legend = el('p', 'dim', 'Middle: DSM. Circles: the helpers. Diamonds: your computers. A moving dot is a job being done. An orange dot needs your OK.');
  side.append(title, legend, pause, list);
  root.append(canvas, side);
  const g = canvas.getContext('2d');

  const AGENTS = [['Claude', '#c9a0ff'], ['Free AI', '#7df0d0'], ['Codex', '#6fa8ff'], ['Antigravity', '#ffb04d'], ['No AI', '#9ea7c2'], ['Quick commands', '#ff8fb1']];
  const CAPS = { 'llm.claude': 0, 'llm.local': 1, 'llm.coder': 1, 'llm.draft': 1, 'llm.vision': 1, 'llm.codex': 2, 'llm.antigravity': 3, actuator: 5 };
  const ACTIVE = ['running', 'ready', 'waiting', 'needs-approval'];
  let still = matchMedia('(prefers-reduced-motion: reduce)').matches, turn = 0, clock = 0, last = 0, follow = null, drawnList = '', drag = null, frame = 0;

  // Queued jobs plus actuator runs and images. Finished ones stay below the running ones: most take only seconds.
  const jobs = () => {
    const state = window.dsm?.state;
    const all = [...(state?.activity || []), ...(state?.jobs || [])];
    // Running first, then what just finished, then a few waiting: old approvals must not push real work off the list.
    const held = j => j.state === 'waiting' || j.state === 'needs-approval';
    const running = all.filter(j => ACTIVE.includes(j.state) && !held(j));
    const done = all.filter(j => !ACTIVE.includes(j.state)).sort((a, b) => (b.finished || b.ended || b.at || 0) - (a.finished || a.ended || a.at || 0));
    return [...running, ...done.slice(0, 10), ...all.filter(held).slice(0, 4)];
  };
  const label = j => j.title ? j.title : `#${j.id} ${window.dsm.what(j)}`;

  function drawList(now) {
    const key = JSON.stringify(now.map(j => [j.id, j.state])) + follow;
    if (key === drawnList) return;
    drawnList = key;
    const flying = now.filter(j => j.state === 'running' || j.state === 'ready').length;  // waiting is not in flight
    title.textContent = flying ? `Working now: ${flying}` : 'Nothing is running';
    list.replaceChildren(...(now.length ? [] : [el('p', 'dim', 'No jobs yet. Ask for something in the box at the top and watch it here.')]), ...now.map(j => {
      const b = add(el('button', 'row'), el('span', '', label(j).slice(0, 70)), el('small', j.state, `${stateWord(j.state)} · done by: ${AGENTS[CAPS[j.cap] ?? 4][0]}`));
      b.type = 'button'; b.setAttribute('aria-pressed', follow === j.id);
      b.onclick = () => { follow = follow === j.id ? null : j.id; draw(); };
      return b;
    }));
  }

  function diamond(x, y, r, colour) {
    g.beginPath(); g.moveTo(x, y - r); g.lineTo(x + r, y); g.lineTo(x, y + r); g.lineTo(x - r, y); g.closePath();
    g.fillStyle = '#10131f'; g.fill(); g.strokeStyle = colour; g.lineWidth = 2; g.stroke();
  }
  function dot(x, y, r, colour, glow) {
    g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = colour; g.shadowColor = colour; g.shadowBlur = glow; g.fill(); g.shadowBlur = 0;
  }
  function text(words, x, y, colour = '#9ea7c2', size = 12) {
    g.fillStyle = colour; g.font = `${size}px Segoe UI, system-ui`; g.textAlign = 'center'; g.fillText(words, x, y);
  }

  function draw() {
    const now = jobs();
    drawList(now);
    const w = canvas.clientWidth, h = canvas.clientHeight, scale = devicePixelRatio || 1;
    if (!w || !h) return;
    if (canvas.width !== Math.round(w * scale) || canvas.height !== Math.round(h * scale)) { canvas.width = Math.round(w * scale); canvas.height = Math.round(h * scale); }
    g.setTransform(scale, 0, 0, scale, 0, 0);
    g.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h / 2, rx = Math.min(w * .42, h * .8), ry = Math.min(h * .4, rx * .62);
    const place = (angle, size) => [cx + Math.cos(angle) * rx * size, cy + Math.sin(angle) * ry * size];
    for (const size of [.5, .74, 1]) { g.beginPath(); g.ellipse(cx, cy, rx * size, ry * size, 0, 0, 7); g.strokeStyle = 'rgba(170,190,255,.14)'; g.lineWidth = 1; g.stroke(); }

    const agents = AGENTS.map(([name, colour], i) => { const [x, y] = place(turn + i * Math.PI * 2 / AGENTS.length, .5); return { name, colour, x, y, busy: now.some(j => j.state === 'running' && (CAPS[j.cap] ?? 4) === i) }; });
    const state = window.dsm?.state;
    const names = Object.keys(state?.computers || {});
    const pcs = names.map((name, i) => { const [x, y] = place(-turn * .5 + i * Math.PI * 2 / Math.max(names.length, 1) + Math.PI, 1); return { name, key: state.computers[name], x, y, online: state.nodes[name]?.Online }; });

    for (const a of agents) { g.beginPath(); g.moveTo(cx, cy); g.lineTo(a.x, a.y); g.strokeStyle = a.busy ? a.colour : 'rgba(170,190,255,.07)'; g.lineWidth = a.busy ? 1.5 : 1; g.stroke(); }

    now.filter(j => ACTIVE.includes(j.state)).forEach((j, i, flying) => {
      const agent = agents[CAPS[j.cap] ?? 4];
      const pc = pcs.find(p => p.key === j.worker);
      let x, y;
      if (j.state === 'running') {  // travels DSM > agent > computer, round and round until it finishes
        const t = (clock * .22 + i * .17) % 1;
        const [from, to, part] = t < .5 ? [{ x: cx, y: cy }, agent, t * 2] : [agent, pc || { x: cx, y: cy }, (t - .5) * 2];
        x = from.x + (to.x - from.x) * part; y = from.y + (to.y - from.y) * part;
      } else {  // waits on the middle ring
        [x, y] = place(Math.PI / 2 + (i - (flying.length - 1) / 2) * .34, .74);
      }
      const colour = j.state === 'running' ? agent.colour : j.state === 'needs-approval' ? '#ffc766' : '#9ea7c2';
      dot(x, y, follow === j.id ? 9 : 6, colour, follow === j.id ? 24 : 12);
      text(follow === j.id ? label(j).slice(0, 80) : j.title ? '' : '#' + j.id, x, y - 14, follow === j.id ? '#f2f4fb' : '#9ea7c2');
    });

    for (const a of agents) { g.beginPath(); g.arc(a.x, a.y, 13, 0, 7); g.fillStyle = '#10131f'; g.fill(); g.strokeStyle = a.colour; g.lineWidth = a.busy ? 3 : 1.5; g.stroke(); text(a.name, a.x, a.y + 28, a.busy ? '#f2f4fb' : '#9ea7c2'); }
    for (const p of pcs) { diamond(p.x, p.y, 17, p.online ? '#7df0d0' : '#ff7d8b'); text(`${p.name}${p.online ? '' : ' (offline)'}`, p.x, p.y + 34, '#f2f4fb'); }
    dot(cx, cy, 24 + (now.some(j => j.state === 'running') ? Math.sin(clock * 3) * 2 : 0), 'rgba(155,156,255,.9)', 34);
    text('DSM', cx, cy + 4, '#0a0c14', 13);
  }

  // About 30 frames a second, and only while this screen is showing: the graphics card belongs to the models.
  function tick(now) {
    frame = 0;
    if (document.body.dataset.app !== 'live') return;
    if (!last || now - last >= 33) {
      const step = last ? Math.min(now - last, 100) / 1000 : 0;
      last = now;
      if (!still && !document.hidden) { clock += step; if (!drag) turn += step * .05; }
      draw();
    }
    frame = requestAnimationFrame(tick);
  }

  canvas.onpointerdown = e => { drag = { x: e.clientX, turn }; canvas.setPointerCapture(e.pointerId); };
  canvas.onpointermove = e => { if (drag) turn = drag.turn + (e.clientX - drag.x) / 200; };
  canvas.onpointerup = canvas.onpointercancel = () => { drag = null; };
  const words = () => { pause.textContent = still ? 'Start the movement' : 'Pause the movement'; };
  pause.onclick = () => { still = !still; words(); };
  words();

  window.showLive = () => { last = 0; if (!frame) frame = requestAnimationFrame(tick); };
  if (location.hash === '#live') showApp('live');
})();
