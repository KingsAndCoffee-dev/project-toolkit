// Every value below is set with textContent: job output, web finds and summaries are untrusted text.
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
const add = (parent, ...kids) => { parent.append(...kids); return parent; };
const $ = id => document.getElementById(id);
const fill = (id, nodes, empty) => $(id).replaceChildren(...(nodes.length ? nodes : [el('p', 'dim', empty)]));
let token = '', open = new Set(), timer;

async function post(action, body) {
  const r = await fetch('/api/' + action, { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) $('note').textContent = data.error;
  refresh();
  return data;
}
const button = (label, action, id, cls) => { const b = el('button', cls, label); b.onclick = () => post(action, { id }); return b; };
// The yes covers exactly what this card showed: the server refuses it if the job has changed since.
const approveJob = j => { const b = el('button', 'primary', 'Approve'); b.onclick = () => post('approve', { id: j.id, shown: j.shown }); return b; };
const what = j => j.meta.audits ? `Audit of job ${j.meta.audits}` : j.cap + '  ' + (j.args.path || j.args.query || j.args.prompt || '').slice(0, 110);

const TIERS = [
  ['Plain code', 'no AI', j => !j.cap.startsWith('llm.')],
  ['Local model', 'free', j => ['llm.local', 'llm.coder', 'llm.draft', 'llm.vision'].includes(j.cap)],
  ['Codex', 'your plan', j => j.cap === 'llm.codex'],
  ['Antigravity', 'your plan', j => j.cap === 'llm.antigravity'],
  ['Claude', 'your plan', j => j.cap === 'llm.claude'],
  ['Audits', 'second opinion', j => !!j.meta.audits],
];

function machine(s, name) {
  const n = s.nodes[name], key = s.computers[name], card = el('div', 'card');
  add(card, el('h3', '', name));
  if (!n) return add(card, el('p', 'dim', 'Reading…'));
  if (!n.Online) return add(card, el('p', 'failed', 'Offline'));
  const busy = [...s.jobs, ...(s.activity || [])].filter(j => j.state === 'running' && j.worker === key);
  if (!busy.length) add(card, el('p', 'dim', 'Idle: no job running'));
  for (const j of busy) add(card, el('p', 'done', `Working: ${j.title || `#${j.id} ${what(j)}`}`));
  add(card, el('p', n.Models?.length ? 'done' : 'dim', n.Models == null ? 'Models: could not check'
    : n.Models.length ? 'Loaded: ' + n.Models.map(m => `${m.name} (${m.gb} GB)`).join(', ') : 'No model loaded'));
  for (const [label, value] of [['CPU', n.CpuPercent], ['MEM', n.MemoryPercent], ['GPU', n.GPU?.Percent]]) {
    const bar = el('i');
    bar.style.setProperty('--v', Number(value) || 0);
    add(card, add(el('div', 'meter'), el('span', '', label), bar, el('span', '', value == null ? '–' : Math.round(value) + '%')));
  }
  return add(card,
    el('p', 'dim', (n.Drives || []).map(d => `${d.Name} ${d.FreeGB} GB`).join(' · ') + ' free'),
    el('p', n.Backup?.State === 'Healthy' ? 'done' : 'needs-approval', 'Backup: ' + (n.Backup?.State ?? 'unknown')),
    el('p', 'mono', Object.entries(s.busy[key]).map(([k, v]) => `${k} ${v}/${s.slots[key][k]}`).join('  ')));
}

function jobRow(s, j) {
  const d = el('details'); d.open = open.has(j.id);
  d.ontoggle = () => d.open ? open.add(j.id) : open.delete(j.id);
  const secs = j.finished && j.started ? ` · ${(j.finished - j.started).toFixed(1)}s` : '';
  const cost = j.usage?.reported_cost_usd ? ` · reported $${j.usage.reported_cost_usd.toFixed(4)}` : '';
  add(d, el('summary', '', what(j)), el('div', 'mono', `${Object.keys(s.computers).find(n => s.computers[n] === j.worker) || 'not started'} · ${j.meta.route || ''}${secs}${cost}`), el('pre', '', j.error || j.output || ''));
  const actions = el('div', 'actions');
  if (j.state === 'ready') add(actions, button('Pause', 'pause', j.id));
  if (j.state === 'paused') add(actions, button('Resume', 'resume', j.id));
  if (['ready', 'running', 'waiting', 'paused'].includes(j.state)) add(actions, button('Cancel', 'cancel', j.id));
  if (j.state === 'done' && j.output) {
    const copy = el('button', '', 'Copy');
    copy.onclick = () => navigator.clipboard.writeText(j.output).then(() => { $('note').textContent = `Copied job ${j.id}`; });
    add(actions, copy);
  }
  if (j.state === 'done' && j.cap.startsWith('llm.')) {
    if ('kept' in j.meta) add(actions, el('span', 'state ' + (j.meta.kept ? 'done' : 'failed'), j.meta.kept ? 'kept' : 'discarded'));
    else add(actions, button('Keep', 'keep', j.id), button('Discard', 'discard', j.id));
  }
  if (['done', 'failed', 'cancelled'].includes(j.state) && !j.meta.stage && !j.meta.audits) {
    const again = el('button', '', 'Again');
    again.onclick = () => post('submit', { cap: j.cap, args: j.args });
    add(actions, again);
  }
  const review = s.jobs.find(r => r.meta.audits === j.id && r.state === 'done');
  if (review) { const v = review.output.split('\n')[0]; add(actions, el('span', 'state ' + (/PASS/.test(v) ? 'done' : 'failed'), v)); }
  else if (j.state === 'done' && j.args.prompt && !j.meta.audits) add(actions, button('Audit', 'audit', j.id));
  return add(el('div', 'job'), el('span', 'mono', '#' + j.id), el('span', 'state ' + j.state, j.state), d, actions);
}

// Screens the server serves in a frame load the first time they are opened.
const FRAMES = { pcs: ['deck', 'deckframe'] };
async function showApp(name) {
  document.body.dataset.app = name;
  document.querySelectorAll('button[data-app]').forEach(b => b.setAttribute('aria-selected', b.dataset.app === name));
  $('note').textContent = '';
  if (name === 'map') return void window.showMap?.();
  if (name === 'live') return void window.showLive?.();
  if (name === 'tools') return void window.showTools?.();
  if (name === 'toolkit') return void window.showToolkit?.();
  if (['chat', 'setup', 'settings'].includes(name)) return void window.showPanel?.(name);
  if (!FRAMES[name]) return;
  const [action, box] = FRAMES[name], frame = $(box).querySelector('iframe');
  if (frame.src) return;
  const r = await post(action, {});
  if (r.url) frame.src = r.url;
}

// Home: the last few jobs and one line per computer
function drawRecent(s) {
  fill('recent', s.jobs.slice(0, 8).map(j => {
    const open_ = el('button', '', 'Open');
    open_.onclick = () => { open.add(j.id); showApp('jobs'); refresh(); };
    return add(el('div', 'row line'), el('span', 'state ' + j.state, j.state), el('span', 'what', `#${j.id}  ${what(j)}`), open_);
  }), 'No jobs yet.');
}
function drawPcs(s) {
  fill('pcsmini', Object.entries(s.computers).map(([name, key]) => {
    const n = s.nodes[name], busy = [...s.jobs, ...(s.activity || [])].some(j => j.state === 'running' && j.worker === key);
    const state = !n ? 'Reading…' : !n.Online ? 'Offline' : busy ? 'Busy' : 'Idle';
    const gauge = (label, value, cls) => {
      const fillbar = el('i', cls); fillbar.style.setProperty('--v', (Number(value) || 0) + '%');
      return add(el('div'), el('div', 'dim', `${label} ${value == null ? '–' : Math.round(value) + '%'}`), add(el('div', 'bar'), fillbar));
    };
    return add(el('div', 'pc'), add(el('div'), el('h3', '', name), el('div', 'state ' + (state === 'Offline' ? 'failed' : state === 'Busy' ? 'running' : 'done'), state)),
      gauge('CPU', n?.CpuPercent), gauge('GPU', n?.GPU?.Percent, 'b'));
  }), 'No computers set up.');
}

async function approveShelf(names) {
  const r = await post('shelf-approve', { names });
  if (r.approved) $('note').textContent = r.failed.length ? r.failed.join(' · ') : `Approved ${r.approved.join(', ')}`;
}
function approveButton(label, names) { const b = el('button', 'primary', label); b.onclick = () => { b.disabled = true; approveShelf(names); }; return b; }
function shelfActions(names) {
  const read = el('button', '', 'Read first');
  read.onclick = () => showApp('toolkit');
  return add(el('div', 'actions'), read, approveButton('Approve', names));
}
// Each find drops down to show why it was kept or thrown out. Redrawn only when it changes, so open ones stay open.
let drawnFinds = '';
function drawFinds(finds) {
  const now = JSON.stringify(finds);
  if (now === drawnFinds) return;
  drawnFinds = now;
  const drop = (row, kept) => {
    const why = row.why || {};
    const box = el('details', 'find');
    add(box, el('summary', '', `${why.score ?? '?'}/10  ${row.title}`));
    for (const [label, value] of [['Why', why.reason], ['What we would use it for', why.use], ['From the page', why.evidence], ['How it was decided', why.how], ['Licence', row.licence]])
      if (value) add(box, add(el('p'), el('strong', '', label + ': '), document.createTextNode(value)));
    for (const rule of why.rules || []) add(box, el('p', 'dim', '· ' + rule));
    if (row.url.startsWith('https://')) {
      const link = el('a', '', row.url);
      link.href = row.url; link.target = '_blank'; link.rel = 'noreferrer noopener';
      add(box, link);
    }
    return box;
  };
  const empty = text => [el('p', 'dim', text)];
  $('finds').replaceChildren(
    el('h3', '', `Kept (${finds.kept.length})`), ...(finds.kept.length ? finds.kept.map(r => drop(r, true)) : empty('Nothing judged yet.')),
    el('h3', '', `Thrown out as junk (${finds.rejected.length})`), ...(finds.rejected.length ? finds.rejected.map(r => drop(r, false)) : empty('Nothing thrown out yet.')));
}

function described(rows) {
  const box = el('details', 'find');
  add(box, el('summary', '', 'What this is'));
  for (const [label, value] of rows) if (value) add(box, add(el('p'), el('strong', '', label + ': '), document.createTextNode(value)));
  return box;
}

let drawnTidy = '';
function drawTidy(tidy) {
  const st = tidy.status;
  $('tidy').disabled = !!st.running;
  if (st.running) $('tidystate').textContent = `Sorting ${st.done} of ${st.total || '…'} on this computer`;
  else if (st.total) $('tidystate').textContent = `Sorted ${st.total - (st.failed || 0)} of ${st.total}. Open to read the summaries (in .toolkit/organized).`;
  $('tidy').onclick = event => { event.preventDefault(); $('tidy').disabled = true; post('tidy', {}); };
  const now = JSON.stringify(tidy.files);
  if (now === drawnTidy) return;
  drawnTidy = now;
  $('organized').replaceChildren(...tidy.files.map(f => add(el('details', 'find'), el('summary', '', f.name.replace('.md', '').replaceAll('-', ' ')), el('pre', '', f.text))));
}

const flagged = e => e.flags?.length ? [el('p', 'caution', 'Check: ' + e.flags.join(', '))] : [];

async function refresh() {
  let s, p;
  try {
    [s, p] = await Promise.all(['state', 'panels'].map(async name => (await fetch('/api/' + name)).json()));
  } catch { $('live').className = 'live'; $('live').textContent = 'offline'; return; }
  $('live').className = 'live on'; $('live').textContent = 'live';
  const online = Object.values(s.nodes).filter(n => n.Online).length;
  const waiting = s.jobs.filter(j => j.state === 'needs-approval');
  $('pill').textContent = `${Object.keys(s.nodes).length ? online + ' of ' + Object.keys(s.computers).length + ' computers online' : 'Checking computers'}  ·  ${waiting.length} waiting for you`;

  const auto = s.auto_research;
  $('autores').hidden = false;
  $('autores').textContent = auto.on ? `Auto-approve research: ON (${auto.left} left) · turn off` : 'Auto-approve research: off';
  $('autores').title = `Only the research loop's Codex and Antigravity jobs, on your plan tokens, for ${auto.hours} hours or ${auto.max} jobs`;
  $('autores').onclick = () => post('auto-research', { on: !auto.on });

  const card = s.gpu;
  $('gpuoff').hidden = $('gpulimit').hidden = false;
  $('gpuoff').classList.toggle('on', card.off);
  $('gpuoff').textContent = card.off ? 'Local models: OFF · turn on' : 'Turn local models off';
  $('gpuoff').title = 'Stops every model running on the graphics card of this computer. Model jobs wait until you turn it back on. Games and other apps are not touched.';
  $('gpuoff').onclick = () => post('gpu', { off: !card.off });
  $('gpulimit').textContent = `GPU ${card.usage ?? '?'}% · ${card.degrees ?? '?'}°C · eases at ${card.temp}°C${card.limit < 100 ? ` · ${card.limit}% limit` : ''}${card.slowed ? ' · slowing models' : ''}`;
  $('gpulimit').title = 'Click to change the temperature where models start slowing';
  $('gpulimit').onclick = () => {
    const temp = parseInt(prompt('Start slowing models at this graphics card temperature, 60 to 90 (°C)', card.temp), 10);
    if (temp) post('gpu', { temp });
  };

  drawFinds(p.finds || { kept: [], rejected: [] });

  const tidy = p.organized || { status: {}, files: [], notes: {} };
  drawTidy(tidy);

  const done = s.jobs.filter(j => j.state === 'done');
  $('tiers').replaceChildren(...TIERS.map(([name, cost, match]) => {
    const count = done.filter(match).length;
    return add(el('div', 'tier' + (count ? ' used' : '')), el('div', 'num', count), el('div', '', name), el('div', 'dim', cost));
  }));
  $('tiers').title = `Finished work among your last ${s.jobs.length} jobs`;

  const w = p.week || { tasks: 0, units: 0, long: 0 };
  const used = w.units >= 1e6 ? (w.units / 1e6).toFixed(1) + 'M' : Math.round(w.units / 1000) + 'k';
  $('week').textContent = `Chats here, last 7 days: ${w.tasks} tasks · ${used} weighted tokens · ${w.long} over 150k`;

  const shelf = p.toolkit.shelf.filter(e => e.waiting);
  const total = waiting.length + shelf.length;
  $('pill').textContent = `${Object.keys(s.nodes).length ? online + ' of ' + Object.keys(s.computers).length + ' computers online' : 'Checking computers'}  ·  ${total} waiting for you`;
  $('approvalbox').classList.toggle('busy', !!total);
  $('waitcount').textContent = total || '';
  const home = document.querySelector('.rail button[data-app="home"]');
  if (total) home.dataset.count = total; else delete home.dataset.count;
  const searches = waiting.filter(j => j.cap === 'research.search');
  $('allsearch').hidden = searches.length < 2;
  $('allsearch').onclick = () => searches.forEach(j => post('approve', { id: j.id, shown: j.shown }));
  const all = shelf.length > 1 ? [add(el('div', 'waiting'), el('h3', '', `${shelf.length} new items for your shelf`), approveButton('Approve all', shelf.map(e => e.name)))] : [];
  const about = e => tidy.notes[e.source?.startsWith('https://') ? e.source : e.name] || {};
  // an opened description stays open across the 8 second refresh
  const open = new Set([...document.querySelectorAll('#approvals .waiting')].filter(n => n.querySelector('details[open]')).map(n => n.dataset.row));
  const keep = (node, row) => { node.dataset.row = row; if (open.has(row)) node.querySelector('details').open = true; return node; };
  const items = shelf.map(e => keep(add(el('div', 'waiting'),
    add(el('div'), el('h3', '', e.name), el('p', 'dim', about(e).what || e.summary), ...flagged(e), described([
      ['What it is', about(e).what || e.summary],
      ['What it would be used for', about(e).use || (e.kind === 'reference' ? 'A link kept for reference. Approving lets chats be pointed to it; nothing is downloaded or run.' : 'A method or tool chats can be pointed to.')],
      ['Why it is here', e.why], ['Filed by', e.proposed_by], ['Kind', e.kind], ['Licence', e.licence], ['Source', e.source]])), shelfActions([e.name])), 'shelf:' + e.name));
  fill('approvals', all.concat(items, waiting.map(j => keep(add(el('div', 'waiting'),
    add(el('div'), el('h3', '', `#${j.id}  ${what(j)}`), el('p', j.cap === 'llm.draft' ? 'caution' : 'dim', s.capabilities[j.cap].purpose + (j.error ? ' · ' + j.error : '')),
      ...(j.cap === 'llm.draft' ? [el('pre', '', j.args.prompt)] : []), described([
        ['What it is', s.capabilities[j.cap].purpose], ['What will be sent or run', String(j.args.prompt || j.args.query || j.args.command || JSON.stringify(j.args))],
        ['Why it needs you', j.cap.startsWith('llm.') ? 'It uses your paid plan tokens or runs model-written code on this computer. No money is charged.' : 'This kind of job does not run without your yes.']])),
    add(el('div', 'actions'), button('Reject', 'cancel', j.id), approveJob(j))), 'job:' + j.id))), 'Nothing is waiting for you.');
  drawRecent(s);
  drawPcs(s);
  window.dsm = { state: s, what };
  const tally = Object.entries(s.scores || {}).map(([kind, caps]) => `${kind}: ` + Object.entries(caps).map(([cap, [kept, rated]]) => `${cap.slice(4)} ${kept}/${rated}`).join(', '));
  const board = tally.length ? [el('p', 'mono', `Kept answers · ${tally.join(' · ')}`)] : [];
  fill('jobs', [...board, ...s.jobs.map(j => jobRow(s, j))], 'No jobs yet.');
  $('nodes').replaceChildren(...Object.keys(s.computers).map(name => machine(s, name)));

  const t = p.toolkit;
  $('libsub').textContent = `ICM ${p.icm.online ? 'running' : 'not running'} · ${p.icm.cartridges.length} cartridges · ${t.shelf.filter(e => !e.waiting).length} approved · ${t.shelf.filter(e => e.waiting).length} to review`;
  fill('cartridges', p.icm.cartridges.map(c => add(el('div', 'row'), el('strong', '', c.name),
    el('span', c.risk === 'safe' ? 'safe' : 'caution', '  ' + c.risk), el('div', 'dim', c.summary))), 'No cartridges found.');
  fill('shelf', t.shelf.map(e => add(el('div', 'row'), el('strong', '', e.name), el('span', e.waiting ? 'caution' : 'safe', e.waiting ? '  waiting' : '  approved'), el('div', 'dim', e.summary), ...(e.waiting ? [shelfActions([e.name])] : []))), 'Nothing on the shelf yet.');
  const scores = (p.scores || []).map(r => add(el('div', 'row'), el('strong', '', r.model),
    el('div', 'mono', [`${r.run} run`, `${r.done} done`, `${r.failed} failed`,
      ...(r.passed_first + r.passed_later ? [`tests passed: ${r.passed_first} first try, ${r.passed_later} later`] : []),
      ...(r.median_seconds === null ? [] : [`median ${r.median_seconds}s`])].join(' · '))));
  fill('usage', scores.concat((p.lessons || []).map(l => add(el('div', 'row'), el('strong', '', 'Learned  '), el('span', '', l))).concat((p.usage || []).map(u => add(el('div', 'row'), el('span', 'mono', Math.round(u.units / 1000) + 'k  '), el('span', '', u.asked || '(continued work)'), el('div', 'mono', [Math.round(u.context / 1000) + 'k carried'].concat(u.tips).join(' · ')))))), 'Nothing yet. It fills as chats finish tasks.');
  fill('report', p.report ? [el('p', 'dim', p.report.date), el('pre', '', p.report.text)] : [], 'No report yet. One is written each night at 02:00, or at the next start.');
  fill('activity', t.activity.map(a => add(el('div', 'row'), el('span', 'mono', (a.at || '').slice(11, 16) + '  '), el('span', '', a.text))), 'Nothing yet.');
  fill('gaps', s.gaps.map(g => el('div', 'row', g)), 'Nothing missing.');
}

async function ask(input, request) {
  const r = await post('submit', { request });
  if (r.id) { $('note').textContent = `Job ${r.id}: ${r.cap} (${r.route})`; input.value = ''; }
}
$('ask').onsubmit = e => { e.preventDefault(); const v = $('text').value.trim(); if (v) ask($('text'), v); };
$('text').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('ask').requestSubmit(); } };
$('research').onsubmit =e => { e.preventDefault(); const v = $('topic').value.trim(); if (v) { ask($('topic'), 'research ' + v); } };

document.querySelectorAll('button[data-run]').forEach(b => b.onclick = async () => {
  const r = await post('submit', { cap: b.dataset.run, args: b.dataset.path ? { path: b.dataset.path } : {} });
  if (r.id) { open.add(r.id); $('note').textContent = `${b.textContent}: job ${r.id}`; }
});
document.querySelectorAll('button[data-fill]').forEach(b => b.onclick = () => { const box = $('text'); box.value = b.dataset.fill; box.focus(); });
$('helpopen').onclick = () => $('help').showModal();
$('helpclose').onclick = () => $('help').close();
document.body.dataset.app = 'home';
document.querySelectorAll('button[data-app]').forEach(b => b.onclick = () => showApp(b.dataset.app));
function choose(attr, chosen) { document.querySelectorAll(`[data-${attr}]`).forEach(b => b.tagName === 'BUTTON' && b.setAttribute('aria-selected', b === chosen)); }
document.querySelectorAll('button[data-pane]').forEach(b => b.onclick = () => { choose('pane', b); document.querySelectorAll('.pane').forEach(n => n.classList.toggle('on', n.id === b.dataset.pane)); });

// Ctrl+K: every screen and quick action in one searchable list
function paletteItems() {
  const q = $('q').value.trim().toLowerCase();
  const all = [...document.querySelectorAll('.rail button, .quick button, .top .prow button')].filter(b => !b.hidden);
  $('list').replaceChildren(...all.filter(b => b.textContent.toLowerCase().includes(q)).map(b => {
    const item = el('button', '', b.textContent);
    item.type = 'button';
    item.onclick = () => { $('palette').close(); b.click(); };
    return item;
  }));
}
function palette() { if ($('palette').open) return $('palette').close(); $('q').value = ''; paletteItems(); $('palette').showModal(); $('q').focus(); }
$('palopen').onclick = palette;
$('q').oninput = paletteItems;
$('q').onkeydown = e => { if (e.code === 'Enter') { e.preventDefault(); $('list').querySelector('button')?.click(); } };
addEventListener('keydown', e => { if ((e.ctrlKey || e.metaKey) && e.code === 'KeyK') { e.preventDefault(); palette(); } });
document.querySelectorAll('button[data-fill]').forEach(b => b.addEventListener('click', () => $('text').focus()));

(async () => {
  try { token = (await (await fetch('/api/session')).json()).token; } catch {}
  refresh();
  const events = new EventSource('/api/events');
  events.onmessage = () => { clearTimeout(timer); timer = setTimeout(refresh, 200); };
  setInterval(() => { if (!document.hidden) refresh(); }, 8000);
})();
