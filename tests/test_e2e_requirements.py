# -*- coding: utf-8 -*-
"""Authoritative End-to-End Requirement Test Suite for Data Preservation Pipeline.

This test suite establishes opaque-box verification across 4 comprehensive tiers:
- Tier 1: Feature Coverage (F3, F4, F5, F6, F7 - Unit parsing, column fallback, null masks, ffill order, keyword protection).
- Tier 2: Boundary & Corner Cases (Boundary quantities, irregular unicode whitespace, packaging specs, unaccented text, sparse columns, scaling).
- Tier 3: Cross-Feature Interactions (Merged cells with varied units, summary rows near valid items, notes with keywords, relational integrity).
- Tier 4: Real-World SME Workload Scenarios (biz_107 produce units, biz_103 multi-item merged headers, biz_123 SQLite joins, biz_110 mass conservation).

All tests execute under standard Python library unittest without external test runner dependencies.
"""

import os
import re
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional

# Setup sys.path to include src/
project_root = Path(__file__).resolve().parent.parent
if str(project_root / "src") not in sys.path:
    sys.path.insert(0, str(project_root / "src"))

import polars as pl

from datamate.core.types import CleanedTable, CleaningStats
from datamate.ingestion.cleaner import DataCleaner
from datamate.ingestion.vn_normalizer import VNNormalizer
from datamate.ingestion.census import WorkbookCensus


