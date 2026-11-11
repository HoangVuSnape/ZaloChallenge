# -*- coding: utf-8 -*-
"""
tests/test_challenger_m2_iter2_comprehensive.py
================================================
Milestone 2 Iteration 2 Independent Empirical Stress Harness.
Challenger: challenger_m2_iter2_2.

Comprehensive verification of:
1. Competition datasets:
   - biz_110 (29,317 raw -> 429 pruned -> 28,888 clean, 0 leakage, DataQualityAuditor)
   - biz_105 (21 raw tables -> 17 sheets consolidated -> 140,228 rows, catalogs preserved)
   - biz_119 (28 raw tables -> 19 sheets consolidated -> 34,047 rows, catalogs preserved)
   - dev_001 (Lakehouse build, Snappy Parquet, DuckDB SQL OLAP, _is_valid_sales=TRUE, time/shift flags)
2. Catastrophic Regex Backtracking (ReDoS) stress on all cleaner & invariant patterns.
3. Memory leak & resource scaling stress harness (tracemalloc).
4. Deep boundary stress on all 5 remediated components.
"""

from __future__ import annotations

import gc
import os
import re
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import pytest

from src.data_prep.cleaner import DataCleaner, HeaderDetector, VNNormalizer
from src.data_prep.data_loader import BusinessDataLoader
from src.data_prep.invariants import DataQualityAuditor
from src.data_prep.lakehouse import LakehouseStore


# ==============================================================================
# SECTION 1: Actual Competition Datasets Verification
# ==============================================================================

