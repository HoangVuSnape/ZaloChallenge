"""
scoring.py
==========
Tính điểm local trên train set.
Scoring theo quy tắc DataMate:
  - Đúng: +1
  - Sai: -1
  - Abstain: 0
"""
import json
from pathlib import Path
from collections import defaultdict
from src.inference.formatter import compare_answers


def load_jsonl(path: str) -> list[dict]:
    """Đọc file JSONL, trả về list of dicts."""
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


def calculate_score(predictions: list[dict], ground_truth: list[dict]) -> dict:
    """
    Tính điểm DataMate.

    Args:
        predictions: list of {"id": ..., "type": ..., "answer": ...}
        ground_truth: list of {"id": ..., "type": ..., "answer": ...}

    Returns:
        dict với các metrics chi tiết
    """
    gt_map = {r["id"]: r for r in ground_truth}

    total = len(gt_map)
    correct = 0
    wrong = 0
    abstained = 0
    missing = 0

    # Phân tích theo type
    by_type = defaultdict(lambda: {"correct": 0, "wrong": 0, "abstain": 0})

    pred_map = {r["id"]: r for r in predictions}

    for qid, true in gt_map.items():
        pred = pred_map.get(qid)
        true_type = true.get("type", "")

        if pred is None:
            # Không có dự đoán → abstain
            abstained += 1
            by_type[true_type]["abstain"] += 1
            continue

        pred_type = pred.get("type", "")

        if pred_type == "abstain":
            abstained += 1
            by_type[true_type]["abstain"] += 1
            continue

        if compare_answers(pred, true):
            correct += 1
            by_type[true_type]["correct"] += 1
        else:
            wrong += 1
            by_type[true_type]["wrong"] += 1

    score = correct - wrong
    answered = correct + wrong
    pa = score / total if total > 0 else 0.0

    return {
        "score": score,
        "pa": pa,
        "total": total,
        "correct": correct,
        "wrong": wrong,
        "abstained": abstained,
        "accuracy_answered": correct / answered if answered > 0 else 0,
        "precision": correct / answered if answered > 0 else 0,
        "coverage": answered / total if total > 0 else 0,
        "by_type": dict(by_type),
    }


def print_score_report(metrics: dict):
    """In báo cáo điểm đẹp."""
    print("\n" + "=" * 50)
    print("📊 SCORE REPORT")
    print("=" * 50)
    print(f"  Tổng câu  : {metrics['total']}")
    print(f"  Đúng (+1) : {metrics['correct']}")
    print(f"  Sai  (-1) : {metrics['wrong']}")
    print(f"  Abstain(0): {metrics['abstained']}")
    print(f"  ĐIỂM      : {metrics['score']:+d}  (PA = {metrics.get('pa', 0.0):+.4f})")
    print(f"  Accuracy  : {metrics['accuracy_answered']:.1%} (trong số đã trả lời)")
    print(f"  Coverage  : {metrics['coverage']:.1%}")
    print()
    print("  Theo type:")
    for t, counts in sorted(metrics["by_type"].items()):
        total_t = counts["correct"] + counts["wrong"] + counts["abstain"]
        print(f"    {t:15s}: ✅{counts['correct']} ❌{counts['wrong']} ⬛{counts['abstain']}  (/{total_t})")
    print("=" * 50)
