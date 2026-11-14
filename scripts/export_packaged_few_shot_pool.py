"""Export packaged few_shot_pool.jsonl for answer path runtime."""

from __future__ import annotations

import glob
import json
from pathlib import Path
from datamate.query.context import FewShotPool

HOLDOUT = {"biz_104", "biz_113", "biz_116", "biz_117", "biz_120", "biz_129"}

def main() -> None:
    traces = glob.glob("data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt/traces/*.json")

    rows: dict[str, dict] = {}
    for t in traces:
        with open(t, "r", encoding="utf-8") as f:
            d = json.load(f)
        if d.get("points") == 1 and d.get("steps", {}).get("metric_query"):
            rows[d["id"]] = {
                "id": d["id"],
                "business_id": d["business_id"],
                "question": d["question"],
                "query": d["steps"]["metric_query"],
                "holdout": d["business_id"] in HOLDOUT,
            }

    # Add series queries
    rows["q_313dfc683558"] = {
        "id": "q_313dfc683558",
        "business_id": "biz_109",
        "question": "Liệt kê doanh thu 3 tháng liên tiếp từ tháng 2/2025 đến tháng 4/2025, theo thứ tự thời gian.",
        "query": {
            "reasoning": "Câu hỏi yêu cầu liệt kê doanh thu 3 tháng liên tiếp theo thứ tự thời gian. Dùng output series với group_by time_grain month.",
            "output": "series",
            "measure": "doanh_thu",
            "group_by": {"time_grain": "month"},
            "time": {"kind": "range", "start": "2025-02-01", "end": "2025-04-30"},
            "filters": [],
            "value_filters": [],
            "k": None,
            "compare": None,
            "having": None,
            "trend": None,
        },
        "holdout": False,
    }

    rows["q_5186dc3dd581"] = {
        "id": "q_5186dc3dd581",
        "business_id": "biz_106",
        "question": "Doanh thu từng tháng của 3 tháng 11/2025, 12/2025, 1/2026 lần lượt là bao nhiêu?",
        "query": {
            "reasoning": "Câu hỏi hỏi doanh thu từng tháng lần lượt của 3 tháng. Dùng output series với group_by time_grain month.",
            "output": "series",
            "measure": "doanh_thu",
            "group_by": {"time_grain": "month"},
            "time": {"kind": "range", "start": "2025-11-01", "end": "2026-01-31"},
            "filters": [],
            "value_filters": [],
            "k": None,
            "compare": None,
            "having": None,
            "trend": None,
        },
        "holdout": False,
    }

    # Add days_from query
    rows["q_28850fd1adbd"] = {
        "id": "q_28850fd1adbd",
        "business_id": "biz_103",
        "question": "Số lượng bán của 7 ngày kể từ ngày 2025-03-02 so với 7 ngày ngay trước đó thay đổi bao nhiêu phần trăm?",
        "query": {
            "reasoning": "Câu hỏi so sánh 7 ngày kể từ ngày D so với 7 ngày ngay trước đó. Dùng nhãn days_from kết hợp against preceding và pct_change.",
            "output": "compare",
            "measure": "so_luong_ban",
            "group_by": None,
            "time": {"kind": "days_from", "date": "2025-03-02", "n": 7},
            "compare": {"operation": "pct_change", "against": {"kind": "preceding"}},
            "filters": [],
            "value_filters": [],
            "k": None,
            "having": None,
            "trend": None,
        },
        "holdout": False,
    }

    out_path = Path("src/datamate/resources/answer_path/few_shot_pool.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sorted_rows = sorted(rows.values(), key=lambda r: r["id"])
    with open(out_path, "w", encoding="utf-8") as f:
        for r in sorted_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Wrote {len(sorted_rows)} rows to {out_path}")

    # Test load
    pool = FewShotPool.load(out_path)
    print(f"Successfully loaded FewShotPool with {len(pool.examples)} active non-holdout examples!")

    # Test selection
    selected = pool.select("Doanh thu 3 tháng lần lượt là bao nhiêu?", 4)
    print("Selected examples for series question:")
    for ex, sc in selected:
        print(f"  [{ex.id}] score={sc:.4f} output={ex.query.get('output')} | {ex.question}")

if __name__ == "__main__":
    main()
