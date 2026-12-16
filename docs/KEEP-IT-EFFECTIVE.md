# Keeping it effective

Protection decays. People get used to warnings, the project grows past the checklist, and "just this once" turns
into a habit. This page is the routine that stops that. The window has the same routine under "How it works, and what
to do when", and `python3 toolkit/tools/toolkit.py guide` prints it.

## The routine

| When | Do this | Why |
| --- | --- | --- |
| **Once, at the start** | Set up this project. Read and approve your AI rules. Check my work. | Gives you a working checklist, a save guard and a first approved set of rules. |
| **Every time you work with an AI** | Open the window and follow "Do this next". When the AI says it is finished, press Check my work and read anything it flags before accepting the work. | The AI's "done" is a claim. The check is the evidence. |
| **Before you share or publish** | Check my work, then Is it safe to share? Do not share while either says "Needs attention". | Sharing is the step you cannot take back. |
| **When you change the AI rules on purpose** | Read and approve AI rules again. | Keeps the approved copy honest. |
| **When a check fails** | Read the explanation. Use "Ask an AI to fix this". Run the check again. | A failing check that is fixed teaches the AI and you. |
| **Before you ask an AI or search** (automatic with the lookup hook) | `answer_cache.py lookup "your question"`. It checks stored tools, then saved answers, free and offline. | Every repeated question is tokens you did not need to spend. |
| **Every week, open the Wishlist** | Read what an AI proposed and approve only what is right and safe. Dismiss wishes that were one-offs. Look at the numbers: if lookups answered offline stay near zero, the library is not matching what you ask, so add what the wishes show. |
| **When you want a tool you do not have** | Ask the library first (`library.py find "what you need"`). Only if nothing fits, search, then have a person add and approve the tool. | A stored tool answers in zero tokens. A search and a model answer cost tokens, every time. |
| **Every week** | Run the health check. Fix what it lists. | It finds the quiet failures: no checks for days, no guard installed, a checklist that no longer matches the project. |
| **When the project grows** | Added tests, a build folder or a website? Run Set up again, or ask a person to add the step. | A new part with no check is a blind spot. The health check tells you. |
| **Every month** | Count the silenced design warnings. Look at the second-AI review results (`review_trigger.py stats`). | See below. |

## Rules that keep it honest

1. **Never approve to make a warning go away.** Approve only after you have read the file and it says what you want.
2. **Never turn a check off to get past it.** Fix the cause, or change the check on purpose and write down why.
3. **An AI must not approve its own rules.** The window never hands approval to an AI, and neither should you.
4. **Fail closed.** If a check cannot run, treat that as a problem, not a pass. The toolkit says "optional, missing" instead of failing quietly; read those lines.
5. **Only a person approves a tool.** A tool runs with your permissions. The library refuses to run anything unapproved or changed, and an AI cannot approve one.
6. **A saved answer is a hint, not a fact.** It carries its age and says "not verified" until a person checks it against its sources. An AI must not mark its own answers verified.
7. **A person decides anything you cannot undo.** Pushing, deleting, publishing, spending.

## Signs it is decaying

| Sign | What it means | What to do |
| --- | --- | --- |
| The health check says you have not checked for over a week | The habit stopped. | Put "Check my work" at the end of every work session. |
| Many silenced design warnings (`roast-ignore`, `.toolkit/ui-ignore.json` growing) | The check is being worked around. | Fix the real ones. Delete ignores for things that no longer exist. |
| Every check passes, always, and nothing was ever flagged | It may be checking the wrong things. | Plant a fake problem (a file named `.env`) and confirm it is caught. |
| `review_trigger.py stats` shows reviews rarely find anything real | The second AI costs more than it gives. | Stop asking for it on small changes, or drop it. |
| Saved answers pile up unchecked, or most are stale | Answers are being trusted without being read. | Check the ones that matter, `prune` the rest. |
| `--skip-gate` or "approve" is used to move faster | Pressure has beaten the guard. | Make the checks faster (`--fast` steps), not weaker. |
| Every search is a miss, or the hook never serves anything | Questions are too different to match, or the hook is not installed. | Check `answer_cache.py stats` and the health check; add the hook from `templates/hooks/`. |
| The checklist has two steps and the project has ten parts | The project outgrew it. | Run Set up again. |

## When to change the toolkit itself

- A check cries wolf more than twice in a row: narrow it, or add a documented ignore with a reason. Do not live with it.
- A mistake got through that a check could have caught: add the check, and a test that fails without it.
- Update the toolkit when a new version is released (`VERSION`, `CHANGELOG.md`) and run `python3 toolkit/tools/first_pour.py` afterwards.
- Run `python3 toolkit/tools/network_audit.py` after adding any tool, so the "what leaves your computer" promise stays true.