class TestTier1FeatureCoverage(unittest.TestCase):
    """Tier 1: Comprehensive verification of individual feature behavioral contracts."""

    def test_f3_vietnamese_retail_unit_parsing(self):
        """F3: Verify VNNormalizer.parse_vn_number extracts numeric value for all commercial VN units.
        
        Specifically tests 'quả', 'lốc', 'bó', 'cục', 'cây', 'bịch', 'can', 'bình',
        along with existing units ('chai', 'hộp', 'kg', 'lon', 'gói', etc.).
        """
        unit_test_cases = [
            ("3 quả", 3.0),
            ("2 lốc", 2.0),
            ("5 bịch", 5.0),
            ("1 bó", 1.0),
            ("2 cục", 2.0),
            ("4 cây", 4.0),
            ("1 can", 1.0),
            ("2 bình", 2.0),
            ("10 gói", 10.0),
            ("1 chai", 1.0),
            ("2 hộp", 2.0),
            ("6 ly", 6.0),
            ("12 lon", 12.0),
            ("1 bao", 1.0),
            ("2 thùng", 2.0),
            ("5 vỉ", 5.0),
            ("10 viên", 10.0),
            ("1.5 kg", 1.5),
            ("500 g", 500.0),
            ("250 ml", 250.0),
            ("2 lít", 2.0),
            ("1 m", 1.0),
        ]

        for text, expected in unit_test_cases:
            with self.subTest(unit_input=text):
                actual = VNNormalizer.parse_vn_number(text)
                self.assertIsNotNone(
                    actual,
                    f"VNNormalizer.parse_vn_number returned None for '{text}'. "
                    f"Unit must be parsed to {expected} without unexpected NaN."
                )
                self.assertAlmostEqual(
                    actual,
                    expected,
                    places=3,
                    msg=f"Expected {expected} for '{text}', got {actual}"
                )

    def test_f4_column_aware_quantity_fallback(self):
        r"""F4: Verify fallback quantity extraction on quantity-named columns.
        
        Interface Contract:
        - VNNormalizer.extract_quantity(val) extracts leading float from any format `r"^([+-]?\d+(?:[.,]\d+)?)"`.
        - DataCleaner.cast_column_types extracts numeric quantity on 'so_luong' / 'sl' columns
          even when units are unlisted (e.g. '15 cuộn', '4 tuýp', '8 thanh').
        """
        # 1. Interface method contract test
        self.assertTrue(
            hasattr(VNNormalizer, "extract_quantity"),
            "VNNormalizer must implement extract_quantity(val: Any) -> Optional[float]"
        )
        extract_func = getattr(VNNormalizer, "extract_quantity", None)
        if extract_func:
            self.assertEqual(extract_func("15 cuộn"), 15.0)
            self.assertEqual(extract_func("4 tuýp"), 4.0)
            self.assertEqual(extract_func("8 thanh"), 8.0)
            self.assertEqual(extract_func("0.5 sợi"), 0.5)
            self.assertIsNone(extract_func("không xác định"))

        # 2. Pipeline casting test on DataFrame column
        df = pl.DataFrame({
            "ten_san_pham": ["Ống nhựa", "Keo dán", "Thước dây"],
            "Số lượng": ["15 cuộn", "4 tuýp", "8 thanh"],
            "DonGia": ["10000", "25000", "50000"]
        })
        cleaned_df, type_map = DataCleaner.cast_column_types(df)
        self.assertEqual(type_map.get("Số lượng"), "numeric")
        self.assertEqual(cleaned_df["Số lượng"].dtype, pl.Float64)
        self.assertFalse(cleaned_df["Số lượng"].is_null().any())
        self.assertEqual(cleaned_df["Số lượng"].to_list(), [15.0, 4.0, 8.0])

    def test_f5_polars_boolean_mask_null_safety(self):
        """F5: Verify prune_summary_rows does NOT drop valid rows with NULL optional fields.
        
        In Polars 3-valued boolean logic, `null | False` evaluates to `null`.
        Evaluating `clean_s.str.contains(...)` on a string column with NULLs produces NULL.
        Filtering by `~is_summary_mask` drops every row where the mask is NULL.
        The fix requires `.fill_null(False)` on each column's mask.
        """
        # Construct DataFrame where 1 row is genuine summary, and 4 valid rows have NULLs in optional columns
        df = pl.DataFrame({
            "Mã đơn hàng": ["ORD001", "ORD002", "ORD003", "ORD004", None],
            "Tên sản phẩm": ["Sản phẩm A", "Sản phẩm B", "Sản phẩm C", "Sản phẩm D", "Cộng ngày"],
            "Ghi chú": [None, "Khách quen", None, None, None],
            "Khuyến mãi": [None, None, "10%", None, None],
            "Tổng tiền": [100000.0, 200000.0, 150000.0, 50000.0, 500000.0]
        })

        cleaned_df, pruned_count = DataCleaner.prune_summary_rows(df)

        self.assertEqual(
            pruned_count,
            1,
            f"Expected exactly 1 summary row pruned, but pruned {pruned_count}. "
            "Rows with NULL optional fields were likely dropped due to Polars 3-valued boolean logic bug."
        )
        self.assertEqual(
            cleaned_df.height,
            4,
            f"Expected 4 valid rows preserved, but got {cleaned_df.height}."
        )
        self.assertEqual(
            cleaned_df["Mã đơn hàng"].drop_nulls().to_list(),
            ["ORD001", "ORD002", "ORD003", "ORD004"]
        )

    def test_f6_pipeline_step_order_ffill_before_pruning(self):
        """F6: Verify clean_table runs forward-fill BEFORE summary pruning.
        
        In merged Excel tables (e.g. biz_103), secondary line items have NULL in parent
        columns (Mã đơn hàng, Ngày). If summary pruning runs first, or uses key_id_cols,
        valid child items are falsely dropped.
        Forward fill MUST run first to populate parent keys on all child items.
        """
        raw_df = pl.DataFrame({
            "Mã đơn hàng": ["ORD100", None, None, "ORD101", None],
            "Ngày đặt hàng": ["2025-05-01", None, None, "2025-05-01", None],
            "Tên sản phẩm": ["Bút bi", "Vở kẻ ngang", "Thước kẻ", "Tẩy gôm", "Cộng ngày"],
            "Số lượng": ["2", "3", "1", "5", None],
            "Tổng tiền": ["10000", "45000", "8000", "25000", "88000"]
        })

        res = DataCleaner.clean_table(
            raw_df=raw_df,
            table_name="test_order_details",
            original_file="test.xlsx",
            sheet_name="sheet1",
            is_excel=True,
            ffill=True
        )

        cleaned_df = res.df
        # Only the 'Cộng ngày' row should be pruned
        self.assertEqual(
            res.stats.summary_rows_pruned,
            1,
            f"Expected 1 summary row pruned, got {res.stats.summary_rows_pruned}"
        )
        self.assertEqual(
            cleaned_df.height,
            4,
            f"Expected 4 order line items preserved, got {cleaned_df.height}. "
            "Merged rows were orphaned or pruned prematurely."
        )
        # Verify forward fill populated 'Mã đơn hàng' on all lines of ORD100
        ord100_rows = cleaned_df.filter(pl.col("Mã đơn hàng") == "ORD100")
        self.assertEqual(
            ord100_rows.height,
            3,
            "ORD100 should have 3 line items after forward-fill."
        )
        self.assertEqual(
            ord100_rows["Tên sản phẩm"].to_list(),
            ["Bút bi", "Vở kẻ ngang", "Thước kẻ"]
        )

    def test_f7_summary_keyword_targeting_and_protection(self):
        """F7: Verify summary scanning targets identifying columns and protects valid items.
        
        - 'Tổng ngày' and 'Cộng ngày' must be recognized as summary lines.
        - Items containing 'tổng' or 'cộng' in product name ('Trà tổng hợp', 'Bánh cộng hòa')
          with positive quantity and price MUST NOT be dropped.
        """
        df = pl.DataFrame({
            "Mã đơn": ["ORD01", "ORD02", "ORD03", None],
            "Tên sản phẩm": ["Trà tổng hợp", "Bánh cộng hòa", "Cà phê sữa", "Tổng ngày 2025-05-01"],
            "Số lượng": [2.0, 1.0, 3.0, None],
            "Tổng tiền": [40000.0, 25000.0, 60000.0, 125000.0]
        })

        cleaned_df, pruned_count = DataCleaner.prune_summary_rows(df)

        self.assertEqual(
            pruned_count,
            1,
            f"Expected 1 summary row ('Tổng ngày') pruned, got {pruned_count}."
        )
        self.assertEqual(
            cleaned_df.height,
            3,
            f"Expected 3 valid items preserved, got {cleaned_df.height}."
        )
        self.assertIn("Trà tổng hợp", cleaned_df["Tên sản phẩm"].to_list())
        self.assertIn("Bánh cộng hòa", cleaned_df["Tên sản phẩm"].to_list())


