# Stage 05: Multilevel ICM Weights and Cascade

## In
- Local models in `models/` (135M Q2, 135M Q4, 0.5B Q4).
- Domain-tagged cartridges in `cartridges/*.json`.

## Do
- Add Tier 0 confidence escalate gate (0ms on out-of-domain tasks).
- Add per-domain hot-swap LoRA routing (`--lora adapters/<domain>.gguf`).
- Build `cascade` backend combining L0 gate, L1 135M spine, and L2 0.5B backup.
- Benchmark all contenders head-to-head in `scripts/benchmark_arena.py`.

## Out
- Synthesized multilevel engine keeping all wins and trimming waste.
- Per-domain LoRA dataset splits in `data/distill_domains/`.

## Check
- Unit tests and head-to-head arena verify speed, size, accuracy, and safety.
- Write `05-multilevel/output/check.md` starting with `Status: pass`.
