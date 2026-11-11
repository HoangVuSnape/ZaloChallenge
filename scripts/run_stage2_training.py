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
    parser = argparse.ArgumentParser(description="Stage 2 Fine-Tuning Runner")
    parser.add_argument("--dry-run", action="store_true", help="Chạy 10 bước kiểm tra không lỗi VRAM/OOM")
    parser.add_argument("--max-samples", type=int, default=None, help="Giới hạn số mẫu train")
    args = parser.parse_args()

    # Kiểm tra xem dataset đã tồn tại chưa
    if not os.path.exists(cfg.TRAIN_DATASET_PATH):
        print(f"[ERROR] Không tìm thấy file dataset: {cfg.TRAIN_DATASET_PATH}")
        print("  Hãy hoàn thành Stage 1 trước: python scripts/run_stage1_datagen.py")
        sys.exit(1)

    cmd = [sys.executable, "src/training/train.py"]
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