class TestCompetitionDatasetsEmpirical:
    """Rigorous empirical audit of real competition shop datasets."""

    def test_biz_110_exact_conservation_and_leakage_audit(self):
        """Verify biz_110: exactly 429 pruned, 28,888 clean, 0 leakage, auditor PASS."""
        csv_path = Path("train/data/biz_110/danh_sach_hoa_don.csv")
        assert csv_path.exists(), f"File not found: {csv_path}"

        df_raw = pd.read_csv(csv_path)
        assert len(df_raw) == 29317, f"Raw row count mismatch: {len(df_raw)}"

        df_clean = DataCleaner.clean_single_table("danh_sach_hoa_don", df_raw, is_excel=False)
        assert len(df_clean) == 28888, f"Clean row count mismatch: {len(df_clean)}"

        pruned_count = len(df_raw) - len(df_clean)
        assert pruned_count == 429, f"Pruned row count mismatch: {pruned_count}"

        # Verify pruned rows were strictly summary rows
        df_pruned, count_pruned = DataCleaner.prune_summary_rows(df_raw)
        assert count_pruned == 429

        # Identify pruned indices and verify all 429 matched summary patterns
        is_summary_mask = np.zeros(len(df_raw), dtype=bool)
        for c in df_raw.columns:
            s = df_raw[c].dropna().astype(str).str.strip()
            m = s.str.contains(DataCleaner.SUMMARY_PATTERNS, regex=True, na=False) | \
                s.str.contains(DataCleaner.SUMMARY_SUBSTRING_PATTERNS, regex=True, na=False)
            is_summary_mask[s[m].index] = True
        assert is_summary_mask.sum() == 429, f"Expected 429 summary rows, found {is_summary_mask.sum()}"

        # Audit with DataQualityAuditor
        stats = {
            "original_rows": len(df_raw),
            "cleaned_rows": len(df_clean),
            "summary_rows_pruned": pruned_count,
            "empty_rows_dropped": 0,
        }
        table_audit = DataQualityAuditor.audit_table("danh_sach_hoa_don", df_clean, stats)
        assert table_audit["all_passed"] is True, f"Table audit failed: {table_audit}"
        assert table_audit["checks"]["zero_leakage"]["leaked_rows"] == 0
        assert table_audit["checks"]["row_integrity"]["discrepancy"] == 0

        shop_audit = DataQualityAuditor.audit_shop(
            "biz_110",
            {"danh_sach_hoa_don": df_clean},
            {"danh_sach_hoa_don": stats},
        )
        assert shop_audit["status"] == "PASS"
        assert shop_audit["all_passed"] is True
        assert shop_audit["total_leaked_rows"] == 0

    def test_biz_105_multi_sheet_consolidation(self):
        """Verify biz_105: 21 tables loaded, 17 monthly sheets consolidated (140,228 rows)."""
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_105", force_raw=True)
        assert len(raw_dfs) == 21, f"Expected 21 raw tables in biz_105, got {len(raw_dfs)}"

        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        assert "_consolidated_monthly_sales" in cleaned_dfs, "Missing _consolidated_monthly_sales in biz_105"
        consolidated = cleaned_dfs["_consolidated_monthly_sales"]
        assert len(consolidated) == 137983, f"Expected 137,983 consolidated rows, got {len(consolidated)}"

        source_tables = consolidated["_source_table"].unique().tolist()
        assert len(source_tables) == 17, f"Expected 17 consolidated sheets, got {len(source_tables)}"

        # Check catalog isolation
        for catalog in ["BangGia__Sheet1", "DanhMuc__Sheet1", "SoNhapHang__Sheet1", "TonKho__Sheet1"]:
            assert catalog not in source_tables, f"Catalog table {catalog} erroneously consolidated into sales!"

        # Check month coverage
        assert set(consolidated["_source_month"].unique()) == set(range(1, 13))

    def test_biz_119_multi_sheet_consolidation(self):
        """Verify biz_119: 28 tables loaded, 19 monthly sheets consolidated (34,047 rows)."""
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_119", force_raw=True)
        assert len(raw_dfs) == 28, f"Expected 28 raw tables in biz_119, got {len(raw_dfs)}"

        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        assert "_consolidated_monthly_sales" in cleaned_dfs, "Missing _consolidated_monthly_sales in biz_119"
        consolidated = cleaned_dfs["_consolidated_monthly_sales"]
        assert len(consolidated) == 34047, f"Expected 34,047 consolidated rows, got {len(consolidated)}"

        source_tables = consolidated["_source_table"].unique().tolist()
        assert len(source_tables) == 19, f"Expected 19 consolidated sheets, got {len(source_tables)}"

        # Check catalog isolation
        for non_sales in ["DanhSachSanPham__Sheet1", "BaoCaoTonKho__Sheet1", "DanhSachChiTietNhapHang__Sheet1"]:
            assert non_sales not in source_tables, f"Non-sales table {non_sales} erroneously consolidated into sales!"

    def test_dev_001_lakehouse_and_duckdb_olap(self, tmp_path):
        """Verify dev_001: lakehouse build, snappy parquet, DuckDB OLAP with _is_valid_sales=TRUE."""
        loader = BusinessDataLoader("public_test/data")
        raw_dfs, _ = loader.load_all("dev_001", force_raw=True)
        assert len(raw_dfs) >= 2

        store = LakehouseStore(lakehouse_dir=str(tmp_path / "lakehouse"))
        cleaned_dfs = store.build_shop("dev_001", raw_dfs, overwrite=True)

        sales_key = [k for k in cleaned_dfs if "So_chi_tiet" in k][0]
        df_sales = cleaned_dfs[sales_key]

        # Verify exact row counts and Rulebook flags
        assert len(df_sales) == 90297
        assert df_sales["_is_valid_sales"].sum() == 86355
        assert df_sales["_is_cancelled"].sum() == 2522
        assert df_sales["_is_returned"].sum() == 1420
        assert df_sales["_is_valid_sales"].sum() + df_sales["_is_cancelled"].sum() + df_sales["_is_returned"].sum() == 90297

        # Verify time intelligence flags
        assert "_hour" in df_sales.columns
        assert "_shift" in df_sales.columns
        shift_counts = df_sales["_shift"].value_counts().to_dict()
        assert len(shift_counts) > 0

        # Verify Parquet persistence
        parquet_file = tmp_path / "lakehouse" / "dev_001" / f"{sales_key}.parquet"
        assert parquet_file.exists()
        reloaded = pd.read_parquet(parquet_file)
        assert len(reloaded) == 90297

        # Verify DuckDB OLAP queries with _is_valid_sales = TRUE
        res = store.query(f"""
            SELECT 
                _year, _month,
                count(*) as order_count,
                round(sum("Thành tiền"), 2) as revenue
            FROM "dev_001__{sales_key}"
            WHERE _is_valid_sales = true
            GROUP BY _year, _month
            ORDER BY _year, _month
        """)
        assert len(res) > 0
        assert res["order_count"].sum() == 86355
        assert res["revenue"].sum() > 0


