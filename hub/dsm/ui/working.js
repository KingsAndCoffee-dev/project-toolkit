'use strict';
// Home, "Working now": each project, which AI (or plain code) is on it, what it was asked to do, how to stop it,
// what to do when a plan is running low, and how much of each plan is used.
// Comes from /api/working. Names, job text and suggestions are untrusted: textContent only.
(() => {
  const root = $('working');
  const STATE = { working: 'Working', ask: 'Needs your OK', waiting: 'Waiting', done: 'Finished', failed: 'Did not work' };
  const KINDS = [['claude', 'Claude'], ['free', 'Free AI'], ['codex', 'Codex'], ['antigravity', 'Antigravity'], ['code', 'Plain code']];
  const lamp = state => { const i = el('i', 'lamp ' + state); i.setAttribute('aria-hidden', 'true'); return i; };
  const chosen = new Map();  // what the person opened or closed stays that way
  const notes = new Map();   // half-typed quick messages, by project
  const plans = new Set();   // projects whose plan is showing
  let drawn = '', busy = false;

  const legend = add(el('p', 'legend'), ...KINDS.map(([kind, name]) => el('span', 'kind ' + kind, name)),
    ...Object.entries(STATE).map(([state, name]) => add(el('span'), lamp(state), document.createTextNode(' ' + name))));
  root.before(legend);
  const warns = el('div', 'planwarn'); warns.setAttribute('role', 'status');
  root.before(warns);

  // data-hold remembers which control had the keyboard, so a redraw can give it back
  const press = (label, hold, onclick, cls) => {
    const b = el('button', cls, label);
    b.type = 'button'; b.dataset.hold = hold;
    b.onclick = async () => { b.disabled = true; try { await onclick(); } finally { b.disabled = false; } };
    return b;
  };
  const held = hold => root.querySelector(`[data-hold="${CSS.escape(hold)}"]`);
  const again = () => { drawn = ''; return window.showWorking(); };
  const send = async (route, body) => { const answer = await post(route, body); await again(); return !answer.error; };

  // Also used by a project's chat, so a suggestion looks and works the same in both places.
  window.suggestBox = (suggest, act) => {
    const box = add(el('div', 'suggest'), el('p', 'suggest-head', suggest.text));
    suggest.tips.forEach((tip, i) => box.append(add(el('div', 'suggest-tip'), el('span', '', tip.text),
      ...(tip.button ? [press(tip.button, `tip ${suggest.text} ${i}`, () => act(tip.do))] : []))));
    if (suggest.keep) box.append(add(el('div', 'suggest-keep'), press(suggest.keep.button, `keep ${suggest.text}`, () => act(suggest.keep.do))));
    return box;
  };
  const suggestAct = todo => todo.kind === 'switch' ? send('lead', { op: 'switch', name: todo.name, to: todo.to })
    : todo.kind === 'keep' ? send('lead', { op: 'keep', name: todo.name }) : showApp('chat');

  // A lead waiting for the person's OK. Used here and in the project's chat.
  // Characters that hide or reorder text are written out, so what is read is what runs.
  const HIDDEN = /[\u0000-\u0008\u000b-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g;
  const shown = text => text.replace(HIDDEN, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
  window.askCard = (ask, answer, project) => {
    const choices = [['once', 'Allow once'], ...(ask.always ? [['always', 'Always for this project']] : []), ['no', 'No']];
    const buttons = choices.map(([choice, label]) => press(label, `ask ${ask.id} ${choice}`, () => answer(choice), choice === 'once' ? 'primary' : ''));
    const card = add(el('div', 'askcard'), el('h3', '', (project ? project + ': ' : '') + ask.title), el('pre', '', shown(ask.exact)),
      el('p', 'dim', ask.why), add(el('div', 'actions'), ...buttons));
    card.setAttribute('role', 'group');
    card.setAttribute('aria-label', 'Waiting for your OK');
    return card;
  };
  const askBox = el('div'); askBox.id = 'leadasks';
  $('approvals').before(askBox);
  let asked = '[]';
  // What an update is doing, what it paused, and what was carried on after a restart.
  const updateBox = el('div'); updateBox.id = 'updatebox'; updateBox.setAttribute('role', 'status');
  root.before(updateBox);
  let told = '';
  function drawUpdate(update) {
    const now = JSON.stringify(update);
    if (now === told) return;
    told = now;
    const report = update.report || {}, lines = [];
    if (update.stage) lines.push(el('p', '', 'Updating: ' + update.stage + (update.waiting?.length ? ' ' + update.waiting.join(', ') : '')));
    if (update.error) lines.push(el('p', '', update.error));
    for (const name of update.paused || []) {
      lines.push(add(el('p'), el('span', '', `Paused for the update: ${name}. `),
        press('Stop', 'stop paused ' + name, () => send('lead', { op: 'stop', name }))));
    }
    if (report.resumed?.length) lines.push(el('p', '', 'Carried on after the restart: ' + report.resumed.join(', ') + '.'));
    for (const held of report.held || []) lines.push(el('p', '', `Not resumed: ${held.name}. ${held.why}`));
    updateBox.replaceChildren(...lines);
  }
  function drawAsks(asks) {
    window.leadAskCount = asks.length;
    const now = JSON.stringify(asks);
    if (now === asked) return;  // redraw only on a change, so a button keeps the keyboard
    asked = now;
    askBox.replaceChildren(...asks.map(a => window.askCard(a, choice => send('lead', { op: 'answer', name: a.name, id: a.id, choice }), a.name)));
  }

  const stopOne = stop => stop.kind === 'job' ? send('cancel', { id: stop.id })
    : stop.kind === 'lead' ? send('lead', { op: 'stop', name: stop.name })
    : stop.kind === 'helper' ? send('lead', { op: 'stop_helper', name: stop.name, id: stop.id })
    : send('orca-act', { do: 'close', handle: stop.handle });

  function items(p) {
    const chat = p.chat, out = [];
    const stops = p.rows.filter(r => r.stop).map(r => r.stop);
    out.push({ text: 'Open folder', hint: 'Its files, in File Explorer', onClick: () => send('lead', { op: 'reveal', name: p.name }) });
    if (chat) {
      if (chat.go && !chat.running && !chat.finished)
        out.push({ text: 'Continue', hint: 'The lead carries on with the plan', onClick: async () => { if (await send('lead', { op: 'continue', name: p.name })) window.openChat(p.name); } });
      out.push({ text: 'Open chat', onClick: () => window.openChat(p.name) });
      for (const [tab, label] of [['preview', 'Preview'], ['log', 'Log'], ['usage', 'Usage']])
        out.push({ text: label, onClick: () => window.openChat(p.name, tab) });
      if (!chat.running) out.push({ text: 'Send a quick message', onClick: async () => {
        notes.set(p.name, notes.get(p.name) || ''); chosen.set(p.name, true);
        await again(); held('note ' + p.name)?.focus();
      } });
    }
    const lead = stops.find(s => s.kind === 'lead');
    if (lead) out.push({ text: 'Stop', hint: 'Ends the lead and what it started', onClick: () => stopOne(lead) });
    else if (stops.length) out.push({ text: stops.length === 1 ? 'Stop' : `Stop all ${stops.length}`, onClick: async () => { for (const s of stops) await stopOne(s); } });
    if (chat) {
      for (const room of chat.rooms.filter(r => r.id !== chat.lead)) {
        const full = room.left !== null && room.left <= 5;
        out.push({
          text: `Move lead to ${room.name} (${room.left === null ? 'no reading yet' : room.left + '% left'})`,
          disabled: chat.running || full,
          hint: chat.running ? 'Press Stop first' : full ? 'It is near its limit' : 'Your Go stays',
          onClick: () => send('lead', { op: 'switch', name: p.name, to: room.id }),
        });
      }
      out.push({ text: plans.has(p.name) ? 'Hide plan' : 'Show plan and progress', onClick: () => {
        if (!plans.delete(p.name)) { plans.add(p.name); chosen.set(p.name, true); }
        return again();
      } });
    }
    return out;
  }

  function quickNote(p) {
    const form = el('form', 'quicknote'); form.noValidate = true;
    const input = el('input'); input.type = 'text'; input.maxLength = 8000; input.value = notes.get(p.name);
    input.placeholder = 'Message to the lead. Enter sends, Escape closes.';
    input.setAttribute('aria-label', 'Quick message for ' + p.name); input.dataset.hold = 'note ' + p.name;
    input.oninput = () => notes.set(p.name, input.value);
    input.onkeydown = e => { if (e.key === 'Escape') { notes.delete(p.name); again(); } };
    form.onsubmit = async e => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text) return;
      notes.delete(p.name);
      if (!await send('lead', { op: 'say', name: p.name, text })) { notes.set(p.name, text); again(); }
    };
    return add(form, input, el('button', 'primary', 'Send'));
  }

  function task(p, r, i) {
    const row = add(el('div', `task ${r.kind} ${r.state}`), lamp(r.state), el('b', '', r.who), el('span', 'what', r.job), el('span', 'say', STATE[r.state]));
    if (r.stop) {
      const b = press('Stop', `stop ${p.name} ${i}`, () => stopOne(r.stop), 'rowstop');
      b.setAttribute('aria-label', `Stop ${r.who} on ${p.name}`);
      row.append(b);
    }
    for (const text of [r.cant, r.note]) if (text) row.append(el('span', 'cant', text));
    return row;
  }

  function project(p) {
    const top = p.rows[0].state, now = p.rows.filter(r => r.state === 'working');
    const used = [...new Set((now.length ? now : p.rows).map(r => r.who))];
    const box = el('details', 'proj ' + top);
    box.dataset.name = p.name;
    box.open = chosen.has(p.name) ? chosen.get(p.name) : top === 'working' || top === 'ask';
    const title = add(el('summary'), lamp(top), el('b', '', p.name), el('span', 'dim', `${now.length ? now.length + ' working' : STATE[top]} · ${used.join(', ')}`));
    title.dataset.tip = 'Press Enter to show or hide the AIs on this project and what each was asked.';
    title.dataset.hold = 'proj ' + p.name;
    title.onclick = () => chosen.set(p.name, !box.open);
    add(box, title, ...p.rows.map((r, i) => task(p, r, i)));
    if (plans.has(p.name) && p.chat) {
      const steps = p.chat.tasks;
      box.append(add(el('div', 'plan'), el('p', 'dim', steps.length ? `${steps.filter(t => t.done).length} of ${steps.length} steps done` : 'No steps written down yet.'),
        add(el('ul'), ...steps.map(t => el('li', t.done ? 'past' : '', (t.done ? '✓ ' : '○ ') + t.text)))));
    }
    const wrap = add(el('div', 'projwrap'), box);
    const menu = items(p);
    if (menu.length) wrap.append(window.dotMenu('Actions for ' + p.name, menu));
    if (notes.has(p.name) && p.chat && !p.chat.running) wrap.append(quickNote(p));
    if (p.chat?.suggest) wrap.append(window.suggestBox(p.chat.suggest, suggestAct));
    return wrap;
  }

  function draw(projects, warnings) {
    const said = JSON.stringify(warnings);
    if (warns.dataset.said !== said) {  // only on a change, so a screen reader is not told again every few seconds
      warns.dataset.said = said;
      warns.replaceChildren(...warnings.map(w => el('p', '', w)));
    }
    const shown = JSON.stringify(projects.map(p => [p.name, p.rows.map(r => [r.who, r.job, r.state, r.stop, r.cant, r.note]),
      p.chat && [p.chat.lead, p.chat.running, p.chat.go, p.chat.finished, p.chat.tasks, p.chat.rooms, p.chat.suggest]]));
    if (shown === drawn || window.dotMenu.isOpen()) return;  // redraw only on a change, and never under an open menu
    drawn = shown;
    const had = root.contains(document.activeElement) ? document.activeElement : null;
    const hold = had?.dataset.hold, caret = had?.selectionStart;
    const active = projects.filter(p => p.rows.some(r => r.state === 'working')).length;
    $('workcount').textContent = active ? `${active} project${active === 1 ? '' : 's'} working` : 'nothing is working right now';
    root.replaceChildren(...projects.map(project));
    if (!projects.length) root.append(el('p', 'dim', 'Nothing has worked in the last half hour. Ask for something above, or open Chat.'));
    if (hold) {
      const back = held(hold);
      back?.focus({ preventScroll: true });
      if (caret != null) back?.setSelectionRange(caret, caret);
    }
  }

  function plan(usage) {
    fill('planrows', usage.rows.map(r => add(el('div', 'row planrow'), el('strong', '', r.label), el('span', '', r.value),
      el('span', 'how', r.how), ...(r.note ? [el('span', 'dim', r.note)] : []))), 'No readings yet.');
  }

  window.showWorking = async () => {
    if (busy || !token || document.hidden || document.body.dataset.app !== 'home') return;
    busy = true;
    try {
      const r = await fetch('/api/working');
      if (r.ok) { const d = await r.json(); window.workingProjects = d.projects; drawAsks(d.asks || []); drawUpdate(d.update || {}); draw(d.projects, d.warnings || []); plan(d.usage || { rows: [] }); }
    } catch { $('workcount').textContent = 'the dashboard did not answer'; }
    busy = false;
  };
  const first = setInterval(() => { if (token) { clearInterval(first); window.showWorking(); } }, 200);
  setInterval(window.showWorking, 4000);
})();
