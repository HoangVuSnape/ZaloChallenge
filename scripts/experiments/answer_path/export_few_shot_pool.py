"""Export a few-shot pool for the context builder (answer-path ticket 10) from a labelling run (ticket 09).

Development tool. Joins ``labels.jsonl`` of a run with the train ``questions.jsonl`` and writes one
``{id, business_id, question, query, holdout}`` row per labelled question (its first matching label) to
``<run>/few_shot_pool.jsonl``, the format ``datamate.query.FewShotPool.load`` reads. Holdout rows are kept
with ``holdout: true``; the pool drops them on load. Only the train split is read.

    python -m scripts.experiments.answer_path.export_few_shot_pool data/derived/answer_path_labels/<run>

Where the pool lives inside the image is decided with the runtime (ticket 11); ``src/`` never reads
``data/``.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.label_train_queries import _jsonl, split_dir

POOL_FILE = "few_shot_pool.jsonl"


def pool_rows(labels: Iterable[Mapping[str, Any]], questions: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One row per labelled question, sorted by id; questions without a label are skipped."""
    text = {q["id"]: q["question"] for q in questions}
    rows: list[dict[str, Any]] = []
    for record in labels:
        matched = record.get("labels") or []
        if not matched or record["id"] not in text:
            continue
        rows.append({"id": record["id"], "business_id": record["business_id"], "question": text[record["id"]],
                     "query": matched[0], "holdout": bool(record.get("holdout", False))})
    return sorted(rows, key=lambda r: r["id"])


def main(argv: Sequence[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    _ = parser.add_argument("run", type=Path, help="labelling run folder holding labels.jsonl")
    _ = parser.add_argument("--split", type=Path, default=None, help="train split folder (default: auto)")
    args = parser.parse_args(argv)
    run: Path = args.run
    split = split_dir(args.split)
    rows = pool_rows(_jsonl(run / "labels.jsonl"), _jsonl(split / "questions.jsonl"))
    out = run / POOL_FILE
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            _ = fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    held = sum(r["holdout"] for r in rows)
    print(f"{out}: {len(rows)} rows ({held} holdout, dropped on load)")
    return out


if __name__ == "__main__":
    _ = main()