class TestTier2BoundaryCornerCases(unittest.TestCase):
    """Tier 2: Verification of edge conditions, boundary values, whitespace, and stress."""

    def test_extreme_and_boundary_quantities(self):
        """Verify handling of zero, small decimals, large figures, and accounting signs."""
        boundary_cases = [
            ("0", 0.0),
            ("0.0", 0.0),
            ("0 kg", 0.0),
            ("0.001", 0.001),
            ("0,001", 0.001),
            ("1,000,000", 1_000_000.0),
            ("1.000.000", 1_000_000.0),
            ("-5", -5.0),
            ("-5 quả", -5.0),
            ("(10)", -10.0),
            ("(10 hộp)", -10.0),
            ("9999999.99", 9_999_999.99),
        ]

        for text, expected in boundary_cases:
            with self.subTest(boundary_input=text):
                actual = VNNormalizer.parse_vn_number(text)
                self.assertIsNotNone(actual, f"Failed to parse boundary number '{text}'")
                self.assertAlmostEqual(actual, expected, places=3)

    def test_irregular_whitespace_and_unicode_spaces(self):
        """Verify handling of non-breaking spaces (\xa0), tab characters, and irregular spaces."""
        irregular_cases = [
            (" 3\xa0quả ", 3.0),
            ("2 \t hộp", 2.0),
            ("  5    chai  ", 5.0),
            ("10\u200b lốc", 10.0),
            ("1.500.000\xa0đ", 1_500_000.0),
            ("15\xa0%\xa0", 15.0),
        ]

        for text, expected in irregular_cases:
            with self.subTest(whitespace_input=repr(text)):
                actual = VNNormalizer.parse_vn_number(text)
                self.assertIsNotNone(actual, f"Failed on whitespace input {repr(text)}")
                self.assertAlmostEqual(actual, expected, places=3)

    def test_compound_packaging_specifications(self):
        """Verify parsing of compound packaging specs ('1 hộp 30', 'bao 25kg', 'thùng 24 lon')."""
        compound_cases = [
            ("1 hộp 30", 1.0),
            ("2 lốc 6 lon", 2.0),
            ("1 thùng 24 lon", 1.0),
            ("3 két 24 chai", 3.0),
            ("5 vỉ 10 viên", 5.0),
            ("1 bao 25kg", 1.0),
        ]

        for text, expected in compound_cases:
            with self.subTest(compound_input=text):
                actual = VNNormalizer.parse_vn_number(text)
                self.assertIsNotNone(
                    actual,
                    f"Compound packaging '{text}' returned None. Must parse primary quantity."
                )
                self.assertAlmostEqual(actual, expected, places=2)

    def test_unaccented_and_mixed_diacritics(self):
        """Verify parsing of unaccented Vietnamese retail unit strings ('3 qua', '2 loc')."""
        unaccented_cases = [
            ("3 qua", 3.0),
            ("2 loc", 2.0),
            ("5 bich", 5.0),
            ("10 hop", 10.0),
            ("1 can", 1.0),
            ("4 cay", 4.0),
            ("1 bo", 1.0),
        ]

        for text, expected in unaccented_cases:
            with self.subTest(unaccented_input=text):
                actual = VNNormalizer.parse_vn_number(text)
                self.assertIsNotNone(
                    actual,
                    f"Unaccented string '{text}' returned None. Retail parser should handle unaccented units."
                )
                self.assertAlmostEqual(actual, expected, places=2)

    def test_all_null_and_sparse_columns(self):
        """Verify strip_empty_rows_and_columns drops 100% null columns while preserving sparse data."""
        df = pl.DataFrame({
            "col_all_null": [None, None, None, None],
            "col_all_empty_str": ["", "  ", "", None],
            "col_sparse": [None, "Ghi chú đặc biệt", None, None],
            "col_data": ["Item 1", "Item 2", "Item 3", "Item 4"],
        })

        cleaned_df, dropped_rows, dropped_cols = DataCleaner.strip_empty_rows_and_columns(df)

        self.assertEqual(dropped_cols, 2, "Expected 2 empty columns dropped.")
        self.assertNotIn("col_all_null", cleaned_df.columns)
        self.assertNotIn("col_all_empty_str", cleaned_df.columns)
        self.assertIn("col_sparse", cleaned_df.columns)
        self.assertIn("col_data", cleaned_df.columns)
        self.assertEqual(cleaned_df.height, 4)

    def test_extreme_size_table_scaling(self):
        """Verify performance and memory stability when cleaning 20,000 rows."""
        import time

        n_rows = 20000
        # Generate 20,000 synthetic rows with periodic summary rows
        products = ["Trà sữa trân châu", "Cà phê đen", "Bánh ngọt", "Bánh mì kẹp"] * 5000
        quantities = ["2 ly", "1 ly", "3 cái", "1 cái"] * 5000
        prices = ["30,000 đ", "20.000", "15000đ", "25,000"] * 5000
        dates = ["2025-05-01", "02/05/2025", "3 thg 5 2025", "45717.0"] * 5000

        large_df = pl.DataFrame({
            "Mã đơn hàng": [f"ORD{i:06d}" for i in range(n_rows)],
            "Ngày": dates,
            "Tên hàng": products,
            "Số lượng": quantities,
            "Đơn giá": prices
        })

        start_time = time.perf_counter()
        cleaned_table = DataCleaner.clean_table(
            raw_df=large_df,
            table_name="large_benchmark",
            original_file="bench.xlsx",
            sheet_name="sheet1",
            is_excel=False,
            ffill=False
        )
        elapsed = time.perf_counter() - start_time

        self.assertEqual(cleaned_table.df.height, n_rows)
        self.assertLess(
            elapsed,
            10.0,
            f"Table cleaning for 20k rows took {elapsed:.2f}s (threshold: 10.0s)"
        )


