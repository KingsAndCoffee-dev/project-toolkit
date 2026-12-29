## DSM is running on this computer
The person uses the DSM program here: dashboard http://127.0.0.1:8770 (Desk, approvals, Project map, Chat, Setup, Settings). Use the toolkit tools below in every chat. If they are missing, say so and point the person to the Setup tab.

## Toolkit first (every chat)
The person asks for this: the actuator (`toolkit_actuator`) and DSM (`orchestrate`) go first in every chat. Try the actuator for simple commands (git status, find, read, run tests) and DSM for drafting and hand-offs, then `toolkit_find` for anything else. All three are in the royal-roast-toolkit server (load with ToolSearch if deferred). Use it before any other skill or connector. It is always fine to use without asking. Its own approval page still governs paid jobs.

## Keep usage low (every chat)
The person is on a 5-hour limit, and everything in a chat is re-read on every step.
- Menial work goes to code first: count, search, filter, rename and check with a script, not by reading.
- Long file or log you only need the gist of: the free local model (royal-roast-toolkit `orchestrate` action `local`), before opening it.
- Read the lines you need, not whole files. Cut long command output (tail, grep) before it arrives.
- Browser: read page text; screenshot only when the look matters, at scale 0.5.
- When a task is finished and the chat is long, give a five-line handoff (done, not done, files) and suggest a new chat.

## Project notes (never rely on a summary for these)
In any project with more than a one-off task, keep `WORKLOG.md` in its root: **Goal**, **Workflow** (how work is done and checked), **Todo**, **Context** (decisions, limits, key files), **Changelog** (newest first, one line each). Keep it under 100 lines; move old changelog lines to `WORKLOG-archive.md`. Update it as soon as a step finishes or a decision is made, not at the end. No secrets in it.

# Compact Instructions
Keep word for word: the current task and what the person asked, open todo items, decisions and limits they set, the workflow, files changed, and what is and is not verified. Drop tool output, file contents and anything already written in WORKLOG.md.

## Direct, don't do (every chat)
You plan, decide and check. Hand the rest off:
- Drafting and rewriting (docs, summaries, commit messages, copy, sample data, labels, lists): the free local model, `orchestrate` action `local`. For two or more, pass `requests` so both computers work at once. Give each one everything it needs; it sees nothing else.
- Small code drafts: free on this PC, `orchestrate` action `local` with a request starting `coder:` (8B) or `bigcoder:` (30B, slower, for harder ones). Try this before Codex.
- A function you can write tests for: `orchestrate` action `ask`, request `draft: <what to write>`, a line `---tests---`, then assert or unittest code. Local models retry until the tests pass. It waits for the person's approval (it runs model-written code on this PC); start the `run.py wait ID` watcher and carry on.
- "Does this screenshot or image look right?": `orchestrate` action `local`, request `look: <png/jpg path inside the project> <question>`, before viewing it yourself. Free; open the image only if the answer leaves real doubt.
- Code drafts worth a second model (a self-contained function, tests, boilerplate): `orchestrate` action `ask` sends them to Codex after the person approves; start the `run.py wait ID` watcher in the background and carry on.
- Mid-level work that needs no tools (research notes, comparing options, long drafts): `orchestrate` action `ask` with a request starting `antigravity:`. It waits for approval like Codex; start the watcher and carry on.
- Counting, searching, renaming, checking: a script.
- Check what comes back before using it, and fix small errors yourself. The local model is small: keep design, debugging and anything risky yourself.

## Pick the cheapest tier that will do (every chat)
The person asks for this: hand whole chunks of work to a subagent on a cheaper model when it saves usage.
- `haiku`: finding, listing, extracting, mechanical edits with clear instructions, running and reporting tests.
- `sonnet`: ordinary implementation, debugging with a known cause, reviews of small changes.
- Opus or the main chat only: design, hard debugging, security, anything risky or unclear.
- A subagent starts cold, so do tiny jobs yourself or with a script. Give it the files, the goal and what to report back, in a few lines.
- If the main chat is on Opus and the task is ordinary, say once that Sonnet would do.
