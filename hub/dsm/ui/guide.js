'use strict';
// One tooltip for the whole dashboard: it shows on mouse-over and on keyboard focus, and Escape closes it.
// Put data-tip on anything. Controls made later by other scripts get theirs from TIPS, by the words on them.
(() => {
  // Words the person will meet, in one place. The page head offers the ones used on that page.
  window.WORDS = {
    'job': 'One thing you asked for.',
    'approval': 'Your OK. Anything that costs paid-plan use, or runs code an AI wrote, waits until you press Approve.',
    'free AI': 'A small AI that runs on your own computers. Nothing is sent to the internet and it costs nothing.',
    'paid plan': 'Your monthly subscription to Claude, Codex or Antigravity. It has a limit. DSM never uses a pay-per-message key.',
    'agent': 'An AI that can change files. It works on its own copy of a project, so your files stay safe.',
    'save point': 'A saved version of your project that you can go back to. Also called a commit.',
    'how-to': 'A written way of doing something, saved so AI chats can reuse it. Also called a skill.',
    'toolkit': 'A set of free checks and saved tools that look over a project for mistakes and private information.',
    'graphics card': 'The part of a computer that runs the free AI quickly. Also called a GPU.',
    'branch': 'A separate copy of the work inside one project. It is joined back in (merged) only if you say so.',
  };

  // Words on a button or label -> what it does. Matched from the start, so "Approve all" also covers "Approve all web searches".
  const TIPS = [
    ['Approve', 'Your yes. The job runs exactly as shown. Read it first.'],
    ['Reject', 'Says no. The job is dropped and nothing runs.'],
    ['Pause the movement', 'Stops the moving picture. Jobs keep running.'],
    ['Start the movement', 'Starts the picture moving again.'],
    ['Pause', 'Holds this job until you press Resume.'],
    ['Resume', 'Lets a paused job carry on.'],
    ['Stop', 'Stops this job or what is running in the window.'],
    ['Useful', 'Tells DSM this answer helped, so it picks helpers better.'],
    ['Not useful', 'Tells DSM this answer did not help.'],
    ['Run again', 'Asks for the same thing once more.'],
    ['Copy', 'Copies the text so you can paste it somewhere else.'],
    ['Double-check', 'A different AI checks this answer. It never checks its own work.'],
    ['Read it', 'Opens it so you can read all of it.'],
    ['Read it first', 'Opens the saved item so you can read it before saying yes.'],
    ['Read', 'Shows the whole of it.'],
    ['Send', 'Sends your message.'],
    ['Start over', 'Clears this chat from the screen. Nothing else is deleted.'],
    ['Help me word it', 'The free AI rewrites your question so it is clearer. You choose which to keep.'],
    ['Use this', 'Puts the clearer version in the message box.'],
    ['Keep mine', 'Throws the rewrite away.'],
    ['Yes, use it', 'Lets the AI run this one tool.'],
    ['No thanks', 'Skips this. Nothing runs.'],
    ['Make it a tool', 'Saves this as a small program you can run again without an AI.'],
    ['Remove', 'Takes it off the list.'],
    ['Run', 'Runs it now.'],
    ['Start', 'Runs this step and shows the result on the right.'],
    ['Quick health check', 'A fast look at whether this project is set up and recently checked.'],
    ['Check again', 'Looks once more and updates the list.'],
    ['Connect this computer', 'Installs the pieces DSM needs on this computer and links Claude chats to it.'],
    ['Update', 'Installs the newer version of DSM and restarts it.'],
    ['Open the detailed', 'A technical view of both computers, for when something is wrong.'],
    ['Choose another folder', 'Pick a different project folder to check.'],
    ['Make a new folder', 'Creates an empty project folder.'],
    ['Make the folder', 'Creates the folder with the name you typed.'],
    ['Ask for my OK', 'Sends the task. It waits on Home until you approve it.'],
    ['New task', 'Give an agent something new to do.'],
    ['Open', 'Opens a new window where an agent can work.'],
    ['Close window', 'Closes this agent window. Anything running in it stops.'],
    ['Close', 'Closes this.'],
    ['Sort my saved stuff', 'Groups what you saved and writes a short summary of each group. Nothing is deleted or approved.'],
    ['Search', 'Sends a few general words to GitHub, Hacker News and arXiv. Never type private things.'],
    ['Find', 'Search every page and button. Shortcut: Ctrl and K.'],
    ['What it is', 'Opens the plain description.'],
    ['Show finished', 'Also list windows that have ended.'],
    ['Saved items', 'What has been approved and saved for AI chats to reuse.'],
    ['Saved tools', 'Small programs you approved.'],
    ['Saved answers', 'Questions already answered, so they are not paid for twice.'],
    ['Waiting for your review', 'Things that want to be saved. Read each one, then approve it or leave it.'],
    ['Add beginner skills', 'Adds a few ready-made how-tos. They still wait for your OK.'],
    ['Design looks', 'Example page designs the AI can learn a layout from.'],
    ['3D surface materials', 'Numbers for making 3D surfaces look real, like metal or glass.'],
    ['Check design rules', 'Looks for things that make a page look generic or hard to use.'],
    ['Check 3D models', 'Looks for 3D model files that are too large or broken.'],
    ['Check my project', 'The four checks, in order.'],
    ['Options', 'How the toolkit behaves.'],
    ['Guide', 'What the toolkit can do, in words.'],
    ['Design help', 'Looks and design checks.'],
  ];
  const fromWords = text => (TIPS.find(([start]) => text === start || text.startsWith(start + ' ') || text.startsWith(start + ':') || text.startsWith(start + '…'))
    || TIPS.find(([start]) => start.length > 3 && text.startsWith(start)))?.[1];

  const nameOf = n => (n.getAttribute('aria-label') || (n.tagName === 'BUTTON' || n.tagName === 'SUMMARY' ? n.textContent : n.closest('label')?.textContent || n.placeholder) || '').trim();
  function give(n) {
    // title only shows for a mouse, so it becomes a tip that the keyboard reaches too.
    if (n.title) { n.dataset.tip = n.title; delete n.dataset.auto; n.removeAttribute('title'); return; }
    if (n.dataset.tip && !('auto' in n.dataset)) return;  // written by hand or from a title: keep it
    const words = nameOf(n);
    if (n.dataset.auto === words) return;
    const tip = fromWords(words) || (n.tagName === 'SUMMARY' ? 'Press Enter to open or close this.' : words);
    if (tip) { n.dataset.tip = tip; n.dataset.auto = words; }
  }
  const CONTROLS = 'button, select, input, textarea, summary, [role="switch"], [title]';
  const sweep = () => document.querySelectorAll(CONTROLS).forEach(give);
  let queued = false;
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; sweep(); }); } })
    .observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['title', 'aria-label'] });
  sweep();

  const tip = document.createElement('div');
  tip.id = 'tip'; tip.setAttribute('role', 'tooltip'); tip.hidden = true;
  document.body.append(tip);
  let owner = null;
  function hide() {
    owner?.removeAttribute('aria-describedby');
    owner = null; tip.hidden = true;
  }
  function show(n) {
    if (!n?.dataset?.tip) return hide();
    hide();
    // A tip that only repeats the words on the control helps nobody.
    if (n.dataset.tip === n.textContent.trim()) return;
    owner = n;
    (n.closest('dialog') || document.body).append(tip);
    tip.textContent = n.dataset.tip; tip.hidden = false;
    n.setAttribute('aria-describedby', 'tip');
    const r = n.getBoundingClientRect(), t = tip.getBoundingClientRect();
    const below = r.bottom + t.height + 12 < innerHeight;
    tip.style.left = Math.max(8, Math.min(r.left, innerWidth - t.width - 8)) + 'px';
    tip.style.top = (below ? r.bottom + 6 : Math.max(8, r.top - t.height - 6)) + 'px';
  }
  addEventListener('focusin', e => { if (e.target.matches?.(':focus-visible')) show(e.target.closest('[data-tip]')); });
  addEventListener('focusout', hide);
  addEventListener('pointerover', e => { const n = e.target.closest?.('[data-tip]'); if (n && n !== owner) show(n); else if (!n && owner && owner !== document.activeElement) hide(); });
  addEventListener('keydown', e => { if (e.key === 'Escape') hide(); });
  addEventListener('scroll', hide, true);
  addEventListener('click', hide);
  // A word with a definition: press it or move to it to read what it means.
  window.term = word => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'term'; b.textContent = word; b.dataset.tip = window.WORDS[word];
    b.onclick = e => { e.stopPropagation(); show(b); };
    return b;
  };
})();
