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

mkdir -p /result/logs

exec python3 -m datamate
