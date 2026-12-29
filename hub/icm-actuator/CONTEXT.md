# Context

## Goal
Build a universal local automation actuator powered by tiny LLMs.

## Core Rules
- Keep every ICM markdown line at 15 words or fewer.
- Use zero third-party Python dependencies (Python 3.9+ stdlib only).
- Lock nano LLM output with strict JSON Schema and GBNF.
- Enforce safety gates in deterministic code, never LLM trust.
- Never send, post, buy, submit, delete, or push without OK.
- Never read or print secrets or credentials.

## Runtime Target
- Apple M1 Pro with 16 GB RAM and Homebrew `llama.cpp`.
- Primary model target: 0.5B to 1.5B GGUF quantized local model.
