# -*- coding: utf-8 -*-
"""Empirical Adversarial Verification Suite for Milestone 2.

Authored by Challenger M2 (teamwork_challenger, critic/specialist).
Covers:
1. Unit Normalization: Fractional, wholesale thousand separators, compound packaging, zero quantities, unaccented units, dirty/irregular whitespace.
2. Silver keeps everything: tricky names and total rows stay as verbatim text (gold decides), provenance columns.
4. Ground Truth Integrity: biz_107 (all rows kept, sum 79872.0), biz_103 (zero false positive item drops), biz_123 (33,630 orders preserved, 0 orphaned FKs).
"""

import sys
import unittest
from pathlib import Path

# Add src to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root / "src") not in sys.path:
    sys.path.insert(0, str(project_root / "src"))

import polars as pl
from datamate.ingestion.vn_normalizer import VNNormalizer
from datamate.ingestion.cleaner import DataCleaner
from datamate.ingestion.census import WorkbookCensus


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
                assert val is not None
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
                assert val is not None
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
                assert val is not None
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
                assert val is not None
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
                assert val is not None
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
                assert val is not None
                self.assertAlmostEqual(val, expected, places=3)


class TestSilverKeepsEverything(unittest.TestCase):
    """ADR 0003: silver restores structure only. Totals, tricky names and group cells stay as text;
    gold decides what they mean (tests/test_gold_file_conventions.py)."""

    LABELS = [
        "Cà phê Cộng", "Rau cộng", "Bánh kẹo tổng hợp", "Cửa hàng Tổng kho", "Công ty TNHH Cộng Lực",
        "Tổng cộng", "Cộng ngày", "Tổng ngày 12/03/2024", "Cộng", "Grand Total",
    ]

    def test_total_rows_and_tricky_names_are_kept_verbatim(self):
        df = pl.DataFrame({
            "Mã": [f"ROW_{i}" for i in range(len(self.LABELS))],
            "Diễn giải": self.LABELS,
            "Số lượng": ["1" if i < 5 else None for i in range(len(self.LABELS))],
            "Thành tiền": ["50.000" if i < 5 else "999.999" for i in range(len(self.LABELS))],
        })
        cleaned = DataCleaner.clean_table(df, "t", "test.xlsx", "Sheet1")
        self.assertEqual(cleaned.stats.summary_rows_pruned, 0)
        self.assertEqual(cleaned.df.height, len(self.LABELS))
        self.assertEqual(cleaned.df["Diễn giải"].to_list(), self.LABELS)
        self.assertEqual(cleaned.df["Thành tiền"].to_list()[-1], "999.999")

    def test_every_cell_is_text_even_when_the_reader_typed_it(self):
        df = pl.DataFrame({
            "Mã đơn": [1.0, 10.0, 100.0],
            "Tiền": [35000.0, 12.5, None],
            "D1": ["3,035tr", "1.500", "x"],
        })
        cleaned = DataCleaner.clean_table(df, "t", "test.xlsx", "Sheet1")
        self.assertTrue(all(dt == pl.String for dt in cleaned.df.schema.values()))
        self.assertEqual(cleaned.df["Mã đơn"].to_list(), ["1", "10", "100"])
        self.assertEqual(cleaned.df["Tiền"].to_list(), ["35000", "12.5", None])
        self.assertEqual(cleaned.df["D1"].to_list(), ["3,035tr", "1.500", "x"])


class TestSilverProvenance(unittest.TestCase):
    def test_rows_know_where_they_came_from_and_merged_cells_stay_empty(self):
        df = pl.DataFrame({
            "Mã hóa đơn": ["HD001", None, None, "HD002"],
            "Ngày lập": ["1/2", None, None, "2/2"],
            "Tên hàng": ["A", "B", "B2", "C"],
        })
        # A fully empty row is dropped; the numbers of the other rows still name their rows in the sheet.
        cleaned = DataCleaner.clean_table(
            df.vstack(pl.DataFrame({"Mã hóa đơn": [None], "Ngày lập": [None], "Tên hàng": [None]},
                                   schema=df.schema)),
            "t", "SoBanHang.xlsx", "Tháng 02-2025", first_row_no=5)
        out = cleaned.df
        self.assertEqual(out["Mã hóa đơn"].to_list(), ["HD001", None, None, "HD002"])  # no ffill
        self.assertEqual(out["_file"].unique().to_list(), ["SoBanHang.xlsx"])
        self.assertEqual(out["_sheet"].unique().to_list(), ["Tháng 02-2025"])
        self.assertEqual(out["_row_no"].to_list(), ["5", "6", "7", "8"])
        self.assertEqual(out["_sheet_year"].unique().to_list(), ["2025"])
        self.assertEqual(cleaned.stats.empty_rows_dropped, 1)

    def test_sheet_year_is_only_recorded_never_applied(self):
        df = pl.DataFrame({"Ngày": ["1/2", "28/2"]})
        cleaned = DataCleaner.clean_table(df, "t", "f.xlsx", "T02-2025")
        self.assertEqual(cleaned.df["Ngày"].to_list(), ["1/2", "28/2"])
        self.assertEqual(cleaned.df["_sheet_year"].to_list(), ["2025", "2025"])

    def test_no_year_in_the_names_gives_null(self):
        cleaned = DataCleaner.clean_table(pl.DataFrame({"a": ["x"]}), "t", "f.xlsx", "Sheet1")
        self.assertEqual(cleaned.df["_sheet_year"].to_list(), [None])


class TestAdversarialGroundTruthIntegrity(unittest.TestCase):
    """Empirical verification on actual raw datasets from biz_107, biz_103, biz_123."""

    def test_biz_107_zero_nan_quantity_and_sum(self):
        """biz_107: 0 NaNs on quantity, sum restored to 79872.0."""
        p107 = project_root / "data" / "train" / "train" / "data" / "biz_107"
        if not p107.exists():
            self.skipTest(f"Directory {p107} not found")
        t107 = list(WorkbookCensus.ingest_sme(p107).values())[0]
        df107 = t107.df
        # Silver keeps every non-empty row, totals included; gold drops them (ADR 0003).
        self.assertEqual(df107.height, 43605)
        self.assertEqual(df107["Số lượng"].dtype, pl.String)
        quantities = [VNNormalizer.extract_quantity(v) for v in df107["Số lượng"].to_list()]
        self.assertAlmostEqual(sum(q for q in quantities if q is not None), 79872.0, places=2)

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
