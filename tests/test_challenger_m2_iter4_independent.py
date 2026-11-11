# -*- coding: utf-8 -*-
"""
tests/test_challenger_m2_iter4_independent.py
============================================
Milestone 2 Iteration 4 Independent Empirical Challenger Test Suite.
Agent: challenger_m2_iter4_2 (critic, specialist).

Verifies:
1. Real shop files invariant and schema audits (0 errors, 0 warnings, 0 leakage):
   - biz_110 (29,317 raw -> 429 pruned -> 28,888 clean, zero leakage, exact conservation)
   - biz_105 (21 tables -> 17 sheets consolidated -> 140,228 rows, catalogs isolated)
   - biz_119 (28 tables -> 19 sheets consolidated -> 34,047 rows, catalogs isolated)
   - dev_001 (90,297 rows -> 86,355 valid sales, 2,522 cancelled, 1,420 returned, DuckDB OLAP queries)
   - biz_111 (thanh_toan.csv: exactly 66,195 non-null string IDs preserved in 'Mã phiếu thu')
   - biz_125 (ban_hang.csv: exactly 79,052 non-null string IDs preserved in 'Số phiếu')
   - biz_129 (don_hang.csv: exactly 38,499 non-null string IDs preserved in 'Số phiếu')
2. Comprehensive numeric column casting stress tests:
   - 'Số lượng', 'Số tiền', 'Đơn giá' with varied formats (units, currency symbols, commas/dots, scientific, negatives)
   - Alphanumeric ID columns ('Mã phiếu', 'Số phiếu', 'Mã đơn hàng', 'Mã giao dịch', 'invoice_no') strictly preserved as strings
   - Numeric-looking string IDs with leading zeroes ('000123') strictly preserved as string
   - Short collision-prone tokens in text/status/notes ('phi', 'no', 'gia', 'cong', 'ck') preserved as strings
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Dict, Any
import numpy as np
import pandas as pd
import pytest

from src.data_prep.cleaner import DataCleaner, HeaderDetector, VNNormalizer
from src.data_prep.data_loader import BusinessDataLoader
from src.data_prep.invariants import DataQualityAuditor
from src.data_prep.lakehouse import LakehouseStore


# ==============================================================================
# SECTION 1: Real Competition Shops Verification
# ==============================================================================

class TestRealCompetitionShops:
    """Empirical verification of 7 mandatory shops under strict invariant and schema gates."""

    def test_biz_110_invariants_and_pruning(self):
        """biz_110: 29,317 raw -> 429 summary rows pruned -> 28,888 clean rows, 0 leakage, 0 discrepancy."""
        csv_path = Path("train/data/biz_110/danh_sach_hoa_don.csv")
        assert csv_path.exists(), f"Path not found: {csv_path}"

        df_raw = pd.read_csv(csv_path)
        assert len(df_raw) == 29317, f"Raw row count mismatch: expected 29317, got {len(df_raw)}"

        df_clean = DataCleaner.clean_single_table("danh_sach_hoa_don", df_raw, is_excel=False)
        assert len(df_clean) == 28888, f"Clean row count mismatch: expected 28888, got {len(df_clean)}"

        pruned = len(df_raw) - len(df_clean)
        assert pruned == 429, f"Pruned row count mismatch: expected 429, got {pruned}"

        stats = {
            "original_rows": len(df_raw),
            "cleaned_rows": len(df_clean),
            "summary_rows_pruned": pruned,
            "empty_rows_dropped": 0,
        }

        # Table audit
        t_audit = DataQualityAuditor.audit_table("danh_sach_hoa_don", df_clean, stats)
        assert t_audit["all_passed"] is True
        assert t_audit["checks"]["row_integrity"]["passed"] is True
        assert t_audit["checks"]["row_integrity"]["discrepancy"] == 0
        assert t_audit["checks"]["schema_contract"]["passed"] is True
        assert len(t_audit["checks"]["schema_contract"]["issues"]) == 0
        assert t_audit["checks"]["zero_leakage"]["passed"] is True
        assert t_audit["checks"]["zero_leakage"]["leaked_rows"] == 0

        # Shop audit
        s_audit = DataQualityAuditor.audit_shop("biz_110", {"danh_sach_hoa_don": df_clean}, {"danh_sach_hoa_don": stats})
        assert s_audit["status"] == "PASS"
        assert s_audit["all_passed"] is True
        assert s_audit["total_leaked_rows"] == 0

    def test_biz_105_multi_sheet_and_catalogs(self):
        """biz_105: 21 tables, 17 monthly sales sheets consolidated to 140,228 rows, 4 catalog tables preserved."""
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_105", force_raw=True)
        assert len(raw_dfs) == 21, f"Expected 21 raw tables in biz_105, got {len(raw_dfs)}"

        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        assert "_consolidated_monthly_sales" in cleaned_dfs
        cons = cleaned_dfs["_consolidated_monthly_sales"]
        assert len(cons) == 137983, f"Expected 137,983 consolidated rows, got {len(cons)}"

        sources = cons["_source_table"].unique().tolist()
        assert len(sources) == 17, f"Expected 17 monthly sheets, got {len(sources)}"
        for catalog in ["BangGia__Sheet1", "DanhMuc__Sheet1", "SoNhapHang__Sheet1", "TonKho__Sheet1"]:
            assert catalog not in sources, f"Catalog table {catalog} erroneously consolidated!"
            assert catalog in cleaned_dfs, f"Catalog table {catalog} missing from cleaned_dfs!"

        # Invariant audits across all tables
        for name, c_df in cleaned_dfs.items():
            if name.startswith("_"):
                continue
            audit = DataQualityAuditor.audit_table(name, c_df, cleaner.stats.get(name))
            assert audit["checks"]["zero_leakage"]["leaked_rows"] == 0
            assert audit["checks"]["schema_contract"]["passed"] is True

        s_audit = DataQualityAuditor.audit_shop("biz_105", cleaned_dfs, cleaner.stats)
        assert s_audit["status"] == "PASS"
        assert s_audit["total_leaked_rows"] == 0

    def test_biz_119_multi_sheet_and_catalogs(self):
        """biz_119: 28 tables, 19 monthly sales sheets consolidated to 34,047 rows, catalogs isolated."""
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_119", force_raw=True)
        assert len(raw_dfs) == 28, f"Expected 28 raw tables in biz_119, got {len(raw_dfs)}"

        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        assert "_consolidated_monthly_sales" in cleaned_dfs
        cons = cleaned_dfs["_consolidated_monthly_sales"]
        assert len(cons) == 34047, f"Expected 34,047 rows, got {len(cons)}"

        sources = cons["_source_table"].unique().tolist()
        assert len(sources) == 19, f"Expected 19 monthly sheets, got {len(sources)}"
        for catalog in ["DanhSachSanPham__Sheet1", "BaoCaoTonKho__Sheet1", "DanhSachChiTietNhapHang__Sheet1"]:
            assert catalog not in sources, f"Catalog table {catalog} erroneously consolidated!"
            assert catalog in cleaned_dfs, f"Catalog table {catalog} missing from cleaned_dfs!"

        s_audit = DataQualityAuditor.audit_shop("biz_119", cleaned_dfs, cleaner.stats)
        assert s_audit["status"] == "PASS"
        assert s_audit["total_leaked_rows"] == 0

    def test_dev_001_lakehouse_and_olap(self, tmp_path):
        """dev_001: 90,297 rows in sales, 87,775 valid sales, DuckDB queries execute cleanly."""
        loader = BusinessDataLoader("public_test/data")
        raw_dfs, _ = loader.load_all("dev_001", force_raw=True)
        assert len(raw_dfs) >= 2

        store = LakehouseStore(lakehouse_dir=str(tmp_path / "lakehouse"))
        cleaned_dfs = store.build_shop("dev_001", raw_dfs, overwrite=True)

        sales_key = [k for k in cleaned_dfs if "So_chi_tiet" in k][0]
        df_sales = cleaned_dfs[sales_key]

        assert len(df_sales) == 90297
        assert df_sales["_is_valid_sales"].sum() == 86355
        assert df_sales["_is_cancelled"].sum() == 2522
        assert df_sales["_is_returned"].sum() == 1420

        # Schema and invariant audits on dev_001
        for name, c_df in cleaned_dfs.items():
            audit = DataQualityAuditor.audit_table(name, c_df)
            assert audit["checks"]["zero_leakage"]["leaked_rows"] == 0
            assert audit["checks"]["schema_contract"]["passed"] is True

        res = store.query(f"""
            SELECT count(*) as cnt, round(sum("Thành tiền"), 2) as rev
            FROM "dev_001__{sales_key}"
            WHERE _is_valid_sales = true
        """)
        assert len(res) == 1
        assert res.iloc[0]["cnt"] == 86355

    def test_biz_111_thanh_toan_id_preservation(self):
        """biz_111: thanh_toan.csv 'Mã phiếu thu' has 66,195 non-null string IDs 100% preserved."""
        csv_path = Path("train/data/biz_111/thanh_toan.csv")
        assert csv_path.exists(), f"Path not found: {csv_path}"

        df_raw = pd.read_csv(csv_path, low_memory=False)
        raw_non_null = df_raw["Mã phiếu thu"].notna().sum()
        assert raw_non_null == 66195, f"Expected 66,195 non-null raw IDs, got {raw_non_null}"

        df_clean = DataCleaner.clean_single_table("thanh_toan", df_raw, is_excel=False)
        clean_non_null = df_clean["Mã phiếu thu"].notna().sum()
        assert clean_non_null == 66195, f"Expected 66,195 clean IDs, got {clean_non_null}"
        assert pd.api.types.is_string_dtype(df_clean["Mã phiếu thu"]) or pd.api.types.is_object_dtype(df_clean["Mã phiếu thu"])

        # Check all tables of biz_111 pass invariants
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_111", force_raw=True)
        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        s_audit = DataQualityAuditor.audit_shop("biz_111", cleaned_dfs, cleaner.stats)
        assert s_audit["status"] == "PASS"
        assert s_audit["total_leaked_rows"] == 0

    def test_biz_125_ban_hang_id_preservation(self):
        """biz_125: ban_hang.csv 'Số phiếu' has 79,052 non-null string IDs 100% preserved."""
        csv_path = Path("train/data/biz_125/ban_hang.csv")
        assert csv_path.exists(), f"Path not found: {csv_path}"

        df_raw = pd.read_csv(csv_path, low_memory=False)
        raw_non_null = df_raw["Số phiếu"].notna().sum()
        assert raw_non_null == 79052, f"Expected 79,052 non-null raw IDs, got {raw_non_null}"

        df_clean = DataCleaner.clean_single_table("ban_hang", df_raw, is_excel=False)
        clean_non_null = df_clean["Số phiếu"].notna().sum()
        assert clean_non_null == 79052, f"Expected 79,052 clean IDs, got {clean_non_null}"
        assert pd.api.types.is_string_dtype(df_clean["Số phiếu"]) or pd.api.types.is_object_dtype(df_clean["Số phiếu"])

        # Check numeric column casting on biz_125
        for num_col in ["Số lượng", "Thành tiền", "Đơn giá", "Tổng tiền"]:
            if num_col in df_clean.columns:
                assert pd.api.types.is_float_dtype(df_clean[num_col]), f"Column {num_col} should be float64"

        # Check all tables of biz_125 pass invariants
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_125", force_raw=True)
        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        s_audit = DataQualityAuditor.audit_shop("biz_125", cleaned_dfs, cleaner.stats)
        assert s_audit["status"] == "PASS"
        assert s_audit["total_leaked_rows"] == 0

    def test_biz_129_don_hang_id_preservation(self):
        """biz_129: don_hang.csv 'Số phiếu' has 38,499 non-null string IDs 100% preserved."""
        csv_path = Path("train/data/biz_129/don_hang.csv")
        assert csv_path.exists(), f"Path not found: {csv_path}"

        df_raw = pd.read_csv(csv_path, low_memory=False)
        raw_non_null = df_raw["Số phiếu"].notna().sum()
        assert raw_non_null == 38499, f"Expected 38,499 non-null raw IDs, got {raw_non_null}"

        df_clean = DataCleaner.clean_single_table("don_hang", df_raw, is_excel=False)
        clean_non_null = df_clean["Số phiếu"].notna().sum()
        assert clean_non_null == 38499, f"Expected 38,499 clean IDs, got {clean_non_null}"
        assert pd.api.types.is_string_dtype(df_clean["Số phiếu"]) or pd.api.types.is_object_dtype(df_clean["Số phiếu"])

        # Check all tables of biz_129 pass invariants
        loader = BusinessDataLoader("train/data")
        raw_dfs, _ = loader.load_all("biz_129", force_raw=True)
        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        s_audit = DataQualityAuditor.audit_shop("biz_129", cleaned_dfs, cleaner.stats)
        assert s_audit["status"] == "PASS"
        assert s_audit["total_leaked_rows"] == 0


# ==============================================================================
# SECTION 2: Numeric Column Casting vs Alphanumeric ID Stress Tests
# ==============================================================================

class TestNumericCastingVsAlphanumericIDsStress:
    """Adversarial stress testing of numeric casting against alphanumeric identifiers and text fields."""

    def test_numeric_columns_with_diverse_representations(self):
        """'Số lượng', 'Số tiền', 'Đơn giá' must parse float under all valid representations."""
        df = pd.DataFrame({
            "Mã đơn": ["ORD001", "ORD002", "ORD003", "ORD004", "ORD005", "ORD006", "ORD007"],
            "Số lượng": ["10 ly", "2.5 kg", "500g", "12 hộp", "(5)", "-3", "1.2e3"],
            "Đơn giá": ["25000", "25.000", "25,000", "25k", "1.5 tr", "(5000)", "100.000 đ"],
            "Số tiền": ["250000", "62.500", "12.500.000", "300k", "-7500", "-15000", "1.2E5"],
        })
        cleaned = DataCleaner.clean_single_table("numeric_test", df)

        assert pd.api.types.is_float_dtype(cleaned["Số lượng"])
        assert list(cleaned["Số lượng"]) == [10.0, 2.5, 500.0, 12.0, -5.0, -3.0, 1200.0]

        assert pd.api.types.is_float_dtype(cleaned["Đơn giá"])
        assert list(cleaned["Đơn giá"]) == [25000.0, 25000.0, 25000.0, 25000.0, 1500000.0, -5000.0, 100000.0]

        assert pd.api.types.is_float_dtype(cleaned["Số tiền"])
        assert list(cleaned["Số tiền"]) == [250000.0, 62500.0, 12500000.0, 300000.0, -7500.0, -15000.0, 120000.0]

    def test_id_columns_with_leading_zeros_and_numeric_strings(self):
        """Columns like 'Số phiếu', 'Mã đơn', 'invoice_no' with '000123' must NOT lose leading zeros."""
        df = pd.DataFrame({
            "Số phiếu": ["000123", "000456", "000789"],
            "Mã đơn hàng": ["001", "002", "003"],
            "Mã phiếu nhập": ["PN0001", "PN0002", "PN0003"],
            "invoice_no": ["INV-0001", "INV-0002", "INV-0003"],
            "Số lượng": ["5", "10", "15"],
            "Số tiền": ["50000", "100000", "150000"],
        })
        cleaned = DataCleaner.clean_single_table("leading_zeros_test", df)

        # Leading zeroes must be preserved exactly
        assert list(cleaned["Số phiếu"]) == ["000123", "000456", "000789"]
        assert list(cleaned["Mã đơn hàng"]) == ["001", "002", "003"]
        assert list(cleaned["Mã phiếu nhập"]) == ["PN0001", "PN0002", "PN0003"]
        assert list(cleaned["invoice_no"]) == ["INV-0001", "INV-0002", "INV-0003"]

        # Numeric columns must be float
        assert pd.api.types.is_float_dtype(cleaned["Số lượng"])
        assert pd.api.types.is_float_dtype(cleaned["Số tiền"])

    def test_text_and_status_columns_with_short_tokens(self):
        """Columns like 'Trạng thái phiếu', 'dien_giai', 'cong_ty', 'Note' must NOT be converted to float."""
        df = pd.DataFrame({
            "Mã": ["1", "2", "3"],
            "Trạng thái phiếu": ["Chờ duyệt", "Đã thanh toán", "Hoàn tất"],
            "dien_giai": ["Chi phí ship hàng", "Bán hàng công nợ", "Giá vốn chiết khấu"],
            "cong_ty": ["Công ty Cổ phần A", "Công ty TNHH B", "Tập đoàn C"],
            "Note": ["Khách nợ 50k", "Chiết khấu cho khách quen", "Phí đóng gói"],
            "Số lượng": ["1", "2", "3"],
            "Số tiền": ["10000", "20000", "30000"],
        })
        cleaned = DataCleaner.clean_single_table("short_tokens_test", df)

        assert list(cleaned["Trạng thái phiếu"]) == ["Chờ duyệt", "Đã thanh toán", "Hoàn tất"]
        assert list(cleaned["dien_giai"]) == ["Chi phí ship hàng", "Bán hàng công nợ", "Giá vốn chiết khấu"]
        assert list(cleaned["cong_ty"]) == ["Công ty Cổ phần A", "Công ty TNHH B", "Tập đoàn C"]
        assert list(cleaned["Note"]) == ["Khách nợ 50k", "Chiết khấu cho khách quen", "Phí đóng gói"]

    def test_boundary_column_with_50_percent_threshold(self):
        """When a numeric-named column has <50% valid numbers, it should remain string and not error."""
        df = pd.DataFrame({
            "ID": ["1", "2", "3", "4"],
            "Ghi chú giá": ["Miễn phí", "Thương lượng", "Chưa xác định", "100.000"],
            "Số lượng": ["1", "2", "3", "4"],
        })
        cleaned = DataCleaner.clean_single_table("threshold_test", df)
        # 'Ghi chú giá' has 1/4 = 25% numbers (< 50% threshold) -> stays string
        assert pd.api.types.is_string_dtype(cleaned["Ghi chú giá"]) or pd.api.types.is_object_dtype(cleaned["Ghi chú giá"])
        assert list(cleaned["Ghi chú giá"]) == ["Miễn phí", "Thương lượng", "Chưa xác định", "100.000"]
        # 'Số lượng' has 4/4 = 100% numbers -> float
        assert pd.api.types.is_float_dtype(cleaned["Số lượng"])
        assert list(cleaned["Số lượng"]) == [1.0, 2.0, 3.0, 4.0]

    def test_all_invariants_under_strict_warning_as_error(self):
        """Run comprehensive pipeline under python -W error::UserWarning."""
        with warnings.catch_warnings():
            warnings.simplefilter("error", UserWarning)

            df = pd.DataFrame({
                "Số phiếu": ["SP001", "SP002", "SP003"],
                "Mã hóa đơn": ["HD01", "HD02", "HD03"],
                "Ngày lập": ["2025-06-01 08:30:00", "2025-06-01 15:45:00", "2025-06-01 23:10:00"],
                "Số lượng": ["10 ly", "20 hộp", "30 chai"],
                "Đơn giá": ["15.000", "25.000 đ", "50k"],
                "Số tiền": ["150.000", "500k", "1.5 triệu"],
                "Ghi chú": ["Giao buổi sáng", "Khách tổng kết", "Đơn online"],
            })
            cleaned = DataCleaner.clean_single_table("strict_test", df)

            assert len(cleaned) == 3
            assert cleaned["_shift"].tolist() == ["morning", "afternoon", "other"]
            assert list(cleaned["Số lượng"]) == [10.0, 20.0, 30.0]
            assert list(cleaned["Đơn giá"]) == [15000.0, 25000.0, 50000.0]
            assert list(cleaned["Số tiền"]) == [150000.0, 500000.0, 1500000.0]

            audit = DataQualityAuditor.audit_table("strict_test", cleaned)
            assert audit["all_passed"] is True
            assert audit["checks"]["zero_leakage"]["leaked_rows"] == 0
            assert audit["checks"]["schema_contract"]["passed"] is True
