# -*- coding: utf-8 -*-
"""Standalone Quality Auditor CLI for checking data before and after cleaning.

Usage:
    python scripts/audit_cleaning_quality.py --sme biz_107
    python scripts/audit_cleaning_quality.py --sme biz_110 --report-md log/biz_110_report.md
    python scripts/audit_cleaning_quality.py --all --data-dir data/train/train/data
"""

import argparse
from pathlib import Path
import sys
import time
from typing import Optional

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from datamate.testing.data_auditor import DataQualityAuditor
from datamate.testing.reporting import generate_dual_reports


def run_sme_audit(
    sme_id: str,
    data_dir: Path,
    report_md: Optional[Path] = None,
    report_json: Optional[Path] = None,
) -> bool:
    """Audit a single SME and print detailed results."""
    sme_dir = data_dir / sme_id
    if not sme_dir.exists():
        print(f"❌ Error: SME folder not found: {sme_dir}")
        return False

    print(f"\nScanning SME: {sme_id} in {sme_dir}...")
    report = DataQualityAuditor.audit_sme(sme_dir)

    status_icon = "✅ PASS" if report.passed else "❌ FAIL"
    print(f"\nResult: {status_icon} | Ingestion & Audit Time: {report.elapsed_sec:.2f}s")
    print(
        f"Raw Rows: {report.total_raw_rows:,} | "
        f"Clean Rows: {report.total_clean_rows:,} | "
        f"Pruned Rows: {report.total_pruned_rows:,} | "
        f"Unexpected NaNs: {report.total_unexpected_nans} | "
        f"False Positive Drops: {report.total_false_positive_drops}"
    )

    print("\n" + "=" * 95)
    print(f"{'Table Name':<35} | {'Raw':<8} | {'Clean':<8} | {'Pruned':<7} | {'NaNs':<5} | {'FPs':<5} | {'Status'}")
    print("-" * 95)
    for t_name, t_rep in report.tables.items():
        t_status = "✅ PASS" if t_rep.passed else "❌ FAIL"
        print(
            f"{t_name:<35} | "
            f"{t_rep.original_rows:<8} | "
            f"{t_rep.cleaned_rows:<8} | "
            f"{t_rep.summary_rows_pruned:<7} | "
            f"{t_rep.unexpected_nan_count:<5} | "
            f"{t_rep.false_positive_drop_count:<5} | "
            f"{t_status}"
        )

    if not report.passed:
        print("\n⚠️ Violations Log:")
        for t_name, t_rep in report.tables.items():
            if not t_rep.passed:
                for v in t_rep.violations:
                    print(f"  - [{t_name}] {v}")

    # Export reports
    md_dest = report_md or (project_root / "log" / "sme_quality_reports" / f"data_quality_report_{sme_id}.md")
    json_dest = report_json or (project_root / "log" / "sme_quality_reports" / f"data_quality_report_{sme_id}.json")
    generate_dual_reports(report, md_dest, json_dest)
    print(f"\nReports generated:\n  - Markdown: {md_dest}\n  - JSON:     {json_dest}")
    print("=" * 95)

    return report.passed


