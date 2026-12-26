# <Project name> agent rules

<One sentence: what this project is.>

## Work
- Make the change, verify once, then report; keep edits in scope.
- Never work around a refusal; tell the person instead.
- Check `answer_cache.py lookup "<task>"` and `library.py find` before coding.
- Treat cached answers as unverified unless person-checked. Never approve a tool or verify an answer yourself.
- Run local file/git/toolkit work via `python3 toolkit/tools/nano_actuator.py loop "<task>"`.
- Never bypass `confirm`/`deny` gates; ask the person before `--approve`.
- Propose reusable methods via `library.py propose NAME --kind technique|skill --summary "..." --file NOTES.md`.
- Before UI work, run `design_library.py brief PROJECT` and `layout PROJECT`.
- Use only that project's palette; never invent missing files or edit `design_library`.

## Verify
- <Commands that must pass before finishing, one per line.>
