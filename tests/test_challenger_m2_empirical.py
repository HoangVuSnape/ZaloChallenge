# -*- coding: utf-8 -*-
"""
tests/test_challenger_m2_empirical.py
======================================
Empirical Verification & Stress Test Suite for Milestone 2 Preprocessing & Data Cleaning Modules.
Challenger 2 Independent Empirical Audit.

Verifies:
1. Mandatory biz_110 invariant & exact row count conservation (29,317 -> 429 pruned -> 28,888 clean).
2. Mandatory multi-sheet consolidation across biz_105 (17 monthly sheets) and biz_119 (19 monthly sheets).
3. Mandatory dev_001 lakehouse storage (Parquet files) and DuckDB SQL OLAP engine execution.
4. Adversarial HeaderDetector boundary tests (offsets 0-5, title penalties, blank rows, pure numbers).
5. Adversarial VNNormalizer edge cases (currencies, accounting negatives, European/Vietnamese delimiters, serial dates).
6. Adversarial Summary row pruning (case-insensitivity, unicode accents, null key IDs, non-string cells).
7. Forward-fill safety on Excel vs CSV.
8. Rulebook flags consistency (_is_valid_sales, _is_cancelled, _is_returned).
"""

from __future__ import annotations

import datetime
import os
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
# SECTION 1: Mandatory Empirical Checks on Competition Datasets
# ==============================================================================

