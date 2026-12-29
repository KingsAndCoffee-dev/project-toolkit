'use strict';
// Agents: what Orca is running, and a hand-off form. Loaded by index.html, uses its el/add/post/token helpers.
// Everything Orca reports is untrusted: textContent only.
(() => {
  const root = $('orcaframe');
  const css = el('style');
  css.textContent = `
  body[data-app="orca"] #orcaframe{display:flex;flex-direction:column;gap:10px;padding:14px;overflow:auto}
  #orcaframe form{display:flex;gap:8px;flex-wrap:wrap;align-items:flex-start}
  #orcaframe input,#orcaframe select,#orcaframe textarea{background:#0b0e18;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px;font:inherit;width:auto;margin:0}
  #orcaframe textarea{flex:1 1 280px}
  #orcarows .row{margin:0 0 10px}
  #orcarows pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;margin:4px 0 0;color:var(--dim)}`;
  document.head.append(css);

  const state = el('p', 'dim', 'Asking Orca…');
  const rows = el('div'); rows.id = 'orcarows';
  const open = el('button', 'primary', 'Start Orca'); open.type = 'button'; open.hidden = true;
  const project = el('input'); project.placeholder = 'Project folder, e.g. icm-actuator'; project.required = true; project.setAttribute('aria-label', 'Project folder');
  const agent = el('select'); agent.setAttribute('aria-label', 'Agent');
  for (const name of ['claude', 'codex']) agent.append(el('option', '', name));
  const task = el('textarea'); task.rows = 2; task.placeholder = 'What should the agent do?'; task.required = true; task.setAttribute('aria-label', 'Task');
  const form = add(el('form'), project, agent, task, el('button', 'primary', 'Send to Orca'));
  const card = (title, ...kids) => add(el('section', 'card'), el('h2', '', title), ...kids);
  root.append(card('Give Orca a job', el('p', 'dim', 'It waits on Home for your approval, then runs in its own copy of the project. Agents you start inside Orca itself skip DSM approvals.'), form),
    card('Agents in Orca', state, open, rows));

  const draw = d => {
    state.textContent = !d.installed ? 'Orca is not installed on this computer.' : !d.running ? d.error || 'Orca is not running.' : `${d.rows.length} workspace(s). The Orca window shows the full terminals.`;
    open.hidden = !d.installed || d.running;
    rows.replaceChildren(...d.rows.map(r => add(el('div', 'row'),
      el('b', '', `${r.project} / ${r.name}`),
      el('div', 'dim', [r.status, r.branch.replace('refs/heads/', ''), r.agents.join(', ')].filter(Boolean).join(' · ')),
      el('pre', '', r.last))));
  };
  let busy = false;
  const load = async () => {
    if (busy || document.hidden || document.body.dataset.app !== 'orca') return;
    busy = true;
    try {
      const r = await fetch('/api/orca');
      const d = await r.json();
      if (r.ok) draw(d); else state.textContent = d.error;
    } catch (e) { state.textContent = 'The dashboard did not answer.'; }
    busy = false;
  };
  open.onclick = async () => { open.disabled = true; state.textContent = 'Starting Orca…'; const r = await post('orca-open', {}); if (r && r.rows) draw(r); open.disabled = false; };
  form.onsubmit = async e => {
    e.preventDefault();
    const r = await post('submit', { cap: 'orca.agent', args: { path: project.value.trim(), agent: agent.value, prompt: task.value.trim() } });
    if (r.id) { $('note').textContent = `Job ${r.id} is waiting for your approval on Home.`; task.value = ''; }
  };
  document.querySelector('button[data-app="orca"]').addEventListener('click', () => setTimeout(load, 0));
  setInterval(load, 5000);
})();
