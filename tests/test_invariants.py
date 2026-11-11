# -*- coding: utf-8 -*-
"""
tests/test_invariants.py
========================
Automated Test Suite for DataQualityAuditor (src/data_prep/invariants.py).

Covers Milestone 1 Invariant Foundation requirements:
1. Row count conservation integrity (positive, negative, edge cases).
2. Schema contract validation (control characters, unnamed columns, residual units, clean schemas).
3. Zero summary row leakage detection (positive, negative, case sensitivity, non-capturing regex).
4. Direct verification against raw biz_110 data (detecting exactly 429 'Cộng ngày' trap rows).
5. Table-level and shop-level composite audits.

Run with:
    pytest tests/test_invariants.py -v
"""

import os
import sys
import pytest
import numpy as np
import pandas as pd

# Ensure repository root is on sys.path
def find_repo_root():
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


# ==============================================================================
# Fixtures & Test Data
# ==============================================================================

@pytest.fixture
def biz_110_raw_path():
    """Path to raw biz_110 danh_sach_hoa_don.csv file."""
    path = os.path.join(REPO_ROOT, "train", "data", "biz_110", "danh_sach_hoa_don.csv")
    if not os.path.exists(path):
        pytest.skip(f"biz_110 raw data not found at: {path}")
    return path


@pytest.fixture
def clean_orders_df():
    """A perfectly clean orders dataframe meeting all schema contracts."""
    return pd.DataFrame({
        "mã_đơn": ["ORD001", "ORD002", "ORD003", "ORD004"],
        "ngày_bán": ["2025-05-01", "2025-05-01", "2025-05-02", "2025-05-03"],
        "khách_hàng": ["Nguyễn Văn A", "Trần Thị B", "Lê Văn C", "Phạm Thị D"],
        "số_lượng": [2, 1, 5, 3],
        "đơn_giá": [25000.0, 50000.0, 15000.0, 30000.0],
        "thành_tiền": [50000.0, 50000.0, 75000.0, 90000.0],
    })


# ==============================================================================
# 1. Test Suite: Row Count Integrity
# ==============================================================================

class TestRowCountIntegrity:
    """Tests for DataQualityAuditor.check_row_count_integrity."""

    def test_row_count_integrity_exact_conservation(self):
        """Conservation holds: original == cleaned + pruned + empty_dropped."""
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=1000,
            cleaned_rows=950,
            pruned_rows=30,
            empty_dropped=20,
        )
        assert res["passed"] is True
        assert res["discrepancy"] == 0
        assert res["original_rows"] == 1000
        assert res["cleaned_rows"] == 950
        assert res["summary_rows_pruned"] == 30
        assert res["empty_rows_dropped"] == 20
        assert "PASS" in res["message"]

    def test_row_count_integrity_zero_pruned_and_dropped(self):
        """Clean dataset where no rows needed pruning or dropping."""
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=500,
            cleaned_rows=500,
            pruned_rows=0,
            empty_dropped=0,
        )
        assert res["passed"] is True
        assert res["discrepancy"] == 0

    def test_row_count_integrity_under_accounting_discrepancy(self):
        """Fails when rows are missing from accounting (discrepancy > 0)."""
        # Sum = 900 + 30 + 20 = 950 != 1000 (50 missing rows)
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=1000,
            cleaned_rows=900,
            pruned_rows=30,
            empty_dropped=20,
        )
        assert res["passed"] is False
        assert res["discrepancy"] == 50
        assert "FAIL" in res["message"]

    def test_row_count_integrity_over_accounting_discrepancy(self):
        """Fails when accounted rows exceed original count (phantom duplication, discrepancy < 0)."""
        # Sum = 1000 + 50 + 10 = 1060 != 1000 (-60 phantom rows)
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=1000,
            cleaned_rows=1000,
            pruned_rows=50,
            empty_dropped=10,
        )
        assert res["passed"] is False
        assert res["discrepancy"] == -60
        assert "FAIL" in res["message"]

    def test_row_count_integrity_all_pruned_or_dropped(self):
        """Edge case: all rows were summary or empty, cleaned_rows is 0."""
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=100,
            cleaned_rows=0,
            pruned_rows=80,
            empty_dropped=20,
        )
        assert res["passed"] is True
        assert res["discrepancy"] == 0

    def test_row_count_integrity_zero_rows_empty_table(self):
        """Edge case: original file was completely empty (0 rows)."""
        res = DataQualityAuditor.check_row_count_integrity(
            original_rows=0,
            cleaned_rows=0,
            pruned_rows=0,
            empty_dropped=0,
        )
        assert res["passed"] is True
        assert res["discrepancy"] == 0

    def test_row_count_integrity_dict_or_stats_input(self):
        """Auditor supports receiving stats dictionary or named arguments."""
        stats_dict = {
            "original_rows": 250,
            "cleaned_rows": 230,
            "summary_rows_pruned": 15,
            "empty_rows_dropped": 5,
        }
        res = DataQualityAuditor.check_row_count_integrity(stats_dict)
        assert res["passed"] is True
        assert res["discrepancy"] == 0


