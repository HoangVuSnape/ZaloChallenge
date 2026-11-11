# -*- coding: utf-8 -*-
"""
tests/test_challenger_m2_empirical_stress.py
============================================
Adversarial Stress Test Suite for Milestone 2 Preprocessing & Data Cleaning Modules.
Challenger 1 Empirical Verification & Stress Harness.

Tests edge cases, contract invariants, and failure modes across:
1. HeaderDetector (non-string headers, title banners, column collisions)
2. VNNormalizer (scientific notation, strange units, invalid dates, serial bounds)
3. prune_summary_rows (false positive immunity, key_id_cols logic bug)
4. apply_forward_fill (line item conservation, flat CSV safety)
5. Rulebook flags & Time Intelligence (_hour, _shift preservation)
"""

from __future__ import annotations

import datetime
import os
import sys
import numpy as np
import pandas as pd
import pytest

from src.data_prep.cleaner import DataCleaner, HeaderDetector, VNNormalizer
from src.data_prep.invariants import DataQualityAuditor


# ==============================================================================
# 1. Stress Tests: HeaderDetector & Column Sanitization
# ==============================================================================

class TestHeaderDetectorStress:
    """Stress tests and boundary checks on HeaderDetector."""

    def test_detect_header_with_non_string_cells(self):
        """Header row with integer, date, float, and boolean values."""
        rows = [
            [None, np.nan, ""],
            [123, datetime.date(2025, 1, 1), 45.6, True],
            ["Mã đơn", "Ngày tạo", "Số lượng", "Đơn giá", "Thành tiền"],
            ["ORD01", "2025-01-01", 2, 50000, 100000],
        ]
        offset = HeaderDetector.detect_header_offset(rows)
        assert offset == 2

    def test_detect_header_all_empty_or_none(self):
        """Detect header offset on empty or pure None rows safely defaults to 0."""
        assert HeaderDetector.detect_header_offset([]) == 0
        assert HeaderDetector.detect_header_offset([[None, None], ["", " "]]) == 0
        assert HeaderDetector.detect_header_offset(pd.DataFrame()) == 0

    def test_detect_header_fewer_than_max_scan_rows(self):
        """Table with only 2 rows total."""
        rows = [
            ["CỬA HÀNG ABC - BÁO CÁO DOANH SỐ HÀNG HÓA NĂM 2025"],
            ["Mã hàng", "Tên hàng", "Số lượng", "Đơn giá", "Thành tiền"],
        ]
        assert HeaderDetector.detect_header_offset(rows, max_scan_rows=5) == 1

    def test_clean_column_names_deduplication_collision(self):
        """
        Adversarial test: checks if deduplication causes collisions when numbered columns exist.
        e.g., ['col', 'col', 'col_2'] or ['a', 'a_2', 'a']
        """
        raw_cols = ["col", "col", "col_2"]
        cleaned = HeaderDetector.clean_column_names(raw_cols)
        # Unique column constraint: must not contain duplicate names
        assert len(cleaned) == len(set(cleaned)), f"Deduplication produced duplicate columns: {cleaned}"

    def test_clean_column_names_already_numbered_collision(self):
        """Adversarial test: ['item', 'item_2', 'item'] should produce unique column names."""
        raw_cols = ["item", "item_2", "item"]
        cleaned = HeaderDetector.clean_column_names(raw_cols)
        assert len(cleaned) == len(set(cleaned)), f"Duplicate columns generated: {cleaned}"

    def test_excel_banner_with_unnamed_columns_detection(self):
        """
        Adversarial test: Excel report title banner in cell A1 with Unnamed columns.
        When loaded with default pd.read_excel, df.columns has:
        ['BÁO CÁO TỔNG KẾT NĂM 2025', 'Unnamed: 1', 'Unnamed: 2', 'Unnamed: 3']
        clean_single_table should detect header on row 0 and NOT retain title banner as column names.
        """
        df = pd.DataFrame([
            ["Mã đơn", "Ngày lập", "Khách hàng", "Số tiền"],
            ["HD01", "2025-01-01", "Khách A", "100,000"],
            ["HD02", "2025-01-02", "Khách B", "200,000"],
        ], columns=["BÁO CÁO TỔNG KẾT NĂM 2025", "Unnamed: 1", "Unnamed: 2", "Unnamed: 3"])

        cleaned = DataCleaner.clean_single_table("report", df, is_excel=True)
        assert "BÁO CÁO TỔNG KẾT NĂM 2025" not in cleaned.columns, \
            f"Title banner retained as column name: {cleaned.columns.tolist()}"
        assert "Mã đơn" in cleaned.columns, \
            f"Real header 'Mã đơn' not promoted to columns: {cleaned.columns.tolist()}"


