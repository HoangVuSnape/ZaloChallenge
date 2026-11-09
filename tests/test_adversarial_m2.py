# -*- coding: utf-8 -*-
"""Empirical Adversarial Verification Suite for Milestone 2.

Authored by Challenger M2 (teamwork_challenger, critic/specialist).
Covers:
1. Unit Normalization: Fractional, wholesale thousand separators, compound packaging, zero quantities, unaccented units, dirty/irregular whitespace.
2. Summary Pruning: Tricky names ('Cà phê Cộng', 'Rau cộng', 'Bánh kẹo tổng hợp', 'Cửa hàng Tổng kho'), schema variations, zero false positives.
3. Merged Cells: Multiple merged headers, variable child items, interleaved summary rows, forward-fill ordering.
4. Ground Truth Integrity: biz_107 (0 NaNs, sum 79872.0), biz_103 (zero false positive item drops), biz_123 (33,630 orders preserved, 0 orphaned FKs).
"""

import sys
import unittest
from pathlib import Path

# Add src to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root / "src") not in sys.path:
    sys.path.insert(0, str(project_root / "src"))

import polars as pl
from zalochallenge.ingestion.vn_normalizer import VNNormalizer
from zalochallenge.ingestion.cleaner import DataCleaner
from zalochallenge.ingestion.census import WorkbookCensus


