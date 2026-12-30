---
name: second-look
description: List the changes that need the person's own review before they land. Use before committing, pushing, releasing or reporting work as finished.
---

# Second look

Some changes are not for an agent to approve. Another model's review does not replace the person's.

Ask for the person's review when the change
- deletes or overwrites data, or changes a stored format;
- touches sign in, permissions, keys, tokens or who can reach a server;
- sends anything off the computer: new network calls, telemetry, uploads;
- spends money or raises a limit;
- edits agent rules, hooks, approval steps, gates or the tests that guard them;
- installs, updates or vendors other people's code;
- cannot be undone: push, publish, migration, message sent.

How to ask
- One block per item: file and line, what it does, worst case, how to undo.
- Put these first, apart from ordinary changes.
- Say what you could not verify.
- Then wait. Silence is not a yes.

`python3 review_trigger.py` decides when a second AI looks; `python3 code_check.py --diff` finds risky lines to list here.