# ==============================================================================
# 2. Stress Tests: VNNormalizer (Scientific Notation, Units, Dates)
# ==============================================================================

class TestVNNormalizerStress:
    """Stress tests on VNNormalizer numeric, currency, unit, and date parsing."""

    def test_scientific_notation_accuracy(self):
        """
        Scientific notation must not be corrupted by dot-thousands removal.
        e.g. '1.2e5' is 120,000.0, NOT 1,200,000.0!
             '2.5E4' is 25,000.0, NOT 250,000.0!
             '1.5e3' is 1,500.0, NOT 15,000.0!
        """
        assert VNNormalizer.parse_vn_number("1.2e5") == pytest.approx(120000.0), \
            f"Got {VNNormalizer.parse_vn_number('1.2e5')} instead of 120000.0 (10x inflation!)"
        assert VNNormalizer.parse_vn_number("2.5E4") == pytest.approx(25000.0), \
            f"Got {VNNormalizer.parse_vn_number('2.5E4')} instead of 25000.0 (10x inflation!)"
        assert VNNormalizer.parse_vn_number("1.5e3") == pytest.approx(1500.0), \
            f"Got {VNNormalizer.parse_vn_number('1.5e3')} instead of 1500.0 (10x inflation!)"

    def test_units_with_parentheses(self):
        """Units enclosed in parentheses, e.g. '10 (hộp)', '(15 ly)'."""
        res = VNNormalizer.parse_vn_number("10 (hộp)")
        assert res == pytest.approx(10.0) or res is None  # Check behavior

    def test_calendar_validity_rejection(self):
        """Invalid calendar dates must return None."""
        assert VNNormalizer.parse_vn_date("2025-02-29") is None  # 2025 non leap
        assert VNNormalizer.parse_vn_date("31/04/2025") is None  # April has 30 days
        assert VNNormalizer.parse_vn_date("29/02/2025") is None  # 2025 non leap
        assert VNNormalizer.parse_vn_date("2025-13-01") is None  # month 13
        assert VNNormalizer.parse_vn_date("32/01/2025") is None  # day 32

    def test_leap_year_acceptance(self):
        """Leap year date 2024-02-29 must parse successfully."""
        assert VNNormalizer.parse_vn_date("2024-02-29") == "2024-02-29"
        assert VNNormalizer.parse_vn_date("29/02/2024") == "2024-02-29"

    def test_excel_serial_date_boundaries(self):
        """Excel serial date valid in [30000, 60000]. Out of bounds returns None."""
        assert VNNormalizer.parse_vn_date(30000) == "1982-02-18"
        assert VNNormalizer.parse_vn_date(60000) == "2064-04-08"
        assert VNNormalizer.parse_vn_date(29999) is None
        assert VNNormalizer.parse_vn_date(60001) is None


# ==============================================================================
# 3. Stress Tests: Summary Row Pruning (False Positives & Key ID Logic)
# ==============================================================================

