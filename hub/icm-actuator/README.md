# ICM Nano Actuator

Universal local automation actuator powered by an ICM architecture and tiny local LLMs (`llama.cpp`).

## Quickstart

```bash
# 1. Verify everything (ICM lint + all tests + Stage 01-03 checks)
python3 scripts/verify_all.py

# 2. Check local runtime & see 1-line nano model download command
./bin/icm-actuator doctor

# 3. Inspect Tier 0 routing & compiled dynamic JSON Schema / GBNF
./bin/icm-actuator route "list files in ./cartridges"
./bin/icm-actuator route "list files in ./cartridges" --format schema

# 4. Run a safe read-only task (works offline with heuristic, or live with llama-server / llama-cli)
./bin/icm-actuator run "list files in ./cartridges"
```

## Plugging In Any New Tool (Universal Cartridges)

Drop a new `.json` file into `cartridges/` following `01-spec/schemas/cartridge.schema.json`.
Tier 0 automatically routes matching tasks to it, and `grammar.py` locks the nano LLM to its exact argument schema.
