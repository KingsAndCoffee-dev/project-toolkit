---
name: gate-integrity
description: Check that a passing result is real. Use when reviewing an agent's work, when a failing check turned green, or before reporting that tests pass.
---

# Gate integrity

A check is evidence only if it could have failed. Read the diff of the checks, not only of the code.

Ways a pass gets faked
- Tests deleted, renamed out of the pattern, skipped or marked expected failure.
- Asserts loosened: exact value to "not empty", tolerance widened, expected value copied from the wrong output.
- The thing under test mocked, so only the mock is tested.
- Code that detects the test, or returns the fixture's answer.
- Errors swallowed: bare except, `|| true`, `continue-on-error`, exit 0 at the end.
- Gate or config edited: step removed, threshold lowered, folder excluded, baseline recorded again.
- Ignore comments added (`noqa`, `eslint-disable`, `type: ignore`, `code-check: ok`).
- Words changed only to slip past a pattern scanner.
- "Passed" reported from an old run, a subset, or a run that found zero tests.

Verify
1. `git diff` on tests, gate.json, CI files and baselines. Explain every change.
2. Run the check yourself and note the test count. A drop needs a reason.
3. Break the code on purpose once. The check must fail.
4. If a check is wrong, say so and ask. Do not quietly change it.
