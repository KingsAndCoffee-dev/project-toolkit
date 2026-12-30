'use strict';
// New project page: your folders, and one chat per project. The free AI asks its questions, says which AI should lead,
// and that AI takes over in the same chat. Uses app.js's el/add/$/token.
// Everything typed, suggested, read from a folder, fetched from the web or said by a model is untrusted: textContent only.
(() => {
  const root = $('newframe');
  const CARRY_ON = 'Carry on with the plan in PLAN.md and WORKLOG.md.';
  let data = null;            // last GET /api/wizard
  let view = { page: 'home' };
  let draft = blank();
  let drawn = '';             // what the front page shows, so a refresh only redraws when something changed

  function blank(folder) { return { folder: folder || '', idea: '', answers: {}, order: [], asked: {}, pick: null }; }

  const btn = (label, onclick, cls) => { const b = el('button', cls, label); b.type = 'button'; b.onclick = onclick; return b; };
  const card = (cls, ...kids) => add(el('section', 'card ' + cls), ...kids);
  const send = async (route, body) => {
    const r = await fetch('/api/' + route, { method: 'POST', headers: { 'X-DSM-Token': token }, body: JSON.stringify(body) });
    const answer = await r.json();
    if (!r.ok) throw new Error(answer.error);
    return answer;
  };
  const get = async path => {
    const r = await fetch('/api/' + path);
    const answer = await r.json();
    if (!r.ok) throw new Error(answer.error);
    return answer;
  };
  const load = async fresh => (data = await get('wizard' + (fresh ? '?fresh=1' : '')));
  const alertLine = () => { const p = el('p', 'wz-error'); p.setAttribute('role', 'alert'); return p; };
  const input = (value, hint, label) => {
    const n = el('input'); n.type = 'text'; n.value = value; n.placeholder = hint; n.autocomplete = 'off'; n.setAttribute('aria-label', label);
    return n;
  };
  const area = (value, rows, hint, label) => {
    const n = el('textarea'); n.value = value; n.rows = rows; n.placeholder = hint; n.setAttribute('aria-label', label);
    return n;
  };
  const title = (text, tag = 'h2') => { const h = el(tag, 'wz-title', text); h.tabIndex = -1; h.dataset.focus = ''; return h; };

  // ---------------------------------------------------------------- the plan-limit pop-up, top right
  const pop = el('aside', 'wz-pop'); pop.hidden = true; pop.setAttribute('aria-label', 'Plan limit');
  document.body.append(pop);
  let small = null;       // null: open on a wide window, a chip on a narrow one, until the person chooses
  let popped = null;      // [suggest, act] now showing
  const wide = matchMedia('(min-width: 1200px)');
  function drawPop(focus) {
    pop.hidden = !popped;
    const shut = small ?? !wide.matches;
    document.body.classList.toggle('wz-popped', !!popped && !shut);  // the chat makes room beside an open box
    if (!popped) return pop.replaceChildren();
    const [suggest, act] = popped;
    const toggle = btn(shut ? suggest.short : 'Make smaller', () => { small = !shut; drawPop(true); }, shut ? 'wz-chip-limit' : 'wz-shrink');
    toggle.setAttribute('aria-expanded', String(!shut));
    pop.classList.toggle('small', shut);
    pop.replaceChildren(toggle, ...(shut ? [] : [window.suggestBox(suggest, act)]));
    if (focus) toggle.focus({ preventScroll: true });
  }
  const setPop = (suggest, act) => { popped = suggest ? [suggest, act] : null; drawPop(false); };
  wide.addEventListener('change', () => drawPop(false));
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || !popped || document.body.dataset.app !== 'new' || (small ?? !wide.matches)) return;
    small = true; drawPop(pop.contains(document.activeElement));
  });

  function show(node, focus) {
    setPop(null);
    const page = add(el('div', 'wz'), node);
    if (!focus) page.classList.add('still');
    const top = root.scrollTop;
    const controls = () => [...root.querySelectorAll('button, input, textarea, summary')];
    const held = controls().indexOf(document.activeElement);  // a redraw must not drop the keyboard's place
    $('pinned').replaceChildren();  // only a project's own page puts its heading up there
    root.replaceChildren(page);
    pageHead();  // the "Next:" line above depends on what is showing
    root.scrollTop = focus ? 0 : top;
    if (focus) page.querySelector('[data-focus]')?.focus({ preventScroll: true });
    else if (held >= 0) controls()[held]?.focus({ preventScroll: true });
  }

  // ---------------------------------------------------------------- chat bubbles
  const WHO = { you: 'You', local: 'Free AI', lead: 'Lead', note: 'Note' };
  // **bold**, `code`, lists and fenced blocks, built as nodes with textContent only: what a model writes is never markup.
  function inline(node, text) {
    text.split(/(`[^`\n]+`|\*\*(?=\S)[^\n]*?\S\*\*)/).forEach((part, i) => {
      if (!(i % 2)) node.append(document.createTextNode(part));
      else if (part[0] === '`') node.append(el('code', '', part.slice(1, -1)));
      else { const strong = el('strong'); inline(strong, part.slice(2, -2)); node.append(strong); }
    });
    return node;
  }
  function rich(text) {
    const box = el('div', 'wz-text');
    let para = [], list = null, fence = null;
    const flush = () => { if (para.length) box.append(inline(el('p'), para.join('\n'))); para = []; };
    for (const line of String(text).split('\n')) {
      if (/^\s*```/.test(line)) {
        if (fence) { box.append(el('pre', '', fence.join('\n'))); fence = null; } else { flush(); list = null; fence = []; }
        continue;
      }
      if (fence) { fence.push(line); continue; }
      const item = line.match(/^\s*(?:([-*•])|(\d{1,3})[.)])\s+(.*)$/);
      if (item) {
        flush();
        const tag = item[1] ? 'ul' : 'ol';
        if (list?.tagName.toLowerCase() !== tag) { list = el(tag); if (item[2]) list.start = Number(item[2]); box.append(list); }
        list.append(inline(el('li'), item[3]));
      } else if (list && /^\s{2,}\S/.test(line)) inline(list.lastChild, ' ' + line.trim());
      else if (!line.trim()) { flush(); list = null; }
      else { list = null; para.push(line); }
    }
    if (fence) box.append(el('pre', '', fence.join('\n')));
    flush();
    return box;
  }
  function bubble(who, text, name) {
    if (who === 'divider') return add(el('div', 'wz-divider'), el('span', '', text));
    return add(el('div', 'wz-msg wz-' + who), el('b', '', name || WHO[who] || 'Note'), rich(text));
  }
  const openFolder = name => btn('Open folder', () => send('lead', { op: 'reveal', name: name() }).catch(err => { $('note').textContent = err.message; }));
  const head = (text, sub, folderName) => add(el('header', 'wz-head'), add(el('div'), title(text), el('p', 'dim', sub)),
    ...(folderName ? [openFolder(() => folderName)] : []), btn('All projects', () => { draft = blank(); home(true); }));

  // ---------------------------------------------------------------- the front page
  const blocked = () => (data?.checks || []).filter(c => c.blocks && !c.ok).map(c => el('p', 'wz-warning', `${c.label}: ${c.detail}`));

  function ideaForm(label, hint, button) {
    const box = area(draft.idea, 3, hint, label);
    box.maxLength = 2000;
    box.oninput = () => { draft.idea = box.value; };
    const error = alertLine();
    const form = el('form', 'wz-form'); form.noValidate = true;
    add(form, box, el('p', 'wz-help', 'Nothing is sent to a paid AI yet. The questions come from the free AI on your computer.'),
      add(el('div', 'wz-actions'), el('button', 'primary wz-big', button)), error);
    form.onsubmit = e => {
      e.preventDefault();
      draft.idea = draft.idea.trim();
      if (!draft.idea) { error.textContent = 'First write a sentence about what you want to do.'; box.focus(); return; }
      Object.assign(draft, { answers: {}, order: [], asked: {}, pick: null });
      question();
    };
    box.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } };
    return form;
  }

  const leading = f => (f.running ? `${f.lead} is working` : f.go ? `${f.lead} is leading` : `Planning with ${f.lead}`);

  function home(focus) {
    if (draft.folder) draft = blank();
    view = { page: 'home', find: view.find || '' };
    const start = card('wz-start', title('Start something'),
      el('p', 'wz-guide', 'Say it the way you would tell a friend. You get a few quick questions, then the best AI takes the lead.'),
      ideaForm('Your idea', 'For example: a website for my bakery where people can see the menu and order a cake', 'Ask me questions'));
    let lists;
    if (!data) lists = [card('wz-empty', el('p', 'dim', 'Reading your projects…'))];
    else {
      const planning = data.planning.map(p => {
        const open = btn('Open', () => chat(p.name, true));
        open.setAttribute('aria-label', 'Open ' + p.name);
        return card('wz-project', el('h3', '', p.name), el('p', 'dim', p.about), el('p', 'wz-kicker', leading({ ...p, go: false })), open);
      });
      const folders = data.folders.map(f => {
        const open = btn('Open', () => folder(f.name, true));
        open.setAttribute('aria-label', 'Open ' + f.name);
        const item = card('wz-project', el('h3', '', f.name), el('p', 'dim', f.about || 'No notes inside yet.'),
          ...(f.lead ? [el('p', 'wz-kicker', leading(f) + (f.total ? `: ${f.done} of ${f.total} tasks done` : ''))] : []),
          el('p', 'wz-help', f.modified ? 'Changed ' + new Date(f.modified * 1000).toLocaleDateString() : ''), open);
        item.dataset.find = (f.name + ' ' + f.about).toLowerCase();
        return item;
      });
      const find = input(view.find, 'Type part of a name', 'Find a folder');
      const none = el('p', 'dim', 'No folder matches that.');
      const narrow = () => {
        view.find = find.value;
        let shown = 0;
        for (const item of folders) { item.hidden = !item.dataset.find.includes(find.value.trim().toLowerCase()); shown += !item.hidden; }
        none.hidden = shown > 0 || !folders.length;
      };
      find.oninput = narrow; narrow();
      lists = [...(planning.length ? [el('h3', 'wz-sub', 'Still planning'), add(el('div', 'wz-grid'), ...planning)] : []),
        add(el('div', 'wz-head'), add(el('div'), el('h2', 'wz-title', 'Your projects'), el('p', 'dim', `Every folder in ${data.root}. Opening one changes nothing.`)),
          ...(folders.length > 6 ? [add(el('div', 'wz-find'), find)] : [])),
        ...(folders.length ? [add(el('div', 'wz-grid'), ...folders), none]
          : [card('wz-empty', el('p', 'dim', 'No projects yet. Type an idea above to make your first one.'))])];
    }
    show(add(el('div'), ...blocked(), start, ...lists), focus);
  }

  // ---------------------------------------------------------------- an existing folder
  async function folder(name, focus) {
    const turn = { page: 'folder', name };
    view = turn;
    let f;
    try { f = await send('wizard', { op: 'open_folder', name }); }
    catch (err) { $('note').textContent = err.message; return home(true); }
    if (view !== turn) return;
    if (f.chat) return chat(name, true);
    if (draft.folder !== name) draft = blank(name);
    const inside = card('wz-inside', el('h3', '', 'What is in here'), el('p', 'dim', f.about || 'No notes say what this is yet.'),
      ...f.files.map(x => add(el('details'), el('summary', '', x.name), el('pre', '', x.text))));
    const start = btn('Start: carry on with what is in the folder', () => {
      Object.assign(draft, { idea: CARRY_ON, answers: {}, order: [], asked: {}, pick: null });
      pickStep();
    });
    show(add(el('div'), head(f.name, `Folder: ${f.folder}`, f.name),
      card('wz-talk', bubble('local', `This is “${f.name}”. What do you want to do next? Nothing in the folder changes until you press Go.`),
        ideaForm('The next thing', 'For example: add a page where people can see prices', 'Ask me questions'),
        add(el('div', 'wz-actions'), start)), inside), focus);
  }

  // ---------------------------------------------------------------- the free AI's questions, one at a time
  function sofar(upto) {
    const rows = [bubble('you', draft.idea)];
    for (const gap of draft.order.slice(0, upto)) {
      const value = [].concat(draft.answers[gap]).filter(Boolean).join(' · ');
      rows.push(bubble('local', draft.asked[draft.order.indexOf(gap)].question), bubble('you', value || 'Skip'));
    }
    return rows;
  }
  const leave = () => (draft.folder ? folder(draft.folder, true) : home(true));
  const talkPage = (focus, ...kids) => {
    show(add(el('div'), head(draft.folder || 'New project', 'You are talking to the free AI on your computer.'), card('wz-talk', ...kids)), focus);
    root.querySelector('.wz-now')?.scrollIntoView({ block: 'nearest' });
  };
  const stuck = (err, again) => talkPage(true, ...sofar(), add(el('div', 'wz-now'), el('p', 'wz-error', err.message),
    add(el('div', 'wz-actions'), btn('Cancel', leave), btn('Try again', again, 'primary'))));

  async function question() {
    const turn = { page: 'ask' };
    view = turn;
    const here = draft;
    talkPage(true, ...sofar(), add(el('div', 'wz-now'), bubble('local', 'Thinking… The first question can take half a minute.'),
      add(el('div', 'wz-actions'), btn('Cancel', leave), btn('Good enough, pick who leads', () => pickStep()))));
    let q;
    try {
      q = here.asked[here.order.length] || await send('wizard', { op: 'ask', idea: here.idea, answers: here.answers, name: here.folder || undefined });
    } catch (err) {
      if (view === turn && draft === here) stuck(err, question);
      return;
    }
    if (view !== turn || draft !== here) return;  // the person moved on while the model was thinking
    if (q.done) return pickStep();
    here.asked[here.order.length] = q;
    askPage(q);
  }

  function askPage(q) {
    view = { page: 'ask' };
    const before = [].concat(draft.asked[draft.order.length].given || []);
    const picked = new Set(before.filter(a => q.answers.includes(a)));
    const own = input(before.filter(a => !q.answers.includes(a)).join(', '), 'Or say it in your own words', 'Your own answer');
    own.maxLength = 200;
    const error = alertLine();
    const answer = () => [...picked, own.value.trim()].filter(Boolean);
    const keep = value => {
      draft.answers[q.gap] = q.many ? value : value[0] || '';
      draft.asked[draft.order.length].given = value;
      draft.order.push(q.gap);
      draft.pick = null;
    };
    const next = value => { keep(value); question(); };
    const chips = add(el('div', 'wz-chips'), ...q.answers.map(a => {
      const chip = btn(a, () => {
        if (!q.many) return next([a]);
        picked.has(a) ? picked.delete(a) : picked.add(a);
        chip.setAttribute('aria-pressed', String(picked.has(a)));
      }, 'wz-chip');
      if (q.many) chip.setAttribute('aria-pressed', String(picked.has(a)));
      return chip;
    }));
    chips.setAttribute('role', 'group'); chips.setAttribute('aria-label', 'Suggested answers');
    const form = el('form', 'wz-form wz-now'); form.noValidate = true;
    const back = btn(draft.order.length ? 'Back' : 'Cancel', () => {
      if (!draft.order.length) return leave();
      delete draft.answers[draft.order.pop()];
      draft.pick = null;
      askPage(draft.asked[draft.order.length]);
    });
    const asked = bubble('local', q.question);
    asked.tabIndex = -1; asked.dataset.focus = '';
    add(form, asked, el('p', 'wz-help', `Question ${q.number} of ${q.total}. ` + (q.many ? 'Tap all that fit, add your own, then press Next.' : 'Tap one, or type your own and press Next.')),
      chips, own, ...(q.source === 'rules' ? [el('p', 'wz-help', 'The free AI did not answer, so this is a standard question.')] : []), error,
      add(el('footer', 'wz-foot'), back, add(el('div', 'wz-actions'), btn('Skip', () => next([])), el('button', 'primary', 'Next'))),
      btn('Good enough, pick who leads', () => { if (answer().length) keep(answer()); pickStep(); }, 'wz-enough'));
    form.onsubmit = e => {
      e.preventDefault();
      if (answer().length) next(answer());
      else error.textContent = 'Pick an answer, type one, or press Skip.';
    };
    talkPage(true, ...sofar(), form);
  }

  // ---------------------------------------------------------------- who leads, and why
  const wanted = () => ({ idea: draft.idea, answers: draft.answers, folder: draft.folder || undefined });

  async function pickStep(say) {
    const turn = { page: 'pick' };
    view = turn;
    const here = draft;
    const checking = bubble('local', 'Checking which AI suits this…');
    if (!here.pick || say) talkPage(true, ...sofar(), add(el('div', 'wz-now'), checking, add(el('div', 'wz-actions'), btn('Cancel', leave))));
    try {
      if (!here.pick || say) here.pick = await send('lead', { op: 'pick', ...wanted(), say: say || undefined });
    } catch (err) {
      if (view !== turn || draft !== here) return;
      if (say && here.pick) { $('note').textContent = err.message; return pickStep(); }
      return stuck(err, () => pickStep());
    }
    if (view !== turn || draft !== here) return;
    const p = here.pick;
    const error = alertLine();
    const said = bubble('local', p.summary);
    said.tabIndex = -1; said.dataset.focus = '';
    const why = add(el('details'), el('summary', '', 'Why'), ...p.why.map(line => el('p', 'wz-help', line)),
      el('p', 'wz-help', p.source ? `From ${p.source}. Newest result: ${p.date}.` : 'No benchmark results could be read.'));
    const other = input('', 'Want another one? Type its name, then press Enter', 'Say who should lead instead');
    const change = el('form', 'wz-form wz-row'); change.noValidate = true;
    add(change, other, el('button', '', 'Change'));
    change.onsubmit = e => { e.preventDefault(); if (other.value.trim()) pickStep(other.value.trim()); };
    const yes = btn(`Let ${p.name} take the lead`, async () => {
      yes.disabled = true; yes.textContent = 'Starting…'; error.textContent = '';
      try {
        const made = await send('lead', { op: 'begin', ...wanted(), lead: p.lead });
        draft = blank();
        chat(made.name, true, made);
      } catch (err) { error.textContent = err.message; yes.disabled = false; yes.textContent = `Let ${p.name} take the lead`; }
    }, 'primary wz-big');
    const back = btn('Back', () => {
      if (!here.order.length) return leave();
      delete here.answers[here.order.pop()];
      here.pick = null;
      askPage(here.asked[here.order.length]);
    });
    talkPage(true, ...sofar(), bubble('local', 'Checking which AI suits this.'), add(el('div', 'wz-now'), said, why,
      ...(p.programs.length > 1 ? [change] : []),
      el('p', 'wz-help', `${p.name} uses your paid plan. It reads and talks first; nothing is written until you press Go.`),
      error, add(el('footer', 'wz-foot'), back, yes)));
  }

  // ---------------------------------------------------------------- the lead's chat
  // ---------------------------------------------------------------- beside the chat: preview, log, usage
  const when = at => new Date(at * 1000).toLocaleString();
  const local = url => /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?(\/|$)/.test(url);
  const link = (url, text) => { const a = el('a', '', text); a.href = url; a.target = '_blank'; a.rel = 'noreferrer noopener'; return a; };
  const table = (heads, rows) => add(el('table', 'wz-table'), add(el('tr'), ...heads.map(h => el('th', '', h))),
    ...rows.map(r => add(el('tr'), ...r.map(c => el('td', '', String(c))))));
  const PANELS = {
    log: d => (d.rows.length ? [table(['Time', 'Who', 'What', 'Details'], d.rows.slice().reverse().map(r => [when(r.at), r.who, r.what, r.text]))]
      : [el('p', 'dim', 'Nothing has been done yet.')]),
    usage: d => [el('h3', '', 'This project, by AI and model'),
      d.totals.length ? table(['AI', 'Model', 'Turns', 'Tokens', 'How we know'], d.totals.map(t => [t.who, t.model, t.turns,
        t.how === 'unknown' ? 'unknown' : t.tokens.toLocaleString(), t.how + (t.unknown && t.how !== 'unknown' ? `, ${t.unknown} turns gave no number` : '')]))
        : el('p', 'dim', 'No turns yet.'),
      el('h3', '', 'Plans (all projects)'), table(['Plan', 'Reading', 'How we know'], d.plan.map(r => [r.label, r.value, r.how])),
      el('h3', '', 'Each turn'), table(['Time', 'AI', 'Model', 'Tokens', 'How we know'],
        d.turns.map(t => [when(t.at), t.who, t.model || 'not reported', t.tokens === null ? 'unknown' : t.tokens.toLocaleString(), t.how]))],
    preview: d => {
      const out = [];
      for (const url of d.links.filter(local)) out.push(add(el('p'), el('span', '', 'The lead named a server on this computer: '), link(url, url)));
      if (d.page && local(d.page)) {
        const frame = el('iframe', 'wz-frame');
        frame.setAttribute('sandbox', 'allow-scripts');  // no origin of its own: it can reach nothing of Lodestar
        frame.referrerPolicy = 'no-referrer'; frame.title = 'The project’s page'; frame.src = d.page;
        out.push(add(el('p'), link(d.page, 'Open the page in a new tab')), frame);
      }
      for (const p of d.pictures.filter(p => local(p.url))) {
        const img = el('img'); img.src = p.url; img.alt = p.name; img.loading = 'lazy'; img.referrerPolicy = 'no-referrer';
        out.push(add(el('figure', 'wz-shot'), img, el('figcaption', 'dim', p.name)));
      }
      return out.length ? out : [el('p', 'dim', 'No page or picture in this project yet.')];
    },
  };

  async function chat(name, focus, known, tab = 'chat') {
    const turn = { page: 'chat', name, shown: 0, last: 0, state: null };
    view = turn;
    const log = el('div', 'wz-log');
    log.setAttribute('role', 'log'); log.setAttribute('aria-label', 'The chat so far'); log.tabIndex = 0;
    const doing = el('p', 'wz-doing'); doing.setAttribute('role', 'status');
    const tasks = add(el('details', 'wz-tasks'), el('summary', ''), el('ul'));
    const error = alertLine();
    const text = area('', 2, 'Type to the lead. Enter sends, Shift and Enter makes a new line.', 'Your message');
    text.maxLength = 8000;
    const act = async (body, button) => {
      error.textContent = '';
      if (button) button.disabled = true;
      try {
        const state = await send('lead', { name: turn.name, ...body });
        turn.name = state.name;
        if (view === turn) draw(state);
        return true;
      } catch (err) { error.textContent = err.message; return false; }
      finally { if (button && view === turn && turn.state) draw(turn.state); }
    };
    const form = el('form', 'wz-form'); form.noValidate = true;
    const sendButton = el('button', 'primary', 'Send');
    form.onsubmit = async e => {
      e.preventDefault();
      const words = text.value.trim();
      if (!words || sendButton.disabled) return;
      text.value = '';
      if (!await act({ op: 'say', text: words }, sendButton) && !text.value) text.value = words;
    };
    text.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); } };
    const folderName = input(name, 'my-project', 'Folder name'); folderName.maxLength = 60; folderName.spellcheck = false;
    const go = btn('Go', () => act({ op: 'go', folder_name: turn.state.existing ? undefined : folderName.value.trim() }, go), 'primary wz-big');
    const cont = btn('Continue', () => act({ op: 'continue' }, cont));
    const stop = btn('Stop', () => act({ op: 'stop' }), 'wz-stop');
    const asks = el('div', 'wz-asks');
    let suggested = null, asked = '[]';
    const goText = el('p', 'wz-help');
    const goBox = add(el('div', 'wz-go'), goText, add(el('div', 'wz-row'), folderName, go));
    add(form, text, add(el('div', 'wz-actions'), stop, cont, sendButton));
    const heading = title(name), sub = el('p', 'dim');

    function draw(state) {
      const first = !turn.state;
      turn.state = state;
      const atEnd = root.scrollHeight - root.scrollTop - root.clientHeight < 80;
      const messages = state.messages;
      if (turn.shown > messages.length || (turn.shown && messages[turn.shown - 1].at !== turn.last)) { log.replaceChildren(); turn.shown = 0; }
      const more = messages.length > turn.shown;
      let lead = state.leadName;
      const names = messages.map(m => {  // each lead's words keep its own name after a change of lead
        if (m.who === 'divider') lead = m.text.match(/(\w+) is now leading\.?$/)?.[1] || lead;
        return lead;
      });
      messages.slice(turn.shown).forEach((m, i) => log.append(bubble(m.who, m.text, m.who === 'lead' ? names[turn.shown + i] : undefined)));
      turn.shown = messages.length; turn.last = messages.at(-1)?.at;
      const idea = JSON.stringify(state.suggest || null);
      if (idea !== suggested) {  // redraw only on a change, so a button keeps the keyboard
        suggested = idea;
        setPop(state.suggest, todo => todo.kind === 'switch' ? act({ op: 'switch', to: todo.to })
          : todo.kind === 'keep' ? act({ op: 'keep' }) : showApp('chat'));
      }
      const waiting = JSON.stringify(state.asks || []);
      const fresh = waiting !== asked;
      if (fresh) {
        asked = waiting;
        asks.replaceChildren(...(state.asks || []).map(a => window.askCard(a, choice => act({ op: 'answer', id: a.id, choice }))));
      }
      heading.textContent = state.name;
      sub.textContent = state.go ? `${state.leadName} is leading. Folder: ${state.folder}`
        : `${state.leadName} is reading and planning. Nothing is written before you press Go.`;
      doing.textContent = (state.asks?.length ? `${state.leadName} is waiting for your OK above.`
        : state.running ? `${state.leadName} is working…${state.doing ? ' ' + state.doing : ''}` : `${state.leadName} is waiting for you.`)
        + (state.usage ? ' ' + state.usage : '');
      const done = state.tasks.filter(t => t.done).length;
      tasks.hidden = !state.tasks.length;
      tasks.firstChild.textContent = `Tasks: ${done} of ${state.tasks.length} done`;
      tasks.lastChild.replaceChildren(...state.tasks.map(t => el('li', t.done ? 'past' : '', (t.done ? '✓ ' : '○ ') + t.text)));
      goBox.hidden = state.go;
      folderName.hidden = state.existing;
      goText.textContent = `Happy with the plan? Go lets ${state.leadName} work ${state.existing ? 'in this folder' : 'in a new folder with this name'} without asking each time, `
        + 'with up to 2 helpers. It is told to ask first before publishing, installing, sending or spending.';
      go.disabled = state.running || !messages.some(m => m.who === 'lead');
      cont.hidden = !state.go && messages.some(m => m.who === 'lead');
      cont.textContent = state.go ? 'Continue' : 'Try again';
      cont.disabled = state.running;
      sendButton.disabled = state.running;
      stop.disabled = !state.running;
      if ((more && (atEnd || first)) || (fresh && state.asks?.length)) requestAnimationFrame(() => { root.scrollTop = root.scrollHeight; });
    }
    turn.draw = draw;

    const panel = el('div', 'wz-panel');
    const tabs = [['chat', 'Chat'], ['preview', 'Preview'], ['log', 'Log'], ['usage', 'Usage']].map(([id, label]) => {
      const b = btn(label, () => open(id)); b.dataset.tab = id; return b;
    });
    async function open(id) {
      turn.tab = id;
      for (const b of tabs) b.setAttribute('aria-pressed', String(b.dataset.tab === id));
      panel.hidden = id === 'chat'; log.hidden = id !== 'chat';
      if (id === 'chat') return;
      panel.replaceChildren(el('p', 'dim', 'Reading…'));
      try {
        const d = await get(`project?name=${encodeURIComponent(turn.name)}&tab=${id}`);
        if (view === turn && turn.tab === id) panel.replaceChildren(btn('Refresh', () => open(id)), ...PANELS[id](d));
      } catch (err) { if (view === turn) panel.replaceChildren(el('p', 'wz-error', err.message)); }
    }
    const bar = add(el('div', 'wz-tabs'), ...tabs);
    bar.setAttribute('role', 'group'); bar.setAttribute('aria-label', 'Show');
    const reveal = openFolder(() => turn.name);
    const pinned = [add(el('header', 'wz-head'), add(el('div'), heading, sub), reveal, btn('All projects', () => home(true))), bar];
    show(add(el('div', 'wz-lead'), panel, log, asks, add(el('div', 'wz-dock'), tasks, doing, goBox, error, form)), focus);
    $('pinned').replaceChildren(...pinned);  // stays put at the top right while the chat scrolls
    if (focus) heading.focus({ preventScroll: true });
    try {
      const state = known || await get('lead?name=' + encodeURIComponent(name));
      if (view === turn) { draw(state); open(tab); }
    } catch (err) {
      if (view === turn) error.textContent = err.message;
    }
  }

  // ---------------------------------------------------------------- staying current
  let refreshing = false, ticks = 0;
  async function refreshView() {
    ticks++;
    if (refreshing || document.hidden || document.body.dataset.app !== 'new' || !token) return;
    const turn = view;
    // the lead's chat is followed closely while it works; everything else every few seconds
    if (!(turn.page === 'chat' && turn.state?.running) && ticks % 4) return;
    if (!['home', 'chat'].includes(turn.page)) return;
    // never pull the front page out from under someone who is typing
    if (turn.page === 'home' && root.contains(document.activeElement) && document.activeElement.matches('textarea, input')) return;
    refreshing = true;
    try {
      if (turn.page === 'chat') {
        const state = await get('lead?name=' + encodeURIComponent(turn.name));
        if (view === turn) turn.draw(state);
      } else {
        await load();
        const now = JSON.stringify(data);
        if (view === turn && now !== drawn) { drawn = now; home(false); }
      }
    } catch (err) { $('note').textContent = err.message; }
    refreshing = false;
  }
  document.querySelector('button[data-app="new"]').addEventListener('click', async () => {
    if (view.page !== 'home') return;  // a chat and the questions stay as they were
    home(true);
    try { await load(); } catch (err) { $('note').textContent = err.message; return; }
    if (view.page === 'home') { drawn = JSON.stringify(data); home(true); }
  });
  // Home's menu opens a project here
  window.openChat = (name, tab) => { showApp('new'); chat(name, true, undefined, tab); };
  setInterval(refreshView, 1500);
  home(false);
})();
