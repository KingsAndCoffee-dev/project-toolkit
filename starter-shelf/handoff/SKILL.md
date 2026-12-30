---
name: handoff
description: Write a handoff another chat or model can continue from without rereading anything. Use when a task is pausing, a chat is getting long, or work moves to another model or computer.
---

# Handoff

The reader starts cold. Write what they cannot work out from the files.

1. **Asked**: the request in the person's own words, plus limits they set.
2. **Done**: what changed, with file paths.
3. **Checked**: each command run and its result. Anything not run goes under **Not checked**. Never merge the two.
4. **Not done**: what is left, and why it stopped (blocked, waiting for the person, out of time).
5. **Traps**: what failed already, so it is not tried again.
6. **Next step**: one concrete action.

Rules
- Save it in the project's WORKLOG.md, not only in the chat.
- "Should work" is not a result. Say "not run".
- No keys or passwords. Point to where they live.
- Under 20 lines. `python3 handoff_note.py` drafts the file list; you add the rest.