class TestMandatoryCompetitionData:
    """Independent empirical tests on real competition datasets."""

    def test_biz_110_exact_pruning_and_auditor_gate(self):
        """
        Verify biz_110:
        - Exactly 29,317 raw rows in danh_sach_hoa_don.csv
        - Exactly 429 summary trap rows ('Cộng ngày') pruned
        - Exactly 28,888 clean rows output
        - 0 summary leakage
        - 0 row count discrepancy
        - 0 schema contract errors
        """
        csv_path = Path("train/data/biz_110/danh_sach_hoa_don.csv")
        assert csv_path.exists(), f"Missing dataset: {csv_path}"

        df_raw = pd.read_csv(csv_path)
        assert len(df_raw) == 29317, f"Raw rows mismatch: expected 29317, got {len(df_raw)}"

        df_clean = DataCleaner.clean_single_table("danh_sach_hoa_don", df_raw, is_excel=False)
        assert len(df_clean) == 28888, f"Clean rows mismatch: expected 28888, got {len(df_clean)}"

        pruned_count = len(df_raw) - len(df_clean)
        assert pruned_count == 429, f"Pruned rows mismatch: expected 429, got {pruned_count}"

        stats = {
            "original_rows": len(df_raw),
            "cleaned_rows": len(df_clean),
            "summary_rows_pruned": pruned_count,
            "empty_rows_dropped": 0,
        }

        # Table-level audit
        table_audit = DataQualityAuditor.audit_table("danh_sach_hoa_don", df_clean, stats)
        assert table_audit["all_passed"] is True
        assert table_audit["checks"]["row_integrity"]["passed"] is True
        assert table_audit["checks"]["row_integrity"]["discrepancy"] == 0
        assert table_audit["checks"]["schema_contract"]["passed"] is True
        assert len(table_audit["checks"]["schema_contract"]["issues"]) == 0
        assert table_audit["checks"]["zero_leakage"]["passed"] is True
        assert table_audit["checks"]["zero_leakage"]["leaked_rows"] == 0

        # Shop-level audit
        shop_audit = DataQualityAuditor.audit_shop(
            "biz_110",
            {"danh_sach_hoa_don": df_clean},
            {"danh_sach_hoa_don": stats},
        )
        assert shop_audit["status"] == "PASS"
        assert shop_audit["all_passed"] is True
        assert shop_audit["total_original_rows"] == 29317
        assert shop_audit["total_cleaned_rows"] == 28888
        assert shop_audit["total_pruned_rows"] == 429
        assert shop_audit["total_leaked_rows"] == 0

    def test_biz_105_multi_sheet_consolidation_17_months(self):
        """
        Verify biz_105 multi-sheet consolidation:
        - 17 monthly sheets across SoBanHang_1 and SoBanHang_2026
        - Auto-unions into '_consolidated_monthly_sales'
        - Preserves catalog tables (BangGia, DanhMuc, SoNhapHang, TonKho)
        """
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_105", force_raw=True)
        assert len(raw_dfs) == 21, f"Expected 21 raw tables in biz_105, got {len(raw_dfs)}"

        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        assert "_consolidated_monthly_sales" in cleaned_dfs, "Missing consolidated table in biz_105"
        consolidated = cleaned_dfs["_consolidated_monthly_sales"]
        assert len(consolidated) == 137983, f"Expected 137983 consolidated rows, got {len(consolidated)}"

        source_tables = consolidated["_source_table"].unique().tolist()
        assert len(source_tables) == 17, f"Expected 17 consolidated sheets, got {len(source_tables)}"

        # Verify catalog sheets were NOT consolidated into sales
        assert "BangGia__Sheet1" not in source_tables
        assert "DanhMuc__Sheet1" not in source_tables
        assert "SoNhapHang__Sheet1" not in source_tables
        assert "TonKho__Sheet1" not in source_tables

        # Verify source month column exists and is populated
        assert "_source_month" in consolidated.columns
        assert set(consolidated["_source_month"].unique()) == set(range(1, 13))

    def test_biz_119_multi_sheet_consolidation_19_months(self):
        """
        Verify biz_119 multi-sheet consolidation:
        - 19 monthly sheets in DanhSachHoaDon (T01-2025 to T12-2025, T01-2026 to T07-2026)
        - Auto-unions into '_consolidated_monthly_sales'
        - Preserves catalog & detail tables (DanhSachSanPham, BaoCaoTonKho, etc.)
        """
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_119", force_raw=True)
        assert len(raw_dfs) == 28, f"Expected 28 raw tables in biz_119, got {len(raw_dfs)}"

        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        assert "_consolidated_monthly_sales" in cleaned_dfs, "Missing consolidated table in biz_119"
        consolidated = cleaned_dfs["_consolidated_monthly_sales"]
        assert len(consolidated) == 34047, f"Expected 34047 consolidated rows, got {len(consolidated)}"

        source_tables = consolidated["_source_table"].unique().tolist()
        assert len(source_tables) == 19, f"Expected 19 consolidated sheets, got {len(source_tables)}"

        # Verify non-invoice sheets were NOT absorbed
        assert "DanhSachSanPham__Sheet1" not in source_tables
        assert "BaoCaoTonKho__Sheet1" not in source_tables
        assert "DanhSachChiTietNhapHang__Sheet1" not in source_tables

    def test_dev_001_lakehouse_storage_and_duckdb_queries(self, tmp_path):
        """
        Verify dev_001 lakehouse integration:
        - Builds clean Parquet files under lakehouse directory
        - Executes SQL OLAP queries via DuckDB
        - Verifies Rulebook flags and row consistency
        """
        loader = BusinessDataLoader("public_test/data")
        raw_dfs, _ = loader.load_all("dev_001", force_raw=True)
        assert len(raw_dfs) >= 2

        store = LakehouseStore(lakehouse_dir=str(tmp_path / "lakehouse"))
        cleaned_dfs = store.build_shop("dev_001", raw_dfs, overwrite=True)

        # Check parquet files on disk
        shop_dir = tmp_path / "lakehouse" / "dev_001"
        assert shop_dir.exists()
        parquet_files = list(shop_dir.glob("*.parquet"))
        assert len(parquet_files) == len(cleaned_dfs)

        # Check sales table
        sales_key = [k for k in cleaned_dfs if "So_chi_tiet" in k][0]
        df_sales = cleaned_dfs[sales_key]
        assert len(df_sales) == 90297

        # Check flags
        assert df_sales["_is_valid_sales"].dtype == bool or df_sales["_is_valid_sales"].dtype == object
        assert df_sales["_is_cancelled"].sum() == 2522
        assert df_sales["_is_returned"].sum() == 1420
        assert df_sales["_is_valid_sales"].sum() == 86355
        assert (df_sales["_is_valid_sales"].sum() + df_sales["_is_cancelled"].sum() + df_sales["_is_returned"].sum()) == len(df_sales)

        # Execute complex DuckDB SQL OLAP queries
        res_shift = store.query(f"""
            SELECT 
                _shift,
                count(*) as row_count,
                round(sum("Thành tiền"), 2) as total_val
            FROM "dev_001__{sales_key}"
            WHERE _is_valid_sales = true
            GROUP BY _shift
            ORDER BY row_count DESC
        """)
        assert len(res_shift) > 0
        assert "other" in res_shift["_shift"].tolist()
        assert res_shift["row_count"].sum() == 86355

        # Audit with DataQualityAuditor
        shop_audit = DataQualityAuditor.audit_shop("dev_001", cleaned_dfs)
        assert shop_audit["status"] == "PASS"
        assert shop_audit["all_passed"] is True


