---
name: silent-failures
description: Hunt failures that make no noise. Use when output is wrong or empty without an error, or when reviewing error handling.
---

# Silent failure hunting

The worst bug reports success. Search for places where "it failed" and "there was nothing" look the same.

Search for
- `except:` or `except Exception:` followed by pass, continue or a default. In JavaScript, an empty `catch`.
- Functions returning `[]`, `{}`, `None` or "" on error.
- Unchecked results: subprocess return code, HTTP status, rows written, a missing `await` or `.catch`.
- `errors="ignore"`, `2>/dev/null`, `-ErrorAction SilentlyContinue`, `|| true`.
- Loops that skip bad items without counting them.
- Timeouts, caps and truncation that cut results without saying so.
- Fallbacks: a second model, path or cached value used without telling anyone.

For each one ask: if this fails tonight, who finds out, and how?

Fix
- Catch only what you expect. Let the rest rise.
- Say what was skipped and how many: "checked 40, skipped 3 (unreadable)".
- Zero items is worth a line when zero is unexpected.
- Prove it: make the step fail on purpose and see the message.
