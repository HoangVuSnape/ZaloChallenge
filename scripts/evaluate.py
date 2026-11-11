# -*- coding: utf-8 -*-
"""
evaluate.py
===========
Đánh giá file kết quả (predictions) so với ground truth (answers).
Tính điểm theo chuẩn Zalo AI Challenge DataMate:
  - Đúng: +1
  - Sai: -1
  - Abstain / Thiếu: 0

Chạy:
    python scripts/evaluate.py --pred eval_output.jsonl --gt train/answers.jsonl
"""
import argparse
import os
import sys
from pathlib import Path

# Đảm bảo UTF-8 cho Windows console
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
os.chdir(ROOT_DIR)

from src.utils.scoring import calculate_score, print_score_report, load_jsonl
from src.utils.config import cfg


def main():
    parser = argparse.ArgumentParser(description="Evaluate predictions against ground truth")
    parser.add_argument("--pred", required=True, help="File JSONL chứa predictions")
    parser.add_argument("--gt", default=cfg.TRAIN_ANSWERS, help="File JSONL ground truth (mặc định train/answers.jsonl)")
    parser.add_argument("--save-report", default=None, help="File txt/json để lưu báo cáo (optional)")
    args = parser.parse_args()

    if not os.path.exists(args.pred):
        print(f"[ERROR] Không tìm thấy file predictions: {args.pred}")
        sys.exit(1)

    if not os.path.exists(args.gt):
        print(f"[ERROR] Không tìm thấy file ground truth: {args.gt}")
        sys.exit(1)

    preds = load_jsonl(args.pred)
    gts = load_jsonl(args.gt)

    print(f"Đọc {len(preds)} dự đoán từ: {args.pred}")
    print(f"Đọc {len(gts)} nhãn đúng từ: {args.gt}")

    metrics = calculate_score(predictions=preds, ground_truth=gts)
    print_score_report(metrics)

    if args.save_report:
        import json
        with open(args.save_report, "w", encoding="utf-8") as f:
            json.dump(metrics, f, ensure_ascii=False, indent=2)
        print(f"\nĐã lưu báo cáo tại: {args.save_report}")


if __name__ == "__main__":
    main()