# ==============================================================================
# SECTION 2: Adversarial Stress Testing on HeaderDetector
# ==============================================================================

class TestAdversarialHeaderDetector:
    """Stress tests on table header detection with dirty or edge case inputs."""

    def test_empty_and_single_cell_inputs(self):
        """Header detection should handle empty or trivial structures without crashing."""
        assert HeaderDetector.detect_header_offset([]) == 0
        assert HeaderDetector.detect_header_offset([[]]) == 0
        assert HeaderDetector.detect_header_offset(pd.DataFrame()) == 0
        assert HeaderDetector.detect_header_offset([["Single Cell"]]) == 0

    def test_all_numeric_rows(self):
        """Rows of pure integers or floats shouldn't crash."""
        rows = [
            [1, 2, 3],
            [4, 5, 6],
            ["Mã hàng", "Tên", "Giá"],
            [10, "Cafe", 20000],
        ]
        assert HeaderDetector.detect_header_offset(rows) == 2

    def test_nan_filled_prefix_rows(self):
        """Multiple rows of NaN and empty strings preceding headers."""
        rows = [
            [np.nan, None, ""],
            ["   ", np.nan, None],
            ["Mã đơn", "Ngày tạo", "Tổng tiền"],
            ["ORD1", "2025-01-01", 100000],
        ]
        assert HeaderDetector.detect_header_offset(rows) == 2

    def test_extremely_long_banner_title_penalty(self):
        """Title with 150 characters and a header keyword should get title penalty."""
        banner = "BÁO CÁO DOANH THU BÁN HÀNG TOÀN HỆ THỐNG NĂM 2025 CHO CÁC CỬA HÀNG VÀ ĐẠI LÝ ỦY QUYỀN TRÊN TOÀN QUỐC"
        rows = [
            [banner],
            ["Mã SP", "Tên SP", "Số lượng", "Đơn giá", "Thành tiền"],
            ["SP1", "Bánh mì", 10, 15000, 150000],
        ]
        assert HeaderDetector.detect_header_offset(rows) == 1

    def test_clean_column_names_weird_symbols(self):
        """Column names with control chars, emojis, quotes, backticks, empty values."""
        raw = ["Mã \r\n SP", ' "Đơn giá" ', "`Thành tiền`", None, "", "Mã SP", "MÃ SP"]
        cleaned = HeaderDetector.clean_column_names(raw)
        assert cleaned[0] == "Mã SP"
        assert cleaned[1] == "Đơn giá"
        assert cleaned[2] == "Thành tiền"
        assert cleaned[3] == "col_4"
        assert cleaned[4] == "col_5"
        assert cleaned[5] == "Mã SP_2"
        assert cleaned[6] == "MÃ SP_3"


