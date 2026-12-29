# ICM Nano Actuator Router

## Read first
- Read `CONTEXT.md` for project scope and rules.
- Read `_shared/plan.md` for lasting architecture decisions.

## Stages
- Stage 01: `01-spec/STAGE.md` — Cartridge and action schemas.
- Stage 02: `02-engine/STAGE.md` — Local llama.cpp engine and grammar lock.
- Stage 03: `03-runner/STAGE.md` — Universal runner, adapters, and safety gates.
- Stage 04: `04-distill/STAGE.md` — Overnight MLX LoRA self-distillation pipeline.
- Stage 05: `05-multilevel/STAGE.md` — Multilevel ICM cascade and domain LoRAs.
- Stage 06: `06-soak/STAGE.md` — Zero-false-positive soak bench and telemetry.

## Verify
- Use bounded loop reasoning (`In -> Do -> Out -> Check`) via `icm-actuator loop`.
- Run `python3 scripts/verify_all.py` before any commit.
- Every stage needs `output/check.md` starting with `Status: pass`.
