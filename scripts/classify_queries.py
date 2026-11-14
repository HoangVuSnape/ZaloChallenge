"""Convenience runner for query classification in Zalo AI Challenge 2026 DataMate.

Run from repository root:
    # Fast offline rule-based classification on public_test
    uv run python scripts/classify_queries.py

    # Plug in an API ("tui cắm api vào chạy cho"):
    uv run python scripts/classify_queries.py --mode api --endpoint https://<ngrok-url>/v1 --model qwen3-8b --api-key-env VLLM_API_KEY
"""

import sys
from pathlib import Path

# Add repo root to path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.experiments.query_classification.pipeline import main

if __name__ == "__main__":
    main()
