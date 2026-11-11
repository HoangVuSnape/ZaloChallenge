#!/usr/bin/env bash
# Zero-argument Docker submission entry point for Team_TVD
set -euo pipefail

export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export NCCL_P2P_DISABLE="${NCCL_P2P_DISABLE:-1}"
export PYTHONUNBUFFERED=1
export PYTHONPATH="/code:${PYTHONPATH:-}"
export DATAMATE_CACHE_DIR="/tmp/datamate_lakehouse"

mkdir -p /result/logs /tmp/datamate_lakehouse
cd /code

exec python3 -m src.inference.run_predict
