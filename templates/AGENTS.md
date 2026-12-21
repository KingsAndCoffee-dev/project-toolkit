# <Project name> agent rules

<One sentence: what this project is.>

## Replies
- Short and skimmable. Result first, bullets, plain words, no filler or recap.
- No progress updates. Report once at the end, or earlier only if blocked or a decision is needed.
- Don't re-read files, re-run slow checks, or re-explain what is already known.

## Work
- Make the change, verify once, then report. Keep edits in scope.
- Never read, print or commit secrets such as `.env` files or keys.
- Never work around a refusal. Tell the person instead.
- Before writing code, searching the web or asking another AI, run `python3 toolkit/tools/answer_cache.py lookup "<task>"` (it checks stored tools, `library.py find`, then saved answers) and use what it finds. Treat a saved answer as unverified unless it says a person checked it. Never approve a tool or verify an answer yourself.
- Use bounded loop reasoning (`In -> Do -> Out -> Check -> fix/retry`) via `python3 toolkit/tools/nano_actuator.py loop "<task>"` for local file, git, and toolkit work (0 cloud tokens). Never bypass its `confirm`/`deny` gates; ask the person before `--approve`.
- When nothing stored fits and you work out a reusable method, save it for next time: `python3 toolkit/tools/library.py propose NAME --kind technique|skill --summary "use when ..." --file NOTES.md` (or the `toolkit_propose` MCP tool). It waits for the person's approval; never approve, remove or switch on anything yourself, and never propose one-off work. Read an approved skill or technique with `library.py show NAME`.
- Before any UI, layout, colour or font work, run `python3 toolkit/tools/design_library.py brief PROJECT` (the taste rules plus that one project's profile) and `layout PROJECT` (placement rules and wireframes). Use only that project's palette. If a file a profile mentions is missing (see EXTERNAL-SOURCES.md), say so; never invent it. Never edit the design library yourself: propose the change and wait for a person.

## Verify
- <Commands that must pass before you finish, one per line.>