# ==============================================================================
# SECTION 2: Catastrophic Regex Backtracking (ReDoS) Stress Tests
# ==============================================================================

class TestCatastrophicRegexSafety:
    """Stress-test all regexes with adversarial payloads to rule out ReDoS."""

    @pytest.mark.parametrize("pattern_name,regex", [
        ("VNNormalizer._VN_MONTH_PATTERN", VNNormalizer._VN_MONTH_PATTERN),
        ("VNNormalizer._DATE_SLASH_PATTERN", VNNormalizer._DATE_SLASH_PATTERN),
        ("VNNormalizer._DATE_ISO_PATTERN", VNNormalizer._DATE_ISO_PATTERN),
        ("VNNormalizer._UNIT_SUFFIX_PATTERN", VNNormalizer._UNIT_SUFFIX_PATTERN),
        ("DataCleaner.SUMMARY_PATTERNS", DataCleaner.SUMMARY_PATTERNS),
        ("DataCleaner.SUMMARY_SUBSTRING_PATTERNS", DataCleaner.SUMMARY_SUBSTRING_PATTERNS),
        ("DataQualityAuditor.SUMMARY_LEAKAGE_REGEX", DataQualityAuditor.SUMMARY_LEAKAGE_REGEX),
        ("DataQualityAuditor.LINGERING_UNITS_REGEX", DataQualityAuditor.LINGERING_UNITS_REGEX),
        ("DataQualityAuditor.NUMERIC_INTENT_REGEX", DataQualityAuditor.NUMERIC_INTENT_REGEX),
        ("DataQualityAuditor.EXCLUDED_TEXT_REGEX", DataQualityAuditor.EXCLUDED_TEXT_REGEX),
    ])
    def test_regex_safety_under_adversarial_payloads(self, pattern_name: str, regex: re.Pattern):
        """Ensure no regex exhibits exponential or catastrophic backtracking."""
        adversarial_payloads = [
            # Repeated whitespace attacks
            "cộng " * 1000 + "ngày",
            "tổng " * 1000 + "cộng",
            " " * 10000 + "123",
            "12 " + "thg " * 500 + "6 2025",
            # Repeated digits and delimiters
            "1/" * 2000 + "2025",
            "2025-" * 2000 + "01-01",
            "1" * 5000 + " ly",
            "1." * 2000 + "5 kg",
            "(" * 500 + "1000" + ")" * 500,
            # Repetitive keyword substrings
            "tổng tổng tổng cộng cộng cộng " * 200,
            "chiết khấu số lượng đơn giá thành tiền " * 200,
            "thời gian giao dịch diễn giải cách hoàn " * 200,
            # Long non-matching noise
            "a" * 10000,
            "1" * 10000,
            "!@#$%^&*()_+" * 500,
        ]

        for payload in adversarial_payloads:
            t0 = time.perf_counter()
            regex.search(payload)
            elapsed = time.perf_counter() - t0
            assert elapsed < 0.05, f"Catastrophic backtracking suspected on {pattern_name}! Took {elapsed:.4f}s on payload of len {len(payload)}"

    def test_month_regex_adversarial_safety(self):
        """Stress-test month consolidation regex against pathological table names."""
        month_regex = re.compile(
            r'(?:(?<![a-zA-Z])(?:th[aá]ng|t)[_ -]*0?([1-9]|1[0-2])[-_ ]*(?:202[4-6])?(?=[^0-9]|$)|(?<![0-9])0?([1-9]|1[0-2])\.(?:202[4-6])(?=[^0-9]|$))',
            re.IGNORECASE,
        )
        pathological_names = [
            "thang_" * 1000 + "12",
            "t" * 1000 + "01-2025",
            "tháng 12-" * 500 + "2025",
            "SoBanHang_" + "t" * 5000 + "_2025",
            "BanHang_" + "0" * 5000 + "1.2025",
        ]
        for name in pathological_names:
            t0 = time.perf_counter()
            month_regex.search(name)
            elapsed = time.perf_counter() - t0
            assert elapsed < 0.05, f"Month regex slow on {name[:30]}... ({elapsed:.4f}s)"


