'use strict';
// Toolkit: the toolkit's own actions, drawn here. Every Approve button on this screen is the person's yes.
(() => {
  const STEPS = [
    ['setup', 'Step 1: Set up this project', 'Adds a to-do list and a guard that checks your work before it is saved.'],
    ['review', 'Step 2: Read the rules for AI', 'Read the instruction files the AI follows (like AGENTS.md). If someone changes them later, you get a warning.'],
    ['check', 'Step 3: Check my work', 'Runs every check and explains anything that is wrong.'],
    ['ready', 'Step 4: Is it safe to share?', 'Looks for passwords, private information, risky files and very large changes.'],
  ];
  const TABS = {
    Check: [],
    Library: [['wishlist', 'Waiting for your review'], ['library', 'Saved tools'], ['answers', 'Saved answers'], ['starter', 'Add beginner skills']],
    Design: [['design', 'Design looks'], ['materials', '3D surface materials'], ['rules', 'Check design rules'], ['models', 'Check 3D models']],
    Settings: [],
    Guide: [],
  };
  const PREF_WORDS = {
    'updates.mode': 'When there is a new version', 'updates.repo': 'Where new versions come from',
    'workspace.projects_root': 'Folder that holds your projects', 'workspace.design_library': 'Folder of design looks',
    'gates.default_mode': 'How thorough the checks are', 'gates.optional_checks': 'Extra checks',
    'ai.researcher_enabled': 'Let an AI look things up', 'ai.mcp_transport': 'How AI apps connect (leave as is)',
    'security.strict_network': 'Be strict about going online', 'ui.theme': 'Light or dark', 'ui.reduced_motion': 'Less movement on screen',
    'ui.auto_open_browser': 'Open the browser by itself',
  };
  const TAB_WORDS = { Check: 'Check my project', Library: 'Saved items', Design: 'Design help', Settings: 'Options', Guide: 'Guide' };
  // What the person should do with each answer: [when all is well, when something is flagged].
  const AFTER = {
    setup: ['Nothing to fix. Do the next step marked “Next”.', 'Read the red or orange lines: each says what went wrong. Fix that, then press “Run again”.'],
    review: ['Nothing to do. You will be warned if these files change.', 'Read the files shown below. If they say what you expect, tick the box and approve. If anything looks strange, do not approve; ask an AI about it.'],
    check: ['Your project passed. Do “Is it safe to share?” before you publish.', 'Fix red lines first; orange ones can wait. Use “A message you can paste to an AI” below, paste it into a chat, then run the check again.'],
    ready: ['It is safe to share this version.', 'Do not share yet. Fix every red line, run “Check my work”, then ask this again.'],
    health: ['Nothing to do.', 'Each line says which button or step fixes it. These are upkeep, not mistakes in your work.'],
    library: ['Nothing is waiting.', 'Read each item. Approve only what you understand and trust; leave the rest.'],
    wishlist: ['Nothing is waiting.', 'These are tools someone wished for. Remove any you do not want.'],
    answers: ['Nothing to do.', 'Compare an answer with its sources before marking it checked.'],
    starter: ['Added. They wait under “Waiting for your review”.', 'Read what was added, then approve what you want.'],
    design: ['These are ideas to copy layout from, not brands to imitate.', 'Fix the lines listed, or ask an AI to.'],
    materials: ['Give these numbers to whoever builds your 3D surfaces.', 'Fix the lines listed, or ask an AI to.'],
    rules: ['Your page follows the design rules.', 'Each line says what to change. Paste the list to an AI to have it fixed.'],
    models: ['Your 3D files are fine.', 'Each line says which file is too big or broken.'],
    settings: ['', 'A switch turns one habit on or off. If unsure, leave it as it is.'],
  };
  const PREF_HELP = {
    'updates.mode': 'Whether new toolkit versions are only announced or also installed.', 'updates.repo': 'The place updates come from. Leave as is.',
    'workspace.projects_root': 'New projects are made inside this folder.', 'workspace.design_library': 'Where example looks are kept.',
    'gates.default_mode': 'Stricter checks find more and take longer.', 'gates.optional_checks': 'Extra checks to run as well.',
    'ai.researcher_enabled': 'Lets an AI search the web for you.', 'ai.mcp_transport': 'How AI apps reach the toolkit. Changing it can disconnect them.',
    'security.strict_network': 'Blocks more kinds of going online.', 'ui.theme': 'Colours of the toolkit window.',
    'ui.reduced_motion': 'Turns moving effects off.', 'ui.auto_open_browser': 'Opens the toolkit window when it starts.',
  };
  let folder = '', tab = 'Check', sub = {}, busy = false, out, body;

  const call = async (name, args = {}) => {
    const r = await fetch('/api/toolkit', { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify({ name, args: { folder: folder || undefined, ...args } }) });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error);
    return data;
  };
  const btn = (label, onclick, cls) => { const b = el('button', cls, label); b.type = 'button'; b.onclick = onclick; return b; };
  const say = e => { $('note').textContent = e.message; };

  // Run one action and draw what it says into the result card. One at a time.
  const run = async (name, args = {}, then = () => {}) => {
    if (busy) return;
    busy = true;
    const box = out;
    box.replaceChildren(el('p', 'dim', 'Working… this can take a moment.'));
    try { const r = await call(name, args); draw(r, box, name); await then(r); }
    catch (e) { box.replaceChildren(el('p', 'caution', e.message)); }
    busy = false;
  };

  function approveBlock({ action, name }) {
    const tick = el('input'); tick.type = 'checkbox';
    const yes = btn(action === 'answers' ? 'Mark as checked' : name ? 'Approve this item' : 'Approve these files',
      () => run(action, { confirmed: true, name }), 'primary');
    yes.disabled = true;
    tick.onchange = () => { yes.disabled = !tick.checked; };
    const read = action === 'answers' ? 'I checked this answer against its sources.' : name ? `I read ${name} above and I trust it.` : 'I read the files above and they look right.';
    return add(el('div', 'prow approve'), add(el('label'), tick, ' ' + read), yes);
  }

  function draw(res, box, name) {
    box.replaceChildren(add(el('h2'), el('b', '', res.headline || (res.ok === false ? 'Needs attention' : 'Done')),
      el('span', res.status === 'good' ? 'safe' : 'caution', { good: 'All good', warn: 'Please look', bad: 'Needs fixing' }[res.status] || '')));
    for (const it of res.items || []) {
      const row = add(el('div', 'row'), el('b', it.level === 'bad' ? 'failed' : it.level === 'warn' ? 'caution' : 'safe', it.title));
      if (it.why) row.append(el('div', '', it.why));
      if (it.fix) row.append(el('div', 'dim', it.fix));
      const gap = /^gap:([0-9a-f]{16})$/.exec(it.kind || ''), look = /^(design|material):(.+)$/.exec(it.kind || '');
      if (gap) row.append(btn('Remove this wish', () => run('wishlist', { name: gap[1] })));
      if (look) row.append(btn(look[1] === 'design' ? 'Show the design notes' : 'Show the numbers', () => run(look[1] === 'design' ? 'design' : 'materials', { name: look[2] })));
      box.append(row);
    }
    if (/^#[0-9a-f]{6}$/i.test(res.swatch || '')) {
      const chip = el('i', 'swatch'); chip.style.background = res.swatch;
      box.append(add(el('p'), chip, ' Main colour ' + res.swatch));
    }
    const advice = AFTER[name];
    const words = advice && advice[res.status === 'warn' || res.status === 'bad' || res.approve ? 1 : 0];
    if (words) box.append(add(el('p', 'after'), el('strong', '', 'What to do with this: '), document.createTextNode(words)));
    const files = Object.entries(res.files || {});
    for (const [file, text] of files) {
      const d = add(el('details', 'find'), el('summary', '', file), el('pre', '', text));
      d.open = true;
      box.append(d);
    }
    if (res.switches) box.append(switches(res.switches));
    if (res.approve) box.append(approveBlock(res.approve));
    else if (name === 'review' && files.length && res.status !== 'good') box.append(approveBlock({ action: 'review' }));
    if (res.ai_message) box.append(add(el('details', 'find'), el('summary', '', 'Need help? A message you can paste to an AI'), el('pre', '', res.ai_message),
      btn('Copy the message', e => navigator.clipboard.writeText(res.ai_message).then(() => { e.target.textContent = 'Copied'; }, say))));
  }

  function switches(list) {
    const wrap = el('div');
    let group = '';
    for (const sw of list) {
      if (sw.group !== group) wrap.append(el('h3', '', group = sw.group));
      const flip = btn(sw.on ? 'On' : 'Off', () => run('toggle', { id: sw.id, on: !sw.on }), sw.on ? 'primary' : '');
      flip.setAttribute('role', 'switch');
      flip.setAttribute('aria-checked', String(sw.on));
      flip.setAttribute('aria-label', sw.label);
      wrap.append(add(el('div', 'row line'), add(el('div', 'what wrap'), el('b', '', sw.label), el('div', 'dim', sw.help)), flip));
    }
    return wrap;
  }

  // Left column per tab; the right column (out) shows the answer.
  const views = {
    async Check() {
      const [s, o, p] = await Promise.all([call('status'), call('overview'), call('progress')]);
      const steps = STEPS.map(([id, name, what]) => {
        const state = s.state?.[id];
        return add(el('div', 'row line'), add(el('div', 'what wrap'), el('b', '', name), el('div', 'dim', what)),
          el('span', state === 'done' ? 'state done' : 'state', state === 'done' ? 'Done' : s.next === id ? 'Next' : state === 'skip' ? 'Nothing to read' : ''),
          btn(state === 'done' ? 'Run again' : 'Start', () => run(id, {}, show), s.next === id ? 'primary' : ''));
      });
      const plan = (p.phases || []).map((ph, i) => el('div', 'row', `${i + 1}. ${ph.name}  ·  ${ph.status}`));
      body.replaceChildren(
        add(el('h2'), el('b', '', 'Project checklist'), btn('Quick health check', () => run('health'))),
        ...(s.exists ? steps : [el('p', 'caution', 'That folder was not found. Pick another one above.')]),
        el('p', 'dim', `${o.pending} waiting for your OK. ${o.approved_total} approved tools. ${o.wishes} tools wished for. ${o.answered_offline} of ${o.lookups} questions answered without the internet.`),
        ...(plan.length ? [el('h3', '', `${p.title || 'Plan'}: ${p.done} of ${p.phases.length} done`), ...plan] : []),
        el('h3', '', 'Latest activity'),
        ...(p.recent?.length ? p.recent.map(r => add(el('div', 'row'), el('span', 'mono', r.at.slice(11, 16) + '  '), el('span', '', r.text))) : [el('p', 'dim', 'Nothing yet.')]));
    },
    async Settings() {
      const [set, prefs] = await Promise.all([call('settings'), call('prefs')]);
      const rows = [];
      for (const [section, fields] of Object.entries(prefs.values || {})) {
        for (const [key, value] of Object.entries(fields)) {
          const full = `${section}.${key}`, choices = prefs.choices?.[full];
          const c = el(choices ? 'select' : 'input');
          if (choices) c.append(...choices.map(x => { const opt = el('option', '', x); opt.selected = x === value; return opt; }));
          else if (typeof value === 'boolean') { c.type = 'checkbox'; c.checked = value; }
          else c.value = value || '';
          c.onchange = () => call('prefs_set', { key: full, value: c.type === 'checkbox' ? c.checked : c.value }).catch(say);
          const label = PREF_WORDS[full] || `${section}: ${key}`.replaceAll('_', ' ');
          c.setAttribute('aria-label', label);
          c.dataset.tip = PREF_HELP[full] || label;
          rows.push(add(el('div', 'row line'), el('span', 'what', label), c));
        }
      }
      body.replaceChildren(el('h2', '', 'Your choices'), el('p', 'dim', 'These save as soon as you change them.'), ...rows);
      draw(set, out, 'settings');
    },
    async Guide() {
      const [g, f] = await Promise.all([call('guide'), call('features')]);
      const part = (title, list) => add(el('details', 'find'), el('summary', '', title), ...list.map(([a, b]) => add(el('p'), el('b', '', a + '. '), b)));
      body.replaceChildren(el('h2', '', 'How it works'), part('How it works', g.how || []), part('Routine', g.routine || []));
      out.replaceChildren(el('h2', '', 'Everything the Toolkit can do'), ...f.features.map(x => add(el('div', 'row'), el('b', '', x.name), el('div', 'dim', x.what), add(el('details'), el('summary', 'dim', 'Command (for experts)'), el('div', 'mono', x.command)))));
    },
  };

  async function show() {
    const acts = TABS[tab];
    if (acts.length) {
      body.replaceChildren(el('h2', '', TAB_WORDS[tab]), el('p', 'dim', 'Pick one. The answer shows on the right.'), ...acts.map(([act, label]) => btn(label, () => { sub[tab] = act; run(act, {}, show); }, sub[tab] === act ? 'primary block' : 'block')));
      return;
    }
    await views[tab]().catch(say);
  }

  const open = async name => {
    tab = name;
    if (TABS[name].length) sub[name] ||= TABS[name][0][0];
    await window.showToolkit();
    if (TABS[name].length) await run(sub[name]);
  };

  window.openToolkit = name => { tab = name; out = null; showApp('toolkit'); };

  window.showToolkit = async () => {
    const root = $('toolkitbody');
    const r = await call('recent').catch(say);
    if (!r) return;
    const pick = el('select');
    pick.setAttribute('aria-label', 'Project folder to check');
    const paths = [...new Set([folder, r.here, ...r.recent.map(x => x.path)].filter(Boolean))];
    folder ||= paths[0];
    pick.append(...paths.map(p => { const o = el('option', '', `${p.split(/[\\/]/).filter(Boolean).pop()}  (${p})`); o.value = p; o.selected = p === folder; return o; }));
    pick.style.maxWidth = '340px';
    const move = async path => { folder = path; await call('remember').catch(say); out = null; open(tab); };
    pick.onchange = () => move(pick.value);
    const name = el('input'); name.placeholder = 'New project name'; name.setAttribute('aria-label', 'New project name');
    const parent = el('input'); parent.value = r.home; parent.setAttribute('aria-label', 'Folder to create it in');
    const maker = add(el('form'), name, parent, el('button', 'primary', 'Make the folder'));
    maker.hidden = true;
    maker.onsubmit = async e => {
      e.preventDefault();
      const res = await call('newproject', { name: name.value, parent: parent.value }).catch(say);
      if (res?.ok) move(res.folder); else if (res) say({ message: res.error });
    };
    const tabs = el('div', 'tabs');
    tabs.append(...Object.keys(TABS).map(name => { const b = btn(TAB_WORDS[name], () => { out = null; open(name); }); b.setAttribute('aria-selected', String(name === tab)); return b; }));
    body = el('div', 'card scroll');
    out ||= add(el('div', 'card scroll'), el('p', 'dim', 'Press a Start button on the left. What it finds shows here.'));
    root.replaceChildren(
      add(el('div', 'prow'), tabs, el('span', 'dim', 'Project:'), pick, btn('Choose another folder…', () => call('pick').then(x => x.folder && move(x.folder), say)),
        btn('Make a new folder', () => { maker.hidden = !maker.hidden; })), maker,
      add(el('div', 'two'), body, out));
    await show();
  };
})();
