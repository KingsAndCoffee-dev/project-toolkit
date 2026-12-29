'use strict';
// Toolkit: the toolkit's own actions, drawn here. Every Approve button on this screen is the person's yes.
(() => {
  const STEPS = [
    ['setup', 'Set up this project', 'Writes the checklist and the save guard.'],
    ['review', 'Read and approve AI rules', 'Read AGENTS.md and friends once, so unapproved edits get flagged.'],
    ['check', 'Check my work', 'Runs every check and explains anything wrong.'],
    ['ready', 'Is it safe to share?', 'Looks for secrets, risky files and oversized changes.'],
  ];
  const TABS = {
    Check: [],
    Library: [['wishlist', 'Waiting for you'], ['library', 'Tool library'], ['answers', 'Saved answers'], ['starter', 'Add starter skills']],
    Design: [['design', 'Design library'], ['materials', 'Material surfaces'], ['rules', 'Check design rules'], ['models', 'Check 3D models']],
    Settings: [],
    Guide: [],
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
    box.replaceChildren(el('p', 'dim', 'Working…'));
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
      el('span', res.status === 'good' ? 'safe' : 'caution', { good: 'All good', warn: 'Needs review', bad: 'Needs attention' }[res.status] || '')));
    for (const it of res.items || []) {
      const row = add(el('div', 'row'), el('b', it.level === 'bad' ? 'failed' : it.level === 'warn' ? 'caution' : 'safe', it.title));
      if (it.why) row.append(el('div', '', it.why));
      if (it.fix) row.append(el('div', 'dim', it.fix));
      const gap = /^gap:([0-9a-f]{16})$/.exec(it.kind || ''), look = /^(design|material):(.+)$/.exec(it.kind || '');
      if (gap) row.append(btn('Dismiss wish', () => run('wishlist', { name: gap[1] })));
      if (look) row.append(btn(look[1] === 'design' ? 'Show brief' : 'Show preset values', () => run(look[1] === 'design' ? 'design' : 'materials', { name: look[2] })));
      box.append(row);
    }
    if (/^#[0-9a-f]{6}$/i.test(res.swatch || '')) {
      const chip = el('i', 'swatch'); chip.style.background = res.swatch;
      box.append(add(el('p'), chip, ' Base colour ' + res.swatch));
    }
    const files = Object.entries(res.files || {});
    for (const [file, text] of files) {
      const d = add(el('details', 'find'), el('summary', '', file), el('pre', '', text));
      d.open = true;
      box.append(d);
    }
    if (res.switches) box.append(switches(res.switches));
    if (res.approve) box.append(approveBlock(res.approve));
    else if (name === 'review' && files.length && res.status !== 'good') box.append(approveBlock({ action: 'review' }));
    if (res.ai_message) box.append(add(el('details', 'find'), el('summary', '', 'Message to paste to an AI'), el('pre', '', res.ai_message),
      btn('Copy', e => navigator.clipboard.writeText(res.ai_message).then(() => { e.target.textContent = 'Copied'; }, say))));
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
          el('span', state === 'done' ? 'state done' : 'state', state === 'done' ? 'done' : s.next === id ? 'next' : state === 'skip' ? 'no files' : ''),
          btn(state === 'done' ? 'Again' : 'Start', () => run(id, {}, show), s.next === id ? 'primary' : ''));
      });
      const plan = (p.phases || []).map((ph, i) => el('div', 'row', `${i + 1}. ${ph.name}  ·  ${ph.status}`));
      body.replaceChildren(
        add(el('h2'), el('b', '', 'Project checklist'), btn('Health check', () => run('health'))),
        ...(s.exists ? steps : [el('p', 'caution', 'That folder was not found.')]),
        el('p', 'dim', `${o.pending} waiting for your OK · ${o.approved_total} approved tools · ${o.wishes} wishes · ${o.answered_offline} of ${o.lookups} answered offline`),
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
          c.setAttribute('aria-label', full);
          rows.push(add(el('div', 'row line'), el('span', 'what', `${section} · ${key.replaceAll('_', ' ')}`), c));
        }
      }
      body.replaceChildren(el('h2', '', 'Preferences'), ...rows);
      draw(set, out, 'settings');
    },
    async Guide() {
      const [g, f] = await Promise.all([call('guide'), call('features')]);
      const part = (title, list) => add(el('details', 'find'), el('summary', '', title), ...list.map(([a, b]) => add(el('p'), el('b', '', a + '. '), b)));
      body.replaceChildren(el('h2', '', 'How it works'), part('How it works', g.how || []), part('Routine', g.routine || []));
      out.replaceChildren(el('h2', '', 'All tools and commands'), ...f.features.map(x => add(el('div', 'row'), el('b', '', x.name), el('div', 'dim', x.what), el('div', 'mono', x.command))));
    },
  };

  async function show() {
    const acts = TABS[tab];
    if (acts.length) {
      body.replaceChildren(el('h2', '', tab), ...acts.map(([act, label]) => btn(label, () => { sub[tab] = act; run(act, {}, show); }, sub[tab] === act ? 'primary block' : 'block')));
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

  window.showToolkit = async () => {
    const root = $('toolkitbody');
    const r = await call('recent').catch(say);
    if (!r) return;
    const pick = el('select');
    pick.setAttribute('aria-label', 'Project folder');
    const paths = [...new Set([folder, r.here, ...r.recent.map(x => x.path)].filter(Boolean))];
    folder ||= paths[0];
    pick.append(...paths.map(p => { const o = el('option', '', p); o.selected = p === folder; return o; }));
    const move = async path => { folder = path; await call('remember').catch(say); out = null; open(tab); };
    pick.onchange = () => move(pick.value);
    const name = el('input'); name.placeholder = 'New project name'; name.setAttribute('aria-label', 'New project name');
    const parent = el('input'); parent.value = r.home; parent.setAttribute('aria-label', 'Folder to create it in');
    const maker = add(el('form'), name, parent, el('button', 'primary', 'Create'));
    maker.hidden = true;
    maker.onsubmit = async e => {
      e.preventDefault();
      const res = await call('newproject', { name: name.value, parent: parent.value }).catch(say);
      if (res?.ok) move(res.folder); else if (res) say({ message: res.error });
    };
    const tabs = el('div', 'tabs');
    tabs.append(...Object.keys(TABS).map(name => { const b = btn(name, () => { out = null; open(name); }); b.setAttribute('aria-selected', String(name === tab)); return b; }));
    body = el('div', 'card scroll');
    out ||= add(el('div', 'card scroll'), el('p', 'dim', 'Pick an action. What it finds shows here.'));
    root.replaceChildren(
      add(el('div', 'prow'), tabs, pick, btn('Browse…', () => call('pick').then(x => x.folder && move(x.folder), say)),
        btn('New project', () => { maker.hidden = !maker.hidden; })), maker,
      add(el('div', 'two'), body, out));
    await show();
  };
})();
