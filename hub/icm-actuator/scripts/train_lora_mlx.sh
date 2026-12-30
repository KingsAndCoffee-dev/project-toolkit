#!/usr/bin/env bash
set -euo pipefail

# Overnight local Apple Silicon MLX LoRA self-distillation script for ICM Nano Actuator
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

BASE_MODEL="${ICM_MLX_BASE_MODEL:-Qwen/Qwen2.5-0.5B-Instruct}"
ITERS="${ICM_LORA_ITERS:-200}"
BATCH_SIZE="${ICM_LORA_BATCH_SIZE:-4}"
ADAPTER_DIR="${ICM_ADAPTER_DIR:-adapters/icm-nano}"
FUSED_DIR="${ICM_FUSED_DIR:-models/fused-icm-nano}"
DATA_DIR="${ICM_DISTILL_DIR:-data/distill}"
VENV_DIR="${ICM_MLX_VENV:-.venv-mlx}"

echo "== 1. Preparing ICM train/valid JSONL dataset =="
./bin/icm-actuator distill prepare --out-dir "$DATA_DIR"

if [ ! -x "$VENV_DIR/bin/python" ]; then
  echo ""
  echo "MLX venv not found at $VENV_DIR."
  echo "Create it once with:"
  echo "  python3 -m venv $VENV_DIR && $VENV_DIR/bin/pip install --upgrade pip mlx-lm"
  exit 2
fi

echo ""
echo "== 2. Running local MLX LoRA fine-tune on Apple Silicon =="
"$VENV_DIR/bin/python" -m mlx_lm.lora \
  --model "$BASE_MODEL" \
  --train \
  --data "$DATA_DIR" \
  --iters "$ITERS" \
  --batch-size "$BATCH_SIZE" \
  --num-layers 8 \
  --adapter-path "$ADAPTER_DIR"

echo ""
echo "== 3. Fusing LoRA adapter into standalone model =="
"$VENV_DIR/bin/python" -m mlx_lm.fuse \
  --model "$BASE_MODEL" \
  --adapter-path "$ADAPTER_DIR" \
  --save-path "$FUSED_DIR"

echo ""
echo "DONE: Fused nano model saved to $FUSED_DIR"
echo "Convert to GGUF for llama-server or serve directly via mlx_lm.server."
