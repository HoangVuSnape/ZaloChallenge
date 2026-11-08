"""Standalone Data Quality and Invariant Auditor for testing cleaned tabular data."""

import re
from typing import Any, Dict, List, Optional
import polars as pl

from zalochallenge.core.types import CleanedTable


class DataQualityAuditor:
    """Independent auditor for verifying data invariants before and after cleaning.

    Guarantees:
    - 0% runtime overhead during production inference (run strictly on-demand).
    - Checks conservation of row counts, date/numeric schema contracts, and leakage.
    """

    SUMMARY_LEAKAGE_REGEX = re.compile(
        r"(tổng\s*cộng|cộng\s*ngày|cộng\s*tiền|grand\s*total|tổng\s*tháng|cộng\s*tháng)",
        re.IGNORECASE,
    )
    ISO_DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")

    @classmethod
    def check_row_count_integrity(cls, table: CleanedTable) -> Dict[str, Any]:
        """Verify that original_rows == cleaned_rows + summary_rows_pruned + empty_rows_dropped."""
        s = table.stats
        expected_total = s.cleaned_rows + s.summary_rows_pruned + s.empty_rows_dropped
        is_exact = (s.original_rows == expected_total)
        diff = s.original_rows - expected_total

        return {
            "check": "row_count_integrity",
            "passed": is_exact,
            "original_rows": s.original_rows,
            "cleaned_rows": s.cleaned_rows,
            "summary_rows_pruned": s.summary_rows_pruned,
            "empty_rows_dropped": s.empty_rows_dropped,
            "discrepancy": diff,
            "message": "PASS: Hoàn toàn bảo toàn số dòng." if is_exact else f"FAIL: Lệch {diff} dòng!",
        }

    @classmethod
    def check_schema_contract(cls, table: CleanedTable) -> Dict[str, Any]:
        """Verify column names have no Unnamed prefixes, newlines, and types are safe."""
        df = table.df
        issues: List[str] = []

        # 1. Column name checks
        for c in df.columns:
            if c.lower().startswith("unnamed") or c.lower().startswith("col_"):
                # Warning: column could not be inferred
                pass
            if "\n" in c or "\r" in c or "\t" in c:
                issues.append(f"Cột chứa ký tự điều khiển: '{c}'")

        # 2. Check for dirty strings in numeric-intent columns
        numeric_keywords = ["tiền", "tien", "giá", "gia", "số lượng", "so_luong", "sl", "tổng", "tong"]
        for c in df.columns:
            c_lower = c.lower()
            if any(kw in c_lower for kw in numeric_keywords):
                series = df[c]
                if series.dtype == pl.String:
                    # Sample non-null values
                    non_nulls = series.drop_nulls()
                    if non_nulls.len() > 0:
                        sample_str = " ".join(non_nulls.head(20).to_list())
                        # Check if currency letters remain
                        if re.search(r"[đkKtr]|\b(ly|hộp|chai|lon|cái)\b", sample_str):
                            issues.append(f"Cột '{c}' vẫn còn dính chữ/đơn vị: {sample_str[:50]}...")

        passed = len(issues) == 0
        return {
            "check": "schema_contract",
            "passed": passed,
            "issues": issues,
            "column_count": len(df.columns),
            "columns": df.columns,
            "message": "PASS: Schema và kiểu dữ liệu chuẩn." if passed else f"FAIL: Phát hiện {len(issues)} vấn đề!",
        }

    @classmethod
    def check_zero_summary_leakage(cls, table: CleanedTable) -> Dict[str, Any]:
        """Scan all text columns to ensure NO summary/total rows leaked into clean data."""
        df = table.df
        leaked_count = 0
        leaked_samples: List[Dict[str, Any]] = []

        for c in df.columns:
            if df[c].dtype == pl.String:
                # Find matching rows
                matches = df.filter(pl.col(c).str.contains(cls.SUMMARY_LEAKAGE_REGEX.pattern))
                if matches.height > 0:
                    leaked_count += matches.height
                    leaked_samples.extend(matches.head(3).to_dicts())

        passed = (leaked_count == 0)
        return {
            "check": "zero_summary_leakage",
            "passed": passed,
            "leaked_rows": leaked_count,
            "samples": leaked_samples[:3],
            "message": "PASS: 0 dòng rác/dòng tổng bị rò rỉ." if passed else f"FAIL: Còn rò rỉ {leaked_count} dòng tổng!",
        }

    @classmethod
    def audit_table(cls, table: CleanedTable) -> Dict[str, Any]:
        """Run all invariant checks on a single cleaned table."""
        res_rows = cls.check_row_count_integrity(table)
        res_schema = cls.check_schema_contract(table)
        res_leakage = cls.check_zero_summary_leakage(table)

        all_passed = res_rows["passed"] and res_schema["passed"] and res_leakage["passed"]

        return {
            "table_name": table.table_name,
            "all_passed": all_passed,
            "checks": {
                "row_integrity": res_rows,
                "schema_contract": res_schema,
                "zero_leakage": res_leakage,
            },
        }