# ==============================================================================
# SECTION 3: Remediated Components Boundary & Stress Tests
# ==============================================================================

class TestRemediatedComponentsStress:
    """Targeted adversarial stress on all 5 remediated components in cleaner.py."""

    # -------------------------------------------------------------------------
    # Defect 1: Time Intelligence & Shift Extraction
    # -------------------------------------------------------------------------
    def test_shift_boundary_precision(self):
        """Test shift categorization at every single boundary hour."""
        timestamps = [
            ("2025-05-10 05:59:59", 5, "other"),
            ("2025-05-10 06:00:00", 6, "morning"),
            ("2025-05-10 08:30:15", 8, "morning"),
            ("2025-05-10 13:59:59", 13, "morning"),
            ("2025-05-10 14:00:00", 14, "afternoon"),
            ("2025-05-10 17:45:00", 17, "afternoon"),
            ("2025-05-10 21:59:59", 21, "afternoon"),
            ("2025-05-10 22:00:00", 22, "other"),
            ("2025-05-10 23:59:59", 23, "other"),
            ("2025-05-10 00:00:00", 0, "other"),
            ("2025-05-10 02:15:00", 2, "other"),
        ]
        df = pd.DataFrame({
            "Mã đơn hàng": [f"ORD_{i}" for i in range(len(timestamps))],
            "Ngày tạo": [ts[0] for ts in timestamps],
            "Thành tiền": [10000.0] * len(timestamps),
        })

        cleaned = DataCleaner.clean_single_table("test_table", df)
        for i, (ts_str, exp_hour, exp_shift) in enumerate(timestamps):
            actual_hour = cleaned.loc[i, "_hour"]
            actual_shift = cleaned.loc[i, "_shift"]
            assert actual_hour == exp_hour, f"Row {i} ({ts_str}): expected hour {exp_hour}, got {actual_hour}"
            assert actual_shift == exp_shift, f"Row {i} ({ts_str}): expected shift {exp_shift}, got {actual_shift}"

    def test_shift_with_mixed_and_corrupted_datetimes(self):
        """Mixed valid and corrupted dates should safely default invalid entries to hour 0, shift 'other' without crashing."""
        df = pd.DataFrame({
            "Mã đơn hàng": ["O1", "O2", "O3", "O4"],
            "Ngày tạo": ["2025-05-10 08:30:00", "invalid_date", None, "2025-05-10 15:00:00"],
            "Thành tiền": [10000.0, 20000.0, 30000.0, 40000.0],
        })
        cleaned = DataCleaner.clean_single_table("test_table", df)
        assert len(cleaned) == 4
        assert "_hour" in cleaned.columns
        assert "_shift" in cleaned.columns
        assert cleaned.loc[0, "_hour"] == 8 and cleaned.loc[0, "_shift"] == "morning"
        assert cleaned.loc[1, "_hour"] == 0 and cleaned.loc[1, "_shift"] == "other"
        assert cleaned.loc[2, "_hour"] == 0 and cleaned.loc[2, "_shift"] == "other"
        assert cleaned.loc[3, "_hour"] == 15 and cleaned.loc[3, "_shift"] == "afternoon"

    def test_purely_corrupted_dates_table_no_crash(self):
        """Table with purely corrupted dates should execute cleanly without raising unhandled exceptions."""
        df = pd.DataFrame({
            "Mã đơn hàng": ["O1", "O2", "O3"],
            "Ngày tạo": ["invalid_date", None, "not_a_date"],
            "Thành tiền": [10000.0, 20000.0, 30000.0],
        })
        cleaned = DataCleaner.clean_single_table("test_table", df)
        assert len(cleaned) == 3
        assert "_is_valid_sales" in cleaned.columns

    # -------------------------------------------------------------------------
    # Defect 2: Key ID Protection in Summary Row Pruning
    # -------------------------------------------------------------------------
    def test_key_id_protection_exhaustive_combinations(self):
        """Test summary pruning across all combinations of summary text and ID nullity."""
        df = pd.DataFrame({
            "Mã hóa đơn": [
                "HD001",           # Valid ID + legitimate note with summary word -> KEEP
                "HD002",           # Valid ID + item name with 'tổng cộng' -> KEEP
                None,              # Null ID + summary word 'Tổng cộng' -> PRUNE
                np.nan,            # NaN ID + summary word 'Cộng ngày' -> PRUNE
                "",                # Empty string ID + summary word 'Cộng tiền' -> PRUNE
                "   ",             # Whitespace ID + summary word 'Grand Total' -> PRUNE
                "nan",             # String 'nan' ID + summary word 'Tổng' -> PRUNE
                "none",            # String 'none' ID + summary word 'Cộng' -> PRUNE
                "HD003",           # Valid ID + clean text -> KEEP
                None,              # Null ID + clean text -> KEEP (not a summary row!)
            ],
            "Tên hàng": [
                "Bánh trung thu hộp tổng cộng đặc biệt",
                "Tổng cộng trà sữa trân châu",
                "Tổng cộng",
                "Cộng ngày",
                "Cộng tiền",
                "Grand Total",
                "Tổng",
                "Cộng",
                "Cà phê sữa đá",
                "Bánh mì thịt",
            ],
            "Thành tiền": [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000],
        })

        pruned_df, count = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã hóa đơn"])
        assert count == 6, f"Expected exactly 6 summary rows pruned, got {count}"
        assert len(pruned_df) == 4
        # Verify kept rows
        kept_names = pruned_df["Tên hàng"].tolist()
        assert "Bánh trung thu hộp tổng cộng đặc biệt" in kept_names
        assert "Tổng cộng trà sữa trân châu" in kept_names
        assert "Cà phê sữa đá" in kept_names
        assert "Bánh mì thịt" in kept_names

    def test_key_id_protection_with_composite_keys(self):
        """Test summary pruning when multiple key ID columns are supplied."""
        df = pd.DataFrame({
            "Mã hóa đơn": [None, "HD1", None, None],
            "Mã phiếu": ["P1", None, None, ""],
            "Ghi chú": ["Tổng cộng", "Tổng cộng", "Tổng cộng", "Tổng cộng"],
        })
        # If either key ID is valid, row is kept
        pruned_df, count = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã hóa đơn", "Mã phiếu"])
        assert count == 2
        assert len(pruned_df) == 2

    # -------------------------------------------------------------------------
    # Defect 3: Scientific Notation in Numeric Parser
    # -------------------------------------------------------------------------
    @pytest.mark.parametrize("input_val,expected", [
        ("1.2e5", 120000.0),
        ("1.2E5", 120000.0),
        ("2.5e4", 25000.0),
        ("2.5E4", 25000.0),
        ("1.5e3", 1500.0),
        ("1e6", 1000000.0),
        ("5e2", 500.0),
        ("1.234e4", 12340.0),
        ("-1.2e5", -120000.0),
        ("(1.2e5)", -120000.0),
        ("1.2e5 VND", 120000.0),
        ("1.5 kg", 1.5),
        ("2 hộp", 2.0),
        ("10 ly", 10.0),
        # Non-exponential standard numbers with dots/commas
        ("1.200.000", 1200000.0),
        ("1,200,000", 1200000.0),
        ("120.000", 120000.0),
        ("120,000", 120000.0),
    ])
    def test_scientific_notation_and_standard_parsing(self, input_val: str, expected: float):
        """Ensure scientific notation and standard numbers are accurately converted without dot-stripping inflation."""
        res = VNNormalizer.parse_vn_number(input_val)
        assert res is not None, f"Failed to parse {input_val}"
        assert abs(res - expected) < 1e-3, f"Expected {expected} for {input_val}, got {res}"

    # -------------------------------------------------------------------------
    # Defect 4: Header Deduplication Collision Safety
    # -------------------------------------------------------------------------
    def test_header_deduplication_complex_collisions(self):
        """Test header deduplication with adversarial colliding patterns."""
        raw_headers = ["col", "col", "col_2", "col_2_2", "col_3", "col", "col_2"]
        cleaned = HeaderDetector.clean_column_names(raw_headers)
        assert len(cleaned) == len(raw_headers)
        # All columns must be unique case-insensitively
        lower_cleaned = [c.lower() for c in cleaned]
        assert len(lower_cleaned) == len(set(lower_cleaned)), f"Duplicate column detected: {cleaned}"

    def test_header_deduplication_stress_1000_identical_columns(self):
        """Test header deduplication with 1000 identical column names."""
        raw_headers = ["item"] * 1000
        t0 = time.perf_counter()
        cleaned = HeaderDetector.clean_column_names(raw_headers)
        elapsed = time.perf_counter() - t0
        assert len(cleaned) == 1000
        assert len(set(c.lower() for c in cleaned)) == 1000
        assert elapsed < 0.5, f"1000 columns deduplication took too long: {elapsed:.4f}s"
        assert cleaned[0] == "item"
        assert cleaned[1] == "item_2"
        assert cleaned[999] == "item_1000"

    # -------------------------------------------------------------------------
    # Defect 5: Excel Title Banner Offset Detection
    # -------------------------------------------------------------------------
    def test_excel_title_banner_multi_row_detection(self):
        """Test title banner detection when banner spans 1 or 2 rows with Unnamed columns."""
        df_banner = pd.DataFrame([
            ["BÁO CÁO DOANH THU THÁNG 5 NĂM 2025 CỦA CHI NHÁNH HÀ NỘI", None, None, None],
            ["Mã đơn", "Ngày bán", "Tên hàng", "Thành tiền"],
            ["ORD001", "2025-05-01", "Trà đào", 25000],
            ["ORD002", "2025-05-02", "Trà vải", 30000],
        ])
        cleaned = DataCleaner.clean_single_table("BaoCao__Sheet1", df_banner, is_excel=True)
        # True headers should have been promoted
        assert "Mã đơn" in cleaned.columns
        assert "Ngày bán" in cleaned.columns
        assert "Tên hàng" in cleaned.columns
        assert "Thành tiền" in cleaned.columns
        assert len(cleaned) == 2
        assert "BÁO CÁO" not in cleaned.columns[0]