# ==============================================================================
# SECTION 3: Adversarial Stress Testing on VNNormalizer
# ==============================================================================

class TestAdversarialVNNormalizer:
    """Stress tests on numeric and date parsing with pathological Vietnamese inputs."""

    @pytest.mark.parametrize(
        "raw_input,expected",
        [
            # Attached units
            ("10ly", 10.0),
            ("5kg", 5.0),
            ("2.5kg", 2.5),
            ("500ml", 500.0),
            ("12hộp", 12.0),
            ("100lon", 100.0),
            # Vietnamese currency & multipliers
            ("150k", 150000.0),
            ("150K", 150000.0),
            ("2.5tr", 2500000.0),
            ("2.5TR", 2500000.0),
            ("10 triệu", 10000000.0),
            ("1.5 tỷ", 1500000000.0),
            ("50 ngàn", 50000.0),
            ("20 nghìn", 20000.0),
            # Delimiters and decimals
            ("1.234.567", 1234567.0),
            ("1,234,567", 1234567.0),
            ("1.234.567,89", 1234567.89),
            ("1,234,567.89", 1234567.89),
            ("500000 vnđ", 500000.0),
            ("500000 VND", 500000.0),
            ("500000 đ", 500000.0),
            ("500000 Đ", 500000.0),
            # Accounting parentheses
            ("(100,000)", -100000.0),
            ("(1.500.000,50)", -1500000.5),
            ("(50k)", -50000.0),
            ("(2.5 tr)", -2500000.0),
            # Negative with sign
            ("-50,000", -50000.0),
            ("-1.5tr", -1500000.0),
        ],
    )
    def test_pathological_number_parsing(self, raw_input, expected):
        res = VNNormalizer.parse_vn_number(raw_input)
        assert res == pytest.approx(expected, rel=1e-5), f"Failed parsing {raw_input}"

    @pytest.mark.parametrize(
        "null_val",
        [None, np.nan, float("nan"), float("inf"), "-inf", "", "  ", "-", "None", "NULL", "n/a", "N/A"],
    )
    def test_null_number_parsing(self, null_val):
        assert VNNormalizer.parse_vn_number(null_val) is None

    @pytest.mark.parametrize(
        "raw_date,expected_iso",
        [
            ("1 thg 6 2025", "2025-06-01"),
            ("01 thg 06 2025", "2025-06-01"),
            ("15 tháng 8, 2024", "2024-08-15"),
            ("31 tháng 12 2025", "2025-12-31"),
            ("29 tháng 2 2024", "2024-02-29"),  # Leap day
            ("2025-01-15", "2025-01-15"),
            ("2025/01/15", "2025-01-15"),
            ("15/01/2025", "2025-01-15"),
            ("15-01-2025", "2025-01-15"),
            ("15/01/2025 10:30:00", "2025-01-15"),
            (45717.0, "2025-03-01"),  # Excel serial
            (45351.0, "2024-02-29"),  # Excel leap day 2024
        ],
    )
    def test_pathological_date_parsing(self, raw_date, expected_iso):
        res = VNNormalizer.parse_vn_date(raw_date)
        assert res == expected_iso, f"Failed parsing date {raw_date}"


# ==============================================================================
# SECTION 4: Adversarial Summary Row Pruning & Forward Fill
# ==============================================================================