# ==============================================================================
# 2. Test Suite: Schema Contract Validation
# ==============================================================================

class TestSchemaContract:
    """Tests for DataQualityAuditor.check_schema_contract."""

    def test_schema_contract_clean_dataframe(self, clean_orders_df):
        """Passing case: clean columns and correct numeric/date types."""
        res = DataQualityAuditor.check_schema_contract(clean_orders_df)
        assert res["passed"] is True
        assert len(res["issues"]) == 0
        assert "PASS" in res["message"]

    def test_schema_contract_catches_control_characters_in_columns(self):
        """Catches newline, carriage return, and tab characters in column headers."""
        df = pd.DataFrame({
            "mã\nđơn": [1, 2],
            "ngày\rtạo": [3, 4],
            "tổng\ttiền": [5, 6],
            "hợp_lệ": [7, 8],
        })
        res = DataQualityAuditor.check_schema_contract(df)
        assert res["passed"] is False
        assert len(res["issues"]) >= 3
        assert any("mã\nđơn" in iss or "điều khiển" in iss for iss in res["issues"])
        assert any("ngày\rtạo" in iss or "điều khiển" in iss for iss in res["issues"])
        assert any("tổng\ttiền" in iss or "điều khiển" in iss for iss in res["issues"])

    def test_schema_contract_catches_unnamed_columns(self):
        """Catches unnamed columns generated by pandas unindexed headers."""
        df = pd.DataFrame({
            "Unnamed: 0": [1, 2],
            "unnamed: 1": ["A", "B"],
            "col_2": [10, 20],
            "mã_hàng": ["SP01", "SP02"],
        })
        res = DataQualityAuditor.check_schema_contract(df)
        assert res["passed"] is False
        assert any("Unnamed: 0" in iss or "unnamed" in iss.lower() for iss in res["issues"])

    def test_schema_contract_catches_residual_string_units(self):
        """Catches residual units ('1 ly', '2 hộp', '50k', '10.000 đ') in numeric columns."""
        df = pd.DataFrame({
            "Mã bill": ["B01", "B02", "B03"],
            "Số lượng": ["1 ly", "2 ly", "3 hộp"],
            "Đơn giá": ["25,000 đ", "30k", "50k"],
            "Thành tiền": ["25000", "60000", "150000"],  # valid strings of pure numbers or numeric
        })
        res = DataQualityAuditor.check_schema_contract(df)
        assert res["passed"] is False
        # Both "Số lượng" and "Đơn giá" must be flagged for lingering units
        issues_text = " ".join(res["issues"]).lower()
        assert "số lượng" in issues_text
        assert "đơn giá" in issues_text
        assert "dính chữ" in issues_text or "đơn vị" in issues_text

    def test_schema_contract_allows_numeric_with_nan(self):
        """Valid numeric column with NaN values does NOT fail schema contract."""
        df = pd.DataFrame({
            "mã_đơn": ["ORD01", "ORD02", "ORD03"],
            "thành_tiền": [10000.0, np.nan, 25000.0],
            "số_lượng": [1.0, 2.0, np.nan],
        })
        res = DataQualityAuditor.check_schema_contract(df)
        assert res["passed"] is True
        assert len(res["issues"]) == 0

    def test_schema_contract_non_numeric_columns_with_unit_words_pass(self):
        """Text columns (e.g. product names) with unit words like 'ly', 'hộp' must not trigger false positive."""
        df = pd.DataFrame({
            "mã_đơn": ["ORD01", "ORD02"],
            "tên_hàng": ["Trà sữa trân châu (ly lớn)", "Bánh ngọt (hộp 6 cái)"],
            "thành_tiền": [35000.0, 120000.0],
        })
        res = DataQualityAuditor.check_schema_contract(df)
        assert res["passed"] is True
        assert len(res["issues"]) == 0

    def test_schema_contract_empty_dataframe(self):
        """Empty DataFrame with valid headers passes schema check."""
        df = pd.DataFrame(columns=["mã_đơn", "ngày_bán", "thành_tiền"])
        res = DataQualityAuditor.check_schema_contract(df)
        assert res["passed"] is True
        assert len(res["issues"]) == 0