class TestSummaryPruningStress:
    """Stress tests on prune_summary_rows."""

    def test_genuine_product_names_not_pruned(self):
        """Genuine Vietnamese product names must never be pruned."""
        df = pd.DataFrame({
            "Mã hàng": ["SP01", "SP02", "SP03", "SP04"],
            "Tên hàng": [
                "Cà phê sữa đá cộng thêm đường",
                "Cộng cà phê phin sữa đặc",
                "Bánh mì tổng hợp đặc biệt",
                "Trà sen vàng",
            ],
            "Đơn giá": [35000, 45000, 30000, 50000],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df)
        assert pruned == 0, f"False positive pruning: {pruned} genuine product rows pruned!"
        assert len(cleaned) == 4

    def test_key_id_cols_logic_protection(self):
        """
        When key_id_cols is provided, rows with NON-NULL key IDs must NOT be pruned
        even if a comment or description mentions 'tổng cộng' or 'cộng tiền'.
        """
        df = pd.DataFrame({
            "Mã đơn": ["HD01", "HD02", np.nan],
            "Ghi chú": [
                "Khách yêu cầu tính tổng cộng tiền phòng",
                "Khách chuyển khoản bình thường",
                "Cộng ngày 01/01/2025",
            ],
            "Tiền": [500000, 200000, 700000],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã đơn"])
        # Only the row with NaN Mã đơn should be pruned!
        assert pruned == 1, f"Expected exactly 1 summary row pruned, got {pruned}"
        assert len(cleaned) == 2, f"Expected 2 rows remaining, got {len(cleaned)}"
        assert list(cleaned["Mã đơn"]) == ["HD01", "HD02"]


# ==============================================================================
# 4. Stress Tests: Forward Fill Safety
# ==============================================================================

class TestForwardFillStress:
    """Stress tests on forward-fill logic."""

    def test_flat_csv_never_forward_filled(self):
        """Flat CSV files must never be forward filled (preserving missing values)."""
        df = pd.DataFrame({
            "Mã đơn": ["HD01", np.nan, "HD02", np.nan],
            "Ngày": ["2025-01-01", np.nan, "2025-01-02", np.nan],
            "Tiền": [100, 200, 300, 400],
        })
        clean = DataCleaner.clean_single_table("data.csv", df, is_excel=False)
        assert clean["Mã đơn"].isna().sum() == 2, "Flat CSV missing values were contaminated by forward-fill!"

    def test_line_item_data_never_overwritten_by_forward_fill(self):
        """Line items with genuine data must preserve their exact values."""
        df = pd.DataFrame({
            "Mã đơn": ["HD01", np.nan, np.nan],
            "Tên hàng": ["Item A", "Item B", "Item C"],
            "Số lượng": [1, 2, 3],
        })
        clean, applied = DataCleaner.apply_forward_fill(df)
        assert applied is True
        assert list(clean["Tên hàng"]) == ["Item A", "Item B", "Item C"]
        assert list(clean["Số lượng"]) == [1, 2, 3]


# ==============================================================================
# 5. Stress Tests: Time Intelligence & Rulebook Flags Preservation
# ==============================================================================

class TestRulebookFlagsAndHourStress:
    """Stress tests on Rulebook business flags and hour/shift preservation."""

    def test_hour_and_shift_preservation(self):
        """
        Validates that datetime strings with time components preserve _hour and _shift:
        - 08:30 -> _hour=8, _shift='morning'
        - 15:00 -> _hour=15, _shift='afternoon'
        - 23:00 -> _hour=23, _shift='other'
        """
        df = pd.DataFrame({
            "Mã đơn": ["ORD1", "ORD2", "ORD3"],
            "Ngày": [
                "2025-01-01 08:30:00",
                "2025-01-01 15:00:00",
                "2025-01-02 23:00:00",
            ],
            "Tiền": [100000, 200000, 150000],
        })
        clean = DataCleaner.clean_single_table("orders", df, is_excel=False)
        assert "_hour" in clean.columns
        assert "_shift" in clean.columns

        assert clean.loc[0, "_hour"] == 8, f"Expected _hour=8, got {clean.loc[0, '_hour']}"
        assert clean.loc[0, "_shift"] == "morning", f"Expected _shift='morning', got {clean.loc[0, '_shift']}"

        assert clean.loc[1, "_hour"] == 15, f"Expected _hour=15, got {clean.loc[1, '_hour']}"
        assert clean.loc[1, "_shift"] == "afternoon", f"Expected _shift='afternoon', got {clean.loc[1, '_shift']}"

        assert clean.loc[2, "_hour"] == 23, f"Expected _hour=23, got {clean.loc[2, '_hour']}"
        assert clean.loc[2, "_shift"] == "other", f"Expected _shift='other', got {clean.loc[2, '_shift']}"
