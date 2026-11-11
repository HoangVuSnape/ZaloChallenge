# -*- coding: utf-8 -*-
"""
run_stage1_datagen.py
=====================
Pipeline sinh synthetic dataset:
  Step 1: generate_traces (Gemini API sinh code traces)
  Step 2: validate_traces (Chạy code sandbox, kiểm tra đáp án)
  Step 3: build_dataset   (Chuyển sang Alpaca format cho fine-tuning)

Chạy:
    python scripts/run_stage1_datagen.py --all --sample 10   # test 10 câu
    python scripts/run_stage1_datagen.py --step generate --start 0 --end 1500
    python scripts/run_stage1_datagen.py --step validate
    python scripts/run_stage1_datagen.py --step build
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


def run_generate(sample=None, start=0, end=None, output=cfg.SYNTHETIC_TRACES_PATH):
    print("\n" + "=" * 50)
    print(">>> STEP 1: Sinh Synthetic Traces qua Gemini API")
    print("=" * 50)
    cmd = [sys.executable, "src/data_prep/generate_traces.py", "--start", str(start), "--output", output]
    if end is not None:
        cmd.extend(["--end", str(end)])
    if sample is not None:
        cmd.extend(["--sample", str(sample)])
    
    ret = subprocess.run(cmd)
    if ret.returncode != 0:
        print(f"[ERROR] generate_traces thất bại với mã lỗi {ret.returncode}")
        return False
    return True


def run_validate(traces_path=cfg.SYNTHETIC_TRACES_PATH):
    print("\n" + "=" * 50)
    print(">>> STEP 2: Validate Traces với Python Sandbox")
    print("=" * 50)
    cmd = [sys.executable, "src/data_prep/validate_traces.py"]
    ret = subprocess.run(cmd)
    if ret.returncode != 0:
        print(f"[ERROR] validate_traces thất bại với mã lỗi {ret.returncode}")
        return False
    return True


def run_build(traces_path=None, output_path=cfg.TRAIN_DATASET_PATH):
    print("\n" + "=" * 50)
    print(">>> STEP 3: Build Training Dataset (Alpaca format)")
    print("=" * 50)
    cmd = [sys.executable, "src/data_prep/build_dataset.py"]
    ret = subprocess.run(cmd)
    if ret.returncode != 0:
        print(f"[ERROR] build_dataset thất bại với mã lỗi {ret.returncode}")
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description="Stage 1 Data Generation Pipeline")
    parser.add_argument("--step", choices=["generate", "validate", "build", "all"], default="all")
    parser.add_argument("--all", action="store_true", help="Chạy toàn bộ pipeline")
    parser.add_argument("--sample", type=int, default=None, help="Chạy thử N câu đầu")
    parser.add_argument("--start", type=int, default=0, help="Start index")
    parser.add_argument("--end", type=int, default=None, help="End index")
    parser.add_argument("--output", default=cfg.SYNTHETIC_TRACES_PATH)
    args = parser.parse_args()

    step = "all" if args.all else args.step

    if step in ("generate", "all"):
        if not run_generate(sample=args.sample, start=args.start, end=args.end, output=args.output):
            sys.exit(1)

    if step in ("validate", "all"):
        if not run_validate(traces_path=args.output):
            sys.exit(1)

    if step in ("build", "all"):
        if not run_build(output_path=cfg.TRAIN_DATASET_PATH):
            sys.exit(1)

    print("\n[SUCCESS] Stage 1 pipeline hoàn tất!")


if __name__ == "__main__":
    main()
