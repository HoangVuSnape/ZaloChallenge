# -*- coding: utf-8 -*-
"""
build_lakehouse.py
==================
Batch script để clean và chuyển đổi toàn bộ data (train & public test)
thành High-Performance Parquet / DuckDB Lakehouse.

Chạy:
    python scripts/build_lakehouse.py --test-only    # Chuyển đổi 14 test shops
    python scripts/build_lakehouse.py --train-only   # Chuyển đổi 30 train shops
    python scripts/build_lakehouse.py --all          # Chuyển đổi toàn bộ 44 shops
    python scripts/build_lakehouse.py --all --audit  # Chuyển đổi và chạy kiểm toán chất lượng
"""
import argparse
import os
import sys
import time
from pathlib import Path

# Đảm bảo UTF-8 cho Windows console
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
os.chdir(ROOT_DIR)

from src.data_prep.data_loader import BusinessDataLoader
from src.data_prep.lakehouse import LakehouseStore
from src.utils.config import cfg


def build_lakehouse_for_dir(data_dir: str, prefix_name: str, store: LakehouseStore, filter_shops: list = None):
    p = Path(data_dir)
    if not p.exists():
        print(f"[WARN] Thư mục không tồn tại: {data_dir}")
        return

    loader = BusinessDataLoader(data_dir)
    all_shops = sorted([d.name for d in p.iterdir() if d.is_dir()])
    if filter_shops:
        shop_ids = [s for s in all_shops if s in filter_shops]
    else:
        shop_ids = all_shops

    if not shop_ids:
        return

    print(f"\n{'='*55}")
    print(f"Xử lý {len(shop_ids)} shops từ {data_dir} ({prefix_name})")
    print(f"{'='*55}")

    total_tables = 0
    total_rows = 0
    t0 = time.time()

    for i, bid in enumerate(shop_ids, 1):
        t_shop = time.time()
        print(f"[{i}/{len(shop_ids)}] Đang load & clean: {bid}...", end="", flush=True)
        try:
            raw_dfs, _ = loader.load_all(bid, force_raw=True)
            cleaned_dfs = store.build_shop(bid, raw_dfs, overwrite=True)
            shop_rows = sum(len(df) for df in cleaned_dfs.values())
            total_tables += len(cleaned_dfs)
            total_rows += shop_rows
            print(f" XONG ({len(cleaned_dfs)} bảng, {shop_rows:,} dòng) trong {time.time() - t_shop:.2f}s")
        except Exception as e:
            print(f" LỖI: {e}")

    print(f"\n--> Hoàn tất {prefix_name}: {total_tables} bảng, {total_rows:,} dòng trong {time.time() - t0:.2f}s")


def main():
    parser = argparse.ArgumentParser(description="Build DataMate Lakehouse")
    parser.add_argument("--test-only", action="store_true", help="Chỉ convert 14 shop public test")
    parser.add_argument("--train-only", action="store_true", help="Chỉ convert 30 shop train")
    parser.add_argument("--all", action="store_true", help="Convert toàn bộ cả train và test")
    parser.add_argument("--audit", action="store_true", help="Chạy kiểm toán chất lượng sau khi build")
    parser.add_argument("--shops", nargs="+", help="Chỉ định danh sách shop_id cụ thể (e.g. dev_008 dev_010)")
    args = parser.parse_args()

    store = LakehouseStore()

    if args.shops:
        build_lakehouse_for_dir(cfg.PUBLIC_TEST_ROOT, "PUBLIC TEST", store, filter_shops=args.shops)
        build_lakehouse_for_dir(cfg.TRAIN_DATA_ROOT, "TRAIN", store, filter_shops=args.shops)
    elif args.test_only:
        build_lakehouse_for_dir(cfg.PUBLIC_TEST_ROOT, "PUBLIC TEST", store)
    elif args.train_only:
        build_lakehouse_for_dir(cfg.TRAIN_DATA_ROOT, "TRAIN", store)
    else:
        # Default or --all: convert public test first, then train
        build_lakehouse_for_dir(cfg.PUBLIC_TEST_ROOT, "PUBLIC TEST", store)
        if args.all:
            build_lakehouse_for_dir(cfg.TRAIN_DATA_ROOT, "TRAIN", store)

    print("\n[SUCCESS] Lakehouse đã sẵn sàng tại data/lakehouse/ !")

    if args.audit:
        from scripts.audit_lakehouse import run_full_audit
        if args.shops:
            run_full_audit(args.shops, "SPECIFIED SHOPS")
        elif args.test_only:
            test_shops = [f"dev_{i:03d}" for i in range(1, 15)]
            run_full_audit(test_shops, "PUBLIC TEST")
        elif args.train_only:
            train_shops = [f"biz_{i:03d}" for i in range(101, 131)]
            run_full_audit(train_shops, "TRAIN")
        else:
            test_shops = [f"dev_{i:03d}" for i in range(1, 15)]
            train_shops = [f"biz_{i:03d}" for i in range(101, 131)]
            run_full_audit(test_shops, "PUBLIC TEST")
            run_full_audit(train_shops, "TRAIN")


if __name__ == "__main__":
    main()
