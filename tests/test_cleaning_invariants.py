# -*- coding: utf-8 -*-
"""Unit tests for Data Invariants and Quality Auditing."""

import sys
import unittest
from pathlib import Path

# Setup paths
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from datamate.ingestion import WorkbookCensus
from datamate.testing.data_auditor import DataQualityAuditor


class TestCleaningInvariants(unittest.TestCase):
    """Test suite verifying invariant properties of cleaned SME data."""

    @classmethod
    def setUpClass(cls):
        cls.train_dir = project_root / "data" / "train" / "train" / "data"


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
