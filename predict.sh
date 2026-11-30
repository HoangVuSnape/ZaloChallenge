#!/usr/bin/env bash
# Entry point required by the organizers: `bash /code/predict.sh`, no arguments.
# Reads /data, writes /result/submission.jsonl and /result/logs/. Fully offline.
# All defaults live in this file or in the image; the organizers do not modify them.
set -euo pipefail

CODE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

export PYTHONPATH="${CODE_DIR}/src${PYTHONPATH:+:${PYTHONPATH}}"
export PYTHONHASHSEED=0
export PYTHONUNBUFFERED=1
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export VLLM_NO_USAGE_STATS=1
export DO_NOT_TRACK=1

mkdir -p /result/logs

# Answer-path defaults (placeholders until measured on train, answer-path tickets 11-13).
# The model itself is chosen in models/manifest.toml ([select] answer_model).
exec python3 -m datamate \
  --data /data \
  --result /result \
  --k 1 \
  --repair-rounds 1 \
  --refine-rounds 2 \
  --reasoning-max-chars 600 \
  --token-budget 4000 \
  --few-shot-k 4 \
  --max-candidates 20 \
  --deadline-s 20400 \
  --reserve-s 90 \
  --seed 0 \
  --max-tokens 1024 \
  --max-model-len 8192 \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization 0.85