class TestTier3CrossFeatureInteractions(unittest.TestCase):
    """Tier 3: Interactions between forward-fill, unit parsing, summary pruning, and relational joins."""

    def test_merged_cells_with_varied_units_interaction(self):
        """Cross-Feature: Merged headers with diverse VN units on child items.
        
        Verifies:
        1. Forward-fill correctly populates order ID and date across child items.
        2. VNNormalizer and DataCleaner convert varied units ('3 quả', '2 lốc', '1 chai') to float.
        3. No NaNs appear in the quantity column.
        """
        raw_df = pl.DataFrame({
            "Mã bill": ["HD001", None, None, "HD002", None],
            "Ngày tạo": ["2025-05-01", None, None, "2025-05-01", None],
            "Sản phẩm": ["Dưa hấu", "Bia Saigon", "Sữa đặc", "Nước suối", "Khăn ướt"],
            "Số lượng": ["3 quả", "2 lốc", "1 hộp", "5 chai", "2 bịch"],
            "Đơn giá": ["20,000 đ", "65,000 đ", "25,000 đ", "5,000 đ", "12,000 đ"],
            "Ghi chú": [None, None, "Hàng tặng", None, None]
        })

        res = DataCleaner.clean_table(
            raw_df=raw_df,
            table_name="test_interaction_units",
            original_file="test.xlsx",
            sheet_name="sheet1",
            is_excel=True,
            ffill=True
        )

        df = res.df
        self.assertEqual(df.height, 5, f"Expected 5 items, got {df.height}")
        self.assertEqual(df["Mã bill"].drop_nulls().len(), 5, "Mã bill must be 100% non-null after ffill")
        self.assertEqual(df["Ngày tạo"].drop_nulls().len(), 5, "Ngày tạo must be 100% non-null after ffill")

        # Check numeric quantity casting
        self.assertEqual(df["Số lượng"].dtype, pl.Float64, "Số lượng must be cast to Float64")
        self.assertEqual(
            df["Số lượng"].null_count(),
            0,
            f"Expected 0 nulls in Số lượng, found {df['Số lượng'].null_count()}! ('3 quả' or '2 lốc' failed)"
        )
        self.assertEqual(df["Số lượng"].to_list(), [3.0, 2.0, 1.0, 5.0, 2.0])

    def test_summary_row_adjacent_to_valid_items(self):
        """Cross-Feature: Interspersed daily summary rows between legitimate transaction items."""
        df = pl.DataFrame({
            "Mã bill": ["B01", "B02", None, "B03", "B04", None],
            "Ngày": ["2025-05-01", "2025-05-01", "2025-05-01", "2025-05-02", "2025-05-02", None],
            "Diễn giải": ["Cà phê", "Trà đào", "Cộng ngày 01/05", "Bạc xỉu", "Sinh tố bơ", "Tổng cộng"],
            "Thành tiền": [30000.0, 35000.0, 65000.0, 32000.0, 45000.0, 142000.0]
        })

        cleaned_df, pruned_count = DataCleaner.prune_summary_rows(df)

        self.assertEqual(pruned_count, 2, "Expected exactly 2 summary rows pruned")
        self.assertEqual(cleaned_df.height, 4, "Expected 4 valid order items retained")
        self.assertEqual(
            cleaned_df["Mã bill"].to_list(),
            ["B01", "B02", "B03", "B04"]
        )
        # Mass conservation: sum of individual bills must equal 142,000
        self.assertEqual(cleaned_df["Thành tiền"].sum(), 142000.0)

    def test_product_name_containing_summary_keywords(self):
        """Cross-Feature: Real products containing 'cộng' or 'tổng' in their name must never be pruned."""
        df = pl.DataFrame({
            "Mã hàng": ["SP01", "SP02", "SP03", "SP04"],
            "Tên hàng": [
                "Cà phê Cộng đặc biệt",
                "Nước ép tổng hợp 5 loại quả",
                "Bánh mì xúc xích cộng phô mai",
                "Gia vị lẩu thái tổng hợp"
            ],
            "Số lượng": ["2 ly", "3 chai", "1 ổ", "5 gói"],
            "Thành tiền": ["60000", "75000", "25000", "50000"]
        })

        cleaned_df, pruned_count = DataCleaner.prune_summary_rows(df)

        self.assertEqual(
            pruned_count,
            0,
            f"False positive pruning: {pruned_count} valid products containing 'cộng'/'tổng' were pruned!"
        )
        self.assertEqual(cleaned_df.height, 4)

    def test_multi_table_relational_integrity(self):
        """Cross-Feature: Relational integrity across master orders and item lines.
        
        Ensures cleaning neither drops valid child lines nor introduces referential corruption.
        """
        # Master Orders
        orders_raw = pl.DataFrame({
            "order_id": ["ORD-101", "ORD-102", "ORD-103", None],
            "order_date": ["2025-05-01", "2025-05-01", "2025-05-02", "Tổng cộng"],
            "customer": ["Nguyễn Văn A", "Trần Thị B", "Lê Văn C", None],
            "total_amount": [150000.0, 80000.0, 220000.0, 450000.0]
        })

        # Order Items
        items_raw = pl.DataFrame({
            "item_id": [1, 2, 3, 4, 5, 6],
            "order_id": ["ORD-101", "ORD-101", "ORD-102", "ORD-103", "ORD-103", "ORD-103"],
            "product_name": ["Áo thun", "Nón kết", "Vớ thể thao", "Quần jean", "Áo khoác", "Thắt lưng"],
            "quantity": ["1 cái", "2 cái", "4 đôi", "1 cái", "1 cái", "1 cái"],
            "line_total": [100000.0, 50000.0, 80000.0, 120000.0, 70000.0, 30000.0]
        })

        clean_orders, pruned_orders = DataCleaner.prune_summary_rows(orders_raw)
        clean_items, pruned_items = DataCleaner.prune_summary_rows(items_raw)

        self.assertEqual(pruned_orders, 1)
        self.assertEqual(pruned_items, 0)
        self.assertEqual(clean_orders.height, 3)
        self.assertEqual(clean_items.height, 6)

        # Relational join test
        joined = clean_items.join(clean_orders, on="order_id", how="inner")
        self.assertEqual(
            joined.height,
            6,
            "100% of order items must match a valid master order."
        )

        # Groupby sum per order must equal master order total_amount
        grouped_sums = (
            joined.group_by("order_id")
            .agg(pl.col("line_total").sum().alias("item_sum"))
            .join(clean_orders, on="order_id")
        )
        for row in grouped_sums.iter_rows(named=True):
            self.assertEqual(
                row["item_sum"],
                row["total_amount"],
                f"Order {row['order_id']} line item sum {row['item_sum']} != header {row['total_amount']}"
            )


