# -*- coding: utf-8 -*-
"""
tests/test_cleaner.py
=====================
Comprehensive Test Suite for DataCleaner, HeaderDetector, and VNNormalizer.

Covers Milestone 2 Requirements:
1. Header detection across offsets (0, 1, 2, 3, 4) with noisy titles & length penalties.
2. Column name sanitization, control character removal, and deduplication.
3. Summary pruning eliminating 'Cộng ngày', 'Tổng cộng', and trailing summaries (429 trap rows in biz_110).
4. Forward-fill on merged Excel orders without corrupting flat CSVs.
5. VNNormalizer unit parsing ('1 ly', '2 hộp', '500g', '20tr', '100k', '50000vnd', '1000đ'),
   accounting negatives '(15,000)', currency multipliers ('k', 'triệu', 'tỷ'), and Vietnamese dates.
6. Multi-sheet temporal auto-consolidation without swallowing catalog sheets (e.g. 'Sheet1').
7. Full integration audit on biz_110 with DataQualityAuditor verifying 0 summary leakage and exact row conservation.

Run with:
    python -m pytest tests/test_cleaner.py -v
"""

from __future__ import annotations

import datetime
import os
import sys
import pytest
import numpy as np
import pandas as pd

# Ensure repository root is on sys.path
def find_repo_root() -> str:
    cur = os.path.abspath(os.path.dirname(__file__))
    while cur and os.path.dirname(cur) != cur:
        if os.path.exists(os.path.join(cur, "PROJECT.md")) or os.path.exists(os.path.join(cur, "train")):
            return cur
        cur = os.path.dirname(cur)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

REPO_ROOT = find_repo_root()
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from src.data_prep.invariants import DataQualityAuditor
from src.data_prep.cleaner import HeaderDetector, VNNormalizer, DataCleaner


# ==============================================================================
# 1. Test Suite: HeaderDetector
# ==============================================================================

