# -*- coding: utf-8 -*-
"""
tests/test_challenger_m2_iter2_stress.py
========================================
Adversarial empirical stress tests for Milestone 2 Iteration 2 Challenger audit:
1. Shift & hour calculations across edge timestamps (midnight, boundaries, nulls, leap year).
2. prune_summary_rows with various permutations of key_id_cols, case variations, and traps.
3. VNNormalizer.parse_vn_number with negative exponents, large scientific floats, currency formats.
4. clean_column_names with deeply nested collision scenarios and case insensitivity.
5. detect_header_offset with 1-row, 2-row, and multi-tier Excel title blocks via clean_single_table.
"""

from __future__ import annotations

import datetime
from typing import List

import numpy as np
import pandas as pd
import pytest

from src.data_prep.cleaner import DataCleaner, HeaderDetector, VNNormalizer


# ===========================================================================
# 1. clean_single_table Shift & Hour Calculations Across Edge Timestamps
# ===========================================================================

class TestShiftAndHourEdgeCases:
    """Adversarial testing of hour extraction and shift classification."""

    @pytest.mark.parametrize(
        "time_str,expected_hour,expected_shift",
        [
            ("2025-01-01 00:00:00", 0, "other"),       # Midnight
            ("2025-01-01 05:59:59", 5, "other"),       # Pre-morning boundary
            ("2025-01-01 06:00:00", 6, "morning"),     # Morning boundary start
            ("2025-01-01 11:30:00", 11, "morning"),    # Mid-morning
            ("2025-01-01 13:59:59", 13, "morning"),    # Morning boundary end
            ("2025-01-01 14:00:00", 14, "afternoon"),  # Afternoon boundary start
            ("2025-01-01 18:45:10", 18, "afternoon"),  # Mid-afternoon
            ("2025-01-01 21:59:59", 21, "afternoon"),  # Afternoon boundary end
            ("2025-01-01 22:00:00", 22, "other"),      # Night boundary start
            ("2025-01-01 23:59:59", 23, "other"),      # End of day
        ],
    )
    def test_shift_and_hour_boundaries(self, time_str: str, expected_hour: int, expected_shift: str):
        df = pd.DataFrame({
            "Mã hóa đơn": ["HD001"],
            "Ngày": [time_str],
            "Tổng tiền": [100000.0],
        })
        cleaned = DataCleaner.clean_single_table("test_table", df)
        assert "_hour" in cleaned.columns
        assert "_shift" in cleaned.columns
        assert cleaned["_hour"].iloc[0] == expected_hour
        assert cleaned["_shift"].iloc[0] == expected_shift

    def test_date_only_timestamps_default_to_hour_zero_and_other_shift(self):
        """Date-only inputs lack hour information and should safely evaluate to hour 0 and 'other'."""
        df = pd.DataFrame({
            "Mã hóa đơn": ["HD01", "HD02", "HD03"],
            "Ngày bán": ["2025-05-15", "15/06/2025", "1 thg 6 2025"],
            "Tổng tiền": [10000.0, 20000.0, 30000.0],
        })
        cleaned = DataCleaner.clean_single_table("sales", df)
        assert (cleaned["_hour"] == 0).all()
        assert (cleaned["_shift"] == "other").all()

    def test_leap_year_timestamp(self):
        """Leap day February 29th must preserve accurate hour and date parts."""
        df = pd.DataFrame({
            "Mã hóa đơn": ["HD_LEAP"],
            "Ngày lập": ["2024-02-29 16:30:00"],
            "Doanh thu": [500000.0],
        })
        cleaned = DataCleaner.clean_single_table("sales", df)
        assert cleaned["_year"].iloc[0] == 2024
        assert cleaned["_month"].iloc[0] == 2
        assert cleaned["_day"].iloc[0] == 29
        assert cleaned["_hour"].iloc[0] == 16
        assert cleaned["_shift"].iloc[0] == "afternoon"

    def test_all_null_or_invalid_dates(self):
        """When date column contains only nulls or unparseable text, cleaner must not crash."""
        df = pd.DataFrame({
            "Mã đơn": ["HD1", "HD2", "HD3"],
            "Ngày": [None, np.nan, "invalid_date_xyz"],
            "Tiền": [100, 200, 300],
        })
        cleaned = DataCleaner.clean_single_table("sales", df)
        # Should not crash; if no valid dates exist, _date_str may not exist or be NaN
        assert len(cleaned) == 3

    def test_mixed_valid_and_null_dates(self):
        """Ensure rows with null dates receive safe default hours without crashing."""
        df = pd.DataFrame({
            "Mã đơn": ["HD1", "HD2", "HD3", "HD4"],
            "Thời gian": ["2025-01-01 09:00:00", None, "2025-01-01 15:30:00", np.nan],
            "Tiền": [100, 200, 300, 400],
        })
        cleaned = DataCleaner.clean_single_table("sales", df)
        assert cleaned["_hour"].iloc[0] == 9
        assert cleaned["_shift"].iloc[0] == "morning"
        assert cleaned["_hour"].iloc[1] == 0
        assert cleaned["_shift"].iloc[1] == "other"
        assert cleaned["_hour"].iloc[2] == 15
        assert cleaned["_shift"].iloc[2] == "afternoon"
        assert cleaned["_hour"].iloc[3] == 0
        assert cleaned["_shift"].iloc[3] == "other"

    def test_table_without_date_column_no_crash(self):
        """Table lacking any date-related columns must clean successfully without date flags."""
        df = pd.DataFrame({
            "Mã sản phẩm": ["SP01", "SP02"],
            "Tên sản phẩm": ["Bút bi", "Thước kẻ"],
            "Giá bán": [5000.0, 10000.0],
        })
        cleaned = DataCleaner.clean_single_table("products", df)
        assert len(cleaned) == 2
        assert "_hour" not in cleaned.columns
        assert "_shift" not in cleaned.columns

    def test_clean_single_table_summary_notes_false_positive_deletion(self):
        """Defect: clean_single_table does not supply key_id_cols to prune_summary_rows,
        causing genuine orders with summary phrases in notes/descriptions to be deleted."""
        df = pd.DataFrame({
            "Mã đơn hàng": ["HD001", "HD002"],
            "Ghi chú": ["Khách nhờ tính tổng cộng", "Giao bình thường"],
            "Tổng tiền": [50000.0, 75000.0],
        })
        cleaned = DataCleaner.clean_single_table("sales_notes", df)
        # Expected: Both HD001 and HD002 should survive because HD001 has a valid invoice ID.
        # Actual bug: HD001 is deleted, surviving count is 1.
        assert len(cleaned) == 2, f"Genuine order HD001 was deleted! Surviving: {len(cleaned)}"

    def test_clean_single_table_iso_date_no_user_warning(self):
        """Defect: clean_single_table uses pd.to_datetime(..., dayfirst=True) on ISO dates,
        triggering UserWarning in pandas 2.x when day != month."""
        import warnings
        df = pd.DataFrame({
            "Mã đơn": ["HD01"],
            "Ngày": ["2025-05-15 10:30:00"],
            "Tiền": [10000.0],
        })
        with warnings.catch_warnings(record=True) as recorded_warnings:
            warnings.simplefilter("always")
            cleaned = DataCleaner.clean_single_table("sales_iso", df)
            user_warnings = [
                w for w in recorded_warnings
                if issubclass(w.category, UserWarning) and "dayfirst=True" in str(w.message)
            ]
            assert len(user_warnings) == 0, (
                f"clean_single_table emitted {len(user_warnings)} UserWarning: {user_warnings[0].message if user_warnings else ''}"
            )



