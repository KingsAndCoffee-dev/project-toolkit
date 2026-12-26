# Project Toolkit (The Royal Roast)

Read `~/AI-RULES.md` first if present (cloud sessions may lack it).
Shared checks, ICM templates, site-kit, and 3D pipeline for Stephen's repos.
Route via `icm/INDEX.md`. Never raw-read `tools/registry.json`; use `icm/areas/` or `python3 tools/registry.py find <kw>`.

## Verify
- `python3 tools/gate.py` (includes `tree_check`, `instruction_check`, `token_budget`)
- Run `python3 tools/instruction_check.py --update-baseline` only after a person reviews instruction edits.