class TestHeaderDetector:
    """Tests for table header detection and column name sanitization."""

    def test_detect_header_offset_0_clean(self):
        """Standard flat table with headers directly on row 0."""
        rows = [
            ["Mã đơn", "Ngày tạo", "Khách hàng", "Tổng tiền", "Trạng thái"],
            ["ORD01", "2025-01-01", "Nguyễn A", "150,000", "Hoàn thành"],
            ["ORD02", "2025-01-02", "Trần B", "200,000", "Hoàn thành"],
        ]
        assert HeaderDetector.detect_header_offset(rows) == 0

    def test_detect_header_offset_1_noisy_title(self):
        """Report title banner on row 0, real headers on row 1 (as in biz_105)."""
        rows = [
            ["BÁO CÁO BÁN HÀNG THEO THÁNG 01/2025 - CỬA HÀNG ABC VIỆT NAM"],
            ["Mã đơn", "Ngày tạo", "Khách hàng", "Tổng tiền", "Trạng thái"],
            ["ORD01", "2025-01-01", "Nguyễn A", "150,000", "Hoàn thành"],
        ]
        assert HeaderDetector.detect_header_offset(rows) == 1

    def test_detect_header_offset_2_store_banner(self):
        """Store banner on row 0, empty separator row 1, headers on row 2."""
        rows = [
            ["CÔNG TY CỔ PHẦN THƯƠNG MẠI DỊCH VỤ ABC - CHI NHÁNH QUẬN 1 TP.HCM"],
            ["", None, None, ""],
            ["STT", "Mã hàng", "Tên hàng hóa", "Đơn vị tính", "Số lượng", "Đơn giá", "Thành tiền"],
            [1, "SP01", "Cà phê đen", "Ly", 2, 25000, 50000]
        ]
        assert HeaderDetector.detect_header_offset(rows) == 2

    def test_detect_header_offset_3_multiline_metadata(self):
        """Title, filter parameters, blank row, then headers on row 3."""
        rows = [
            ["BẢNG KÊ CHI TIẾT HÓA ĐƠN BÁN LẺ DÀNH CHO KHÁCH HÀNG THÂN THIẾT"],
            ["Thời gian xuất: Từ 01/01/2025 đến 31/01/2025 | Người lập: Nguyễn Quản Lý"],
            [None, None, None, None],
            ["Mã hóa đơn", "Ngày lập", "Tên khách", "Tiền hàng", "Chiết khấu", "Tổng thanh toán"],
            ["HD001", "01/01/2025", "Anh Bình", 100000, 10000, 90000]
        ]
        assert HeaderDetector.detect_header_offset(rows) == 3

    def test_detect_header_offset_4_complex_report_header(self):
        """Company, address, tax/phone, report name, then headers on row 4."""
        rows = [
            ["CỬA HÀNG TIỆN LỢI MINIMART 24/7"],
            ["Địa chỉ: 123 Đường Lê Lợi, Phường Bến Nghé, Quận 1"],
            ["Số điện thoại: 0909123456 - Mã số thuế: 0312345678"],
            ["BÁO CÁO TỒN KHO VÀ DOANH SỐ SẢN PHẨM NĂM 2025"],
            ["Mã SP", "Tên sản phẩm", "Đơn vị", "Giá vốn", "Giá bán", "Tồn kho", "Trạng thái"],
            ["SP001", "Sữa tươi 1L", "Hộp", 25000, 32000, 150, "Đang bán"]
        ]
        assert HeaderDetector.detect_header_offset(rows) == 4

    def test_header_detector_title_penalty(self):
        """A single long title containing keyword 'doanh thu' must be penalized in favor of real headers."""
        rows = [
            ["BÁO CÁO TỔNG HỢP DOANH THU VÀ THÀNH TIỀN TOÀN CỬA HÀNG NĂM 2025"],
            ["Mã GD", "Ngày giao dịch", "Số lượng", "Đơn giá", "Tổng cộng"],
            ["GD001", "2025-01-01", 10, 50000, 500000]
        ]
        assert HeaderDetector.detect_header_offset(rows) == 1

    def test_clean_column_names_whitespace_and_control(self):
        """Strips control chars (newlines, tabs) and collapses consecutive whitespace."""
        raw_cols = [" Mã\nđơn ", "Tên\r\nkhách ", "\tSố\t lượng\t", "Thành   tiền"]
        cleaned = HeaderDetector.clean_column_names(raw_cols)
        assert cleaned == ["Mã đơn", "Tên khách", "Số lượng", "Thành tiền"]

    def test_clean_column_names_quotes(self):
        """Removes SQL-unfriendly quotes from column headers."""
        raw_cols = ['"Mã hóa đơn"', "'Tên khách'", '`Đơn giá`', '"Thành tiền"']
        cleaned = HeaderDetector.clean_column_names(raw_cols)
        assert cleaned == ["Mã hóa đơn", "Tên khách", "Đơn giá", "Thành tiền"]

    def test_clean_column_names_unnamed_and_empty(self):
        """Converts empty, None, or Unnamed headers into safe col_i names."""
        raw_cols = [None, "", "   ", "Unnamed: 3", "unnamed: 4", "Hợp lệ"]
        cleaned = HeaderDetector.clean_column_names(raw_cols)
        assert cleaned == ["col_1", "col_2", "col_3", "col_4", "col_5", "Hợp lệ"]

    def test_clean_column_names_deduplication(self):
        """Disambiguates duplicate column headers by appending _2, _3."""
        raw_cols = ["Mã", "Tên", "Mã", "Giá", "Mã"]
        cleaned = HeaderDetector.clean_column_names(raw_cols)
        assert cleaned == ["Mã", "Tên", "Mã_2", "Giá", "Mã_3"]

    def test_clean_column_names_case_insensitive_deduplication(self):
        """Case-insensitively deduplicates columns to prevent SQL/DuckDB conflicts."""
        raw_cols = ["Đơn giá", "đơn giá", "ĐƠN GIÁ"]
        cleaned = HeaderDetector.clean_column_names(raw_cols)
        assert cleaned == ["Đơn giá", "đơn giá_2", "ĐƠN GIÁ_3"]


# ==============================================================================
# 2. Test Suite: VNNormalizer
# ==============================================================================