class TestTier4RealWorldSMEWorkloads(unittest.TestCase):
    """Tier 4: Realistic E2E tests simulating and executing against SME datasets (biz_107, biz_103, biz_123, biz_110)."""

    @classmethod
    def setUpClass(cls):
        cls.train_dir = project_root / "data" / "train" / "train" / "data"

    def test_scenario_biz_107_retail_unit_preservation(self):
        """Tier 4 / biz_107: Verify produce units ('3 quả', '2 lốc') are NOT converted to NaN.
        
        This is the exact case identified in ORIGINAL_REQUEST.md and Notebook 05.
        In biz_107/SoBanHang.xlsx, 'Số lượng' contains retail units like '3 quả', '2 lốc', '1 hộp', '5 chai'.
        The cleaned table must achieve 0 unexpected NaNs on extractable quantity values.
        """
        biz_dir = self.train_dir / "biz_107"
        if biz_dir.exists():
            tables = WorkbookCensus.ingest_sme(biz_dir)
            t = list(tables.values())[0]
            df = t.df

            # Verify 'Số lượng' column exists
            self.assertIn("Số lượng", df.columns)
            qty_col = df["Số lượng"]

            # Ground truth: 'Số lượng' must be cast to numeric Float64
            self.assertEqual(
                qty_col.dtype,
                pl.Float64,
                f"Column 'Số lượng' in biz_107 must be Float64, got {qty_col.dtype}"
            )

            # Check zero unexpected NaN: In the raw table, rows with '3 quả' and '2 lốc' must have valid floats
            # On current buggy pipeline, 1,883 rows fail and become null!
            unexpected_null_count = qty_col.null_count()
            self.assertEqual(
                unexpected_null_count,
                0,
                f"Zero Unexpected NaN violation in biz_107: found {unexpected_null_count} NaNs in 'Số lượng'. "
                f"'3 quả' and '2 lốc' were dropped/converted to NaN."
            )
        else:
            # High-fidelity mock test representing biz_107 exact raw structure
            raw_biz_107_sample = pl.DataFrame({
                "Trạng thái xử lý": ["Hoàn thành", "Hoàn thành", "Hoàn thành", "Hoàn thành"],
                "Tổng tiền": ["45000", "130000", "55000", "25000"],
                "ngay_ban": ["45717.0", "45717.0", "45718.0", "45718.0"],
                "Số lượng": ["3 quả", "2 lốc", "1 hộp", "5 chai"],
                "Nội dung": ["Dưa hấu Long An", "Bia 333", "Bánh Cosy", "Nước suối Aquafina"],
                "don_gia": ["15000", "65000", "55000", "5000"]
            })
            cleaned = DataCleaner.clean_table(
                raw_df=raw_biz_107_sample,
                table_name="biz_107_mock",
                original_file="SoBanHang.xlsx",
                sheet_name="sheet1",
                is_excel=True,
                ffill=True
            )
            self.assertEqual(cleaned.df["Số lượng"].null_count(), 0)
            self.assertEqual(cleaned.df["Số lượng"].to_list(), [3.0, 2.0, 1.0, 5.0])

    def test_scenario_biz_103_invoice_line_item_preservation(self):
        """Tier 4 / biz_103: Verify zero false-positive drops on multi-item merged invoices.
        
        In biz_103/DonHang_ChiTiet.xlsx, orders span multiple lines where order ID and date
        are present only on the first line (Excel merged cells).
        The buggy pipeline previously dropped >60% of lines as summary/null rows.
        The invariant requires preserving all valid item lines.
        """
        biz_dir = self.train_dir / "biz_103"
        if biz_dir.exists():
            tables = WorkbookCensus.ingest_sme(biz_dir)
            t_sample = [t for t in tables.values() if "04_2025" in t.table_name]
            if t_sample:
                t = t_sample[0]
                df = t.df

                # Original raw rows in 04_2025 is 2,753
                # The buggy code pruned 1,655 rows, leaving only 1,098!
                # Genuine summary rows in this sheet are 0 (it's pure invoice item data).
                self.assertGreater(
                    df.height,
                    2500,
                    f"Massive false positive row drop in biz_103: {t.stats.summary_rows_pruned} rows were pruned! "
                    f"Expected >2,500 valid item rows, got only {df.height}."
                )

                # Row groups are filled in gold, by concept (ADR 0003): silver keeps the blank cells,
                # and every gold line of the SME belongs to a real order, none to a one-line stand-in.
                import duckdb
                from datamate.ingestion.readme_parser import load_readme
                from datamate.semantic.binding import bind_sme, load_silver
                from datamate.semantic.gold import load_gold
                from datamate.semantic.gold_builder import build_gold
                from datamate.semantic.metadata import load_vocabulary
                vocab = load_vocabulary()
                gold = load_gold(vocab)
                con = duckdb.connect()
                binding = bind_sme(con, tables, load_silver(con, tables), load_readme(biz_dir), vocab, gold)
                _ = build_gold(con, binding, gold, vocab)
                row = con.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE order_id LIKE 'line-%') "
                                  "FROM gold_order_line").fetchone()
                assert row is not None
                self.assertGreater(row[0], 2500)
                self.assertEqual(row[1], 0, "Every item line must belong to its order (gold row groups).")
                con.close()
        else:
            # Synthetic representation of biz_103 multi-item merged orders
            raw_biz_103 = pl.DataFrame({
                "Mã đơn hàng": ["ORD000001", None, None, "ORD000002", "ORD000003"],
                "Ngày đặt hàng": ["01/04/2025", None, None, "01/04/2025", "01/04/2025"],
                "Trạng thái đơn hàng": ["đã lấy", None, None, "đã lấy", "đã lấy"],
                "Tên khách hàng": ["Doãn Dũng Bình", None, None, "Doãn Huy Trang", "Tăng Ngọc Loan"],
                "Tên sản phẩm": ["Sữa tắm", "Kem đánh răng", "Bàn chải", "Nước ngọt", "Bánh snack"],
                "Số lượng sản phẩm": ["3 chai", "3 hộp", "2 cái", "2 lon", "2 gói"],
                "Giá sản phẩm": ["52000", "55000", "25000", "10000", "6000"],
                "Tổng tiền": ["156000", "165000", "50000", "20000", "12000"]
            })
            cleaned = DataCleaner.clean_table(
                raw_df=raw_biz_103,
                table_name="biz_103_mock",
                original_file="DonHang_ChiTiet.xlsx",
                sheet_name="sheet1",
                is_excel=True,
                ffill=True
            )
            self.assertEqual(cleaned.df.height, 5, "All 5 item lines must be preserved")
            self.assertEqual(cleaned.df["Mã đơn hàng"].null_count(), 0)

    def test_scenario_biz_123_sqlite_multi_table_integrity(self):
        """Tier 4 / biz_123: Verify SQLite 17-table relational JOIN integrity.
        
        Verifies that orders (sqlite__don_hang) and line items (sqlite__chi_tiet_don)
        maintain 100% relational integrity without corrupted or dropped rows.
        """
        biz_dir = self.train_dir / "biz_123"
        if not biz_dir.exists():
            self.skipTest("biz_123 not found")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        self.assertIn("sqlite__don_hang", tables)
        self.assertIn("sqlite__chi_tiet_don", tables)

        df_orders = tables["sqlite__don_hang"].df
        df_items = tables["sqlite__chi_tiet_don"].df

        # Verify exact order count (33,630) and items count (64,149)
        self.assertEqual(df_orders.height, 33630)
        self.assertEqual(df_items.height, 64149)

        # Verify foreign key join integrity between orders and items
        joined_ord_items = df_orders.join(df_items, on="MaHoaDon", how="inner")
        self.assertEqual(
            joined_ord_items["MaHoaDon"].n_unique(),
            33630,
            "100% of orders in sqlite__don_hang must have line items in sqlite__chi_tiet_don"
        )
        self.assertEqual(joined_ord_items.height, 64149)

        # Verify foreign key join integrity between orders and employees
        self.assertIn("sqlite__nhan_vien", tables)
        df_emp = tables["sqlite__nhan_vien"].df
        joined_ord_emp = df_orders.join(df_emp, on="MaNhanVien", how="inner")
        self.assertEqual(
            joined_ord_emp.height,
            33630,
            "100% of orders must link to a valid employee in sqlite__nhan_vien"
        )

    def test_scenario_biz_110_mass_conservation_and_summary_pruning(self):
        """Tier 4 / biz_110: Verify exact pruning of 429 summary rows and mass conservation on 2025-05-01.
        
        - Summary pruning must prune exactly 429 'Cộng ngày' rows.
        - Sum of individual bills on 2025-05-01 must equal exactly 5,786,000 VND across 84 bills.
        """
        biz_dir = self.train_dir / "biz_110"
        if not biz_dir.exists():
            self.skipTest("biz_110 not found")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        self.assertIn("danh_sach_hoa_don", tables)
        t = tables["danh_sach_hoa_don"]
        df = t.df

        # 1. Verify summary rows pruned
        self.assertEqual(
            t.stats.summary_rows_pruned,
            429,
            f"Expected exactly 429 summary rows pruned, got {t.stats.summary_rows_pruned}"
        )

        # 2. Check Day 1 (2025-05-01) orders
        day1 = df.filter(pl.col("Ngày giao dịch") == "2025-05-01")
        self.assertEqual(day1.height, 84, f"Expected 84 bills on 2025-05-01, got {day1.height}")

        # 3. Sum of revenue on Day 1 must match 5,786,000.0 VND
        day1_rev = day1["TongTien"].cast(pl.Float64).sum()
        self.assertEqual(
            day1_rev,
            5786000.0,
            f"Expected Day 1 revenue of 5,786,000 VND, got {day1_rev}"
        )


if __name__ == "__main__":
    unittest.main()
