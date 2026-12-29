# Stage 02: Local Nano Engine and Grammar Lock

## In
- Cartridge contract from `01-spec/schemas/`.
- Installed `/opt/homebrew/bin/llama-cli` and `/opt/homebrew/bin/llama-server`.

## Do
- Build `icm_actuator/grammar.py` for per-request JSON Schema and GBNF output.
- Build `icm_actuator/engine.py` supporting `llama-server`, `llama-cli`, and `heuristic`.
- Build `icm_actuator/icm_stage.py` to parse stages and enforce 15-word lint.

## Out
- Dynamic grammar compiler preventing hallucinated tools or invalid arguments.
- Multi-backend nano inference client with deterministic prompt formatting.

## Check
- Unit tests verify schema compilation, GBNF output, and backend parsing.
- Write `02-engine/output/check.md` starting with `Status: pass`.
