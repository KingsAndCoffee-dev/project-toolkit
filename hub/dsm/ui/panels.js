// Setup and Options, and the header toolbar. Uses app.js's el/add/$/token helpers. Chat is in talk.js.
// File contents are shown with textContent only: they are untrusted.
(() => {
  const css = el('style');
  css.textContent = `
  body[data-app="setup"] #setupframe,body[data-app="settings"] #settingsframe{display:flex;flex-direction:column;gap:10px;padding:14px;overflow:auto}
  .item{display:grid;grid-template-columns:14px minmax(0,1fr) auto;gap:10px;align-items:start;padding:9px 0;border-bottom:1px solid var(--line)}
  .dot{width:9px;height:9px;margin-top:6px;border-radius:50%;background:var(--warn);box-shadow:0 0 8px var(--warn)}
  .dot.ok{background:var(--a);box-shadow:0 0 8px var(--a)} .dot.opt{background:var(--dim);box-shadow:none}
  @media(max-width:700px){#say{flex-wrap:wrap} #say textarea{flex:1 1 100%}}
  .item p{margin:3px 0} #log .empty{color:var(--dim);border:0;padding:0}
  .dim{color:var(--dim)} .prow{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
  .panels select{flex:none;min-width:110px;max-width:100%;background:#0d101b;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:5px 8px;font:inherit}
  #log{flex:1;min-height:140px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
  #log p{margin:0 0 10px;padding:8px 11px;border-radius:10px;border:1px solid var(--line)} #log p.me{background:rgba(138,139,255,.14);margin-left:15%}
  #say{flex:none;align-items:flex-end}
  .rewrite{flex:none;max-height:30vh;overflow:auto;border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:rgba(125,240,208,.06);white-space:pre-wrap}
  table.models{border-collapse:collapse;width:100%;font-size:14px} .models td,.models th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
  code{font-family:var(--mono);user-select:all}`;
  document.head.append(css);
  for (const id of ['setupframe', 'settingsframe']) $(id).classList.add('panels');

  const get = async path => (await fetch(path)).json();
  const send = (action, body) => fetch('/api/' + action, { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify(body) });
  const btn = (label, onclick, title, cls) => { const b = el('button', cls, label); b.type = 'button'; b.onclick = onclick; if (title) b.title = title; return b; };
  const note = text => { $('note').textContent = text; };
  const act = async (action, body) => { const r = await send(action, body); const data = await r.json(); if (!r.ok) note(data.error); return r.ok ? data : null; };

  async function install(action, b) {
    b.disabled = true; note(action === 'update' ? 'Testing the new version, then installing it…' : 'Connecting this computer… this can take a few minutes.');
    const done = await act(action, {});
    b.disabled = false;
    if (!done) return;
    if (done.updating) { note(done.said.join(' · ')); return watchUpdate(); }
    note(done.said.join(' · ') + ' · DSM is restarting…');
    setTimeout(() => location.reload(), 8000);
  }

  // Follows an update until the new program answers, or says why it did not happen.
  function watchUpdate() {
    let gone = false;
    const timer = setInterval(async () => {
      try {
        const r = await fetch('/api/working');
        if (gone || r.status === 403) return location.reload();
        const update = (await r.json()).update || {};
        if (update.error) { clearInterval(timer); note(update.error); } else if (update.stage) note(update.stage);
        else if (r.ok) location.reload();
      } catch { gone = true; note('DSM is restarting…'); }
    }, 1500);
  }

  // Toolbar: always visible
  const gpuButton = btn('Free AI', async () => { await act('gpu', { off: !gpuButton.dataset.off }); toolbar(); });
  const updateButton = btn('Update DSM now', () => install('update', updateButton), 'A newer version is ready. This tests it, installs it and restarts DSM. Nothing is downloaded.', 'primary');
  updateButton.hidden = true;
  $('palopen').before(add(el('div', 'prow'), gpuButton));
  document.querySelector('.rail .foot').before(updateButton);  // sidebar, only while an update is waiting
  async function toolbar() {
    const s = await get('/api/settings');
    gpuButton.dataset.off = s.gpu.off ? '1' : '';
    gpuButton.textContent = s.gpu.off ? 'Free AI: off' : 'Free AI: on';
    gpuButton.setAttribute('aria-pressed', String(!s.gpu.off));
    gpuButton.title = s.gpu.off ? 'Press to turn the free AI on.' : 'Press to turn the free AI off and free up the graphics card.';
    updateButton.hidden = !s.update;
  }

  async function setup() {
    const box = $('setupframe');
    box.replaceChildren(el('h2', '', 'Checking this computer…'));
    const data = await get('/api/setup');
    const todo = data.items.filter(i => !i.ok && !i.optional).length;
    const rows = data.items.map(i => {
      // The colour is never the only sign: each line also says it in words.
      const state = i.ok ? 'Ready' : i.optional ? 'Extra, not set up' : 'Needs you';
      const row = add(el('div', 'item'), el('span', 'dot' + (i.ok ? ' ok' : i.optional ? ' opt' : '')),
        add(el('div'), el('h3', '', i.title || i.name), el('p', 'state ' + (i.ok ? 'done' : i.optional ? 'dim' : 'caution'), state), el('p', 'dim', i.what), i.fix ? el('p', '', 'What to do: ' + i.fix) : ''));
      if (i.button) { const b = btn(i.button === 'update' ? 'Update' : 'Connect this computer', () => install(i.button, b), i.fix); row.append(b); }
      return row;
    });
    const guide = ['On each computer, open this page and press “Connect this computer” until nothing says “Needs you”.',
      'Then open a new Claude chat. Chats that were already open do not notice changes.',
      'Ask for things as you normally do. Small jobs go to the free AI. Anything needing your OK waits on Home.',
      'Later updates arrive by themselves through the shared folder. When one is ready, an “Update DSM now” button appears on the left.'];
    box.replaceChildren(el('h2', '', `${data.host}: ${todo ? todo + (todo === 1 ? ' thing needs you' : ' things need you') : 'everything needed is ready'}`),
      add(el('details', 'find'), el('summary', '', 'How to set up a computer (4 steps)'), add(el('ol'), ...guide.map(g => el('li', '', g)))), add(el('div'), ...rows), btn('Check again', setup));
  }

  async function settings() {
    const box = $('settingsframe'), s = await get('/api/settings');
    const field = (label, help, control) => { control.setAttribute('aria-label', label); return add(el('div', 'item'), el('span'), add(el('div'), el('h3', '', label), el('p', 'dim', help)), control); };
    const option = (v, t) => { const o = el('option', '', t); o.value = v; return o; };
    const pick = (value, choices) => {
      const n = el('select');
      n.append(...choices.map(([v, t]) => option(v, t)));
      if (!choices.some(([v]) => String(v) === String(value))) n.append(option(value, String(value)));
      n.value = value;
      return n;
    };
    const saved = () => note('Saved. Free AI settings start with the next job. Chat length starts with your next new chat.');
    const local = (name, choices) => { const n = pick(s.local[name], choices); n.onchange = async () => { if (await act('settings', { [name]: n.value })) saved(); }; return n; };
    const cap = pick(s.claude_cap ?? '', [['', 'Let Claude decide'], [100000, 'Short (100k)'], [150000, 'Medium (150k)'], [200000, 'Long (200k)'], [400000, 'Very long (400k)']]);
    cap.onchange = async () => { if (await act('claude-cap', { value: cap.value })) saved(); };
    const limit = pick(s.gpu.limit, [30, 45, 60, 75, 90, 100].map(v => [v, v + '%']));
    limit.onchange = async () => { if (await act('gpu', { limit: limit.value })) saved(); };
    box.replaceChildren(el('h2', '', 'How much the AI remembers'),
      field('How long a Claude chat gets before it is summed up', 'Shorter uses less of your 5-hour limit. Longer remembers more.', cap),
      field('How much the free AI can read at once', 'A bigger number lets it read longer files, but uses more graphics memory.', local('num_ctx', [[4096, 'A little (4k)'], [8192, 'Normal (8k)'], [16384, 'A lot (16k)'], [32768, 'Very much (32k)']])),
      field('How long the free AI’s answers can be', 'The longest answer it may write.', local('num_predict', [[800, 'Short'], [2000, 'Normal'], [4000, 'Long'], [8000, 'Very long']])),
      el('h2', '', 'Graphics card (the part that runs the free AI)'),
      field('How hard it may work', '100% is fastest. A lower number keeps the computer cooler and quieter.', limit),
      field('How much of the AI goes on the graphics card', 'Leave on Automatic. “None” is very slow but leaves the card free.', local('gpu_layers', [[-1, 'Automatic'], [0, 'None'], [10, '10 layers'], [20, '20 layers'], [30, '30 layers']])),
      field('Keep the free AI ready after answering', 'Longer means the next answer comes faster, but it keeps using graphics memory.', local('keep_alive', [[0, 'Stop at once'], [60, '1 minute'], [300, '5 minutes'], [600, '10 minutes'], [1800, '30 minutes']])));
  }

  const pages = { chat: () => window.showTalk(), setup, settings };
  window.showPanel = name => pages[name]?.().catch(e => note(e.message));
  const waiting = setInterval(() => {
    if (!token) return;
    clearInterval(waiting); toolbar();
    get('/api/setup').then(d => { const n = d.items.filter(i => !i.ok && !i.optional).length; if (n) for (const at of ['button[data-app="setup"]', '.rail button[data-page="settings"]']) document.querySelector(at).dataset.count = n; });
    if (pages[document.body.dataset.app]) window.showPanel(document.body.dataset.app);
  }, 200);
  setInterval(() => { if (token && !document.hidden) toolbar(); }, 30000);
})();