# ===========================================================================
# 2. prune_summary_rows Permutations & Mixed Case Traps
# ===========================================================================

class TestSummaryPruningEdgeCases:
    """Adversarial testing of summary row detection and key ID protection."""

    @pytest.mark.parametrize(
        "summary_text",
        [
            "TỔNG CỘNG",
            "Tổng Cộng",
            "tổng cộng",
            "tỔnG cỘnG",
            "CỘNG NGÀY",
            "Cộng Ngày",
            "cộng ngày",
            "cộng ngày 01/01/2025",
            "CỘNG NGÀY: 2025-05-15",
            "TOTAL",
            "Total",
            "GRAND TOTAL",
            "Grand Total",
            "CỘNG THÁNG",
            "cộng tháng",
            "TỔNG THÁNG",
            "CỘNG TIỀN",
            "TỔNG TIỀN",
            "Tổng",
            "Cộng",
        ],
    )
    def test_summary_patterns_case_and_variations_pruned_when_null_id(self, summary_text: str):
        df = pd.DataFrame({
            "Mã hóa đơn": [np.nan],
            "Tên": [summary_text],
            "Thành tiền": [999999.0],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã hóa đơn"])
        assert pruned == 1, f"Failed to prune summary text '{summary_text}'"
        assert len(cleaned) == 0

    def test_key_id_cols_various_null_representations(self):
        """Rows with pseudo-null strings in ID col ('nan', 'none', 'null', '') must still be pruned."""
        df = pd.DataFrame({
            "Mã đơn": ["", "  ", "nan", "None", "null", "NaN", "NULL"],
            "Mô tả": [
                "Tổng cộng",
                "Cộng ngày",
                "tổng cộng",
                "cộng ngày",
                "total",
                "grand total",
                "tổng cộng",
            ],
            "Số tiền": [100, 200, 300, 400, 500, 600, 700],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã đơn"])
        assert pruned == 7, f"Expected 7 pruned, got {pruned}. Surviving: {cleaned['Mã đơn'].tolist()}"

    def test_multiple_key_id_cols_any_valid_conserves_row(self):
        """If multiple key_id_cols are supplied, having ANY valid ID must conserve the row."""
        df = pd.DataFrame({
            "Mã hóa đơn": ["HD01", np.nan, np.nan],
            "Mã sản phẩm": [np.nan, "SP99", np.nan],
            "Ghi chú": ["Khách yêu cầu tính tổng cộng", "Cộng tiền khuyến mãi", "Tổng cộng"],
            "Tiền": [1000, 2000, 3000],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(
            df, key_id_cols=["Mã hóa đơn", "Mã sản phẩm"]
        )
        # Rows 0 and 1 have at least one valid ID -> kept
        # Row 2 has both IDs null and has summary text -> pruned
        assert pruned == 1
        assert len(cleaned) == 2
        assert cleaned["Tiền"].tolist() == [1000, 2000]

    def test_key_id_cols_with_integer_or_numeric_id_zero(self):
        """Numeric ID 0 is a valid ID and must NOT be treated as null."""
        df = pd.DataFrame({
            "Mã ID": [0, 1, np.nan],
            "Diễn giải": ["tổng cộng hóa đơn", "tổng cộng hàng", "tổng cộng"],
            "Tiền": [10, 20, 30],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã ID"])
        assert pruned == 1
        assert len(cleaned) == 2
        assert cleaned["Mã ID"].tolist()[:2] == [0.0, 1.0] or cleaned["Mã ID"].tolist()[:2] == [0, 1]

    def test_non_existent_key_id_cols_graceful_handling(self):
        """Passing non-existent columns in key_id_cols should not crash."""
        df = pd.DataFrame({
            "Tên": ["tổng cộng", "bánh mì"],
            "Tiền": [100, 200],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["ID_KHONG_TON_TAI"])
        assert pruned == 1
        assert len(cleaned) == 1
        assert cleaned["Tên"].iloc[0] == "bánh mì"


# ===========================================================================
# 3. VNNormalizer.parse_vn_number Negative Exponents & Currency
# ===========================================================================

class TestVNNormalizerNumericAdversarial:
    """Adversarial testing of scientific notation, negative exponents, and currency parsing."""

    @pytest.mark.parametrize(
        "raw_val,expected",
        [
            ("1.2e-4", 0.00012),
            ("3.5E-5", 0.000035),
            ("1e-6", 0.000001),
            ("-2.5e-3", -0.0025),
            ("(1.2e-4)", -0.00012),
            ("1,2e-4", 0.00012),          # Comma as decimal in scientific
            ("1.5e+04", 15000.0),
            ("2.0E+06", 2000000.0),
            ("1e10", 10000000000.0),
            ("1.23456789e9", 1234567890.0),
            ("0e0", 0.0),
            ("0.0", 0.0),
            ("0", 0.0),
            ("0 đ", 0.0),
            ("0k", 0.0),
        ],
    )
    def test_scientific_notation_and_zeroes(self, raw_val: str, expected: float):
        result = VNNormalizer.parse_vn_number(raw_val)
        assert result is not None
        assert result == pytest.approx(expected, rel=1e-5)

    @pytest.mark.parametrize(
        "raw_val,expected",
        [
            ("100.000 vnđ", 100000.0),
            ("100.000 VND", 100000.0),
            ("50000 đ", 50000.0),
            ("50000 Đ", 50000.0),
            ("20k", 20000.0),
            ("20K", 20000.0),
            ("1.5 triệu", 1500000.0),
            ("2.5 trieu", 2500000.0),
            ("2 tỷ", 2000000000.0),
            ("2 ty", 2000000000.0),
            ("50 ngàn", 50000.0),
            ("500 nghìn", 500000.0),
            ("10 tr", 10000000.0),
            ("10 TR", 10000000.0),
            ("(50k)", -50000.0),
            ("(1.5 triệu)", -1500000.0),
            ("-100.000 vnđ", -100000.0),
            ("$50", 50.0),
            ("($250)", -250.0),
        ],
    )
    def test_currency_formats_and_multipliers(self, raw_val: str, expected: float):
        result = VNNormalizer.parse_vn_number(raw_val)
        assert result is not None
        assert result == pytest.approx(expected, rel=1e-5)

    @pytest.mark.parametrize(
        "null_val",
        [None, "", "  ", "nan", "NaN", "null", "NULL", "none", "None", "-", "n/a", "N/A", "abc"],
    )
    def test_null_and_invalid_numbers_return_none(self, null_val: Any):
        assert VNNormalizer.parse_vn_number(null_val) is None


# ===========================================================================
# 4. clean_column_names Deeply Nested Collision Scenarios
# ===========================================================================

class TestCleanColumnNamesCollisions:
    """Adversarial testing of header deduplication and sanitization."""

    def test_deeply_nested_collision_pattern(self):
        """Assigned test case: ['col', 'col_2', 'col_2', 'col_2_2']."""
        raw = ["col", "col_2", "col_2", "col_2_2"]
        cleaned = HeaderDetector.clean_column_names(raw)
        # All column names must be strictly unique (case-insensitive)
        assert len(cleaned) == 4
        assert len(set(c.lower() for c in cleaned)) == 4
        # Verify deterministic expected disambiguation
        assert cleaned[0] == "col"
        assert cleaned[1] == "col_2"
        # Since 'col_2' is duplicated and 'col_2_2' is already in input, candidate resolves uniquely
        assert len(set(cleaned)) == 4

    def test_multi_duplicate_numbered_series(self):
        """Multiple duplicates intermingled with pre-numbered names."""
        raw = ["item", "item_1", "item_2", "item", "item_2", "item_3", "item"]
        cleaned = HeaderDetector.clean_column_names(raw)
        assert len(cleaned) == 7
        assert len(set(c.lower() for c in cleaned)) == 7

    def test_case_insensitive_deduplication_stress(self):
        """Mixed casing of same column name."""
        raw = ["Name", "name", "NAME", "name_2", "Name_2", "NAME_3"]
        cleaned = HeaderDetector.clean_column_names(raw)
        assert len(cleaned) == 6
        assert len(set(c.lower() for c in cleaned)) == 6

    def test_unnamed_and_empty_collision_stress(self):
        """Mix of unnamed columns, empty strings, and manual 'col_' names."""
        raw = ["", "Unnamed: 0", "col_1", "col_2", "col_1_2", None, "   "]
        cleaned = HeaderDetector.clean_column_names(raw)
        assert len(cleaned) == 7
        assert len(set(c.lower() for c in cleaned)) == 7


# ===========================================================================
# 5. detect_header_offset Multi-Tier Excel Title Blocks
# ===========================================================================

class TestHeaderDetectorMultiTierExcel:
    """Adversarial testing of header detection across 1-row, 2-row, and multi-tier title blocks."""

    def test_one_row_title_banner_via_clean_single_table(self):
        """1-row title banner followed by real headers."""
        raw_rows = [
            ["BÁO CÁO DOANH THU HOẠT ĐỘNG KINH DOANH NĂM 2025", None, None, None],
            ["Mã đơn", "Ngày lập", "Khách hàng", "Tổng tiền"],
            ["HD001", "2025-01-01", "Nguyễn Văn A", 100000],
            ["HD002", "2025-01-02", "Trần Thị B", 200000],
        ]
        df = pd.DataFrame(raw_rows)
        cleaned = DataCleaner.clean_single_table("excel_report", df, is_excel=True)
        assert "Mã đơn" in cleaned.columns
        assert "Ngày lập" in cleaned.columns
        assert len(cleaned) == 2
        assert cleaned["Mã đơn"].iloc[0] == "HD001"

    def test_two_row_title_banner_via_clean_single_table(self):
        """2-row title block (Company name + Report title) followed by real headers."""
        raw_rows = [
            ["CÔNG TY CỔ PHẦN THƯƠNG MẠI DỊCH VỤ AN BÌNH", None, None, None, None],
            ["BÁO CÁO CHI TIẾT BÁN HÀNG THEO THÁNG TỪ 01/01/2025 ĐẾN 31/12/2025", None, None, None, None],
            ["Mã hóa đơn", "Ngày bán", "Tên sản phẩm", "Số lượng", "Thành tiền"],
            ["HD01", "2025-03-01", "Cà phê sữa", 2, 40000],
            ["HD02", "2025-03-01", "Trà đào", 1, 25000],
        ]
        df = pd.DataFrame(raw_rows)
        cleaned = DataCleaner.clean_single_table("sales_report", df, is_excel=True)
        assert "Mã hóa đơn" in cleaned.columns
        assert "Tên sản phẩm" in cleaned.columns
        assert len(cleaned) == 2
        assert cleaned["Mã hóa đơn"].iloc[0] == "HD01"

    def test_three_row_multi_tier_title_block(self):
        """3-row metadata block: Company, Branch, Title, then real headers."""
        rows = [
            ["TỔNG CÔNG TY THƯƠNG MẠI SAO MAI", None, None, None],
            ["CHI NHÁNH QUẬN 1 - TP HỒ CHÍ MINH", None, None, None],
            ["BÁO CÁO BÁN LẺ HÀNG HÓA THÁNG 5 NĂM 2025", None, None, None],
            ["Mã hàng", "Tên hàng hóa", "Đơn vị tính", "Đơn giá"],
            ["SP01", "Sữa tươi", "hộp", 12000],
        ]
        offset = HeaderDetector.detect_header_offset(rows, max_scan_rows=5)
        assert offset == 3, f"Expected header offset 3, got {offset}"

    def test_zero_offset_clean_header_at_row_0(self):
        """When row 0 is already the true header row, offset must be 0."""
        rows = [
            ["Mã hóa đơn", "Ngày tạo", "Khách hàng", "Thành tiền"],
            ["HD01", "2025-01-01", "Lê Văn C", 50000],
            ["HD02", "2025-01-02", "Phạm Văn D", 75000],
        ]
        offset = HeaderDetector.detect_header_offset(rows)
        assert offset == 0