class TestVNNormalizer:
    """Tests for Vietnamese numeric, currency, unit, and date normalization."""

    @pytest.mark.parametrize("input_val, expected", [
        ("1 ly", 1.0),
        ("2 hộp", 2.0),
        ("500g", 500.0),
        ("3 chai", 3.0),
        ("10 cái", 10.0),
        ("5 lon", 5.0),
        ("1.5 kg", 1.5),
        ("20tr", 20000000.0),
        ("100k", 100000.0),
        ("50000vnd", 50000.0),
        ("1000đ", 1000.0),
        ("1.5 triệu", 1500000.0),
        ("2 tỷ", 2000000000.0),
        ("50 ngàn", 50000.0),
        ("500 nghìn", 500000.0),
    ])
    def test_unit_and_currency_parsing(self, input_val, expected):
        res = VNNormalizer.parse_vn_number(input_val)
        assert res == pytest.approx(expected)

    @pytest.mark.parametrize("input_val, expected", [
        ("(15,000)", -15000.0),
        ("(15.000,50)", -15000.5),
        ("-25,000", -25000.0),
        ("(500k)", -500000.0),
        ("(2.5 triệu)", -2500000.0),
    ])
    def test_accounting_negatives(self, input_val, expected):
        res = VNNormalizer.parse_vn_number(input_val)
        assert res == pytest.approx(expected)

    @pytest.mark.parametrize("input_val, expected", [
        ("1.500.000,50", 1500000.5),
        ("1,500,000.50", 1500000.5),
        ("1.500.000", 1500000.0),
        ("1,500,000", 1500000.0),
        ("27,333", 27333.0),
        ("15%", 15.0),
        (12345, 12345.0),
        (99.9, 99.9),
    ])
    def test_numeric_delimiters_and_types(self, input_val, expected):
        res = VNNormalizer.parse_vn_number(input_val)
        assert res == pytest.approx(expected)

    @pytest.mark.parametrize("input_val", [None, "", "nan", "null", "none", "-", "N/A"])
    def test_numeric_nulls(self, input_val):
        assert VNNormalizer.parse_vn_number(input_val) is None

    @pytest.mark.parametrize("input_val, expected", [
        ("1 thg 6 2025", "2025-06-01"),
        ("15 tháng 8, 2024", "2024-08-15"),
        ("05 Tháng 12 2025", "2025-12-05"),
        ("01/06/2025", "2025-06-01"),
        ("1/6/2025", "2025-06-01"),
        ("31-12-2024", "2024-12-31"),
        ("2025-06-01", "2025-06-01"),
        ("2025-06-01 15:30:00", "2025-06-01"),
        (45717.0, "2025-03-01"),
        ("45717.0", "2025-03-01"),
        (45716.0, "2025-02-28"),
        (45321, "2024-01-30"),
        (datetime.date(2025, 6, 1), "2025-06-01"),
        (datetime.datetime(2025, 6, 1, 8, 30), "2025-06-01"),
    ])
    def test_date_parsing(self, input_val, expected):
        assert VNNormalizer.parse_vn_date(input_val) == expected

    @pytest.mark.parametrize("input_val", [None, "", "nan", "null", "none", "-", "không_phải_ngày"])
    def test_date_nulls(self, input_val):
        assert VNNormalizer.parse_vn_date(input_val) is None


# ==============================================================================
# 3. Test Suite: Summary Row Pruning
# ==============================================================================