# ==============================================================================
# 3. Test Suite: Zero Summary Leakage Detection
# ==============================================================================

class TestZeroSummaryLeakage:
    """Tests for DataQualityAuditor.check_zero_summary_leakage."""

    def test_zero_summary_leakage_clean_data(self, clean_orders_df):
        """Passing case: clean table with 0 summary leakage."""
        res = DataQualityAuditor.check_zero_summary_leakage(clean_orders_df)
        assert res["passed"] is True
        assert res["leaked_rows"] == 0
        assert len(res["samples"]) == 0
        assert "PASS" in res["message"]

    def test_zero_summary_leakage_catches_cong_ngay(self):
        """Catches 'Cộng ngày' rows (as found in biz_110 trap rows)."""
        df = pd.DataFrame({
            "Mã bill": ["ORD001", "ORD002", np.nan],
            "Bên mua": ["Khách lẻ", "Nguyễn Văn B", "Cộng ngày 01/05/2025"],
            "TongTien": ["35,000", "50,000", "85,000"],
        })
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is False
        assert res["leaked_rows"] == 1
        assert len(res["samples"]) == 1
        assert "FAIL" in res["message"]

    def test_zero_summary_leakage_catches_tong_cong(self):
        """Catches 'Tổng cộng' summary rows."""
        df = pd.DataFrame({
            "Mặt hàng": ["Cà phê đen", "Bạc xỉu", "Tổng cộng"],
            "Doanh số": [50000, 70000, 120000],
        })
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is False
        assert res["leaked_rows"] == 1

    def test_zero_summary_leakage_catches_grand_total_case_insensitive(self):
        """Catches 'Grand Total' across mixed casings."""
        df = pd.DataFrame({
            "Khu vực": ["Miền Bắc", "Miền Nam", "Grand Total", "grand total", "GRAND TOTAL"],
            "Tiền": [100, 200, 300, 300, 300],
        })
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is False
        assert res["leaked_rows"] == 3

    def test_zero_summary_leakage_catches_cong_tien_and_monthly(self):
        """Catches 'Cộng tiền', 'Tổng tháng', 'Cộng tháng' keywords."""
        df = pd.DataFrame({
            "Ghi chú": ["Cộng tiền", "Tổng tháng 05/2025", "Cộng tháng 06/2025", "Giao hàng thành công"],
        })
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is False
        assert res["leaked_rows"] == 3

    def test_zero_summary_leakage_no_false_positives_for_legitimate_words(self):
        """Does not falsely trigger on words containing 'cộng' or 'tổng' in legitimate product names."""
        df = pd.DataFrame({
            "Món": ["Cà phê sữa đá cộng thêm đường", "Trà đào cộng trân châu trắng", "Tổng kho phân phối"],
            "Số lượng": [1, 2, 5],
        })
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is True
        assert res["leaked_rows"] == 0

    def test_zero_summary_leakage_empty_dataframe(self):
        """Empty DataFrame passes with 0 leakage."""
        df = pd.DataFrame(columns=["A", "B", "C"])
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is True
        assert res["leaked_rows"] == 0

    def test_zero_summary_leakage_handles_mixed_types_and_nans(self):
        """Robustness check against nulls, booleans, timestamps, and numbers."""
        df = pd.DataFrame({
            "int_col": [1, 2, 3],
            "float_col": [1.5, np.nan, 3.5],
            "bool_col": [True, False, True],
            "obj_col": [None, "Hàng hóa", np.nan],
        })
        res = DataQualityAuditor.check_zero_summary_leakage(df)
        assert res["passed"] is True
        assert res["leaked_rows"] == 0


# ==============================================================================
# 4. Test Suite: Verification Against Raw biz_110 Dataset
# ==============================================================================

