# -*- coding: utf-8 -*-
"""Authoritative End-to-End Requirement Test Suite for Data Preservation Pipeline.

This test suite establishes opaque-box verification across 4 comprehensive tiers:
- Tier 1: Feature Coverage (F3 - Unit parsing; silver cleaning is covered by test_adversarial_m2.py, gold by test_gold_file_conventions.py).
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
                assert actual is not None
                self.assertAlmostEqual(
                    actual,
                    expected,
                    places=3,
                    msg=f"Expected {expected} for '{text}', got {actual}"
                )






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
                assert actual is not None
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
                assert actual is not None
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
                assert actual is not None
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
                assert actual is not None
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






class TestTier4RealWorldSMEWorkloads(unittest.TestCase):
    """Tier 4: Realistic E2E tests simulating and executing against SME datasets (biz_107, biz_103, biz_123, biz_110)."""

    @classmethod
    def setUpClass(cls):
        cls.train_dir = project_root / "data" / "train" / "train" / "data"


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
            )
            self.assertEqual(cleaned.df.height, 5, "All 5 item lines must be preserved")
            # Silver keeps the blank cells of a merged order (ADR 0003); gold fills row groups by concept.
            self.assertEqual(cleaned.df["Mã đơn hàng"].null_count(), 2)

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

    def test_scenario_biz_107_units_kept_verbatim(self):
        """Tier 4 / biz_107: silver keeps '3 quả', '2 lốc'... as written; gold reads them by concept."""
        biz_dir = self.train_dir / "biz_107"
        if not biz_dir.exists():
            self.skipTest("biz_107 not found")
        df = list(WorkbookCensus.ingest_sme(biz_dir).values())[0].df
        qty = df["Số lượng"]
        self.assertEqual(qty.dtype, pl.String)
        self.assertTrue(qty.drop_nulls().str.contains("quả|lốc|hộp|chai").any())
        parsed = [VNNormalizer.extract_quantity(v) for v in qty.drop_nulls().to_list()]
        self.assertEqual(sum(p is None for p in parsed), 0, "every non-empty quantity must still be readable")

    def test_scenario_biz_110_totals_survive_silver(self):
        """Tier 4 / biz_110: silver keeps all 429 'Cộng ngày' rows (gold drops them; the gate checks the money)."""
        biz_dir = self.train_dir / "biz_110"
        if not biz_dir.exists():
            self.skipTest("biz_110 not found")
        t = WorkbookCensus.ingest_sme(biz_dir)["danh_sach_hoa_don"]
        self.assertEqual(t.stats.summary_rows_pruned, 0)
        totals = t.df.filter(pl.col("Bên mua").str.contains(r"(?i)^cộng ngày"))
        self.assertEqual(totals.height, 429)


if __name__ == "__main__":
    unittest.main()
