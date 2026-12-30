'use strict';
// Tools: what was made into a tool automatically, what was not and why, and the person's choice on each.
(() => {
  const send = async (action, body) => {
    const r = await fetch('/api/' + action, { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify(body) });
    const data = await r.json();
    if (!r.ok) throw new Error(data.error);
    return data;
  };
  const btn = (label, onclick, cls) => { const b = el('button', cls, label); b.type = 'button'; b.onclick = onclick; return b; };
  const say = e => { $('note').textContent = e.message; };

  // One tool: what it does, and a button that is the person's yes. Used here and under chat answers.
  window.toolRow = (t, { words = '', label = 'Run', after } = {}) => {
    const row = add(el('div', 'row'), el('b', '', t.name), el('div', 'dim', t.use_when));
    if (t.ask_claude) return add(row, el('div', 'dim', 'This one can run any command, so it has no button here. Ask a Claude chat to use it.'));
    const args = el('input'), out = el('pre');
    args.value = words;
    args.placeholder = t.usage || 'A file, folder or search words. Often you can leave this empty.';
    args.setAttribute('aria-label', 'What to run ' + t.name + ' on');
    out.hidden = true;
    const go = btn(t.changes ? `${label} (can change files)` : label, async () => {
      go.disabled = true; out.hidden = false; out.textContent = 'Running…';
      try {
        const r = await send('tool-run', { name: t.name, args: args.value, yes: t.changes });
        out.textContent = r.output || '(no output)';
        await after?.(out.textContent);
      } catch (e) { out.textContent = e.message; }
      go.disabled = false;
    });
    return add(row, add(el('div', 'prow toolrun'), args, go), out);
  };

  window.showTools = async () => {
    try {
      const d = await send('tool-list', {});
      const choose = (id, choice) => send('tool-decide', { id, choice }).then(() => window.showTools(), say);
      const made = d.auto.map(t => add(window.toolRow(t), btn('Remove', () => choose(t.name, 'remove'))));
      const missed = d.not_made.map(n => add(el('div', 'row'), el('b', '', n.what), el('div', 'dim', n.why + (n.times > 1 ? ` This was done ${n.times} times.` : '')),
        add(el('div', 'prow'), btn('Make it a tool', () => choose(n.id, 'make'), 'primary'), btn('No thanks', () => choose(n.id, 'dismiss')))));
      const column = (title, rows, empty) => add(el('section', 'card fill'), el('h2', '', title),
        add(el('div', 'scroll'), ...(rows.length ? rows : [el('p', 'dim', empty)])));
      $('toolsframe').replaceChildren(
        column(`Tools made for you (${made.length}), ${d.total} tools in all`, made, 'None yet. When an AI writes a program worth keeping, it shows up here.'),
        column(`Not turned into tools (${missed.length})`, missed, 'Nothing waiting. Work done only once is listed here, with the reason.'));
    } catch (e) { say(e); }
  };
})();