class TestSummaryPruning:
    """Tests for DataCleaner.prune_summary_rows."""

    def test_prune_summary_rows_exact_keywords(self):
        """Removes exact matches of summary keywords."""
        df = pd.DataFrame({
            "Mã bill": ["HD01", "HD02", np.nan, "HD03", np.nan],
            "Tên khách": ["Anh A", "Chị B", "Tổng cộng", "Anh C", "Cộng tiền"],
            "Thành tiền": [10000, 20000, 30000, 15000, 15000]
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df)
        assert pruned == 2
        assert len(cleaned) == 3
        assert list(cleaned["Mã bill"]) == ["HD01", "HD02", "HD03"]

    def test_prune_summary_rows_substrings(self):
        """Removes rows matching summary phrases with dates or descriptions."""
        df = pd.DataFrame({
            "Mã bill": ["HD01", np.nan, "HD02", np.nan],
            "Diễn giải": ["Bán lẻ", "Cộng ngày 01/05/2025", "Bán sỉ", "Grand Total: 100tr"],
            "Tiền": [50000, 50000, 150000, 200000]
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df)
        assert pruned == 2
        assert len(cleaned) == 2
        assert list(cleaned["Mã bill"]) == ["HD01", "HD02"]

    def test_prune_summary_rows_null_key_id_trap(self):
        """Specifically verifies the biz_110 trap pattern: NULL invoice ID on summary rows."""
        df = pd.DataFrame({
            "Mã bill": ["BILL01", np.nan, "BILL02"],
            "Bên mua": ["Khách A", "Cộng ngày 15/06/2025", "Khách B"],
            "TongTien": [100000, 100000, 200000]
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã bill"])
        assert pruned == 1
        assert len(cleaned) == 2
        assert list(cleaned["Mã bill"]) == ["BILL01", "BILL02"]

    def test_prune_summary_rows_clean_table(self):
        """Verifies clean tables remain 100% conserved with pruned_count == 0."""
        df = pd.DataFrame({
            "Mã bill": ["HD01", "HD02", "HD03"],
            "Tên": ["A", "B", "C"],
            "Tiền": [100, 200, 300]
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df)
        assert pruned == 0
        assert len(cleaned) == 3


# ==============================================================================
# 4. Test Suite: Forward Fill on Merged Excel Orders
# ==============================================================================

class TestForwardFill:
    """Tests for DataCleaner.apply_forward_fill."""

    def test_apply_forward_fill_excel_merged_cells(self):
        """Propagates invoice header fields across multi-item lines."""
        df = pd.DataFrame({
            "Mã hóa đơn": ["HD01", np.nan, "HD02", np.nan, np.nan],
            "Ngày bán": ["2025-01-01", np.nan, "2025-01-02", np.nan, np.nan],
            "Tên khách hàng": ["Nguyễn A", np.nan, "Trần B", np.nan, np.nan],
            "Tên hàng": ["Áo", "Quần", "Nón", "Áo", "Vớ"],
            "Số lượng": [1, 2, 1, 1, 3],
        })
        filled, applied = DataCleaner.apply_forward_fill(df)
        assert applied is True
        assert list(filled["Mã hóa đơn"]) == ["HD01", "HD01", "HD02", "HD02", "HD02"]
        assert list(filled["Ngày bán"]) == ["2025-01-01", "2025-01-01", "2025-01-02", "2025-01-02", "2025-01-02"]
        assert list(filled["Tên khách hàng"]) == ["Nguyễn A", "Nguyễn A", "Trần B", "Trần B", "Trần B"]
        # Detail columns MUST NOT be altered
        assert list(filled["Tên hàng"]) == ["Áo", "Quần", "Nón", "Áo", "Vớ"]

    def test_apply_forward_fill_no_target_cols(self):
        """Returns applied=False when no header columns match."""
        df = pd.DataFrame({
            "Sản phẩm": ["A", "B"],
            "Giá": [10, 20]
        })
        filled, applied = DataCleaner.apply_forward_fill(df)
        assert applied is False
        assert len(filled) == 2


# ==============================================================================
# 5. Test Suite: Multi-Sheet Temporal Auto-Union
# ==============================================================================

class TestMultiSheetTemporalConsolidation:
    """Tests for automatic consolidation of partitioned monthly sheets."""

    def test_consolidate_monthly_tables_synthetic(self):
        """Auto-unions tables matching monthly patterns and adds source tracking."""
        dfs = {
            "BanHang_T01_2025": pd.DataFrame({"Mã": ["A1"], "Tiền": [100]}),
            "BanHang_T02_2025": pd.DataFrame({"Mã": ["A2"], "Tiền": [200]}),
            "BanHang_T03_2025": pd.DataFrame({"Mã": ["A3"], "Tiền": [300]}),
            "DanhMuc_SanPham": pd.DataFrame({"Mã": ["P1"], "Tên": ["Bánh"]}),
        }
        cleaner = DataCleaner(dfs)
        cleaned = cleaner.clean_all()

        assert "_consolidated_monthly_sales" in cleaned
        consolidated = cleaned["_consolidated_monthly_sales"]
        assert len(consolidated) == 3
        assert list(consolidated["_source_month"]) == [1, 2, 3]
        # Catalog table must remain separate
        assert "DanhMuc_SanPham" in cleaned
        assert len(cleaned["DanhMuc_SanPham"]) == 1

    def test_consolidate_monthly_pattern_ignores_sheet1(self):
        """Guarantees catalog tables with generic 'Sheet1' are not mistaken for monthly sales."""
        dfs = {
            "TonKho__Sheet1": pd.DataFrame({"Mã": ["P1"], "Tồn": [50]}),
            "BangGia__Sheet1": pd.DataFrame({"Mã": ["P1"], "Giá": [100]}),
        }
        cleaner = DataCleaner(dfs)
        cleaned = cleaner.clean_all()
        assert "_consolidated_monthly_sales" not in cleaned


# ==============================================================================
# 6. Test Suite: End-to-End Integration & Auditor Verification on biz_110
# ==============================================================================

class TestCleanerIntegrationBiz110:
    """Full invariant and audit verification using raw biz_110 data."""

    @pytest.fixture
    def biz110_raw(self):
        path = os.path.join(REPO_ROOT, "train", "data", "biz_110", "danh_sach_hoa_don.csv")
        if not os.path.exists(path):
            pytest.skip(f"biz_110 data file not found at {path}")
        return pd.read_csv(path)

    def test_biz110_pruning_and_auditing(self, biz110_raw):
        """
        Validates that cleaning biz_110:
        1. Starts with 29,317 rows.
        2. Prunes exactly 429 'Cộng ngày' trap rows.
        3. Leaves exactly 28,888 clean rows.
        4. Passes 100% of DataQualityAuditor checks (leakage, row integrity, schema contract).
        """
        orig_count = len(biz110_raw)
        assert orig_count == 29317, f"Expected 29,317 raw rows, got {orig_count}"

        # Clean single table
        cleaned_df = DataCleaner.clean_single_table("danh_sach_hoa_don", biz110_raw, is_excel=False)
        cleaned_count = len(cleaned_df)
        pruned_count = orig_count - cleaned_count

        assert pruned_count == 429, f"Expected exactly 429 summary rows pruned, got {pruned_count}"
        assert cleaned_count == 28888, f"Expected exactly 28,888 clean rows, got {cleaned_count}"

        stats = {
            "original_rows": orig_count,
            "cleaned_rows": cleaned_count,
            "summary_rows_pruned": pruned_count,
            "empty_rows_dropped": 0
        }

        # Table-level invariant audit
        audit_res = DataQualityAuditor.audit_table("danh_sach_hoa_don", cleaned_df, stats)
        assert audit_res["all_passed"] is True, f"Table audit failed: {audit_res}"
        assert audit_res["checks"]["zero_leakage"]["leaked_rows"] == 0
        assert audit_res["checks"]["row_integrity"]["discrepancy"] == 0
        assert audit_res["checks"]["schema_contract"]["passed"] is True

        # Shop-level composite audit
        shop_res = DataQualityAuditor.audit_shop("biz_110", {"danh_sach_hoa_don": cleaned_df}, {"danh_sach_hoa_don": stats})
        assert shop_res["all_passed"] is True
        assert shop_res["status"] == "PASS"
        assert shop_res["total_original_rows"] == 29317
        assert shop_res["total_cleaned_rows"] == 28888
        assert shop_res["total_pruned_rows"] == 429
        assert shop_res["total_leaked_rows"] == 0


# ==============================================================================
# 7. Test Suite: Remediation Verifications (Milestone 2 Defect Fixes)
# ==============================================================================

class TestRemediationDefects:
    """Verifies that all 5 remediated defects are robustly covered by unit tests."""

    def test_remediation_duplicate_column_collision(self):
        """HeaderDetector prevents column collisions when numbered headers exist."""
        cols = ["col", "col", "col_2"]
        cleaned = HeaderDetector.clean_column_names(cols)
        assert len(cleaned) == 3
        assert len(set(cleaned)) == 3
        assert cleaned == ["col", "col_2", "col_2_2"]

        cols2 = ["item", "item_2", "item"]
        cleaned2 = HeaderDetector.clean_column_names(cols2)
        assert len(cleaned2) == 3
        assert len(set(cleaned2)) == 3
        assert cleaned2 == ["item", "item_2", "item_3"]

    def test_remediation_scientific_notation_accuracy(self):
        """VNNormalizer parses scientific notation without 10x dot-thousands inflation."""
        assert VNNormalizer.parse_vn_number("1.2e5") == pytest.approx(120000.0)
        assert VNNormalizer.parse_vn_number("2.5E4") == pytest.approx(25000.0)
        assert VNNormalizer.parse_vn_number("1.5e3") == pytest.approx(1500.0)
        assert VNNormalizer.parse_vn_number("1,2e5") == pytest.approx(120000.0)
        assert VNNormalizer.parse_vn_number("1e6") == pytest.approx(1000000.0)

    def test_remediation_key_id_cols_logic_protection(self):
        """prune_summary_rows does not delete genuine orders with valid IDs matching summary words."""
        df = pd.DataFrame({
            "Mã đơn": ["HD001", "HD002", None, ""],
            "Ghi chú": [
                "Khách yêu cầu tính tổng cộng tiền",
                "Đơn hàng bình thường",
                "Cộng ngày 01/01/2025",
                "Tổng cộng cuối ngày",
            ],
            "Doanh số": [500000, 200000, 700000, 1000000],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã đơn"])
        assert pruned == 2
        assert len(cleaned) == 2
        assert list(cleaned["Mã đơn"]) == ["HD001", "HD002"]

    def test_remediation_excel_title_banner_offset(self):
        """clean_single_table promotes true header row when row 0 is an Excel title banner."""
        df = pd.DataFrame([
            ["Mã đơn", "Ngày lập", "Khách hàng", "Số tiền"],
            ["HD01", "2025-01-01", "Khách A", "100,000"],
            ["HD02", "2025-01-02", "Khách B", "200,000"],
        ], columns=["BÁO CÁO DOANH SỐ CHI TIẾT NĂM 2025", "Unnamed: 1", "Unnamed: 2", "Unnamed: 3"])

        cleaned = DataCleaner.clean_single_table("report", df, is_excel=True)
        assert "BÁO CÁO DOANH SỐ CHI TIẾT NĂM 2025" not in cleaned.columns
        assert "Mã đơn" in cleaned.columns
        assert len(cleaned) == 2
        assert list(cleaned["Mã đơn"]) == ["HD01", "HD02"]

    def test_remediation_hour_and_shift_preservation(self):
        """clean_single_table preserves _hour and computes correct _shift from timestamps."""
        df = pd.DataFrame({
            "Mã đơn": ["ORD1", "ORD2", "ORD3", "ORD4"],
            "Ngày": [
                "2025-01-01 08:30:00",
                "2025-01-01 15:00:00",
                "2025-01-02 23:00:00",
                "2025-01-03 05:00:00",
            ],
            "Tiền": [100000, 200000, 150000, 300000],
        })
        cleaned = DataCleaner.clean_single_table("orders", df, is_excel=False)
        assert "_hour" in cleaned.columns
        assert "_shift" in cleaned.columns

        # 08:30:00 -> hour 8, morning (6-14)
        assert cleaned.loc[0, "_hour"] == 8
        assert cleaned.loc[0, "_shift"] == "morning"

        # 15:00:00 -> hour 15, afternoon (14-22)
        assert cleaned.loc[1, "_hour"] == 15
        assert cleaned.loc[1, "_shift"] == "afternoon"

        # 23:00:00 -> hour 23, other
        assert cleaned.loc[2, "_hour"] == 23
        assert cleaned.loc[2, "_shift"] == "other"

        # 05:00:00 -> hour 5, other
        assert cleaned.loc[3, "_hour"] == 5
        assert cleaned.loc[3, "_shift"] == "other"

    def test_clean_single_table_auto_detect_id_cols_protects_orders(self):
        """clean_single_table auto-detects key ID columns to protect valid orders with summary keywords."""
        df = pd.DataFrame({
            "Mã đơn hàng": ["HD001", "HD002"],
            "Ghi chú": ["Khách nhờ tính tổng cộng", "Giao bình thường"],
            "Tổng tiền": [50000.0, 75000.0],
        })
        cleaned = DataCleaner.clean_single_table("sales_notes", df)
        assert len(cleaned) == 2, f"Genuine order HD001 must not be deleted! Surviving: {len(cleaned)}"
        assert list(cleaned["Mã đơn hàng"]) == ["HD001", "HD002"]

    def test_prune_summary_rows_uppercase_null_strings(self):
        """prune_summary_rows prunes trap summary rows even with uppercase null strings like NULL, NaN, None."""
        df = pd.DataFrame({
            "Mã đơn": ["", "  ", "nan", "None", "null", "NaN", "NULL", "n/a", "na", "-"],
            "Mô tả": [
                "Tổng cộng", "Cộng ngày", "tổng cộng", "cộng ngày",
                "total", "grand total", "tổng cộng", "Tổng cộng", "Cộng", "Total"
            ],
            "Số tiền": [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df, key_id_cols=["Mã đơn"])
        assert pruned == 10, f"Expected all 10 summary rows pruned, got {pruned}. Surviving: {cleaned['Mã đơn'].tolist()}"
        assert len(cleaned) == 0

    def test_clean_single_table_iso_date_no_user_warning(self):
        """clean_single_table parses ISO date timestamps with format='mixed' without raising UserWarning."""
        import warnings
        df = pd.DataFrame({
            "Mã đơn": ["HD01", "HD02"],
            "Ngày": ["2025-05-15 10:30:00", "2025-11-20"],
            "Tiền": [10000.0, 25000.0],
        })
        with warnings.catch_warnings(record=True) as recorded_warnings:
            warnings.simplefilter("always")
            cleaned = DataCleaner.clean_single_table("sales_iso", df)
            user_warnings = [
                w for w in recorded_warnings
                if issubclass(w.category, UserWarning) and "dayfirst" in str(w.message).lower()
            ]
            assert len(user_warnings) == 0, (
                f"clean_single_table emitted {len(user_warnings)} UserWarning: "
                f"{user_warnings[0].message if user_warnings else ''}"
            )
        assert len(cleaned) == 2
        assert "_date_str" in cleaned.columns
        assert list(cleaned["_date_str"]) == ["2025-05-15", "2025-11-20"]

    def test_remediation_iter4_alphanumeric_ids_and_text_preserved(self):
        """clean_single_table preserves alphanumeric IDs, notes, and statuses matching short tokens."""
        df = pd.DataFrame({
            "Mã phiếu thu": ["PAY000001", "PAY000002"],
            "Số phiếu": ["ORD000001", "ORD000002"],
            "Mã phiếu nhập": ["PN00001", "PN00002"],
            "Trạng thái phiếu": ["Đã nhập hàng", "Hoàn tất"],
            "Mã giao dịch": ["TXN-001", "TXN-002"],
            "Note": ["Khách hẹn giao sau", "Ghi chú đơn đặc biệt"],
            "dien_giai": ["Bán lẻ linh kiện", "Bán sỉ thiết bị"],
            "cong_ty": ["Công ty Cổ phần Alpha", "Công ty TNHH Beta"],
            "Số lượng": ["2", "5"],
            "Số tiền": ["100000", "250000"],
        })
        cleaned = DataCleaner.clean_single_table("biz_multi_cols", df)
        assert len(cleaned) == 2
        # Text/ID columns must retain their non-null string values
        assert list(cleaned["Mã phiếu thu"]) == ["PAY000001", "PAY000002"]
        assert list(cleaned["Số phiếu"]) == ["ORD000001", "ORD000002"]
        assert list(cleaned["Mã phiếu nhập"]) == ["PN00001", "PN00002"]
        assert list(cleaned["Trạng thái phiếu"]) == ["Đã nhập hàng", "Hoàn tất"]
        assert list(cleaned["Mã giao dịch"]) == ["TXN-001", "TXN-002"]
        assert list(cleaned["Note"]) == ["Khách hẹn giao sau", "Ghi chú đơn đặc biệt"]
        assert list(cleaned["dien_giai"]) == ["Bán lẻ linh kiện", "Bán sỉ thiết bị"]
        assert list(cleaned["cong_ty"]) == ["Công ty Cổ phần Alpha", "Công ty TNHH Beta"]
        # Numeric columns must be parsed as float
        assert pd.api.types.is_float_dtype(cleaned["Số lượng"])
        assert list(cleaned["Số lượng"]) == [2.0, 5.0]
        assert pd.api.types.is_float_dtype(cleaned["Số tiền"])
        assert list(cleaned["Số tiền"]) == [100000.0, 250000.0]

    def test_remediation_iter4_english_invoice_identifiers_protected(self):
        """id_candidates recognizes english identifiers (invoice_no, order_num, etc.) protecting valid orders."""
        df = pd.DataFrame({
            "invoice_no": ["INV-001", "INV-002"],
            "customer": ["Alice", "Bob"],
            "notes": ["Khách nhờ tính tổng cộng", "Giao hàng tận nơi"],
            "total": [50000.0, 75000.0],
        })
        cleaned = DataCleaner.clean_single_table("english_invoices", df)
        assert len(cleaned) == 2, f"Genuine order INV-001 must not be deleted! Surviving: {len(cleaned)}"
        assert list(cleaned["invoice_no"]) == ["INV-001", "INV-002"]
        assert list(cleaned["customer"]) == ["Alice", "Bob"]


