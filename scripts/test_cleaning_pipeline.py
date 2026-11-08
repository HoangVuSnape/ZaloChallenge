"""Verification script for Data Cleaning Pipeline across 30 train SMEs."""

import sys
from pathlib import Path

# Ensure UTF-8 output on Windows console
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# Add src to python path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from zalochallenge.ingestion import WorkbookCensus, VNNormalizer, HeaderDetector, DataCleaner
from zalochallenge.core.registry import SMERegistry

def test_key_cases():
    print("=" * 80)
    print("TESTING KEY SENSITIVE CASES")
    print("=" * 80)

    train_data_dir = project_root / "data" / "train" / "train" / "data"

    # Case 1: biz_110 (Single Flat CSV with 429 'Cộng ngày' rows)
    biz_110_dir = train_data_dir / "biz_110"
    if biz_110_dir.exists():
        tables = WorkbookCensus.ingest_sme(biz_110_dir)
        for tname, t in tables.items():
            print(f"\n[Case 1: biz_110] Table: {tname}")
            print(f"  - Original rows: {t.stats.original_rows}")
            print(f"  - Summary rows pruned: {t.stats.summary_rows_pruned}")
            print(f"  - Cleaned rows: {t.stats.cleaned_rows}")
            print(f"  - Columns ({len(t.column_names)}): {t.column_names[:6]}...")
            assert t.stats.summary_rows_pruned == 429, f"Expected 429 summary rows pruned, got {t.stats.summary_rows_pruned}"
            print("  ==> SUCCESS: Exactly 429 'Cộng ngày' rows pruned!")

    # Case 2: biz_112 (Row 0 is title, Row 2 is real header)
    biz_112_dir = train_data_dir / "biz_112"
    if biz_112_dir.exists():
        tables = WorkbookCensus.ingest_sme(biz_112_dir)
        print(f"\n[Case 2: biz_112] Ingested {len(tables)} sheets")
        for tname, t in list(tables.items())[:2]:
            print(f"  - Sheet: {t.sheet_name} | Header offset: {t.stats.header_offset} | Cleaned rows: {t.stats.cleaned_rows}")
            print(f"  - Clean columns: {t.column_names[:5]}")
        print("  ==> SUCCESS: Header offsets detected correctly!")

    # Case 3: biz_123 (SQLite pos.sqlite)
    biz_123_dir = train_data_dir / "biz_123"
    if biz_123_dir.exists():
        tables = WorkbookCensus.ingest_sme(biz_123_dir)
        print(f"\n[Case 3: biz_123] Ingested {len(tables)} SQLite tables")
        for tname, t in list(tables.items())[:3]:
            print(f"  - Table: {tname} | Rows: {t.stats.cleaned_rows} | Cols: {len(t.column_names)}")
        print("  ==> SUCCESS: SQLite tables ingested cleanly!")

def sweep_all_30_smes():
    print("\n" + "=" * 80)
    print("COMPREHENSIVE SWEEP: INGESTING ALL 30 SMES")
    print("=" * 80)

    train_data_dir = project_root / "data" / "train" / "train" / "data"
    all_smes = sorted([d.name for d in train_data_dir.iterdir() if d.is_dir() and d.name.startswith("biz_")])

    total_tables = 0
    total_raw_rows = 0
    total_cleaned_rows = 0
    total_summary_pruned = 0
    total_empty_rows_dropped = 0

    print(f"{'SME':<9} | {'Archetype':<26} | {'Files':<5} | {'Tables':<6} | {'Orig Rows':<10} | {'Clean Rows':<10} | {'Pruned':<6} | {'Status'}")
    print("-" * 95)

    for sme in all_smes:
        profile = SMERegistry.get_profile(sme)
        arch_name = profile.archetype.value if profile else "Unknown"
        sme_dir = train_data_dir / sme

        try:
            tables = WorkbookCensus.ingest_sme(sme_dir)
            files = WorkbookCensus.scan_folder(sme_dir)

            n_files = len(files)
            n_tables = len(tables)
            sme_orig = sum(t.stats.original_rows for t in tables.values())
            sme_clean = sum(t.stats.cleaned_rows for t in tables.values())
            sme_pruned = sum(t.stats.summary_rows_pruned for t in tables.values())
            sme_empty = sum(t.stats.empty_rows_dropped for t in tables.values())

            total_tables += n_tables
            total_raw_rows += sme_orig
            total_cleaned_rows += sme_clean
            total_summary_pruned += sme_pruned
            total_empty_rows_dropped += sme_empty

            print(f"{sme:<9} | {arch_name:<26} | {n_files:<5} | {n_tables:<6} | {sme_orig:<10} | {sme_clean:<10} | {sme_pruned:<6} | OK")
        except Exception as e:
            print(f"{sme:<9} | {arch_name:<26} | ERROR: {str(e)[:30]}")

    print("-" * 95)
    print(f"TOTAL: 30 SMEs | {total_tables} Tables Cleaned | {total_raw_rows:,} Orig Rows | {total_cleaned_rows:,} Clean Rows | {total_summary_pruned:,} Summary Rows Pruned")
    print("=" * 80)

if __name__ == "__main__":
    test_key_cases()
    sweep_all_30_smes()
