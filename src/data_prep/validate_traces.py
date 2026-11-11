# -*- coding: utf-8 -*-
"""
validate_traces.py
==================
Stage 1b: Chạy từng synthetic code trace trên LakehouseStore (bảng sạch + Canonical Views
+ DuckDB `con` + `LunarCalendar`), đối chiếu với ground truth bằng bộ chấm chính thức.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from tqdm import tqdm

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from src.data_prep.lakehouse import LakehouseStore
from src.inference.executor import PythonSandbox
from src.inference.formatter import AnswerFormatter, compare_answers
from src.utils.config import cfg


def load_jsonl(path: str) -> List[dict]:
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return records


def validate_traces(
    traces_path: str = cfg.SYNTHETIC_TRACES_PATH,
    output_path: Optional[str] = None,
    data_root: str = cfg.TRAIN_DATA_ROOT,
    calendar_path: Optional[str] = cfg.CALENDAR_TRAIN,
) -> Tuple[str, Dict[str, int]]:
    if output_path is None:
        p = Path(traces_path)
        output_path = str(p.parent / f"{p.stem}_validated{p.suffix}")

    traces = load_jsonl(traces_path)
    print(f"\n[Validate] {len(traces)} traces -> {output_path}")

    lakehouse = LakehouseStore()
    sandbox = PythonSandbox(timeout=30)
    formatter = AnswerFormatter()
    shop_dfs: Dict[str, dict] = {}
    stats = {"total": 0, "pass": 0, "fail_exec": 0, "fail_ans": 0}
    done_ids = set()

    if os.path.exists(output_path):
        for rec in load_jsonl(output_path):
            done_ids.add(rec["id"])

    cal_arg = calendar_path if (calendar_path and os.path.exists(calendar_path)) else None

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "a", encoding="utf-8") as f_out:
        for trace in tqdm(traces, desc="Validating"):
            if trace["id"] in done_ids:
                continue

            stats["total"] += 1
            bid = trace["business_id"]
            code = trace["code"]
            as_of = trace["as_of_date"]

            try:
                if bid not in shop_dfs:
                    dfs, _, _ = lakehouse.get_shop_bundle(bid, data_root, include_canonical_views=True)
                    shop_dfs[bid] = dfs
                dfs = shop_dfs[bid]
            except Exception as e:
                trace["validated"] = False
                trace["error"] = f"Load error: {e}"
                f_out.write(json.dumps(trace, ensure_ascii=False) + "\n")
                stats["fail_exec"] += 1
                continue

            result, error = sandbox.execute(code, dfs, as_of, calendar_path=cal_arg)
            if result is None:
                trace["validated"] = False
                trace["error"] = error or "No output"
                f_out.write(json.dumps(trace, ensure_ascii=False) + "\n")
                stats["fail_exec"] += 1
                continue

            formatted = formatter.format(result, trace["id"])
            expected = {
                "type": trace["expected_type"],
                "answer": trace["expected_answer"],
                "alias": trace.get("expected_alias", []),
            }
            is_correct = compare_answers(formatted, expected)
            trace["validated"] = is_correct
            trace["actual_result"] = formatted
            if not is_correct:
                trace["error"] = f"Wrong: got {formatted}, expected {expected}"
                stats["fail_ans"] += 1
            else:
                stats["pass"] += 1

            f_out.write(json.dumps(trace, ensure_ascii=False) + "\n")
            f_out.flush()

    print(f"\nVALIDATION REPORT: pass={stats['pass']}/{stats['total']} fail_exec={stats['fail_exec']} fail_ans={stats['fail_ans']}")
    return output_path, stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--traces", default=cfg.SYNTHETIC_TRACES_PATH)
    parser.add_argument("--output", default=None)
    parser.add_argument("--data-root", default=cfg.TRAIN_DATA_ROOT)
    parser.add_argument("--calendar", default=cfg.CALENDAR_TRAIN)
    args = parser.parse_args()
    validate_traces(args.traces, args.output, args.data_root, args.calendar)
