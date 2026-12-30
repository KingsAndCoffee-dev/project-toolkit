# T04 — Airlock Gate (`gate.py`)

> **Quality gates** · Run project checks · Risk: `safe` · Cartridge: `tk_gate`

Run every check listed in gate.json, one line each. Full logs go to .toolkit/logs/.

**CLI examples:**
```bash
python3 path/to/gate.py [gate.json] [--fast] [--json] [step_name ...]  (run from your project root)
python3 path/to/gate.py --mode plan --plan-file PLAN.md [--json]       (verify local path refs in a plan)
Pass --fast to run only steps marked "fast": true (or tagged "fast") for a quick inner-loop check.
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T04 gate Run project checks"`
- **Run once:** `icm-actuator run "run T04 gate"`
- **Batch:** `icm-actuator batch "run T04 gate"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T04 gate", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
python3 tools/gate.py --fast
```

## Local health dashboard

Run from the toolkit root.

    python3 tools/gate.py --audit .. --out .toolkit/health.html
    python3 tools/gate.py --fast --json
    python3 tools/gate.py --fast --fresh
    python3 tools/gate.py

The audit reads direct sibling configurations and histories without running sibling commands.
Local sibling gate runs refresh the toolkit report automatically.
Open .toolkit/health.html offline. Reload after running checks.
The audit command reports findings without blocking other projects.
Use --json for project rows. Each contains project, profile, last run and findings.
Missing configurations can include external repositories and alternate worktrees.
Review detected profiles and equivalent commands before changing existing projects.

## Configuration

Every gate requires uniquely named steps with nonempty command arrays.
Use required for exact project-specific step names. The initializer records these automatically.
Explicit profile values enforce the following names.

| Profile | Required names |
| --- | --- |
| base | tree, secrets |
| site | tree, secrets, ui, a11y |
| library | tree, secrets, tests |
| app | tree, secrets, tests, build |
| toolkit | tree, instruction, budget, network, design, tests, secrets, lint |

Unprofiled gates retain their existing commands. Inferred profiles are advisory.
Names alone cannot verify what a custom command actually does.
Adjacent steps sharing a parallel string run together with two workers.
Keep producers, consumers and steps touching shared outputs in separate groups.
Timeout defaults to 900 seconds per command. Set timeout in seconds up to 86400.
On POSIX, timeout stops the process group. Windows stops the direct child.

Only fast runs reuse successful steps declaring inputs as project-relative file globs.
Include every input, including scripts, configurations and dependencies.
Avoid caching environment-sensitive checks, generated outputs and network calls.
Missing matches disable caching. Full runs always execute every configured command.
Only a full default configuration run can produce a full pass marker.
The toolkit uses installed Ruff for undefined names and Node for secret scanning.

## Measurements

.toolkit/gate-history.jsonl records local timing, command labels, outcomes and cache hits.
No command arguments or step output are copied into history.
Logs remain in .toolkit/logs. Keep these files local.
The report groups commands across projects. Timing changes are investigation prompts.
A warning requires three recent executions totaling over three seconds
and exceeding the prior three by more than 50 percent.
The dashboard includes the latest 100 runs per project.
Run python3 -m unittest tests/audit_test.py for isolated broken fixtures.