class TestAdversarialSummaryPruning:
    """Stress tests on summary row pruning."""

    def test_case_insensitive_and_accent_variations(self):
        """Summary rows with various casings, spaces, accents."""
        df = pd.DataFrame({
            "Mã đơn": ["ORD1", None, "ORD2", None, "ORD3", None],
            "Diễn giải": ["Bán hàng", "CỘNG NGÀY", "Bán hàng", "tổng cộng", "Bán hàng", "GRAND TOTAL"],
            "Thành tiền": [100, 100, 200, 200, 300, 300],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã đơn"])
        assert pruned == 3
        assert len(cleaned) == 3
        assert cleaned["Mã đơn"].tolist() == ["ORD1", "ORD2", "ORD3"]

    def test_summary_keyword_in_legitimate_product_name(self):
        """
        If a product name contains a summary keyword (e.g. 'Cà phê Cộng' or 'Sữa đặc tổng hợp')
        AND has a valid order ID, it should NOT be pruned when key_id_cols is supplied.
        """
        df = pd.DataFrame({
            "Mã đơn": ["ORD1", "ORD2", None],
            "Tên hàng": ["Cà phê Cộng size L", "Bánh sữa tổng hợp", "Cộng ngày"],
            "Thành tiền": [30000, 45000, 75000],
        })
        # When key_id_cols is supplied, only row with null key ID is pruned
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã đơn"])
        assert pruned == 1
        assert len(cleaned) == 2
        assert "Cà phê Cộng size L" in cleaned["Tên hàng"].values

    def test_forward_fill_excel_vs_csv(self):
        """Forward fill should run on Excel tables, but NEVER on CSV tables."""
        raw_data = {
            "Mã đơn": ["ORD1", None, "ORD2", None],
            "Tên hàng": ["SP A", "SP B", "SP C", "SP D"],
            "Thành tiền": [10000, 20000, 30000, 40000],
        }

        # CSV mode: forward fill disabled
        df_csv = pd.DataFrame(raw_data)
        clean_csv = DataCleaner.clean_single_table("sales.csv", df_csv, is_excel=False)
        assert clean_csv["Mã đơn"].isna().sum() == 2, "CSV should NOT forward fill missing IDs!"

        # Excel mode: forward fill enabled
        df_excel = pd.DataFrame(raw_data)
        clean_excel = DataCleaner.clean_single_table("sales.xlsx", df_excel, is_excel=True)
        assert clean_excel["Mã đơn"].isna().sum() == 0, "Excel MUST forward fill merged IDs!"
        assert clean_excel["Mã đơn"].tolist() == ["ORD1", "ORD1", "ORD2", "ORD2"]


# ==============================================================================
# SECTION 5: Rulebook Flags and Type Contracts
# ==============================================================================

class TestRulebookFlagsAndContracts:
    """Verifies that rulebook flags adhere to ADR specifications."""

    def test_rulebook_flags_integrity(self):
        df = pd.DataFrame({
            "Mã đơn": ["ORD1", "ORD2", "ORD3", "ORD4"],
            "Ngày": ["2025-01-01 08:30:00", "2025-01-01 15:00:00", "2025-01-02 23:00:00", "2025-01-03 10:00:00"],
            "Trạng thái": ["Hoàn thành", "Đã hủy", "Trả hàng", "Đang giao"],
            "Thành tiền": [100000, 200000, 150000, 300000],
        })
        clean = DataCleaner.clean_single_table("orders", df, is_excel=False)

        # Check flags exist
        for col in ["_is_cancelled", "_is_returned", "_is_valid_sales", "_shift", "_year", "_month", "_day", "_hour"]:
            assert col in clean.columns, f"Missing flag column: {col}"

        # Mutual exclusivity / consistency
        assert clean.loc[0, "_is_valid_sales"] == True
        assert clean.loc[1, "_is_cancelled"] == True
        assert clean.loc[1, "_is_valid_sales"] == False
        assert clean.loc[2, "_is_returned"] == True
        assert clean.loc[2, "_is_valid_sales"] == False
        assert clean.loc[3, "_is_valid_sales"] == True  # delivering is valid revenue!

        # Shift & hour checks: verified accurate time intelligence preservation
        assert clean.loc[0, "_hour"] == 8
        assert clean.loc[0, "_shift"] == "morning"
        assert clean.loc[1, "_hour"] == 15
        assert clean.loc[1, "_shift"] == "afternoon"
        assert clean.loc[2, "_hour"] == 23
        assert clean.loc[2, "_shift"] == "other"
        assert clean.loc[3, "_hour"] == 10
        assert clean.loc[3, "_shift"] == "morning"
