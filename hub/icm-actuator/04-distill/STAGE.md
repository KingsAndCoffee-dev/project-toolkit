# Stage 04: Overnight MLX LoRA Self-Distillation

## In
- Flywheel JSONL logs in `data/flywheel/`.
- Registered universal cartridges in `cartridges/*.json`.

## Do
- Build `icm_actuator/distill.py` to generate seeds and train/valid JSONL splits.
- Add `distill` subcommands to `icm_actuator/cli.py`.
- Create `scripts/train_lora_mlx.sh` for local Apple Silicon MLX LoRA runs.

## Out
- Ready `data/distill/train.jsonl` and `valid.jsonl` in MLX chat format.
- One-command overnight LoRA training script for M1 Pro.

## Check
- Unit tests verify seed synthesis, flywheel merging, and MLX JSONL schema.
- Write `04-distill/output/check.md` starting with `Status: pass`.
