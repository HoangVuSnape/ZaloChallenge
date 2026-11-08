# -*- coding: utf-8 -*-
"""Standalone Quality Auditor CLI for checking data before and after cleaning.

Usage:
    python scripts/audit_cleaning_quality.py --sme biz_110
    python scripts/audit_cleaning_quality.py --all
"""

import argparse
import sys
import time
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from zalochallenge.ingestion import WorkbookCensus
from zalochallenge.testing.invariants import DataQualityAuditor
from zalochallenge.core.registry import SMERegistry


def audit_sme(sme_id: str, train_dir: Path) -> dict:
    sme_dir = train_dir / sme_id
    if not sme_dir.exists():
        print(f"❌ Không tìm thấy thư mục: {sme_dir}")
        return {"sme": sme_id, "status": "NOT_FOUND"}

    start = time.perf_counter()
    tables = WorkbookCensus.ingest_sme(sme_dir)
    elapsed = time.perf_counter() - start

    all_table_passed = True
    total_orig = 0
    total_clean = 0
    total_pruned = 0
    total_leaked = 0

    table_results = []
    for t_name, table in tables.items():
        res = DataQualityAuditor.audit_table(table)
        total_orig += table.stats.original_rows
        total_clean += table.stats.cleaned_rows
        total_pruned += table.stats.summary_rows_pruned
        leaked = res["checks"]["zero_leakage"]["leaked_rows"]
        total_leaked += leaked

        if not res["all_passed"]:
            all_table_passed = False

        table_results.append({
            "name": t_name,
            "orig": table.stats.original_rows,
            "clean": table.stats.cleaned_rows,
            "pruned": table.stats.summary_rows_pruned,
            "leaked": leaked,
            "passed": res["all_passed"],
        })

    return {
        "sme": sme_id,
        "status": "PASS" if all_table_passed else "FAIL",
        "elapsed_sec": elapsed,
        "tables_count": len(tables),
        "total_orig": total_orig,
        "total_clean": total_clean,
        "total_pruned": total_pruned,
        "total_leaked": total_leaked,
        "tables": table_results,
    }


def main():
    parser = argparse.ArgumentParser(description="Standalone Data Cleaning Quality Auditor")
    parser.add_argument("--sme", type=str, help="Kiểm tra một SME cụ thể (ví dụ: biz_110)")
    parser.add_argument("--all", action="store_true", help="Quét và kiểm tra toàn bộ 30 SME")
    args = parser.parse_args()

    train_dir = project_root / "data" / "train" / "train" / "data"

    print("=" * 85)
    print("      DATA CLEANING INVARIANTS & QUALITY AUDITOR (STANDALONE CHECKER)")
    print("=" * 85)

    if args.sme:
        res = audit_sme(args.sme, train_dir)
        print(f"\nAudit SME: {res['sme']} | Kết quả: {res['status']} | Thời gian: {res['elapsed_sec']:.2f}s")
        print(f"Tổng dòng gốc: {res['total_orig']:,} | Sạch: {res['total_clean']:,} | Dòng rác loại bỏ: {res['total_pruned']:,} | Rò rỉ rác: {res['total_leaked']}")
        print("\nChi tiết từng bảng:")
        print(f"{'Tên bảng':<35} | {'Gốc':<8} | {'Sạch':<8} | {'Pruned':<7} | {'Rò rỉ':<6} | {'Status'}")
        print("-" * 80)
        for t in res["tables"]:
            status_str = "✅ PASS" if t["passed"] else "❌ FAIL"
            print(f"{t['name']:<35} | {t['orig']:<8} | {t['clean']:<8} | {t['pruned']:<7} | {t['leaked']:<6} | {status_str}")

    elif args.all:
        sme_dirs = sorted([d.name for d in train_dir.iterdir() if d.is_dir() and d.name.startswith("biz_")])
        print(f"Bắt đầu quét kiểm định độc lập {len(sme_dirs)} doanh nghiệp tập train...\n")
        print(f"{'SME':<9} | {'Bảng':<5} | {'Dòng gốc':<10} | {'Dòng sạch':<10} | {'Pruned':<7} | {'Rò rỉ':<6} | {'Thời gian':<8} | {'Status'}")
        print("-" * 85)

        total_pass = 0
        total_fail = 0
        total_pruned_all = 0

        for sme in sme_dirs:
            res = audit_sme(sme, train_dir)
            status_str = "✅ PASS" if res["status"] == "PASS" else "❌ FAIL"
            if res["status"] == "PASS":
                total_pass += 1
            else:
                total_fail += 1
            total_pruned_all += res["total_pruned"]

            print(f"{res['sme']:<9} | {res['tables_count']:<5} | {res['total_orig']:<10} | {res['total_clean']:<10} | {res['total_pruned']:<7} | {res['total_leaked']:<6} | {res['elapsed_sec']:<7.2f}s | {status_str}")

        print("-" * 85)
        print(f"TỔNG KẾT: {total_pass}/{len(sme_dirs)} SME ĐẠT CHUẨN (PASS) | Tổng dòng rác loại bỏ: {total_pruned_all:,}")
        print("=" * 85)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