def run_all_audit(
    data_dir: Path,
    report_md: Optional[Path] = None,
    report_json: Optional[Path] = None,
) -> bool:
    """Audit all SMEs across the data directory."""
    data_dir = Path(data_dir)
    if not data_dir.exists():
        print(f"❌ Error: Data directory not found: {data_dir}")
        return False

    if (data_dir / "public_test" / "data").exists():
        data_dir = data_dir / "public_test" / "data"
    elif (data_dir / "train" / "data").exists():
        data_dir = data_dir / "train" / "data"

    sme_dirs = sorted([d for d in data_dir.iterdir() if d.is_dir() and (d.name.startswith("biz_") or d.name.startswith("dev_"))])
    print(f"\nDiscovered {len(sme_dirs)} SMEs to audit in {data_dir}...")

    master_report = DataQualityAuditor.audit_all(data_dir)

    print("\n" + "=" * 105)
    print(f"{'SME ID':<9} | {'Tables':<6} | {'Raw Rows':<10} | {'Clean Rows':<10} | {'Pruned':<7} | {'NaNs':<5} | {'FPs':<5} | {'Time':<8} | {'Status'}")
    print("-" * 105)

    for sme_id, s_rep in master_report.sme_reports.items():
        s_status = "✅ PASS" if s_rep.passed else "❌ FAIL"
        print(
            f"{sme_id:<9} | "
            f"{s_rep.total_tables:<6} | "
            f"{s_rep.total_raw_rows:<10,} | "
            f"{s_rep.total_clean_rows:<10,} | "
            f"{s_rep.total_pruned_rows:<7,} | "
            f"{s_rep.total_unexpected_nans:<5} | "
            f"{s_rep.total_false_positive_drops:<5} | "
            f"{s_rep.elapsed_sec:<7.2f}s | "
            f"{s_status}"
        )

    print("-" * 105)
    summary_status = "✅ PASS" if master_report.passed else "❌ FAIL"
    print(
        f"TOTAL SUMMARY: {master_report.passed_smes}/{master_report.total_smes} SMEs PASS ({summary_status}) | "
        f"Total Tables: {master_report.total_tables} | "
        f"Raw: {master_report.total_raw_rows:,} | "
        f"Clean: {master_report.total_clean_rows:,} | "
        f"Pruned: {master_report.total_pruned_rows:,} | "
        f"Unexpected NaNs: {master_report.total_unexpected_nans} | "
        f"False Positives: {master_report.total_false_positive_drops} | "
        f"Total Time: {master_report.elapsed_sec:.2f}s"
    )

    is_public_test = any(s.startswith("dev_") for s in master_report.sme_reports.keys())
    default_md_name = "data_quality_report_public_test.md" if is_public_test else "data_quality_report.md"
    default_json_name = "data_quality_report_public_test.json" if is_public_test else "data_quality_report.json"
    sme_folder_name = "sme_quality_reports_public_test" if is_public_test else "sme_quality_reports"

    # Export reports
    quality_dir = project_root / "log" / "quality_reports"
    quality_dir.mkdir(parents=True, exist_ok=True)
    md_dest = report_md or (quality_dir / default_md_name)
    json_dest = report_json or (quality_dir / default_json_name)
    generate_dual_reports(master_report, md_dest, json_dest)
    print(f"\nDual master reports exported:\n  - Markdown: {md_dest}\n  - JSON:     {json_dest}")

    # Also export individual reports for all SMEs
    sme_dir_dest = project_root / "log" / sme_folder_name
    sme_dir_dest.mkdir(parents=True, exist_ok=True)
    for s_id, s_report in master_report.sme_reports.items():
        s_md = sme_dir_dest / f"data_quality_report_{s_id}.md"
        s_json = sme_dir_dest / f"data_quality_report_{s_id}.json"
        generate_dual_reports(s_report, s_md, s_json)
    print(f"  - Individual SME reports generated for all {len(master_report.sme_reports)} SMEs in: {sme_dir_dest}")
    print("=" * 105)

    return master_report.passed


def main():
    parser = argparse.ArgumentParser(
        description="Standalone Data Cleaning Quality & Invariant Auditor (Milestone 3 Suite)"
    )
    parser.add_argument("--sme", type=str, help="Audit a specific SME folder (e.g. biz_107, biz_110)")
    parser.add_argument("--all", action="store_true", help="Audit all 30 SMEs across dataset directory")
    parser.add_argument(
        "--data-dir",
        type=str,
        default=str(project_root / "data" / "train" / "train" / "data"),
        help="Path to root data directory containing SME folders (default: data/train/train/data)",
    )
    parser.add_argument(
        "--report-md",
        type=str,
        default=None,
        help="Custom output file path for Markdown report (default: log/data_quality_report.md)",
    )
    parser.add_argument(
        "--report-json",
        type=str,
        default=None,
        help="Custom output file path for JSON report (default: log/data_quality_report.json)",
    )
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    report_md = Path(args.report_md) if args.report_md else None
    report_json = Path(args.report_json) if args.report_json else None

    print("=" * 95)
    print("      DATA CLEANING INVARIANTS & QUALITY AUDITING SUITE (CLI RUNNER)")
    print("=" * 95)

    if args.sme:
        success = run_sme_audit(
            sme_id=args.sme,
            data_dir=data_dir,
            report_md=report_md,
            report_json=report_json,
        )
        sys.exit(0 if success else 1)
    elif args.all:
        success = run_all_audit(
            data_dir=data_dir,
            report_md=report_md,
            report_json=report_json,
        )
        sys.exit(0 if success else 1)
    else:
        parser.print_help()
        sys.exit(0)


if __name__ == "__main__":
    main()
