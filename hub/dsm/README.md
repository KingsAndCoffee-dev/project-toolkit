# DSM Orchestrator

Design: `PHASE-0.md`. Page: http://127.0.0.1:8770 (MAIN-PC only).

It starts at sign-in through the "DSM Orchestrator" shortcut (`shell:startup`; delete it to stop that).
To start it by hand:

```powershell
python "$env:USERPROFILE\.dsm-orchestrator\app\run.py" serve
```

- Ask: the page, `run.py ask "..."`, or tell Claude/Codex "orchestrate this". New chats also delegate on their own
  (`.claude/hooks/icm_route.py`; delete `DELEGATE` there to stop).
- Workflows: `run.py plan examples/demo-plan.json examples/demo` (passed stages are skipped).
- After changing code: `python orchestrator/run.py release` (tests first, then both PCs), restart.
- Queue and token: `~/.dsm-orchestrator` (never synced).

## Status, 2026-12-23

| Phase | State |
|---|---|
| 1 Stabilize | Fixes done, loose folders in git, MAIN-PC backup healthy. **Open:** restore test, MSI backup, CLIs on MSI |
| 2 Scheduler | Built and tested: claims, leases, restart recovery, MSI worker, approvals |
| 3 Dispatch | 10 capabilities, cheapest-first router. Local model, Claude and Codex verified |
| 4 ICM | Plan files with stages, checks and skipping |
| 5 Research, audit | Research (automatic, generic keywords only; finds wait for review) and second-model audit built |
| 6 Interface | One-screen dashboard for jobs, both PCs, ICM and the toolkit, with quick buttons and a built-in guide; pet reacts after its next restart |
| 7 End to end | **Partly:** restart, unreachable MSI and bad input tested; cable pull mid-job and low disk not tested |

## Known limits

- Approval is per job. Anyone using this Windows account can approve.
- Cancelling a running local job discards its result but does not stop the process.
- A job on the MSI is one SSH session; its worker key still allows a full shell.
- The capability list is `dsm/caps.py`, not yet merged into the toolkit registry.
- No agent can edit code yet; Claude and Codex only answer.
- No pause-while-you-are-active limit; only job slots per computer.
- The old dashboard (port 8765) is unchanged.

## One page

The DSM page has three tabs: Desk, Toolkit & approvals (the Project Toolkit window, started by DSM) and PCs (the two-PC control deck on port 8765, which keeps running on its own). New dashboards are added here as tabs, not as separate pages.