class TestRawBiz110Data:
    """End-to-end invariant audit test against raw biz_110 data."""

    def test_biz_110_raw_detects_429_trap_rows(self, biz_110_raw_path):
        """
        Critical Milestone 1 Verification:
        Demonstrates that check_zero_summary_leakage detects exactly 429 trap rows
        in the raw biz_110/danh_sach_hoa_don.csv file.
        """
        raw_df = pd.read_csv(biz_110_raw_path)
        assert len(raw_df) == 29317, f"Expected 29,317 raw rows in biz_110, got {len(raw_df)}"

        res = DataQualityAuditor.check_zero_summary_leakage(raw_df)

        assert res["passed"] is False, "Raw biz_110 data should NOT pass zero_summary_leakage check!"
        assert res["leaked_rows"] == 429, f"Expected exactly 429 leaked trap rows, detected {res['leaked_rows']}"
        assert len(res["samples"]) > 0, "Expected leaked sample snippets in audit output"
        assert "FAIL" in res["message"]

    def test_biz_110_pruned_passes_all_invariants(self, biz_110_raw_path):
        """
        Simulate pruning the 429 summary rows in biz_110:
        1. Cleaned dataframe has 29,317 - 429 = 28,888 rows.
        2. check_zero_summary_leakage passes with 0 leaked rows.
        3. check_row_count_integrity passes with discrepancy == 0.
        """
        raw_df = pd.read_csv(biz_110_raw_path)
        original_count = len(raw_df)

        # Prune summary rows matching 'Cộng ngày'
        summary_mask = raw_df["Bên mua"].astype(str).str.contains(r"Cộng\s*ngày", case=False, na=False)
        pruned_count = int(summary_mask.sum())
        assert pruned_count == 429, f"Expected 429 summary rows pruned, got {pruned_count}"

        cleaned_df = raw_df[~summary_mask].copy()
        cleaned_count = len(cleaned_df)
        assert cleaned_count == 28888, f"Expected 28,888 cleaned rows, got {cleaned_count}"

        # 1. Verify zero leakage on cleaned table
        leakage_res = DataQualityAuditor.check_zero_summary_leakage(cleaned_df)
        assert leakage_res["passed"] is True
        assert leakage_res["leaked_rows"] == 0

        # 2. Verify row count conservation
        integrity_res = DataQualityAuditor.check_row_count_integrity(
            original_rows=original_count,
            cleaned_rows=cleaned_count,
            pruned_rows=pruned_count,
            empty_dropped=0,
        )
        assert integrity_res["passed"] is True
        assert integrity_res["discrepancy"] == 0


# ==============================================================================
# 5. Test Suite: Composite Table and Shop Audits
# ==============================================================================

class TestAuditTableAndShop:
    """Tests for composite DataQualityAuditor.audit_table and audit_shop methods."""

    def test_audit_table_full_pass(self, clean_orders_df):
        """A clean table with accurate cleaning stats passes all audits."""
        stats = {
            "original_rows": 4,
            "cleaned_rows": 4,
            "summary_rows_pruned": 0,
            "empty_rows_dropped": 0,
        }
        res = DataQualityAuditor.audit_table("orders", clean_orders_df, stats)
        assert res["table_name"] == "orders"
        assert res["all_passed"] is True
        assert res["checks"]["row_integrity"]["passed"] is True
        assert res["checks"]["schema_contract"]["passed"] is True
        assert res["checks"]["zero_leakage"]["passed"] is True

    def test_audit_table_fails_on_leakage(self):
        """audit_table reports all_passed=False if summary leakage is detected."""
        df = pd.DataFrame({
            "Mặt hàng": ["A", "Tổng cộng"],
            "Tiền": [10, 20],
        })
        stats = {"original_rows": 2, "cleaned_rows": 2, "summary_rows_pruned": 0, "empty_rows_dropped": 0}
        res = DataQualityAuditor.audit_table("bad_orders", df, stats)
        assert res["all_passed"] is False
        assert res["checks"]["zero_leakage"]["passed"] is False

    def test_audit_shop_aggregates_multiple_tables(self, clean_orders_df):
        """audit_shop runs across multiple tables and aggregates pass/fail status."""
        tables = {
            "orders": clean_orders_df,
            "products": pd.DataFrame({"mã_sp": ["SP1", "SP2"], "tên_sp": ["Bút", "Thước"]}),
        }
        shop_stats = {
            "orders": {"original_rows": 4, "cleaned_rows": 4, "summary_rows_pruned": 0, "empty_rows_dropped": 0},
            "products": {"original_rows": 2, "cleaned_rows": 2, "summary_rows_pruned": 0, "empty_rows_dropped": 0},
        }
        res = DataQualityAuditor.audit_shop("biz_test", tables, shop_stats)
        assert res["business_id"] == "biz_test"
        assert res["all_passed"] is True
        assert res["total_tables"] == 2
        assert "orders" in res["tables"]
        assert "products" in res["tables"]


if __name__ == "__main__":
    pytest.main(["-v", __file__])
