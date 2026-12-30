// Every value below is set with textContent: job output, web finds and summaries are untrusted text.
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
const add = (parent, ...kids) => { parent.append(...kids); return parent; };
const $ = id => document.getElementById(id);
// Plain words for what the code calls things. Screens show these; the server still gets the real names.
const STATE_WORDS = { ready: 'Waiting its turn', running: 'Working', waiting: 'Waiting', 'needs-approval': 'Needs your OK', paused: 'Paused', done: 'Done', failed: 'Did not work', cancelled: 'Stopped' };
const stateWord = s => STATE_WORDS[s] || s;
const JOBS = {
  'sys.info': ['Check this computer', 'Looks at the processor and free disk space.'],
  'file.list': ['List a folder', 'Shows the files in a folder.'],
  'file.read': ['Read a file', 'Shows what is inside a file.'],
  'git.status': ['What changed', 'Lists the files changed since the last save point.'],
  'gate.fast': ['Quick project check', 'Runs a project’s quick checks.'],
  'research.search': ['Web search', 'Sends a few general words to GitHub, Hacker News and arXiv. You review what it finds.'],
  'research.follow': ['Second web search', 'Searches again, using ideas from the last round.'],
  'library.list': ['Show saved how-tos', 'Lists what is saved and what waits for your review.'],
  'llm.local': ['Ask the free AI', 'A small AI on your own computers answers.'],
  'llm.coder': ['Free AI writes code', 'An AI on this computer writes a code draft.'],
  'llm.vision': ['Free AI checks a picture', 'An AI on this computer looks at a picture.'],
  'llm.draft': ['Free AI writes and tests code', 'An AI on this computer writes code, then runs it to test it.'],
  'llm.claude': ['Ask Claude', 'Claude answers. It cannot change files.'],
  'llm.codex': ['Ask Codex', 'Codex answers. It can read but not change files.'],
  'llm.antigravity': ['Ask Antigravity', 'Antigravity (Google Gemini) answers with a plan.'],
  'team.edit': ['AI edits project files', 'Codex or Antigravity changes the named files in one project, with no network. It reports what changed.'],
  'orca.agent': ['AI agent changes files', 'An AI agent works on its own copy of a project and can change files there.'],
};
const jobName = cap => JOBS[cap]?.[0] || cap;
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
const what = j => {
  if (j.meta.audits) return `Second check of job ${j.meta.audits}`;
  const detail = (j.args.path || j.args.query || j.args.prompt || '').slice(0, 110);
  return jobName(j.cap) + (detail && detail !== '.' ? ': ' + detail : '');
};

const TIERS = [
  ['No AI', 'free', j => !j.cap.startsWith('llm.')],
  ['Free AI', 'free', j => ['llm.local', 'llm.coder', 'llm.draft', 'llm.vision'].includes(j.cap)],
  ['Codex', 'paid plan', j => j.cap === 'llm.codex'],
  ['Antigravity', 'paid plan', j => j.cap === 'llm.antigravity'],
  ['Claude', 'paid plan', j => j.cap === 'llm.claude'],
  ['Checks', 'second opinion', j => !!j.meta.audits],
];