class TestAdversarialUnitNormalization(unittest.TestCase):
    """Stress-test unit normalization with tricky, dirty, and boundary inputs."""

    def test_fractional_quantities(self):
        """Verify fractional quantities with both dot and comma decimal representations."""
        cases = [
            ("0.5 quả", 0.5),
            ("2,5 lốc", 2.5),
            ("0,001 kg", 0.001),
            ("0.75 chai", 0.75),
            ("0,25 hộp", 0.25),
            ("12,5 lon", 12.5),
            ("0.1 bao", 0.1),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                val = VNNormalizer.parse_vn_number(raw)
                self.assertIsNotNone(val, f"Failed to parse fractional '{raw}'")
                self.assertAlmostEqual(val, expected, places=4)

    def test_thousand_separators_with_units(self):
        """Verify wholesale thousand separators do not get truncated to decimals."""
        cases = [
            ("1.000 cái", 1000.0),
            ("2.500 lon", 2500.0),
            ("10.000 hộp", 10000.0),
            ("1,000 cái", 1000.0),
            ("50.000 gói", 50000.0),
            ("100.000 viên", 100000.0),
            ("1.500 chai", 1500.0),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                val = VNNormalizer.parse_vn_number(raw)
                self.assertIsNotNone(val, f"Failed to parse thousand-separated '{raw}'")
                self.assertEqual(val, expected)

    def test_compound_packaging_specifications(self):
        """Verify compound packaging specifications with trailing specs."""
        cases = [
            ("10 lốc 6 lon", 10.0),
            ("1 bao 25kg", 1.0),
            ("5 xe 4m3", 5.0),
            ("2 vỉ 10 viên", 2.0),
            ("1 thùng (24 lon)", 1.0),
            ("1 hộp 30", 1.0),
            ("4 khay 12 ly", 4.0),
            ("12 can 5 lít", 12.0),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                val = VNNormalizer.parse_vn_number(raw)
                self.assertIsNotNone(val, f"Failed to parse compound packaging '{raw}'")
                self.assertEqual(val, expected)

    def test_zero_and_negative_quantities(self):
        """Verify zero quantities and accounting negative quantities."""
        cases = [
            ("0 chai", 0.0),
            ("0,0 quả", 0.0),
            ("0.0 hop", 0.0),
            ("(10 hộp)", -10.0),
            ("-5 quả", -5.0),
            ("(2.500 cái)", -2500.0),
            ("+3 lon", 3.0),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                val = VNNormalizer.parse_vn_number(raw)
                self.assertIsNotNone(val, f"Failed to parse zero/negative '{raw}'")
                self.assertEqual(val, expected)

    def test_unaccented_units(self):
        """Verify unaccented commercial unit tokens."""
        cases = [
            ("10 hop", 10.0),
            ("5 qua", 5.0),
            ("2 loc", 2.0),
            ("1 bao", 1.0),
            ("3 cay", 3.0),
            ("4 chai", 4.0),
            ("6 ly", 6.0),
            ("2 thung", 2.0),
            ("8 bich", 8.0),
            ("15 goi", 15.0),
            ("50 vien", 50.0),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                val = VNNormalizer.parse_vn_number(raw)
                self.assertIsNotNone(val, f"Failed to parse unaccented unit '{raw}'")
                self.assertEqual(val, expected)

    def test_dirty_whitespace_and_fallback(self):
        """Verify irregular unicode whitespace (NBSP, ZWSP, tabs) and column-aware fallback."""
        cases = [
            (" 2,5\xa0lốc ", 2.5),
            ("3\u200bquả", 3.0),
            ("4\tchai", 4.0),
            ("15 cuộn", 15.0),
            ("4 tuýp", 4.0),
            ("8 thanh", 8.0),
            ("0.5 sợi", 0.5),
            ("100 mét vuông", 100.0),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                val = VNNormalizer.parse_vn_number(raw)
                if val is None:
                    val = VNNormalizer.extract_quantity(raw)
                self.assertIsNotNone(val, f"Failed dirty/fallback '{raw}'")
                self.assertAlmostEqual(val, expected, places=3)


class TestAdversarialSummaryPruning(unittest.TestCase):
    """Adversarially challenge summary pruning with tricky names and diverse schemas."""

    def setUp(self):
        self.tricky_names = [
            "Cà phê Cộng",
            "Rau cộng",
            "Bánh kẹo tổng hợp",
            "Cửa hàng Tổng kho",
            "Công ty TNHH Cộng Lực",
            "Tổng đại lý Miền Bắc",
            "Cộng cà phê",
            "Trà sữa Cộng 1975",
        ]
        self.genuine_summaries = [
            "Tổng cộng",
            "Cộng ngày",
            "Tổng ngày",
            "Cộng",
            "Tổng",
            "Cộng ngày 25/04/2025",
            "Tổng ngày 12/03/2024",
            "Grand Total",
            "Total",
            "cộng tiền",
            "tổng hàng",
        ]

    def test_tricky_names_in_descriptive_columns_no_numeric(self):
        """Verify tricky names are NOT pruned even when table has NO numeric columns."""
        df = pl.DataFrame({
            "Mã sản phẩm": [f"SP{i}" for i in range(len(self.tricky_names))],
            "Tên hàng hóa": self.tricky_names,
            "Ghi chú": ["Giao buổi sáng" for _ in self.tricky_names],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df)
        self.assertEqual(pruned, 0)
        self.assertEqual(cleaned.height, len(self.tricky_names))
        self.assertEqual(cleaned["Tên hàng hóa"].to_list(), self.tricky_names)

    def test_tricky_names_with_null_numeric_values(self):
        """Verify tricky names are NOT pruned when numeric columns exist but contain NULL."""
        df = pl.DataFrame({
            "Mã": [f"M{i}" for i in range(len(self.tricky_names))],
            "Tên": self.tricky_names,
            "Số lượng": [None] * len(self.tricky_names),
            "Đơn giá": [None] * len(self.tricky_names),
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df)
        self.assertEqual(pruned, 0)
        self.assertEqual(cleaned.height, len(self.tricky_names))

    def test_mixed_tricky_items_and_genuine_summaries(self):
        """Verify perfect separation: all genuine summaries pruned, zero tricky items pruned."""
        all_labels = self.tricky_names + self.genuine_summaries
        df = pl.DataFrame({
            "Mã": [f"ROW_{i}" for i in range(len(all_labels))],
            "Diễn giải": all_labels,
            "Số lượng": [1.0 if i < len(self.tricky_names) else None for i in range(len(all_labels))],
            "Thành tiền": [50000.0 if i < len(self.tricky_names) else 999999.0 for i in range(len(all_labels))],
        })
        cleaned, pruned = DataCleaner.prune_summary_rows(df)
        self.assertEqual(pruned, len(self.genuine_summaries))
        self.assertEqual(cleaned.height, len(self.tricky_names))
        remaining = set(cleaned["Diễn giải"].to_list())
        for tricky in self.tricky_names:
            self.assertIn(tricky, remaining, f"False positive pruning on '{tricky}'")


class TestAdversarialMergedCells(unittest.TestCase):
    """Stress-test forward-fill and summary pruning sequence on multi-item merged Excel structures."""

    def test_multi_header_merged_excel_cleaning(self):
        """Verify child items inherit headers and are not pruned when forward-fill runs first."""
        rows = [
            # Invoice 1 (3 items)
            {"Mã hóa đơn": "HD001", "Ngày lập": "2025-04-01", "Khách hàng": "KH_A", "Tên hàng": "Mặt hàng 1", "Số lượng": "2 hộp", "Đơn giá": "15.000"},
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Mặt hàng 2", "Số lượng": "1 bao 25kg", "Đơn giá": "250.000"},
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Cà phê Cộng", "Số lượng": "5 ly", "Đơn giá": "30.000"},
            # Invoice 2 (1 item)
            {"Mã hóa đơn": "HD002", "Ngày lập": "2025-04-01", "Khách hàng": "KH_B", "Tên hàng": "Rau cộng", "Số lượng": "0.5 kg", "Đơn giá": "40.000"},
            # Daily summary row
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Cộng ngày", "Số lượng": None, "Đơn giá": "335.000"},
            # Invoice 3 (5 items)
            {"Mã hóa đơn": "HD003", "Ngày lập": "2025-04-02", "Khách hàng": "KH_C", "Tên hàng": "Item 3A", "Số lượng": "10 lốc 6 lon", "Đơn giá": "60.000"},
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Item 3B", "Số lượng": "2,5 lốc", "Đơn giá": "50.000"},
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Item 3C", "Số lượng": "1.000 cái", "Đơn giá": "5.000"},
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Item 3D", "Số lượng": "0 chai", "Đơn giá": "0"},
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Item 3E", "Số lượng": "5 qua", "Đơn giá": "20.000"},
            # Total summary row
            {"Mã hóa đơn": None,    "Ngày lập": None,         "Khách hàng": None,   "Tên hàng": "Tổng cộng", "Số lượng": None, "Đơn giá": None},
        ]
        df_raw = pl.DataFrame(rows)
        cleaned = DataCleaner.clean_table(df_raw, "test_merged", "test.xlsx", "Sheet1", is_excel=True, ffill=True)

        self.assertEqual(cleaned.stats.summary_rows_pruned, 2)
        self.assertEqual(cleaned.df.height, 9)
        self.assertEqual(cleaned.df["Mã hóa đơn"].null_count(), 0)
        self.assertEqual(cleaned.df["Ngày lập"].null_count(), 0)
        self.assertEqual(cleaned.df["Khách hàng"].null_count(), 0)
        self.assertEqual(cleaned.df["Số lượng"].null_count(), 0)

        # Check values
        quantities = cleaned.df["Số lượng"].to_list()
        self.assertEqual(quantities, [2.0, 1.0, 5.0, 0.5, 10.0, 2.5, 1000.0, 0.0, 5.0])


class TestAdversarialGroundTruthIntegrity(unittest.TestCase):
    """Empirical verification on actual raw datasets from biz_107, biz_103, biz_123."""

    def test_biz_107_zero_nan_quantity_and_sum(self):
        """biz_107: 0 NaNs on quantity, sum restored to 79872.0."""
        p107 = project_root / "data" / "train" / "train" / "data" / "biz_107"
        if not p107.exists():
            self.skipTest(f"Directory {p107} not found")
        t107 = list(WorkbookCensus.ingest_sme(p107).values())[0]
        df107 = t107.df
        self.assertEqual(df107.height, 43079)
        self.assertEqual(df107["Số lượng"].null_count(), 0)
        self.assertAlmostEqual(df107["Số lượng"].sum(), 79872.0, places=2)

    def test_biz_103_zero_false_positive_drops(self):
        """biz_103: Multi-item merged invoice preservation (month 04_2025 >= 2500 rows)."""
        p103 = project_root / "data" / "train" / "train" / "data" / "biz_103"
        if not p103.exists():
            self.skipTest(f"Directory {p103} not found")
        t103 = WorkbookCensus.ingest_sme(p103)
        total_rows = sum(t.df.height for t in t103.values())
        self.assertGreater(total_rows, 30000)
        for k, t in t103.items():
            if "04_2025" in k or "4_2025" in k:
                self.assertGreaterEqual(t.df.height, 2500)

    def test_biz_123_sqlite_preservation_and_join_integrity(self):
        """biz_123: 33,630 orders preserved, 0 orphaned items."""
        p123 = project_root / "data" / "train" / "train" / "data" / "biz_123"
        if not p123.exists():
            self.skipTest(f"Directory {p123} not found")
        t123 = WorkbookCensus.ingest_sme(p123)
        orders = t123["sqlite__don_hang"].df
        items = t123["sqlite__chi_tiet_don"].df
        self.assertEqual(orders.height, 33630)
        self.assertEqual(items.height, 64149)
        order_ids = set(orders["MaHoaDon"].to_list())
        item_order_ids = set(items["MaHoaDon"].to_list())
        self.assertEqual(len(item_order_ids - order_ids), 0)


if __name__ == "__main__":
    unittest.main()
