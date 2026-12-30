'use strict';
// Agents: DSM's own screen over Orca, which runs hidden. Uses app.js's el/add/$/post.
// Everything Orca reports is untrusted: textContent only.
(() => {
  const root = $('orcaframe');
  const css = el('style');
  css.textContent = `
  body[data-app="orca"] #orcaframe{display:flex;flex-direction:column;gap:8px;min-height:0;overflow:hidden}
  body[data-app="orca"] #pagehead{display:flex;gap:14px;align-items:baseline;flex-wrap:wrap} body[data-app="orca"] #pagenext{display:none}
  #orcaframe input,#orcaframe select,#orcaframe textarea{background:#0b0e18;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font:inherit;margin:0}
  #orcaframe .ag-row{display:flex;flex:none;gap:8px;align-items:center;flex-wrap:wrap}
  #orcaframe .ag-tabs{display:flex;flex:none;gap:4px;overflow-x:auto;border-bottom:1px solid var(--line)}
  #orcaframe .ag-tabs button{flex:none;background:none;border:0;border-bottom:3px solid transparent;border-radius:0;color:var(--dim);white-space:nowrap}
  #orcaframe .ag-tabs button[aria-current="true"]{color:var(--text);border-bottom-color:var(--a)}
  #orcaframe .screenout{flex:1 1 0;min-height:240px;max-height:none;overflow:auto;margin:0;padding:14px 16px;color:var(--text);background:linear-gradient(160deg,rgba(155,156,255,.07),transparent 30%),#05070d;border:1px solid var(--line);border-radius:14px;box-shadow:inset 0 1px 0 rgba(255,255,255,.07),0 18px 40px rgba(0,0,0,.35);font:14px/1.45 "Cascadia Mono",Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
  #orcaframe form.ag-say{flex:1;min-width:260px}
  #orcaframe .ag-say input{flex:1;border:0;background:none}
  #orcaframe .ag-newjob{flex:none;max-height:45vh;overflow:auto}
  #orcaframe .ag-newjob form{display:grid;gap:8px;border:0;background:none;padding:0}
  #orcaframe .ag-newjob label span{display:block}
  #orcaframe .ag-newjob input,#orcaframe .ag-newjob textarea{width:100%}
  #orcaframe .ag-tabs .lamp{margin-right:7px}
  #orcaframe .ag-tabs button.working{border-bottom-color:var(--a);background:linear-gradient(0deg,rgba(125,240,208,.2),transparent);background-size:100% 200%;animation:glow 1.8s ease-in-out infinite}
  #orcaframe .screenout.working{border-color:var(--a);animation:rim 1.8s ease-in-out infinite}
  @media(max-width:700px){body[data-app="orca"] #orcaframe{min-height:85vh}}`;
  document.head.append(css);

  const btn = (label, cls, run) => { const b = el('button', cls, label); b.type = 'button'; b.onclick = run; return b; };
  const WINDOW_HELP = 'No window is open yet.\n\nA window shows what an AI agent is typing and doing.\nPick a project next to "Open a window in" or press "New task".';

  // Top row: give a task, open a window.
  const state = el('span', 'dim', 'Starting the agent engine…');
  const where = el('select'); where.setAttribute('aria-label', 'Project to open a window in');
  const openButton = btn('Open', '', async () => {
    if (!where.value) return;
    openButton.disabled = true;  // one press, one window
    const made = await post('orca-act', { do: 'new', path: where.value });
    openButton.disabled = false;
    if (made.handle) { pick(made.handle); await load(); input.focus(); }
  });
  const oldBox = el('input'); oldBox.type = 'checkbox'; oldBox.onchange = () => { drawn = ''; load(); };
  const jobToggle = btn('New task', 'primary', () => { jobCard.hidden = !jobCard.hidden; jobToggle.setAttribute('aria-expanded', String(!jobCard.hidden)); if (!jobCard.hidden) project.focus(); });
  jobToggle.setAttribute('aria-expanded', 'false');
  const top = add(el('div', 'ag-row'), jobToggle, el('span', 'dim', 'Open a window in'), where, openButton,
    add(el('label', 'dim'), oldBox, ' Show finished'), state);

  const project = el('input'); project.placeholder = 'Folder name, e.g. icm-actuator'; project.required = true;
  const agent = el('select');
  for (const [value, name] of [['claude', 'Claude'], ['codex', 'Codex']]) { const o = el('option', '', name); o.value = value; agent.append(o); }
  const task = el('textarea'); task.rows = 3; task.placeholder = 'e.g. Fix the spelling on the home page'; task.required = true;
  const labelled = (words, control) => add(el('label'), el('span', '', words), control);
  const job = add(el('form'), labelled('Which project?', project), labelled('Which AI?', agent), labelled('What should it do?', task), el('button', 'primary', 'Ask for my OK'));
  const jobCard = add(el('section', 'card ag-newjob'), el('p', 'dim', 'First it waits on Home for your OK. Then the agent works on its own copy of the project.'), job);
  jobCard.hidden = true;

  const tabs = el('nav', 'ag-tabs'); tabs.setAttribute('aria-label', 'Open windows');
  const out = el('pre', 'screenout'); out.tabIndex = 0;
  out.setAttribute('aria-label', 'What the window shows. Click it, then use the arrow keys and Enter to answer choices.');

  // Bottom row: type a message, or press the keys a menu (like "trust this folder?") needs.
  const input = el('input'); input.placeholder = 'Type a message, then press Enter'; input.setAttribute('aria-label', 'Message to the agent'); input.autocomplete = 'off';
  const form = add(el('form', 'ag-say'), input, el('button', 'primary', 'Send'));
  const press = async name => {
    if (!current) return;
    await post('orca-act', { do: 'key', handle: current, key: name });
    setTimeout(read, 300);
  };
  const KEY_NAMES = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', Enter: 'enter', Escape: 'esc' };
  const keyButtons = [['up', '↑', 'Arrow up'], ['down', '↓', 'Arrow down'], ['enter', 'Enter', 'Choose the highlighted line'], ['esc', 'Esc', 'Go back'], ['stop', 'Stop', 'Stop what is running (Ctrl C)']]
    .map(([name, words, tip]) => { const b = btn(words, '', () => press(name)); b.title = tip; b.setAttribute('aria-label', tip); return b; });
  const closeButton = btn('Close window', '', async () => {
    if (!current || !confirm('Close this window? Anything running in it will stop.')) return;
    await post('orca-act', { do: 'close', handle: current }); pick(''); load();
  });
  out.onkeydown = ev => {  // click the window, then use the keyboard as you would in it
    const plain = !ev.ctrlKey && !ev.altKey && !ev.metaKey;
    const name = ev.ctrlKey && ev.code === 'KeyC' && !String(getSelection()) ? 'stop' : plain && KEY_NAMES[ev.code];
    if (name) { ev.preventDefault(); press(name); }
    else if (plain && ev.code !== 'Tab') input.focus();  // the letter lands in the message box
  };
  input.onkeydown = ev => {  // with nothing typed, the arrows and Enter still reach the window
    if (!input.value && !ev.isComposing && KEY_NAMES[ev.code]) { ev.preventDefault(); press(KEY_NAMES[ev.code]); }
  };

  const lampGuide = el('p', 'legend');
  lampGuide.append(...[['working', 'Working: it is printing right now'], ['waiting', 'Quiet: probably waiting for you'], ['done', 'Finished']]
    .map(([state, words]) => add(el('span'), el('i', 'lamp ' + state), document.createTextNode(' ' + words))));

  root.append(top, jobCard, lampGuide, tabs, out, add(el('div', 'ag-row'), form, ...keyButtons, closeButton));

  let current = '', busy = false, reading = false, drawn = '', working = new Set();
  const mark = () => out.classList.toggle('working', working.has(current));
  function pick(handle) {
    current = handle; out.textContent = handle ? '' : WINDOW_HELP;
    input.disabled = closeButton.disabled = !handle;
    for (const b of keyButtons) b.disabled = !handle;
    for (const b of tabs.children) b.setAttribute('aria-current', b.dataset.handle === handle);
    mark();
    if (handle) read();
  }
  pick('');

  const draw = d => {
    state.textContent = !d.installed ? 'Agents need a free program called Orca. It is not installed on this computer.' : !d.running ? d.error || 'The agent engine is not running.' : '';
    const all = d.rows.flatMap(r => r.terminals.filter(t => t.live || oldBox.checked).map(t => ({ ...t, project: r.project })));
    working = new Set(all.filter(t => t.busy).map(t => t.handle));
    mark();
    const next = JSON.stringify([all.map(t => [t.handle, t.title, t.live, t.busy]), d.rows.map(r => r.path)]);
    if (next === drawn) return;  // redraw only on a change, so focus and the open list stay put
    drawn = next;
    const chosen = where.value, seen = {};
    where.replaceChildren(...d.rows.map(r => { const o = el('option', '', r.name && r.name !== r.project ? `${r.project} (${r.name})` : r.project); o.value = r.path; return o; }));
    if (d.rows.some(r => r.path === chosen)) where.value = chosen;
    openButton.disabled = !d.rows.length;
    tabs.replaceChildren(...all.map(t => {
      // Say the project once, and number windows that would otherwise look the same.
      const base = t.title.includes(t.project) ? t.title : `${t.project}: ${t.title}`;
      seen[base] = (seen[base] || 0) + 1;
      const b = btn(`${base}${seen[base] > 1 ? ` (${seen[base]})` : ''}${t.live ? '' : ' (finished)'}`, '', () => pick(t.handle));
      b.dataset.handle = t.handle; b.setAttribute('aria-current', t.handle === current);
      const doing = !t.live ? 'done' : t.busy ? 'working' : 'waiting';
      b.className = doing;
      b.prepend(el('i', 'lamp ' + doing));
      b.setAttribute('aria-label', `${b.textContent}: ${{ done: 'finished', working: 'working now', waiting: 'quiet, probably waiting for you' }[doing]}`);
      b.dataset.tip = 'Press to watch this window.';
      return b;
    }));
    if (!current) { const live = all.filter(t => t.live).pop(); if (live) pick(live.handle); }  // open on the newest window
  };
  const shown = () => !document.hidden && document.body.dataset.app === 'orca';
  async function load() {
    if (busy || !shown()) return;
    busy = true;
    try {
      const r = await fetch('/api/orca');
      const d = await r.json();
      if (r.ok) draw(d); else state.textContent = d.error;
    } catch (e) { state.textContent = 'The dashboard did not answer.'; }
    busy = false;
  }
  async function read() {
    if (reading || !current || !shown() || !token) return;
    reading = true;
    const asked = current;
    try {
      // not post(): that redraws the whole dashboard, and this runs every 1.5 s
      const d = await (await fetch('/api/orca-act', { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify({ do: 'read', handle: asked }) })).json();
      if (asked === current && d.lines) {
        const bottom = out.scrollHeight - out.scrollTop - out.clientHeight < 40;
        const text = d.lines.join('\n');
        if (text !== out.textContent) { out.textContent = text; if (bottom) out.scrollTop = out.scrollHeight; }
      }
    } catch (e) { state.textContent = 'The dashboard did not answer.'; }
    reading = false;
  }
  form.onsubmit = async e => {
    e.preventDefault();
    const text = input.value;
    if (!current || !text.trim()) return;
    input.value = '';
    await post('orca-act', { do: 'send', handle: current, text });
    setTimeout(read, 300);
  };
  job.onsubmit = async e => {
    e.preventDefault();
    // Agents are told to use the toolkit; the approval card on Home shows these words too.
    const kit = (await (await fetch('/api/providers')).json()).kit || '';
    const r = await post('submit', { cap: 'orca.agent', args: { path: project.value.trim(), agent: agent.value, prompt: task.value.trim() + kit } });
    if (r.id) { $('note').textContent = `Job ${r.id} is waiting for your OK on Home.`; task.value = ''; jobCard.hidden = true; }
  };
  document.querySelector('button[data-app="orca"]').addEventListener('click', () => setTimeout(load, 0));
  setInterval(load, 4000);
  setInterval(read, 1500);
})();
