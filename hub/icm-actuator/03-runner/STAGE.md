# Stage 03: Universal Runner and Safety Gates

## In
- Validated cartridges from Stage 01.
- Grammar compiler and nano engine from Stage 02.

## Do
- Build `icm_actuator/cartridges.py` with 0-token Tier 0 cartridge router.
- Build `icm_actuator/safety.py` with hard deny and confirm rules.
- Build `icm_actuator/executors.py`, `runner.py`, `flywheel.py`, and `cli.py`.

## Out
- Working `bin/icm-actuator` CLI running full 4-tier ICM loops.
- Escalation JSONL logger feeding future Stage 04 LoRA training.

## Check
- End-to-end tests verify routing, safety blocks, execution, and `check.md` output.
- Write `03-runner/output/check.md` starting with `Status: pass`.
