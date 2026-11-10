# -*- coding: utf-8 -*-
"""Master Data Quality Auditor Engine.

Coordinates comprehensive data quality and invariant auditing across:
- Individual tables
- Entire SME folders (audit_sme)
- Complete dataset directories (audit_all)
- Dual reporting export (generate_reports)
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import time
from typing import Any, Dict, List, Optional, Union
import polars as pl

from datamate.core.types import CleanedTable
from datamate.ingestion.census import WorkbookCensus
from datamate.testing.invariants import (
    InvariantAuditor,
    check_mass_conservation,
    check_row_count_integrity,
    check_row_retention_anomaly,
    check_schema_contract,
    check_zero_summary_leakage,
    check_zero_unexpected_nan,
)


@dataclass
class TableReport:
    """Audit report for an individual tabular dataset."""

    table_name: str
    original_file: str
    sheet_name: str
    original_rows: int
    cleaned_rows: int
    summary_rows_pruned: int
    passed: bool
    checks: Dict[str, Any]
    violations: List[str] = field(default_factory=list)
    unexpected_nan_count: int = 0
    false_positive_drop_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        return asdict(self)


@dataclass
class SMEReport:
    """Audit report for an SME encompassing all its ingested tables."""

    sme_id: str
    sme_dir: str
    passed: bool
    total_tables: int
    passed_tables: int
    failed_tables: int
    total_raw_rows: int
    total_clean_rows: int
    total_pruned_rows: int
    total_unexpected_nans: int
    total_false_positive_drops: int
    elapsed_sec: float
    tables: Dict[str, TableReport] = field(default_factory=dict)
    summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        d = asdict(self)
        d["tables"] = {k: v.to_dict() if hasattr(v, "to_dict") else v for k, v in self.tables.items()}
        return d


@dataclass
class MasterAuditReport:
    """Top-level audit report covering the entire dataset across all SMEs."""

    timestamp: str
    passed: bool
    total_smes: int
    passed_smes: int
    failed_smes: int
    total_tables: int
    total_raw_rows: int
    total_clean_rows: int
    total_pruned_rows: int
    total_unexpected_nans: int
    total_false_positive_drops: int
    elapsed_sec: float
    sme_reports: Dict[str, SMEReport] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        d = asdict(self)
        d["sme_reports"] = {
            k: v.to_dict() if hasattr(v, "to_dict") else v for k, v in self.sme_reports.items()
        }
        return d


class DataQualityAuditor(InvariantAuditor):
    """Master Data Quality Auditor Engine orchestrating table and SME audits."""

    @classmethod
    def load_raw_dataframe(cls, sme_dir: Path, table: CleanedTable) -> Optional[pl.DataFrame]:
        """Retrieve raw Polars DataFrame for a table prior to cleaning."""
        file_path = sme_dir / table.original_file
        if not file_path.exists():
            return None

        ext = file_path.suffix.lower()
        try:
            if ext in (".xlsx", ".xls"):
                import fastexcel
                excel_reader = fastexcel.read_excel(str(file_path))
                sheet = excel_reader.load_sheet(table.sheet_name, header_row=table.stats.header_offset)
                return sheet.to_polars()
            elif ext == ".csv":
                return pl.read_csv(
                    file_path,
                    skip_rows=table.stats.header_offset,
                    infer_schema_length=0,
                    truncate_ragged_lines=True,
                    ignore_errors=True,
                )
            elif ext in (".sqlite", ".db"):
                conn = sqlite3.connect(str(file_path))
                raw_df = pl.read_database(f"SELECT * FROM [{table.sheet_name}]", conn)
                conn.close()
                return raw_df
        except Exception:
            return None

        return None

    @classmethod
    def audit_table(
        cls,
        table: CleanedTable,
        raw_df: Optional[pl.DataFrame] = None,
    ) -> TableReport:
        """Run all invariant checks on a single table and return TableReport."""
        res_rows = cls.check_row_count_integrity(table)
        res_schema = cls.check_schema_contract(table)
        res_leakage = cls.check_zero_summary_leakage(table)
        res_retention = cls.check_row_retention_anomaly(table, raw_df=raw_df)
        res_mass = cls.check_mass_conservation(table, raw_df=raw_df)

        checks: Dict[str, Any] = {
            "row_integrity": res_rows,
            "schema_contract": res_schema,
            "zero_leakage": res_leakage,
            "row_retention": res_retention,
            "mass_conservation": res_mass,
        }

        unexpected_nan_count = 0
        if raw_df is not None:
            res_nan = cls.check_zero_unexpected_nan(
                raw_df=raw_df,
                cleaned_df=table.df,
                table_name=table.table_name,
            )
            checks["zero_unexpected_nan"] = res_nan
            unexpected_nan_count = res_nan.get("unexpected_nan_count", 0)

        violations: List[str] = []
        for check_name, check_res in checks.items():
            if not check_res.get("passed", False):
                violations.append(f"{check_name}: {check_res.get('message', 'Check failed')}")

        all_passed = (len(violations) == 0)
        false_positive_drops = res_retention.get("false_positive_drops", 0)

        return TableReport(
            table_name=table.table_name,
            original_file=table.original_file,
            sheet_name=table.sheet_name,
            original_rows=table.stats.original_rows,
            cleaned_rows=table.stats.cleaned_rows,
            summary_rows_pruned=table.stats.summary_rows_pruned,
            passed=all_passed,
            checks=checks,
            violations=violations,
            unexpected_nan_count=unexpected_nan_count,
            false_positive_drop_count=false_positive_drops,
        )

    @classmethod
    def audit_sme(cls, sme_dir: Path) -> SMEReport:
        """Audit all tables belonging to an SME across all invariant rules.

        Args:
            sme_dir: Path to the SME directory.

        Returns:
            SMEReport aggregating table-level results.
        """
        sme_dir = Path(sme_dir)
        sme_id = sme_dir.name
        start_time = time.perf_counter()

        tables = WorkbookCensus.ingest_sme(sme_dir)

        table_reports: Dict[str, TableReport] = {}
        total_raw = 0
        total_clean = 0
        total_pruned = 0
        total_unexpected_nans = 0
        total_false_positives = 0
        passed_tables_count = 0

        for t_name, table in tables.items():
            raw_df = cls.load_raw_dataframe(sme_dir, table)
            report = cls.audit_table(table, raw_df=raw_df)

            table_reports[t_name] = report
            total_raw += report.original_rows
            total_clean += report.cleaned_rows
            total_pruned += report.summary_rows_pruned
            total_unexpected_nans += report.unexpected_nan_count
            total_false_positives += report.false_positive_drop_count

            if report.passed:
                passed_tables_count += 1

        elapsed = time.perf_counter() - start_time
        all_passed = (passed_tables_count == len(tables)) and (len(tables) > 0)

        return SMEReport(
            sme_id=sme_id,
            sme_dir=str(sme_dir),
            passed=all_passed,
            total_tables=len(tables),
            passed_tables=passed_tables_count,
            failed_tables=len(tables) - passed_tables_count,
            total_raw_rows=total_raw,
            total_clean_rows=total_clean,
            total_pruned_rows=total_pruned,
            total_unexpected_nans=total_unexpected_nans,
            total_false_positive_drops=total_false_positives,
            elapsed_sec=elapsed,
            tables=table_reports,
            summary={
                "retention_rate": (total_clean / total_raw) if total_raw > 0 else 1.0,
                "pruned_rate": (total_pruned / total_raw) if total_raw > 0 else 0.0,
                "all_invariants_met": all_passed,
            },
        )

    @classmethod
    def audit_all(cls, data_dir: Path) -> MasterAuditReport:
        """Audit all SMEs within a dataset directory.

        Args:
            data_dir: Path to directory containing SME folders (e.g. biz_101, biz_102, ...).

        Returns:
            MasterAuditReport consolidating dataset-wide metrics.
        """
        data_dir = Path(data_dir)
        # Auto-resolve nested public_test/public_test/data or train/train/data if root passed
        if (data_dir / "public_test" / "data").exists():
            data_dir = data_dir / "public_test" / "data"
        elif (data_dir / "train" / "data").exists():
            data_dir = data_dir / "train" / "data"

        sme_dirs = sorted([d for d in data_dir.iterdir() if d.is_dir() and (d.name.startswith("biz_") or d.name.startswith("dev_"))])

        start_time = time.perf_counter()
        sme_reports: Dict[str, SMEReport] = {}

        total_tables = 0
        total_raw = 0
        total_clean = 0
        total_pruned = 0
        total_unexpected_nans = 0
        total_false_positives = 0
        passed_smes = 0

        for s_dir in sme_dirs:
            rep = cls.audit_sme(s_dir)
            sme_reports[rep.sme_id] = rep

            total_tables += rep.total_tables
            total_raw += rep.total_raw_rows
            total_clean += rep.total_clean_rows
            total_pruned += rep.total_pruned_rows
            total_unexpected_nans += rep.total_unexpected_nans
            total_false_positives += rep.total_false_positive_drops

            if rep.passed:
                passed_smes += 1

        elapsed = time.perf_counter() - start_time
        all_passed = (passed_smes == len(sme_dirs)) and (len(sme_dirs) > 0)
        timestamp = datetime.now(timezone.utc).isoformat()

        return MasterAuditReport(
            timestamp=timestamp,
            passed=all_passed,
            total_smes=len(sme_dirs),
            passed_smes=passed_smes,
            failed_smes=len(sme_dirs) - passed_smes,
            total_tables=total_tables,
            total_raw_rows=total_raw,
            total_clean_rows=total_clean,
            total_pruned_rows=total_pruned,
            total_unexpected_nans=total_unexpected_nans,
            total_false_positive_drops=total_false_positives,
            elapsed_sec=elapsed,
            sme_reports=sme_reports,
        )

    @classmethod
    def generate_reports(
        cls,
        output_md: Path,
        output_json: Path,
        master_report: Optional[MasterAuditReport] = None,
        data_dir: Optional[Path] = None,
    ) -> bool:
        """Export dual-format reports (Markdown and JSON) and return True iff all invariants pass."""
        from datamate.testing.reporting import export_json_report, export_markdown_report

        if master_report is None:
            if data_dir is None:
                raise ValueError("data_dir must be provided if master_report is not supplied")
            master_report = cls.audit_all(data_dir)

        export_markdown_report(master_report, output_md)
        export_json_report(master_report, output_json)

        return master_report.passed