function machine(s, name) {
  const n = s.nodes[name], key = s.computers[name], card = el('div', 'card');
  add(card, el('h3', '', name));
  if (!n) return add(card, el('p', 'dim', 'Reading…'));
  if (!n.Online) return add(card, el('p', 'failed', 'Off or not reachable. Check that it is switched on and connected.'));
  const busy = [...s.jobs, ...(s.activity || [])].filter(j => j.state === 'running' && j.worker === key);
  if (!busy.length) add(card, el('p', 'dim', 'Free right now: no job running'));
  for (const j of busy) add(card, el('p', 'done', `Working on: ${j.title || `#${j.id} ${what(j)}`}`));
  add(card, el('p', n.Models?.length ? 'done' : 'dim', n.Models == null ? 'Free AI: could not check'
    : n.Models.length ? 'Free AI ready to answer: ' + n.Models.map(m => `${m.name} (${m.gb} GB)`).join(', ') : 'Free AI is resting (it starts when needed)'));
  add(card, el('p', 'dim', 'How busy it is:'));
  for (const [label, value] of [['Processor', n.CpuPercent], ['Memory', n.MemoryPercent], ['Graphics card', n.GPU?.Percent]]) {
    const bar = el('i');
    bar.style.setProperty('--v', Number(value) || 0);
    add(card, add(el('div', 'meter'), el('span', '', label), bar, el('span', '', value == null ? '–' : Math.round(value) + '%')));
  }
  return add(card,
    el('p', 'dim', 'Free space: ' + (n.Drives || []).map(d => `drive ${d.Name} ${d.FreeGB} GB`).join(', ')),
    el('p', n.Backup?.State === 'Healthy' ? 'done' : 'needs-approval', 'Backup: ' + ({ Healthy: 'working', 'Not configured': 'not set up yet' }[n.Backup?.State] ?? n.Backup?.State ?? 'could not check')),
    el('p', 'dim', 'Jobs running now / most at once: ' + Object.entries(s.busy[key]).map(([k, v]) => `${SLOT_WORDS[k] || k} ${v}/${s.slots[key][k]}`).join(', ')));
}
const SLOT_WORDS = { cpu: 'normal', gpu: 'free AI', paid: 'paid AI', research: 'web search' };

function jobRow(s, j) {
  const d = el('details'); d.open = open.has(j.id);
  d.ontoggle = () => d.open ? open.add(j.id) : open.delete(j.id);
  const secs = j.finished && j.started ? ` · ${(j.finished - j.started).toFixed(1)}s` : '';
  const cost = j.usage?.reported_cost_usd ? ` · reported $${j.usage.reported_cost_usd.toFixed(4)}` : '';
  const where = Object.keys(s.computers).find(n => s.computers[n] === j.worker);
  add(d, el('summary', '', what(j)), el('div', 'mono', `${where ? 'Done on ' + where : 'Not started yet'}${secs ? ' · took' + secs.slice(2) : ''}${cost}`), el('pre', '', j.error || j.output || 'No answer yet.'));
  const actions = el('div', 'actions');
  if (j.state === 'ready') add(actions, button('Pause', 'pause', j.id));
  if (j.state === 'paused') add(actions, button('Resume', 'resume', j.id));
  if (['ready', 'running', 'waiting', 'paused'].includes(j.state)) add(actions, button('Stop', 'cancel', j.id));
  if (j.state === 'done' && j.output) {
    const copy = el('button', '', 'Copy answer');
    copy.onclick = () => navigator.clipboard.writeText(j.output).then(() => { $('note').textContent = `Copied job ${j.id}`; });
    add(actions, copy);
  }
  if (j.state === 'done' && j.cap.startsWith('llm.')) {
    if ('kept' in j.meta) add(actions, el('span', 'state ' + (j.meta.kept ? 'done' : 'failed'), j.meta.kept ? 'You said: useful' : 'You said: not useful'));
    else add(actions, button('Useful', 'keep', j.id), button('Not useful', 'discard', j.id));
  }
  if (['done', 'failed', 'cancelled'].includes(j.state) && !j.meta.stage && !j.meta.audits) {
    const again = el('button', '', 'Run again');
    again.onclick = () => post('submit', { cap: j.cap, args: j.args });
    add(actions, again);
  }
  const review = s.jobs.find(r => r.meta.audits === j.id && r.state === 'done');
  if (review) { const v = review.output.split('\n')[0]; add(actions, el('span', 'state ' + (/PASS/.test(v) ? 'done' : 'failed'), v)); }
  else if (j.state === 'done' && j.args.prompt && !j.meta.audits) add(actions, button('Double-check', 'audit', j.id));
  return add(el('div', 'job'), el('span', 'mono', '#' + j.id), el('span', 'state ' + j.state, stateWord(j.state)), d, actions);
}

// Screens the server serves in a frame load the first time they are opened.
const FRAMES = { pcs: ['deck', 'deckframe'] };
// Five pages, each with a few parts (the row under the top bar). A part is what the other scripts call an app.
// Every part says what it is for, what to do next, and offers the words it uses with what they mean.
let waitingCount = 0;
const PAGES = {
  home: ['home', 'Home', 'Ask for something, approve it, and see what is working now.', () => waitingCount
    ? 'read each item under “Waiting for your OK”, then press Approve or Reject.' : 'type what you want in the box at the top and press Run.', ['job', 'approval', 'free AI', 'paid plan']],
  jobs: ['home', 'Home: all jobs', 'Every job you asked for, newest first.', 'press a job to read its answer.', ['job', 'paid plan', 'how-to']],
  live: ['home', 'Home: live picture', 'A moving picture of the jobs. DSM sits in the middle and hands each job to a helper on one of your computers.', 'press a job in the list to follow it.', ['job', 'graphics card']],
  new: ['projects', 'Projects', 'Open a project or start a new one. A free AI asks a few questions, then the best AI takes the lead in the same chat.', () => document.querySelector('#newframe .wz-lead')
    ? 'talk to the lead. Press Go when you like the plan, or Stop at any time.' : document.querySelector('#newframe .wz-talk') ? 'answer in the chat.' : 'type your idea, or open a project below.', ['agent', 'approval', 'paid plan']],
  toolkit: ['projects', 'Projects: check a project', 'Free checks that look for mistakes and private information. They read your project; they do not change your code.', 'pick the project, then press Start on the step marked “Next”.', ['toolkit', 'save point', 'how-to']],
  map: ['projects', 'Projects: map', 'A picture of your past AI chats. Each big dot is a project. The smaller dots are things you asked.', 'press a dot to read it. Drag to move around and scroll to zoom.', ['agent']],
  chat: ['chat', 'Chat', 'One place to talk to any AI that is connected.', 'pick who to talk to, type in the box and press Send.', ['free AI', 'paid plan', 'approval', 'agent']],
  orca: ['chat', 'Chat: agents that edit files', 'Agents can change files in your projects. Each one works on its own copy, so your files stay safe.', 'press “New task”, or press a window to watch it.', ['agent', 'approval', 'branch']],
  tools: ['library', 'Library: saved tools', 'Small programs that each do one job, so no AI has to work it out again.', 'press Run to use one.', ['how-to']],
  howtos: ['library', 'Library: how-tos', 'Written ways of doing things. An approved one can be offered to your AI chats.', 'read one before you approve it.', ['how-to', 'approval']],
  finds: ['library', 'Library: web finds', 'Useful things found on the web. Nothing here is installed.', 'press a find to see why it was kept, or search for something new.', ['how-to']],
  pcs: ['settings', 'Settings: computers', 'How your two computers are doing: how busy they are, free space and backups.', 'nothing, unless a box says it is not reachable or a backup is not set up.', ['graphics card', 'free AI']],
  setup: ['settings', 'Settings: setup checklist', 'What DSM needs connected. A green dot means ready. An orange dot needs you.', 'press the button next to any orange dot.', ['toolkit']],
  settings: ['settings', 'Settings: options', 'How much the AI remembers and how hard your graphics card works. The starting values are fine.', 'change one thing at a time. It saves by itself.', ['free AI', 'graphics card']],
  help: ['settings', 'Settings: help', 'What this program is, who does the work and what costs money.', 'read what you need; nothing here changes anything.', ['job', 'agent', 'paid plan']],
};
const lastPart = { home: 'home', projects: 'new', chat: 'chat', library: 'tools', settings: 'pcs' };
let drawnWords = '';
function pageHead() {
  const [page, title, about, next, words] = PAGES[document.body.dataset.app] || PAGES.home;
  document.body.dataset.page = page;
  const line = 'Next: ' + (typeof next === 'function' ? next() : next);
  $('pagetitle').textContent = title; $('pagewhat').textContent = about;
  if ($('pagenext').textContent !== line) $('pagenext').textContent = line;  // screen readers hear it once
  if (window.term && drawnWords !== words.join()) { drawnWords = words.join(); $('pagewords').replaceChildren(el('span', 'dim', 'What these words mean:'), ...words.map(window.term)); }
}
async function showApp(name) {
  document.body.dataset.app = name;
  lastPart[PAGES[name][0]] = name;
  pageHead();
  for (const b of document.querySelectorAll('.rail button[data-page], #subnav button')) {
    const on = b.dataset.app ? b.dataset.app === name : b.dataset.page === PAGES[name][0];
    b.setAttribute('aria-selected', on);
    if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  }
  $('note').textContent = '';
  if (name === 'map') return void window.showMap?.();
  if (name === 'live') return void window.showLive?.();
  if (name === 'tools') return void window.showTools?.();
  if (name === 'toolkit') return void window.showToolkit?.();
  if (name === 'home') return void window.showWorking?.();
  if (['chat', 'setup', 'settings'].includes(name)) return void window.showPanel?.(name);
}
const showPage = page => showApp(lastPart[page]);
async function loadFrame(name) {
  const [action, box] = FRAMES[name], frame = $(box).querySelector('iframe');
  if (frame.src) return;
  const r = await post(action, {});
  if (r.url) frame.src = r.url;
}

// Home: the last few jobs and one line per computer
function drawRecent(s) {
  fill('recent', s.jobs.slice(0, 8).map(j => {
    const open_ = el('button', '', 'Read it');
    open_.setAttribute('aria-label', `Read job ${j.id}`);
    open_.onclick = () => { open.add(j.id); showApp('jobs'); refresh(); };
    return add(el('div', 'row line'), el('span', 'state ' + j.state, stateWord(j.state)), el('span', 'what', what(j)), open_);
  }), 'No jobs yet. Type something in the box at the top to make one.');
}
// Both computers, up front. A reading that is old says when it was taken; one that is missing says unknown.
function drawPcs(s) {
  const here = Object.values(s.computers).includes('peer') ? 'msi' : 'main-pc';  // where this page's leads run
  const percent = v => (v == null ? 'unknown' : Math.round(v) + '%');
  const projectOf = j => String(j.args?.path || j.meta?.project || '').replace(/\\/g, '/').split('/').filter(Boolean).pop();
  fill('pcsmini', Object.entries(s.computers).map(([name, key]) => {
    const n = s.nodes[name], live = !!n?.Online;
    const jobs = [...s.jobs, ...(s.activity || [])].filter(j => j.state === 'running' && j.worker === key);
    const leads = key === here ? (window.workingProjects || []).flatMap(p => p.rows
      .filter(r => r.state === 'working' && /\((lead|helper)\)$/.test(r.who)).map(r => `${p.name}: ${r.who}, ${r.job}`)) : [];
    const doing = [...jobs.map(j => `${projectOf(j) ? projectOf(j) + ': ' : ''}${j.title || `#${j.id} ${what(j)}`}`), ...leads];
    const state = !n ? 'unknown' : !n.Online ? 'Off or not reachable' : doing.length ? 'Busy' : 'Free';
    const old = n?.at && Date.now() / 1000 - n.at > 90 ? ` (as of ${new Date(n.at * 1000).toLocaleTimeString()})` : '';
    const gauge = (label, value, cls) => {
      const bar = el('i', cls); bar.style.setProperty('--v', (Number(live && value) || 0) + '%');
      return add(el('div'), el('div', 'dim', `${label} ${percent(live ? value : null)}`), add(el('div', 'bar'), bar));
    };
    const heat = key === here && s.gpu?.degrees != null ? `${s.gpu.degrees}°C` : 'unknown';
    const disk = live && n.Drives?.length ? n.Drives.map(d => `${d.Name} ${d.FreeGB} GB free`).join(', ') : 'unknown';
    const model = !live || n.Models == null ? 'unknown' : n.Models.length ? n.Models.map(m => `${m.name} (${m.gb} GB)`).join(', ') : 'none loaded';
    return add(el('div', 'pcnow'),
      add(el('div', 'pchead'), el('h3', '', name), el('span', 'state ' + (state === 'Busy' ? 'running' : state === 'Free' ? 'done' : 'failed'), state + old)),
      add(el('div', 'pcgauges'), gauge('Processor', n?.CpuPercent), gauge('Graphics', n?.GPU?.Percent, 'b'), gauge('Memory', n?.MemoryPercent)),
      el('p', 'dim', `Graphics heat: ${heat}. Disk: ${disk}.`),
      el('p', 'dim', `Free AI model loaded: ${model}`),
      ...(doing.length ? doing.slice(0, 8).map(t => el('p', 'pcdoing', 'Now: ' + t))
        : [el('p', 'dim', live ? 'Now: nothing is running' : 'Now: unknown')]));
  }), 'No computers set up.');
}

async function approveShelf(names) {
  const r = await post('shelf-approve', { names });
  if (r.approved) $('note').textContent = r.failed.length ? r.failed.join(' · ') : `Approved ${r.approved.join(', ')}`;
}
function approveButton(label, names) { const b = el('button', 'primary', label); b.onclick = () => { b.disabled = true; approveShelf(names); }; return b; }
function shelfActions(names) {
  const read = el('button', '', 'Read it first');
  read.onclick = () => window.openToolkit('Library');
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
    add(box, el('summary', '', `Score ${why.score ?? '?'} out of 10: ${row.title}`));
    for (const [label, value] of [['Why', why.reason], ['What we would use it for', why.use], ['From the page', why.evidence], ['How it was decided', why.how], ['Licence (rules for using it)', row.licence]])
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
  if (st.running) $('tidystate').textContent = `Sorting ${st.done} of ${st.total || '…'} on this computer…`;
  else if (st.total) $('tidystate').textContent = `Sorted ${st.total - (st.failed || 0)} of ${st.total}. Click this line to read the summaries.`;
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
  } catch { $('live').className = 'live'; $('live').textContent = 'Not connected'; return; }
  $('live').className = 'live on'; $('live').textContent = 'Connected';
  const online = Object.values(s.nodes).filter(n => n.Online).length;
  const waiting = s.jobs.filter(j => j.state === 'needs-approval');

  const auto = s.auto_research;
  $('autores').hidden = false;
  $('autores').textContent = auto.on ? `Research may use my paid plan without asking: ON (${auto.left} jobs left). Turn off` : 'Research may use my paid plan without asking: off';
  $('autores').title = `If on, web research may ask Codex and Antigravity (your paid plan) without your OK, for ${auto.hours} hours or ${auto.max} jobs. Nothing else is affected.`;
  $('autores').setAttribute('aria-pressed', String(auto.on));
  $('autores').onclick = () => post('auto-research', { on: !auto.on });

  const card = s.gpu;
  $('gpuoff').hidden = $('gpulimit').hidden = false;
  $('gpuoff').classList.toggle('on', card.off);
  $('gpuoff').textContent = card.off ? 'Free AI is OFF. Turn it on' : 'Turn the free AI off';
  $('gpuoff').title = 'Turns off the free AI on this computer to free the graphics card. Its jobs wait until you turn it on again. Games and other apps are not touched.';
  $('gpuoff').onclick = () => post('gpu', { off: !card.off });
  $('gpulimit').textContent = card.slowed ? 'Graphics card too hot: free AI slowed' : `Set graphics heat limit${card.degrees == null ? '' : ` (now ${card.degrees}°C)`}`;
  $('gpulimit').title = `Using ${card.usage ?? '?'}% now. The free AI slows down at ${card.temp}°C to keep the card cool.`;
  $('gpulimit').onclick = () => {
    const temp = parseInt(prompt('How hot may the graphics card get before the free AI slows down? Type a number from 60 to 90 (degrees C).', card.temp), 10);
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
  $('week').textContent = `Your Claude chats in the last 7 days: ${w.tasks} tasks, about ${used} units of your plan used, ${w.long} very long chats.`;

  const shelf = p.toolkit.shelf.filter(e => e.waiting);
  const total = waiting.length + shelf.length + (window.leadAskCount || 0);  // leads waiting for a press count too
  $('pill').textContent = `${Object.keys(s.nodes).length ? online + ' of ' + Object.keys(s.computers).length + ' computers on' : 'Checking computers'} · ${total} waiting for your OK`;
  waitingCount = total; pageHead();
  $('approvalbox').classList.toggle('busy', !!total);
  $('waitcount').textContent = total || '';
  const home = document.querySelector('.rail button[data-page="home"]');
  if (total) home.dataset.count = total; else delete home.dataset.count;
  const searches = waiting.filter(j => j.cap === 'research.search');
  $('allsearch').hidden = searches.length < 2;
  $('allsearch').onclick = () => searches.forEach(j => post('approve', { id: j.id, shown: j.shown }));
  const all = shelf.length > 1 ? [add(el('div', 'waiting'), el('h3', '', `${shelf.length} new how-tos want to be saved`), approveButton('Approve all', shelf.map(e => e.name)))] : [];
  const about = e => tidy.notes[e.source?.startsWith('https://') ? e.source : e.name] || {};
  // an opened description stays open across the 8 second refresh
  const open = new Set([...document.querySelectorAll('#approvals .waiting')].filter(n => n.querySelector('details[open]')).map(n => n.dataset.row));
  const keep = (node, row) => { node.dataset.row = row; if (open.has(row)) node.querySelector('details').open = true; return node; };
  const items = shelf.map(e => keep(add(el('div', 'waiting'),
    add(el('div'), el('h3', '', e.name), el('p', 'dim', about(e).what || e.summary), ...flagged(e), described([
      ['What it is', about(e).what || e.summary],
      ['What it would be used for', about(e).use || (e.kind === 'reference' ? 'A web link saved to look at later. If you approve it, AI chats can be told about it. Nothing is downloaded or run.' : 'A way of doing something, or a tool, that AI chats can be told about.')],
      ['Why it is here', e.why], ['Added by', e.proposed_by], ['Kind', e.kind], ['Licence (rules for using it)', e.licence], ['Where it came from', e.source]])), shelfActions([e.name])), 'shelf:' + e.name));
  fill('approvals', all.concat(items, waiting.map(j => keep(add(el('div', 'waiting'),
    add(el('div'), el('h3', '', `#${j.id}  ${what(j)}`), el('p', j.cap === 'llm.draft' ? 'caution' : 'dim', (JOBS[j.cap]?.[1] || s.capabilities[j.cap].purpose) + (j.error ? ' · ' + j.error : '')),
      ...(j.cap === 'llm.draft' ? [el('pre', '', j.args.prompt)] : []), described([
        ['What it is', JOBS[j.cap]?.[1] || s.capabilities[j.cap].purpose], ['Exactly what will be sent or run', String(j.args.prompt || j.args.query || j.args.command || JSON.stringify(j.args))],
        ['Why it needs your OK', j.cap.startsWith('llm.') ? 'It uses your paid AI plan, or runs code an AI wrote on this computer. You are not charged extra money.' : 'This kind of job never starts without your OK.']])),
    add(el('div', 'actions'), button('Reject', 'cancel', j.id), approveJob(j))), 'job:' + j.id))), 'Nothing is waiting. You are all caught up.');
  drawRecent(s);
  drawPcs(s);
  window.dsm = { state: s, what };
  const tally = Object.entries(s.scores || {}).map(([kind, caps]) => `${kind} questions: ` + Object.entries(caps).map(([cap, [kept, rated]]) => `${jobName(cap)} ${kept} of ${rated}`).join(', '));
  const board = tally.length ? [el('p', 'dim', `Answers you marked useful. ${tally.join('. ')}.`)] : [];
  fill('jobs', [...board, ...s.jobs.map(j => jobRow(s, j))], 'No jobs yet. Type something in the box at the top to make one.');
  $('nodes').replaceChildren(...Object.keys(s.computers).map(name => machine(s, name)));

  const t = p.toolkit;
  $('libsub').textContent = `The no-AI helper is ${p.icm.online ? 'on' : 'off'}. It has ${p.icm.cartridges.length} skills. Saved how-tos: ${t.shelf.filter(e => !e.waiting).length} approved, ${t.shelf.filter(e => e.waiting).length} to review.`;
  fill('cartridges', p.icm.cartridges.map(c => add(el('div', 'row'), el('strong', '', c.name),
    el('span', c.risk === 'safe' ? 'safe' : 'caution', c.risk === 'safe' ? '  only reads' : '  can change things'), el('div', 'dim', c.summary))), 'No skills found.');
  fill('shelf', t.shelf.map(e => add(el('div', 'row'), el('strong', '', e.name), el('span', e.waiting ? 'caution' : 'safe', e.waiting ? '  needs your review' : '  approved'), el('div', 'dim', e.summary), ...(e.waiting ? [shelfActions([e.name])] : []))), 'Nothing saved yet.');
  const scores = (p.scores || []).map(r => add(el('div', 'row'), el('strong', '', r.model),
    el('div', 'mono', [`${r.run} started`, `${r.done} finished`, `${r.failed} did not work`,
      ...(r.passed_first + r.passed_later ? [`passed tests: ${r.passed_first} on the first try, ${r.passed_later} after more tries`] : []),
      ...(r.median_seconds === null ? [] : [`usually takes ${r.median_seconds} seconds`])].join(' · '))));
  fill('usage', scores.concat((p.lessons || []).map(l => add(el('div', 'row'), el('strong', '', 'Lesson learned: '), el('span', '', l))).concat((p.usage || []).map(u => add(el('div', 'row'), el('span', 'mono', Math.round(u.units / 1000) + 'k units  '), el('span', '', u.asked || '(kept working)'), el('div', 'mono', [Math.round(u.context / 1000) + 'k of memory carried along'].concat(u.tips).join(' · ')))))), 'Nothing yet. It fills as AI chats finish tasks.');
  $('usage').append(...(p.leads || []).map(t => add(el('div', 'row'), el('span', 'mono', (t.tokens === null ? 'no number' : t.tokens.toLocaleString() + ' tokens') + '  '),
    el('span', '', `${t.who} leading ${t.name}`), el('div', 'mono', `${t.how} · ${new Date(t.at * 1000).toLocaleString()}`))));
  fill('report', p.report ? [el('p', 'dim', p.report.date), el('pre', '', p.report.text)] : [], 'No report yet. One is written each night at 2 a.m., or the next time DSM starts.');
  fill('activity', t.activity.map(a => add(el('div', 'row'), el('span', 'mono', (a.at || '').slice(11, 16) + '  '), el('span', '', a.text))), 'Nothing yet.');
  fill('gaps', s.gaps.map(g => el('div', 'row', g)), 'Nothing is missing.');
}

async function ask(input, request) {
  const r = await post('submit', { request });
  if (r.id) {
    $('note').textContent = `Started job ${r.id}: ${jobName(r.cap)}.` + (r.state === 'needs-approval' ? ' It is waiting for your OK on Home.' : ' Find it under Latest jobs.');
    input.value = '';
  }
}
$('ask').onsubmit = e => { e.preventDefault(); const v = $('text').value.trim(); if (v) ask($('text'), v); };
$('text').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('ask').requestSubmit(); } };
$('research').onsubmit =e => { e.preventDefault(); const v = $('topic').value.trim(); if (v) { ask($('topic'), 'research ' + v); } };

document.querySelectorAll('button[data-run]').forEach(b => b.onclick = async () => {
  const r = await post('submit', { cap: b.dataset.run, args: b.dataset.path ? { path: b.dataset.path } : {} });
  if (r.id) { open.add(r.id); $('note').textContent = `Started job ${r.id}: ${b.textContent}. Find it under Latest jobs.`; }
});
document.querySelectorAll('button[data-fill]').forEach(b => b.onclick = () => { const box = $('text'); box.value = b.dataset.fill; box.focus(); });
document.body.dataset.app = 'home';
pageHead();
document.querySelectorAll('button[data-app]').forEach(b => b.onclick = () => showApp(b.dataset.app));
document.querySelectorAll('.rail button[data-page]').forEach(b => b.onclick = () => showPage(b.dataset.page));
addEventListener('load', pageHead);  // the word buttons come from guide.js, which loads after this file
$('deckopen').onclick = async () => {
  const box = $('deckframe'), show = box.hidden;
  box.hidden = !show;
  $('deckopen').setAttribute('aria-expanded', String(show));
  $('deckopen').textContent = show ? 'Hide the detailed view' : 'Show the detailed (technical) view';
  if (show) await loadFrame('pcs');
};
const PANE_WORDS = {
  activity: 'What DSM and its tools did, newest first.',
  usage: 'How much each AI was used, and tips to use less of your plan.',
  report: 'The checks DSM ran last night.',
  shelf: 'Ways of doing things that are saved so AI chats can reuse them.',
  cartridges: 'Simple jobs a small program can do without any AI.',
  gaps: 'Things someone asked for that no tool can do yet.',
};
$('panesub').textContent = PANE_WORDS.activity;
// Each card has its own row of tabs.
document.querySelectorAll('button[data-pane]').forEach(b => b.onclick = () => {
  const card = b.closest('.card');
  card.querySelectorAll('button[data-pane]').forEach(n => n.setAttribute('aria-selected', n === b));
  card.querySelector('.panesub').textContent = PANE_WORDS[b.dataset.pane];
  card.querySelectorAll('.pane').forEach(n => n.classList.toggle('on', n.id === b.dataset.pane));
});

// Ctrl+K: every screen and quick action in one searchable list
function paletteItems() {
  const q = $('q').value.trim().toLowerCase();
  const all = [...document.querySelectorAll('.rail button, #subnav button, .quick button, .top .prow button')].filter(b => !b.hidden);
  const label = b => { const n = b.querySelector('.nl'); return n ? `${n.firstChild.textContent}: ${n.lastChild.textContent}` : b.textContent; };
  $('list').replaceChildren(...all.filter(b => label(b).toLowerCase().includes(q)).map(b => {
    const item = el('button', '', label(b));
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