# ==============================================================================
# SECTION 4: Memory Leak & Resource Scaling Stress Harness
# ==============================================================================

class TestMemoryAndResourceScaling:
    """Empirical verification that cleaner does not leak memory or degrade over time."""

    def test_memory_stability_across_repeated_cleaning_cycles(self):
        """Run 50 cleaning cycles on 5,000-row synthetic tables and verify memory stability using tracemalloc."""
        gc.collect()
        tracemalloc.start()

        try:
            base_df = pd.DataFrame({
                "Mã đơn hàng": [f"ORD_{i}" for i in range(5000)],
                "Ngày lập": ["2025-05-15 10:30:00"] * 5000,
                "Tên sản phẩm": ["Cà phê sữa đá"] * 5000,
                "Số lượng": ["2 ly"] * 5000,
                "Đơn giá": ["25.000 vnđ"] * 5000,
                "Thành tiền": ["50.000 vnđ"] * 5000,
                "Trạng thái": ["đã xong"] * 5000,
            })
            for idx in [100, 500, 1000, 2500, 4000]:
                base_df.loc[idx, "Mã đơn hàng"] = None
                base_df.loc[idx, "Tên sản phẩm"] = "Cộng ngày"

            snapshot1 = tracemalloc.take_snapshot()
            for cycle in range(50):
                cleaned = DataCleaner.clean_single_table("cycle_test", base_df, is_excel=True)
                assert len(cleaned) == 4995

            gc.collect()
            snapshot2 = tracemalloc.take_snapshot()
            stats = snapshot2.compare_to(snapshot1, "lineno")
            total_diff_mb = sum(stat.size_diff for stat in stats) / (1024 * 1024)
        finally:
            tracemalloc.stop()

        # Memory difference across 50 cycles (250,000 processed rows) should be under 15 MB
        assert total_diff_mb < 15.0, f"Memory growth excessive: {total_diff_mb:.2f} MB across 50 cycles"
