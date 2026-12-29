'use strict';
// New project wizard and Orca's own screens. Uses app.js's el/add/$/token/post/approveJob.
// Everything typed, suggested or reported is untrusted: textContent only.
(() => {
  const root = $('newframe');
  const STEPS = ['Ready check', 'Idea', 'Choices', 'Review', 'Done'];
  const MY_LOOK = 'My glass style';
  let data = null;          // last GET /api/wizard
  let view = { page: 'home' };
  let draft = blank();
  let drawn = '';           // what is on screen, so a refresh only redraws when something changed

  function blank() { return { idea: '', suggestedFor: null, source: '', spec: { name: '', type: 'Website', look: '', builder: 'claude', who: '', must: [], skip: [], test: '' } }; }

  const btn = (label, onclick, cls) => { const b = el('button', cls, label); b.type = 'button'; b.onclick = onclick; return b; };
  // One click starts the builder in the project folder; the copy box under it is only the fallback.
  function starter(p, stage, label, branch) {
    const said = el('p', 'dim', 'Opens in the Orca window, in this project folder. Nothing to paste.');
    said.setAttribute('role', 'status');
    const go = btn(label, async () => {
      go.disabled = true; said.textContent = 'Opening…';
      const r = await post('wizard', { op: 'open', name: p.name, stage, branch: branch || '' });
      said.textContent = r.said || r.error || 'That did not work.';
      go.disabled = false;
    }, 'primary');
    return add(el('div', 'wz-copy'), go, said);
  }
  const OWN = 'Or paste it yourself: Claude desktop app, Code tab, new session in this project folder.';
  const card = (cls, ...kids) => add(el('section', 'card ' + cls), ...kids);
  const busyWhile = async (button, label, work) => {
    const before = button.textContent;
    button.disabled = true; button.textContent = label;
    try { return await work(); } finally { button.disabled = false; button.textContent = before; }
  };
  const call = async body => {
    const r = await fetch('/api/wizard', { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify(body) });
    const answer = await r.json();
    if (!r.ok) throw new Error(answer.error);
    return answer;
  };
  const load = async (fresh) => {
    const r = await fetch('/api/wizard' + (fresh ? '?fresh=1' : ''));
    const answer = await r.json();
    if (!r.ok) throw new Error(answer.error);
    data = answer;
    return answer;
  };

  // A line that says what went wrong, right where the person is looking.
  const alertLine = () => { const p = el('p', 'wz-error'); p.setAttribute('role', 'alert'); return p; };

  function copyBox(label, text, rows) {
    const box = el('textarea', 'wz-prompt');
    box.value = text; box.readOnly = true; box.rows = rows || 6; box.setAttribute('aria-label', label);
    const copy = btn('Copy ' + label.toLowerCase(), async () => {
      try { await navigator.clipboard.writeText(box.value); copy.textContent = 'Copied'; }
      catch { box.select(); copy.textContent = 'Selected: press Ctrl C'; }
      setTimeout(() => { copy.textContent = 'Copy ' + label.toLowerCase(); }, 2000);
    }, 'primary');
    return add(el('div', 'wz-copy'), box, copy);
  }

  let ids = 0;
  // A label, a "?" tooltip, the control and one line of help.
  function field(label, control, help, tip, wide) {
    const id = 'wz-f' + (++ids);
    control.id = id;
    const name = el('label', '', label); name.htmlFor = id;
    const mark = btn('?', null, 'wz-tip'); mark.setAttribute('aria-label', 'About: ' + label);
    const bubble = el('span', 'wz-bubble', tip); bubble.id = id + '-tip'; bubble.setAttribute('role', 'tooltip');
    mark.setAttribute('aria-describedby', bubble.id);
    const line = el('p', 'wz-help', help); line.id = id + '-help';
    control.setAttribute('aria-describedby', line.id);
    return add(el('div', 'wz-field' + (wide ? ' wide' : '')), add(el('div', 'wz-label'), name, mark, bubble), control, line);
  }
  const input = (value, hint) => { const n = el('input'); n.type = 'text'; n.value = value; if (hint) n.placeholder = hint; n.autocomplete = 'off'; return n; };
  const area = (value, rows, hint) => { const n = el('textarea'); n.value = value; n.rows = rows; if (hint) n.placeholder = hint; return n; };
  const select = (options, value) => {
    const n = el('select');
    for (const [v, text] of options) { const o = el('option', '', text); o.value = v; n.append(o); }
    n.value = value;
    return n;
  };

  function meter(percent, label) {
    const fillBar = el('i'); fillBar.style.width = percent + '%';
    const bar = add(el('div', 'wz-meter'), fillBar);
    bar.setAttribute('role', 'progressbar'); bar.setAttribute('aria-valuemin', 0); bar.setAttribute('aria-valuemax', 100);
    bar.setAttribute('aria-valuenow', percent); bar.setAttribute('aria-label', label);
    return bar;
  }

  function show(node, focus) {
    const page = add(el('div', 'wz'), node);
    if (!focus) page.classList.add('still');
    const top = root.scrollTop;
    const controls = () => [...root.querySelectorAll('button, input, select, textarea')];
    const held = controls().indexOf(document.activeElement);  // a redraw must not drop the keyboard's place
    root.replaceChildren(page);
    root.scrollTop = focus ? 0 : top;
    if (focus) page.querySelector('[data-focus]')?.focus({ preventScroll: true });
    else if (held >= 0) controls()[held]?.focus({ preventScroll: true });
  }
  const title = (text, tag = 'h2') => { const h = el(tag, 'wz-title', text); h.tabIndex = -1; h.dataset.focus = ''; return h; };

  // ---------------------------------------------------------------- list of projects
  function home(focus) {
    view = { page: 'home' };
    const start = btn('Start new project', () => { draft = blank(); step(0); }, 'primary wz-big');
    const head = add(el('header', 'wz-head'),
      add(el('div'), title('New project'), el('p', 'dim', 'Answer a few questions. You get a folder, a plan and a clear next step, set up the right way.')), start);
    let body;
    if (!data) body = card('wz-empty', el('p', 'dim', 'Reading your projects…'));
    else if (!data.projects.length) body = card('wz-empty', el('h3', '', 'No projects yet'),
      el('p', 'dim', 'Press Start new project. It takes about two minutes and nothing costs money.'));
    else body = add(el('div', 'wz-grid'), ...data.projects.map(p => {
      const open = btn('Open', () => progress(p.name, null, true));
      open.setAttribute('aria-label', 'Open ' + p.name);
      return card('wz-project', add(el('div', 'wz-row'), el('h3', '', p.name), el('span', 'dim', p.spec.type)),
        meter(p.percent, p.name + ' progress'),
        el('p', 'dim', p.missing ? 'Folder not found' : `${p.percent}% · What now: ${p.now.title}`), open);
    }));
    show(add(el('div'), head, body), focus);
  }

  // ---------------------------------------------------------------- setup steps
  function stepper(current) {
    const list = el('ol', 'wz-stepper'); list.setAttribute('aria-label', 'Set up steps');
    STEPS.forEach((name, i) => {
      const item = add(el('li', i < current ? 'past' : i === current ? 'here' : ''), el('b', '', i < current ? '✓' : String(i + 1)), el('span', '', name));
      if (i === current) item.setAttribute('aria-current', 'step');
      list.append(item);
    });
    return list;
  }

  function frame(n, heading, guide, content, next, nextLabel) {
    view = { page: 'step', n };
    const error = alertLine();
    const go = el('button', 'primary wz-big', nextLabel || 'Next');
    const form = el('form', 'wz-form'); form.noValidate = true;
    const back = btn(n === 0 ? 'Cancel' : 'Back', () => (n === 0 ? home(true) : (form.keep?.(), step(n - 1))));
    add(form, add(card('wz-step', title(heading), el('p', 'wz-guide', guide), content, error), add(el('footer', 'wz-foot'), back, go)));
    form.onsubmit = async e => {
      e.preventDefault();
      error.textContent = '';
      try { await busyWhile(go, n === 1 ? 'Thinking…' : n === 3 ? 'Creating…' : 'Working…', next); }
      catch (err) { error.textContent = err.message; }
    };
    show(add(el('div'), stepper(n), form), true);
    return { form, go, error };
  }

  async function step(n) {
    if (n === 0) return ready();
    if (n === 1) return idea();
    if (n === 2) return choices();
    if (n === 3) return review();
  }

  function ready() {
    const list = el('ul', 'wz-checks');
    const draw = () => {
      const rows = data ? data.checks : [];
      list.replaceChildren(...rows.map(c => {
        const mark = el('span', 'wz-mark ' + (c.ok ? 'ok' : c.blocks ? 'bad' : 'warn'), c.ok ? '✓' : '!');
        mark.setAttribute('aria-label', c.ok ? 'Ready' : c.blocks ? 'Needed' : 'Warning');
        const item = add(el('li'), mark, add(el('div'), el('h3', '', c.label), el('p', 'dim', c.detail)));
        if (c.start) item.append(btn('Start Orca', async e => {
          await busyWhile(e.target, 'Starting…', async () => { await post('orca-open', {}); await load(true); });
          draw();
        }));
        return item;
      }));
      if (!rows.length) list.replaceChildren(el('li', 'dim', 'Checking this computer…'));
      const blocked = rows.some(c => c.blocks && !c.ok);
      if (made) made.go.disabled = blocked || !rows.length;
    };
    let made = null;
    const again = btn('Check again', async e => { await busyWhile(e.target, 'Checking…', () => load(true)); draw(); }, 'wz-again');
    made = frame(0, 'Is this computer ready?', 'Only git is required. Anything else that shows a warning can be sorted out later.',
      add(el('div'), list, again), async () => step(1));
    draw();
    load(true).then(draw).catch(err => { made.error.textContent = err.message; });
  }

  function idea() {
    const box = area(draft.idea, 6, 'For example: a website for my bakery where people can see the menu and order a cake');
    const made = frame(1, 'What do you want to make?', 'Say it the way you would tell a friend. The free local model fills in the next page from this, and you can change all of it.',
      field('Your idea', box, 'A few sentences is plenty.', 'This text goes into PLAN.md in your new folder. It is never sent to a paid model from here.', true),
      async () => {
        draft.idea = box.value.trim();
        if (!draft.idea) throw new Error('Write a sentence about what you want to make.');
        if (draft.suggestedFor !== draft.idea) {
          const got = await call({ op: 'suggest', idea: draft.idea });
          draft.spec = { ...draft.spec, ...got.spec, look: draft.spec.look, test: draft.spec.test };
          draft.source = got.source;
          draft.suggestedFor = draft.idea;
        }
        choices();
      });
    made.form.keep = () => { draft.idea = box.value.trim(); };
    box.onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) made.form.requestSubmit(); };
    box.focus();
  }

  function choices() {
    const s = draft.spec, looks = data?.designs || [];
    const name = input(s.name, 'my-project'); name.maxLength = 60; name.spellcheck = false;
    const type = select((data?.types || [s.type]).map(t => [t, t]), s.type);
    const look = select([['', MY_LOOK + ' (default)'], ...looks.map(d => [d.name, d.name])], s.look);
    const about = el('p', 'wz-help');
    const describe = () => { about.textContent = look.value ? looks.find(d => d.name === look.value)?.about || '' : ''; };
    look.onchange = describe;
    const builder = select([['claude', 'Claude'], ['codex', 'Codex']], s.builder);
    const who = input(s.who, 'For example: my customers'); who.maxLength = 200;
    const must = area(s.must.join('\n'), 5, 'One per line');
    const skip = area(s.skip.join('\n'), 5, 'One per line');
    const test = input(s.test, 'Leave empty if you are not sure'); test.maxLength = 200; test.spellcheck = false;
    const lookField = field('Look', look, 'How the screens should look.', 'My glass style adds no design file. Any other choice copies that guide into your folder as DESIGN.md.');
    lookField.append(about); describe();
    const lines = box => box.value.split('\n').map(x => x.trim()).filter(Boolean);
    const keep = () => Object.assign(draft.spec, { name: name.value.trim(), type: type.value, look: look.value, builder: builder.value,
      who: who.value.trim(), must: lines(must), skip: lines(skip), test: test.value.trim() });
    const made = frame(2, 'Check the choices',
      draft.source === 'model' ? 'The local model filled these in from your idea. Change anything that is wrong.' : 'These were filled by simple rules from your idea. Change anything that is wrong.',
      add(el('div', 'wz-fields'),
        field('Project name', name, 'Also the folder name. No spaces.', 'Letters, numbers, dash and underscore, up to 60. It must not already exist.'),
        field('Type', type, 'What kind of thing it is.', 'This goes into the plan so your builder picks sensible tools.'),
        lookField,
        field('Builder', builder, 'Who writes the first version.', 'Either one uses your own signed-in plan. You can change who does each later task.'),
        field('Who it is for', who, 'The people who will use it.', 'It helps the builder make the right trade-offs.', true),
        field('Must have', must, 'What the first version needs. These become your task list.', 'Keep it short: three to five is a good first version.'),
        field('Not now', skip, 'Things to leave for later.', 'Writing these down stops the builder from doing extra work.'),
        field('Test command (optional)', test, 'For example: npm test. It is only quoted in prompts.', 'DSM never runs this. Your builder reads it in the prompt and runs it itself.', true)),
      async () => {
        keep();
        draft.preview = await call({ op: 'preview', spec: { ...draft.spec, idea: draft.idea } });
        review();
      });
    made.form.keep = keep;
    name.focus();
  }

  function review() {
    const p = draft.preview, s = p.spec;
    const facts = el('dl', 'wz-facts');
    for (const [k, v] of [['Folder', p.folder], ['Type', s.type], ['Look', s.look || MY_LOOK], ['Builder', s.builder],
      ['Files to be made', p.files.join(', ')], ['Must have', s.must.join(' · ') || 'None yet']]) facts.append(el('dt', '', k), el('dd', '', v));
    frame(3, 'Ready to create?', 'Nothing has been written yet.', add(el('div'), facts,
      el('p', 'wz-note', 'Create also makes the first save (commit) in this new folder, then opens a planning chat with the right model in Orca. That chat uses your plan.'),
      el('h3', 'wz-sub', 'Planning prompt you will use next'), copyBox('Planning prompt', p.prompt, 7)),
      async () => {
        const made = await call({ op: 'create', spec: { ...draft.spec, idea: draft.idea } });
        let warnings = made.warnings;
        if (!warnings.length) {
          const chat = await post('wizard', { op: 'open', name: made.project.name, stage: 'plan' });
          warnings = [chat.said || `The planning chat did not start: ${chat.error}. Use the button under Plan.`];
        }
        await load();
        progress(made.project.name, warnings, true);
      }, 'Create');
  }

  // ---------------------------------------------------------------- progress page
  function progress(name, warnings, focus, tab) {
    const p = data?.projects.find(x => x.name === name);
    if (!p) return home(focus);
    const same = view.page === 'project' && view.name === name;
    view = { page: 'project', name, tab: tab || (same ? view.tab : null), warnings: warnings || (same ? view.warnings : null), drafts: same ? view.drafts : {} };
    const current = view.tab || p.now.step;
    const head = add(el('header', 'wz-head'),
      add(el('div'), title(p.name), el('p', 'mono', p.folder)),
      btn('All projects', () => home(true)));

    const bar = el('nav', 'wz-bar'); bar.setAttribute('aria-label', 'Project stages');
    p.steps.forEach((s, i) => {
      const b = btn('', () => progress(name, null, false, s.id), [s.done ? 'past' : '', s.id === p.now.step && !p.finished ? 'here' : ''].join(' '));
      add(b, el('b', '', s.done ? '✓' : String(i + 1)), el('span', '', s.label));
      b.setAttribute('aria-pressed', String(s.id === current));
      b.title = s.done ? s.label + ': done' : s.label;
      bar.append(b);
    });

    const now = card('wz-now', el('p', 'wz-kicker', 'What now?'), el('h3', '', p.now.title), el('p', '', p.now.text));
    if (!p.missing && current !== p.now.step) now.append(btn('Take me there', () => progress(name, null, false, p.now.step), 'primary'));
    const warn = (view.warnings || []).map(w => el('p', 'wz-warning', w));
    const body = p.missing ? el('div') : card('wz-panel', ...PANELS[current](p));
    const overall = meter(p.percent, p.name + ' progress');
    show(add(el('div'), head, overall, p.missing ? el('div') : bar, ...warn, now, body), focus);
    drawn = JSON.stringify(p);
  }

  const redraw = async () => { await load(); if (view.page === 'project') progress(view.name, null, false); };
  const change = async (body, error) => {
    try { await call(body); await redraw(); }
    catch (err) { error.textContent = err.message; }
  };
  const toggle = (label, checked, onchange) => {
    const box = el('input'); box.type = 'checkbox'; box.checked = checked;
    box.onchange = () => onchange(box.checked, box);
    return add(el('label', 'wz-toggle'), box, el('span', '', label));
  };
  const heading = (text, guide) => [el('h2', '', text), el('p', 'wz-guide', guide)];
  const stat = (value, label) => add(el('div', 'wz-stat'), el('b', '', String(value)), el('span', 'dim', label));

  const PANELS = {
    setup: p => [...heading('Set up', 'Your folder has a plan, a worklog, safety checks and its first save.'),
      add(el('div', 'wz-stats'), stat(p.saves, 'saves (commits)'), stat(p.spec.type, 'type'), stat(p.spec.look || MY_LOOK, 'look'), stat(p.spec.builder, 'builder')),
      el('p', 'dim', 'Open this folder in your builder to work on it.'), copyBox('Folder path', p.folder, 1),
      ...(p.saves ? [] : [el('p', 'wz-warning', 'To make the first save, run these in the folder: git config user.name "Your name", git config user.email "you@example.com", git add -A, git commit -m "Set up project".')])],

    plan: p => {
      const error = alertLine();
      return [...heading('Plan', 'Press the button and answer its questions. Agree what gets built before anything is built.'),
        starter(p, 'plan', 'Start planning chat'), el('p', 'dim', OWN),
        copyBox('Planning prompt', p.prompts.plan, 8),
        toggle('I agreed the plan (this starts the build)', p.agreed, async on => {
          await change({ op: 'agree', name: p.name, agreed: on }, error);
          if (!on) return;
          const chat = await post('wizard', { op: 'open', name: p.name, stage: 'build' });
          view.warnings = [chat.said || `The build did not start: ${chat.error}. Use the button under Build.`];
          await redraw();
        }), error];
    },

    build: p => [...heading('Build', 'Press the button to build the first version. Orca only sees saved work, so it commits at the end.'),
      starter(p, 'build', 'Start building'), el('p', 'dim', OWN),
      add(el('div', 'wz-stats'), stat(p.saves, 'saves (commits)'), stat(p.unsaved, 'unsaved changes'), stat(p.has_plan ? 'Yes' : 'No', 'PLAN.md is there')),
      ...(p.unsaved ? [el('p', 'wz-warning', 'There are unsaved changes. Agents in Orca will not see them until they are saved.'), el('pre', '', p.changes.join('\n'))] : []),
      copyBox('Build prompt', p.prompts.build, 6)],

    handoff: p => {
      const open = p.tasks.filter(t => !t.done);
      const intro = heading('Hand off', 'Give one task to an agent in Orca. Run two at once only if they touch different files.');
      if (!open.length) return [...intro, el('p', 'dim', 'No open tasks. Add lines like "- [ ] Add a contact page" under "## Tasks" in PLAN.md.')];
      const chosen = open.find(t => t.text === view.drafts.task) || open[0];
      view.drafts.task = chosen.text;
      const task = select(open.map(t => [t.text, t.text]), chosen.text);
      const agent = select([['claude', 'Claude'], ['codex', 'Codex']], view.drafts.agent || p.spec.builder);
      const prompt = area(view.drafts[chosen.text] ?? chosen.prompt, 9);
      prompt.oninput = () => { view.drafts[chosen.text] = prompt.value; };
      agent.onchange = () => { view.drafts.agent = agent.value; };
      task.onchange = () => { view.drafts.task = task.value; progress(p.name, null, false, 'handoff'); };
      const said = el('p', 'wz-said'); said.setAttribute('role', 'status'); said.textContent = view.drafts.said || '';
      const send = btn('Send to Orca', async e => {
        await busyWhile(e.target, 'Sending…', async () => {
          const r = await post('submit', { cap: 'orca.agent', args: { path: p.name, agent: agent.value, prompt: prompt.value.trim() } });
          view.drafts.said = r.id ? `Job ${r.id} is waiting for your approval.` : '';
          if (!r.id) { said.textContent = r.error || 'The job was not accepted.'; return; }
          await load();
          progress(p.name, null, false, 'approve');
        });
      }, 'primary');
      return [...intro, ...(p.unsaved ? [el('p', 'wz-warning', 'You have unsaved changes. The agent will not see them.')] : []),
        add(el('div', 'wz-fields'),
          field('Task', task, 'From the Tasks list in PLAN.md.', 'One task at a time is easiest to check.'),
          field('Agent', agent, 'Who does it.', 'It runs on your signed-in plan, in its own copy of the project.'),
          field('Prompt', prompt, 'Edit anything. Narrow "Work only in" if you know the files.', 'This exact text is what you approve on the next step.', true)),
        add(el('div', 'wz-actions'), send), said];
    },

    approve: p => {
      const rows = p.waiting.map(j => {
        const yes = approveJob(j);
        yes.addEventListener('click', () => setTimeout(() => redraw().catch(() => {}), 500));
        const no = btn('Reject', async () => { await post('cancel', { id: j.id }); await redraw(); });
        return add(el('div', 'wz-job'), el('h3', '', `#${j.id} · ${j.agent}`), el('pre', '', j.prompt), add(el('div', 'wz-actions'), no, yes));
      });
      const past = p.jobs.filter(j => j.state !== 'needs-approval').map(j =>
        add(el('div', 'wz-line'), el('span', 'state ' + j.state, j.state), el('span', '', `#${j.id} · ${j.error || j.prompt.split('\n').find(l => l.startsWith('Task:')) || j.prompt}`)));
      return [...heading('Approve', 'Nothing starts until you say so. Read the whole prompt, then press Approve.'),
        ...(rows.length ? rows : [el('p', 'dim', 'Nothing is waiting for your approval.')]),
        ...(past.length ? [el('h3', 'wz-sub', 'Earlier jobs'), ...past] : [])];
    },

    review: p => [...heading('Review', 'Each agent works on its own branch. Read what changed, then bring it in yourself. There is no merge button here.'),
      ...(p.branches.length ? p.branches.map(b => add(el('div', 'wz-job'),
        add(el('div', 'wz-row'), el('h3', '', b.name), el('span', b.ahead ? 'caution' : 'safe', b.ahead ? `${b.ahead} new save(s)` : 'nothing new')),
        ...(b.ahead ? [el('pre', '', b.stat), starter(p, 'review', 'Start review chat', b.name), copyBox('Review prompt', b.prompt, 5)] : [])))
        : [el('p', 'dim', 'No agent branches yet. They appear after an approved hand-off.')])],

    next: p => {
      const error = alertLine();
      return [...heading('Next', 'Tick a task once you have checked it. Ticks are kept by DSM, so your folder stays clean.'),
        ...(p.tasks.length ? p.tasks.map(t => toggle(t.text, t.done, async (on, box) => {
          box.disabled = true;
          await change({ op: 'tick', name: p.name, task: t.text, done: on }, error);
          box.disabled = false; box.checked = on && !error.textContent ? true : box.checked;
        })) : [el('p', 'dim', 'No tasks in PLAN.md yet. Add "- [ ] " lines under "## Tasks".')]),
        error];
    },
  };

  // ---------------------------------------------------------------- Orca's own screens
  const screens = $('screensframe');
  function drawScreens() {
    const error = alertLine();
    const status = el('div', 'wz-said'); status.setAttribute('role', 'status');
    const holder = el('div', 'wz-orca');
    const show_ = btn('Show Orca here', async e => {
      error.textContent = ''; status.replaceChildren(); holder.replaceChildren();
      if (!confirm('This link gives full control of this PC. Pairing may make Orca listen on your local network, and work started inside Orca skips DSM approvals.\n\nShow Orca here?')) return;
      await busyWhile(e.target, 'Asking Orca…', async () => {
        try {
          const r = await call({ op: 'screens', confirm: true });
          if (r.open.length) status.append(el('p', 'wz-warning', `Orca is listening beyond this PC: ${r.open.join(', ')}. Other devices on your network may be able to reach it. Close Orca, or remove the pairing in Orca, when you are done.`));
          else status.append(el('p', 'dim', r.listening.length ? `Orca listens only on this PC: ${r.listening.join(', ')}.` : 'Could not check which addresses Orca listens on.'));
          if (!r.url) { status.append(el('p', 'wz-warning', r.problem)); return; }
          const frameEl = el('iframe');
          frameEl.title = 'Orca';
          frameEl.referrerPolicy = 'no-referrer';
          frameEl.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-forms allow-popups allow-modals allow-downloads');
          frameEl.allow = 'clipboard-read; clipboard-write';
          frameEl.src = r.url;
          holder.append(frameEl);
          status.append(el('p', 'dim', 'If the area below stays blank, Orca does not allow being shown inside another page. Use the Orca window.'));
          e.target.hidden = true;
          hide.hidden = false;
        } catch (err) { error.textContent = err.message; }
      });
    }, 'primary wz-big');
    const hide = btn('Hide Orca', () => drawScreens());
    hide.hidden = true;
    const risks = el('ul', 'wz-risks');
    for (const text of ['The link gives full control of this PC. Do not share your screen while it is shown.',
      'Pairing may make Orca start listening on your local network.',
      'Work you start inside Orca skips DSM approvals.']) risks.append(el('li', '', text));
    screens.replaceChildren(card('wz-screens', el('h2', '', "Orca's own screens"), el('p', 'wz-guide', 'Use Orca right here. Read this first:'), risks,
      add(el('div', 'wz-actions'), show_, hide), error, status), holder);
  }
  drawScreens();

  // ---------------------------------------------------------------- staying current
  let refreshing = false;
  async function refreshView() {
    if (refreshing || document.hidden || document.body.dataset.app !== 'new' || view.page === 'step' || !token) return;
    // never pull the page out from under someone who is typing or choosing
    if (root.contains(document.activeElement) && document.activeElement.matches('textarea:not([readonly]), input, select')) return;
    refreshing = true;
    try {
      await load();
      if (view.page === 'home') {
        const now = JSON.stringify(data.projects);
        if (now !== drawn) { drawn = now; home(false); }
      } else if (view.page === 'project' && JSON.stringify(data.projects.find(p => p.name === view.name)) !== drawn) {
        progress(view.name, null, false);
      }
    } catch (err) { $('note').textContent = err.message; }
    refreshing = false;
  }
  document.querySelector('button[data-app="new"]').addEventListener('click', async () => {
    if (view.page === 'step') return;
    if (view.page === 'home') home(true);
    try { await load(); } catch (err) { $('note').textContent = err.message; return; }
    if (view.page === 'home') { drawn = JSON.stringify(data.projects); home(true); } else if (view.page === 'project') progress(view.name, null, true);
  });
  setInterval(refreshView, 6000);
  home(false);
})();
