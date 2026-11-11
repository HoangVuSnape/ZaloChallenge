# -*- coding: utf-8 -*-
"""
run_stage2_training.py
======================
Wrapper chạy Stage 2: QLoRA Fine-tuning.

Chạy:
    python scripts/run_stage2_training.py --dry-run
    python scripts/run_stage2_training.py
    python scripts/run_stage2_training.py --max-samples 500
"""
from __future__ import annotations

import argparse
import os
import subprocess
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

from src.utils.config import cfg


def main():
    parser = argparse.ArgumentParser(description="Stage 2 Fine-Tuning Runner (Team_TVD)")
    parser.add_argument("--dry-run", action="store_true", help="Chạy 10 bước kiểm tra không lỗi VRAM/OOM")
    parser.add_argument("--max-samples", type=int, default=None, help="Giới hạn số mẫu train")
    parser.add_argument("--base-model", default=None, help="Base HuggingFace model ID / local path (mặc định Qwen/Qwen3-8B)")
    parser.add_argument("--train-dataset", default=None, help="Override train JSONL path")
    parser.add_argument("--val-dataset", default=None, help="Override shop-disjoint val JSONL path")
    parser.add_argument("--output-dir", default=None, help="LoRA adapter output dir")
    parser.add_argument("--merged-dir", default=None, help="Merged 16-bit HF checkpoint dir for offline vLLM")
    parser.add_argument("--merge-export", action="store_true", help="Merge LoRA weights into 16-bit checkpoint")
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    train_path = args.train_dataset or cfg.TRAIN_DATASET_PATH
    if not os.path.exists(train_path):
        print(f"[ERROR] Không tìm thấy file dataset: {train_path}")
        print("  Hãy hoàn thành Stage 1 trước: python scripts/run_stage1_datagen.py")
        sys.exit(1)

    cmd = [sys.executable, "src/training/train.py", "--train-dataset", train_path]
    val_path = args.val_dataset or getattr(cfg, "VAL_DATASET_PATH", "data/sft_val_dataset.jsonl")
    if val_path and os.path.exists(val_path):
        cmd.extend(["--val-dataset", val_path])
    if args.base_model:
        cmd.extend(["--base-model", args.base_model])
    if args.output_dir:
        cmd.extend(["--output-dir", args.output_dir])
    if args.merged_dir:
        cmd.extend(["--merged-dir", args.merged_dir])
    if args.merge_export:
        cmd.append("--merge-export")
    if args.epochs is not None:
        cmd.extend(["--epochs", str(args.epochs)])
    if args.seed is not None:
        cmd.extend(["--seed", str(args.seed)])
    if args.dry_run:
        cmd.append("--dry-run")
    if args.max_samples:
        cmd.extend(["--max-samples", str(args.max_samples)])

    print("\n" + "=" * 50)
    print(">>> STAGE 2: Khởi động QLoRA Fine-tuning")
    print("=" * 50)
    print(f"Lệnh: {' '.join(cmd)}\n")

    ret = subprocess.run(cmd)
    if ret.returncode != 0:
        print(f"[ERROR] Training thất bại với mã lỗi {ret.returncode}")
        sys.exit(ret.returncode)

    print("\n[SUCCESS] Stage 2 training hoàn tất!")


if __name__ == "__main__":
    main()
