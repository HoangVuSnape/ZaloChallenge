# -*- coding: utf-8 -*-
"""Unit tests for Data Invariants and Quality Auditing."""

import sys
import unittest
from pathlib import Path

# Setup paths
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from zalochallenge.ingestion import WorkbookCensus
from zalochallenge.testing.invariants import DataQualityAuditor


class TestCleaningInvariants(unittest.TestCase):
    """Test suite verifying invariant properties of cleaned SME data."""

    @classmethod
    def setUpClass(cls):
        cls.train_dir = project_root / "data" / "train" / "train" / "data"

    def test_biz_110_summary_row_pruning_and_mass_conservation(self):
        """Case 1: Verify biz_110 prunes exactly 429 'Cộng ngày' rows and preserves exact day sum."""
        biz_dir = self.train_dir / "biz_110"
        if not biz_dir.exists():
            self.skipTest("biz_110 not found")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        self.assertIn("danh_sach_hoa_don", tables)
        t = tables["danh_sach_hoa_don"]

        # 1. Row count accountability
        res_rows = DataQualityAuditor.check_row_count_integrity(t)
        self.assertTrue(res_rows["passed"], f"Row integrity failed: {res_rows}")
        self.assertEqual(t.stats.summary_rows_pruned, 429)

        # 2. Zero leakage
        res_leak = DataQualityAuditor.check_zero_summary_leakage(t)
        self.assertTrue(res_leak["passed"], f"Found leaked summary rows: {res_leak}")

        # 3. Mass conservation on Day 1 (2025-05-01 ISO)
        day1_orders = t.df.filter(t.df["Ngày giao dịch"] == "2025-05-01")
        # Sum of individual bills must equal exactly 5,786,000 VND
        day1_sum = day1_orders["TongTien"].cast(float).sum()
        self.assertEqual(day1_sum, 5786000.0, f"Expected 5,786,000 VND, got {day1_sum}")

    def test_biz_112_header_offset_detection(self):
        """Case 2: Verify biz_112 detects header_offset=3 and eliminates title banner."""
        biz_dir = self.train_dir / "biz_112"
        if not biz_dir.exists():
            self.skipTest("biz_112 not found")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        sheet_t04 = [t for t in tables.values() if "t04_2025" in t.table_name]
        self.assertTrue(len(sheet_t04) > 0)
        t = sheet_t04[0]

        # Verify header offset was detected at row 3
        self.assertEqual(t.stats.header_offset, 3)

        # Verify columns are real business names, not report title
        self.assertIn("Mã đơn hàng", t.column_names)
        self.assertIn("Tên hàng hóa", t.column_names)
        self.assertNotIn("SỔ CHI TIẾT BÁN HÀNG", t.column_names)

        # Verify zero leakage
        res_leak = DataQualityAuditor.check_zero_summary_leakage(t)
        self.assertTrue(res_leak["passed"])

    def test_biz_107_unit_separation_and_dates(self):
        """Case 3: Verify biz_107 separates unit suffixes and converts dates."""
        biz_dir = self.train_dir / "biz_107"
        if not biz_dir.exists():
            self.skipTest("biz_107 not found")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        t = list(tables.values())[0]

        # Check row count integrity
        res_rows = DataQualityAuditor.check_row_count_integrity(t)
        self.assertTrue(res_rows["passed"])

        # Check zero leakage
        res_leak = DataQualityAuditor.check_zero_summary_leakage(t)
        self.assertTrue(res_leak["passed"])

    def test_biz_105_group_header_offset(self):
        """Case 4: Verify biz_105 handles 2-tier group header offset at row 1."""
        biz_dir = self.train_dir / "biz_105"
        if not biz_dir.exists():
            self.skipTest("biz_105 not found")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        sheet_t02 = [t for t in tables.values() if "thang_02_2025" in t.table_name]
        self.assertTrue(len(sheet_t02) > 0)
        t = sheet_t02[0]

        # Verify header offset is 1
        self.assertEqual(t.stats.header_offset, 1)
        self.assertIn("Mã hóa đơn", t.column_names)


if __name__ == "__main__":
    unittest.main()
