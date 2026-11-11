#!/usr/bin/env bash
# End-to-end reproducible Stage 1 validate/build -> Stage 2 QLoRA train & merge -> manifest
# Usage (from repository root on Linux / Cloud GPU):
#   bash training_code/train.sh
set -euo pipefail

export PYTHONPATH="${PYTHONPATH:-.}:."
BASE_MODEL="${BASE_MODEL:-Qwen/Qwen3-8B}"
MERGED_DIR="${MERGED_DIR:-models/datamate-qwen3-8b}"
TRAIN_JSONL="${TRAIN_JSONL:-training_code/data/sft_train_dataset.jsonl}"
VAL_JSONL="${VAL_JSONL:-training_code/data/sft_val_dataset.jsonl}"
TRACES_RAW="${TRACES_RAW:-data/traces_raw.jsonl}"
TRACES_VALID="${TRACES_VALID:-data/traces_validated.jsonl}"

echo "=== [Team_TVD] Step 1: Validate teacher traces in sandbox (if raw traces present) ==="
if [ -f "${TRACES_RAW}" ]; then
  python3 -m src.data_prep.validate_traces --input "${TRACES_RAW}" --output "${TRACES_VALID}"
fi

echo "=== [Team_TVD] Step 2: Build shop-disjoint ChatML SFT train/val datasets ==="
if [ -f "${TRACES_VALID}" ]; then
  python3 -m src.data_prep.build_dataset \
    --input "${TRACES_VALID}" \
    --output "${TRAIN_JSONL}" \
    --val-output "${VAL_JSONL}"
fi

if [ ! -f "${TRAIN_JSONL}" ]; then
  echo "[ERROR] Missing ${TRAIN_JSONL}. Generate or copy validated SFT dataset before training."
  exit 1
fi

echo "=== [Team_TVD] Step 3: QLoRA SFT training + BF16 merge export (${BASE_MODEL}) ==="
python3 src/training/train.py \
  --base-model "${BASE_MODEL}" \
  --train-dataset "${TRAIN_JSONL}" \
  --val-dataset "${VAL_JSONL}" \
  --output-dir training_code/checkpoints/datamate-lora \
  --merged-dir "${MERGED_DIR}" \
  --merge-export \
  --metrics-out training_code/logs/train_metrics.json

echo "=== [Team_TVD] Step 4: Generate data_manifest.json & update models/manifest.toml SHA-256 ==="
python3 -m training_code.generate_manifest \
  --datasets "${TRAIN_JSONL}" "${VAL_JSONL}" \
  --models "${MERGED_DIR}" \
  --output training_code/data_manifest.json \
  --update-model-manifest

echo "=== [Team_TVD] Training & export pipeline complete! ==="
