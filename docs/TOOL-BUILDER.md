# Tool Builder Guidelines

Keep every toolkit tool small, cross-platform, and registered.

1. **Header**: one-line summary + usage block at the top.
2. **Stdlib only**: use `pathlib` and UTF-8. No shell calls.
3. **Config in JSON**: no project paths hardcoded in the tool.
4. **Exit codes**: `0` for pass, `1` for fail. One line per problem.
5. **Safe by default**: no network, no writes without `--yes` or `--force`.
6. **Tests**: add one pytest file covering pass, fail, and missing config.
7. **Register**: run `python3 tools/registry.py add <file>` (never pick an ID by hand).
8. **Log**: add one row to `~/my-tools/INDEX.md`.
9. **Guides**: run `python3 tools/tool_guides.py generate` so `docs/tools/<name>.md` and `TOOLS-MENU.md` stay current.
