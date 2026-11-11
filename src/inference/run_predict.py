# -*- coding: utf-8 -*-
"""
src/inference/run_predict.py
============================
Official Docker entry point (`python3 -m src.inference.run_predict`) invoked by
`bash /code/predict.sh` with zero arguments.

Reads from read-only `/data` (`questions.jsonl`, `data/`, `rulebook.md`, `calendar.csv`),
caches cleaned Parquet/Lakehouse tables strictly inside `/tmp`, writes each record
immediately with flush to `/result/submission.jsonl` and `/result/logs/<id>.json`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.inference.agent import DataMateAgent
from src.inference.llm_engine import TextGenerator, validate_manifest


def load_jsonl(path: Path) -> List[dict]:
    records: List[dict] = []
    if not path.exists():
        return records
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def run_pipeline(
    data_dir: str = "/data",
    result_dir: str = "/result",
    model_path: Optional[str] = None,
    manifest_path: str = "models/manifest.toml",
    engine: Optional[TextGenerator] = None,
    n_consistency: int = 1,
    max_samples: Optional[int] = None,
) -> Dict[str, int]:
    """Run offline batch inference writing `/result/submission.jsonl` and `/result/logs/`."""
    data_root_path = Path(data_dir)
    res_root_path = Path(result_dir)
    logs_dir = res_root_path / "logs"
    res_root_path.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    os.environ.setdefault("DATAMATE_CACHE_DIR", "/tmp/datamate_lakehouse")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

    resolved_model = model_path
    if engine is None:
        m_info = validate_manifest(manifest_path=manifest_path, root_dir=str(PROJECT_ROOT), check_weights=True)
        selected_role = next(iter(m_info["select"]))
        resolved_model = str(PROJECT_ROOT / m_info["models"][selected_role]["path"])

    questions_path = data_root_path / "questions.jsonl"
    questions = load_jsonl(questions_path)
    if max_samples is not None:
        questions = questions[:max_samples]

    sub_path = res_root_path / "submission.jsonl"
    done_ids = {rec["id"] for rec in load_jsonl(sub_path) if "id" in rec}
    pending = [q for q in questions if q.get("id") not in done_ids]

    agent = DataMateAgent(
        model_path=resolved_model or "",
        data_root=str(data_root_path / "data"),
        rulebook_path=str(data_root_path / "rulebook.md"),
        calendar_path=str(data_root_path / "calendar.csv"),
        engine=engine,
        n_consistency=n_consistency,
        lakehouse_dir=os.environ.get("DATAMATE_CACHE_DIR"),
    )

    processed = 0
    with sub_path.open("a", encoding="utf-8") as f_sub:
        for q in pending:
            qid = q["id"]
            try:
                out = agent.answer_with_log(q)
                sub_rec = out["submission"]
                log_rec = out["log"]
            except Exception as e:
                sub_rec = {"id": qid, "type": "abstain"}
                log_rec = {
                    "id": qid,
                    "answer": {"type": "abstain"},
                    "elapsed_ms": 0,
                    "thinking": None,
                    "code": None,
                    "output": f"Unhandled error: {e}",
                }

            f_sub.write(json.dumps(sub_rec, ensure_ascii=False) + "\n")
            f_sub.flush()

            safe_qid = str(qid).replace("/", "_").replace("\\", "_")
            log_file = logs_dir / f"{safe_qid}.json"
            log_file.write_text(json.dumps(log_rec, ensure_ascii=False, indent=2), encoding="utf-8")
            processed += 1

    return {"total": len(questions), "processed": processed, "skipped_existing": len(done_ids)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline DataMate inference entry point")
    parser.add_argument("--data-dir", default=os.getenv("DATAMATE_DATA_DIR", "/data"))
    parser.add_argument("--result-dir", default=os.getenv("DATAMATE_RESULT_DIR", "/result"))
    parser.add_argument("--manifest", default=str(PROJECT_ROOT / "models" / "manifest.toml"))
    parser.add_argument("--n-consistency", type=int, default=int(os.getenv("DATAMATE_N_CONSISTENCY", "1")))
    parser.add_argument("--sample", type=int, default=None)
    args = parser.parse_args()

    summary = run_pipeline(
        data_dir=args.data_dir,
        result_dir=args.result_dir,
        manifest_path=args.manifest,
        n_consistency=args.n_consistency,
        max_samples=args.sample,
    )
    print(f"[DONE] {summary}")


if __name__ == "__main__":
    main()
