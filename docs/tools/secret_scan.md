# T11 — Vault Scanner (`secret_scan.mjs`)

> **Security & secrets** · Find leaked secrets · Risk: `safe` · Cartridge: `tk_secret_scan`

Stops a build when a key, .env or secret is about to be shipped.

**CLI examples:**
```bash
Usage: node path/to/secret_scan.mjs <folder>...
```

## ICM Actuator (Optional — 0 Cloud Tokens)

- **Preview route:** `icm-actuator route "T11 secret_scan Find leaked secrets"`
- **Run once:** `icm-actuator run "run T11 secret scan"`
- **Batch:** `icm-actuator batch "run T11 secret scan"`
- **MCP (`toolkit_actuator`):** `{"action": "run", "task": "run T11 secret scan", "brief": true}`

Never pass `--approve` without explicit user OK. If `icm-actuator` is absent, use the direct command below.

## Direct Run (Single-AI / No-Actuator Fallback)

```bash
node tools/secret_scan.mjs
```

## Repository mode

Run node ../project-toolkit/tools/secret_scan.mjs --repo from a project root.
Checks tracked files and unignored additions. Ignores local-only ignored files.
Run the folder scan separately on the actual build output.
Hermes scans detect literal strings only. They cannot validate encrypted or encoded values.
