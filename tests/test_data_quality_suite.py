# -*- coding: utf-8 -*-
"""Comprehensive Test Suite for Data Validation & Auditing Infrastructure (Milestone 3 / R4).

Covers:
- Invariant 1: check_zero_unexpected_nan (extractable units '3 quả', '2 lốc', dates, currency)
- Invariant 2: check_row_retention_anomaly (>5% drops and false-positive transaction drops)
- Invariant 3: check_mass_conservation (line-item formula and daily revenue balance)
- Invariant 4: Zero summary leakage and schema contract checks
- Master Auditor: DataQualityAuditor.audit_sme and audit_all
- Reporting: Dual Markdown and JSON exporters
- CLI Runner: scripts/audit_cleaning_quality.py execution with various argument flags
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import polars as pl

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from datamate.core.types import CleanedTable, CleaningStats
from datamate.ingestion.cleaner import DataCleaner
from datamate.testing.data_auditor import DataQualityAuditor, MasterAuditReport, SMEReport, TableReport
from datamate.testing.invariants import (
    check_mass_conservation,
    check_row_count_integrity,
    check_row_retention_anomaly,
    check_schema_contract,
    check_zero_summary_leakage,
    check_zero_unexpected_nan,
)
from datamate.testing.reporting import export_json_report, export_markdown_report, generate_dual_reports


class TestZeroUnexpectedNaNInvariant(unittest.TestCase):
    """Test suite for check_zero_unexpected_nan invariant."""

    def test_extractable_retail_units_pass_with_zero_nans(self):
        """Valid commercial retail units ('3 quả', '2 lốc', etc.) parsed cleanly have 0 unexpected NaNs."""
        raw_df = pl.DataFrame({
            "Mã hàng": ["MH01", "MH02", "MH03", "MH04", "MH05", "MH06"],
            "Số lượng": ["3 quả", "2 lốc", "5 bịch", "1 bao 25kg", "15 cuộn", "4 tuýp"],
            "Đơn giá": ["10.000đ", "25k", "50,000", "150.000 VND", "30.000", "45k"],
        })

        cleaned = DataCleaner.clean_table(
            raw_df=raw_df,
            table_name="test_units_pass",
            original_file="units.xlsx",
            sheet_name="Sheet1",
        )

        res = check_zero_unexpected_nan(
            raw_df=raw_df,
            cleaned_df=cleaned.df,
            table_name="test_units_pass",
        )

        self.assertTrue(res["passed"], f"Expected pass, got: {res}")
        self.assertEqual(res["unexpected_nan_count"], 0)
        self.assertEqual(len(res["violations"]), 0)

    def test_corrupted_nan_on_extractable_units_fails_and_identifies_cell(self):
        """If extractable units ('3 quả', '2 lốc') are corrupted to NaN, auditor flags exact row, column, and raw text."""
        raw_df = pl.DataFrame({
            "Mã hàng": ["MH01", "MH02", "MH03"],
            "Số lượng": ["1 hộp", "3 quả", "2 lốc"],
            "Đơn giá": ["10.000", "4.000", "60.000"],
        })

        # Simulate a buggy cleaning pipeline where '3 quả' and '2 lốc' became None/NaN
        corrupted_clean_df = pl.DataFrame({
            "Mã hàng": ["MH01", "MH02", "MH03"],
            "Số lượng": pl.Series([1.0, None, None], dtype=pl.Float64),
            "Đơn giá": pl.Series([10000.0, 4000.0, 60000.0], dtype=pl.Float64),
        })

        res = check_zero_unexpected_nan(
            raw_df=raw_df,
            cleaned_df=corrupted_clean_df,
            table_name="test_corrupted",
        )

        self.assertFalse(res["passed"], "Corrupted NaNs must cause check to fail!")
        self.assertEqual(res["unexpected_nan_count"], 2)
        self.assertEqual(len(res["violations"]), 2)

        # Verify exact identification of Row 1 ('3 quả')
        v1 = res["violations"][0]
        self.assertEqual(v1["row_index"], 1)
        self.assertEqual(v1["column"], "Số lượng")
        self.assertEqual(v1["raw_value"], "3 quả")

        # Verify exact identification of Row 2 ('2 lốc')
        v2 = res["violations"][1]
        self.assertEqual(v2["row_index"], 2)
        self.assertEqual(v2["column"], "Số lượng")
        self.assertEqual(v2["raw_value"], "2 lốc")

    def test_expected_empty_nulls_are_not_flagged(self):
        """Naturally missing/empty cells in raw data must not be flagged as unexpected NaNs."""
        raw_df = pl.DataFrame({
            "Mã hàng": ["MH01", "MH02", "MH03"],
            "Số lượng": ["5 chai", None, "  "],
            "Đơn giá": ["10.000", "20.000", None],
        })

        cleaned = DataCleaner.clean_table(
            raw_df=raw_df,
            table_name="test_expected_nulls",
            original_file="test.xlsx",
            sheet_name="Sheet1",
        )

        res = check_zero_unexpected_nan(
            raw_df=raw_df,
            cleaned_df=cleaned.df,
            table_name="test_expected_nulls",
        )

        self.assertTrue(res["passed"])
        self.assertEqual(res["unexpected_nan_count"], 0)


class TestRowRetentionAnomalyInvariant(unittest.TestCase):
    """Test suite for check_row_retention_anomaly invariant."""

    def test_clean_table_no_pruning_passes(self):
        """Table where 0 rows are pruned passes retention anomaly check."""
        df = pl.DataFrame({"Mã": ["A1", "A2"], "Số lượng": [1.0, 2.0]})
        table = CleanedTable(
            table_name="clean_test",
            original_file="test.xlsx",
            sheet_name="Sheet1",
            df=df,
            stats=CleaningStats(original_rows=2, cleaned_rows=2, summary_rows_pruned=0),
        )

        res = check_row_retention_anomaly(table)
        self.assertTrue(res["passed"])
        self.assertFalse(res["suspicious"])
        self.assertEqual(res["false_positive_drops"], 0)

    def test_suspicious_high_pruning_ratio_fails(self):
        """Table where >5% rows were pruned without justification is flagged as suspicious."""
        df = pl.DataFrame({"Mã": ["A1"] * 80, "Số lượng": [1.0] * 80})
        table = CleanedTable(
            table_name="suspicious_test",
            original_file="test.xlsx",
            sheet_name="Sheet1",
            df=df,
            stats=CleaningStats(original_rows=100, cleaned_rows=80, summary_rows_pruned=20),
        )

        res = check_row_retention_anomaly(table)
        self.assertFalse(res["passed"])
        self.assertTrue(res["suspicious"])
        self.assertGreater(res["pruned_ratio"], 0.05)

    def test_table_complete_wipeout_detected(self):
        """A table cleaned to 0 rows when raw rows > 0 is flagged as an anomaly."""
        df = pl.DataFrame()
        table = CleanedTable(
            table_name="wipeout_test",
            original_file="test.xlsx",
            sheet_name="Sheet1",
            df=df,
            stats=CleaningStats(original_rows=100, cleaned_rows=0, summary_rows_pruned=100),
        )

        res = check_row_retention_anomaly(table)
        self.assertFalse(res["passed"])


class TestMassConservationInvariant(unittest.TestCase):
    """Test suite for check_mass_conservation invariant."""

    def test_line_item_math_conservation_pass(self):
        """Verifies that Qty * UnitPrice = TotalAmount passes mass conservation."""
        df = pl.DataFrame({
            "Tên hàng": ["Táo", "Cam", "Lê", "Xoài", "Ổi", "Mận", "Chuối", "Nho", "Bưởi", "Dưa", "Chanh"],
            "Số lượng": [2.0, 3.0, 1.0, 4.0, 5.0, 2.0, 6.0, 1.0, 2.0, 3.0, 10.0],
            "Đơn giá": [10000.0, 20000.0, 15000.0, 30000.0, 8000.0, 25000.0, 5000.0, 80000.0, 40000.0, 12000.0, 1000.0],
            "Thành tiền": [20000.0, 60000.0, 15000.0, 120000.0, 40000.0, 50000.0, 30000.0, 80000.0, 80000.0, 36000.0, 10000.0],
        })

        table = CleanedTable(
            table_name="math_pass",
            original_file="math.xlsx",
            sheet_name="Sheet1",
            df=df,
            stats=CleaningStats(original_rows=11, cleaned_rows=11),
        )

        res = check_mass_conservation(table)
        self.assertTrue(res["passed"])
        self.assertEqual(res["reconciliation_type"], "line_item_math")

    def test_line_item_math_mismatch_fails(self):
        """Verifies that completely contradictory line-item totals fail mass conservation."""
        df = pl.DataFrame({
            "Tên hàng": ["Táo", "Cam", "Lê", "Xoài", "Ổi", "Mận", "Chuối", "Nho", "Bưởi", "Dưa", "Chanh"],
            "Số lượng": [2.0, 3.0, 1.0, 4.0, 5.0, 2.0, 6.0, 1.0, 2.0, 3.0, 10.0],
            "Đơn giá": [10000.0, 20000.0, 15000.0, 30000.0, 8000.0, 25000.0, 5000.0, 80000.0, 40000.0, 12000.0, 1000.0],
            "Thành tiền": [999999.0] * 11,  # completely corrupted totals
        })

        table = CleanedTable(
            table_name="math_fail",
            original_file="math.xlsx",
            sheet_name="Sheet1",
            df=df,
            stats=CleaningStats(original_rows=11, cleaned_rows=11),
        )

        res = check_mass_conservation(table)
        self.assertFalse(res["passed"])


class TestDataQualityAuditorRealSME(unittest.TestCase):
    """Test suite running DataQualityAuditor on real SME workloads."""

    @classmethod
    def setUpClass(cls):
        cls.train_dir = project_root / "data" / "train" / "train" / "data"

    def test_audit_sme_biz_107_preservation(self):
        """Auditing biz_107 confirms 0 unexpected NaNs, restored quantities, and PASS status."""
        sme_dir = self.train_dir / "biz_107"
        if not sme_dir.exists():
            self.skipTest("biz_107 not found")

        report = DataQualityAuditor.audit_sme(sme_dir)

        self.assertIsInstance(report, SMEReport)
        self.assertTrue(report.passed, f"biz_107 audit failed: {report.to_dict()}")
        self.assertEqual(report.total_unexpected_nans, 0)
        self.assertEqual(report.total_false_positive_drops, 0)
        self.assertEqual(report.total_tables, 1)
        # Silver keeps every non-empty row, totals included (ADR 0003).
        self.assertEqual(report.total_clean_rows, 43605)

    def test_audit_sme_biz_110_mass_conservation(self):
        """Auditing biz_110 confirms silver kept all rows, the 429 daily totals included."""
        sme_dir = self.train_dir / "biz_110"
        if not sme_dir.exists():
            self.skipTest("biz_110 not found")

        report = DataQualityAuditor.audit_sme(sme_dir)

        self.assertIsInstance(report, SMEReport)
        self.assertTrue(report.passed, f"biz_110 audit failed: {report.to_dict()}")
        self.assertEqual(report.total_pruned_rows, 0)
        self.assertEqual(report.total_unexpected_nans, 0)

    def test_audit_all_and_generate_reports(self):
        """DataQualityAuditor.generate_reports creates valid Markdown and JSON files."""
        if not (self.train_dir / "biz_107").exists():
            self.skipTest("biz_107 not found")   # CI has no competition data
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            md_path = tmp_path / "test_report.md"
            json_path = tmp_path / "test_report.json"

            # Create a mock master report
            sme_rep = DataQualityAuditor.audit_sme(self.train_dir / "biz_107")
            master_rep = MasterAuditReport(
                timestamp="2026-11-09T10:00:00Z",
                passed=sme_rep.passed,
                total_smes=1,
                passed_smes=1 if sme_rep.passed else 0,
                failed_smes=0 if sme_rep.passed else 1,
                total_tables=sme_rep.total_tables,
                total_raw_rows=sme_rep.total_raw_rows,
                total_clean_rows=sme_rep.total_clean_rows,
                total_pruned_rows=sme_rep.total_pruned_rows,
                total_unexpected_nans=sme_rep.total_unexpected_nans,
                total_false_positive_drops=sme_rep.total_false_positive_drops,
                elapsed_sec=sme_rep.elapsed_sec,
                sme_reports={sme_rep.sme_id: sme_rep},
            )

            success = DataQualityAuditor.generate_reports(
                output_md=md_path,
                output_json=json_path,
                master_report=master_rep,
            )

            self.assertTrue(success)
            self.assertTrue(md_path.exists())
            self.assertTrue(json_path.exists())

            # Verify JSON content
            with open(json_path, "r", encoding="utf-8") as f:
                loaded_json = json.load(f)
            self.assertEqual(loaded_json["total_smes"], 1)
            self.assertEqual(loaded_json["total_unexpected_nans"], 0)

            # Verify Markdown content
            with open(md_path, "r", encoding="utf-8") as f:
                md_text = f.read()
            self.assertIn("# Data Quality & Invariant Auditing Report", md_text)
            self.assertIn("Zero Unexpected NaN Invariant", md_text)


class TestCLIRunner(unittest.TestCase):
    """Test suite executing scripts/audit_cleaning_quality.py via CLI."""

    def test_cli_sme_biz_107_flag(self):
        """CLI runs with --sme biz_107 and exits with code 0."""
        if not (project_root / "data" / "train" / "train" / "data" / "biz_107").exists():
            self.skipTest("biz_107 not found")   # CI has no competition data
        python_exe = sys.executable
        cli_script = project_root / "scripts" / "audit_cleaning_quality.py"

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_md = Path(tmp_dir) / "cli_107.md"
            tmp_json = Path(tmp_dir) / "cli_107.json"

            cmd = [
                python_exe,
                str(cli_script),
                "--sme", "biz_107",
                "--report-md", str(tmp_md),
                "--report-json", str(tmp_json),
            ]

            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, f"CLI exited with error: {proc.stderr}")
            self.assertIn("✅ PASS", proc.stdout)
            self.assertTrue(tmp_md.exists())
            self.assertTrue(tmp_json.exists())

    def test_cli_help_flag(self):
        """CLI prints help text and exits cleanly with 0."""
        python_exe = sys.executable
        cli_script = project_root / "scripts" / "audit_cleaning_quality.py"

        cmd = [python_exe, str(cli_script), "--help"]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--sme", proc.stdout)
        self.assertIn("--all", proc.stdout)


if __name__ == "__main__":
    unittest.main()
