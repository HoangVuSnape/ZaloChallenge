# -*- coding: utf-8 -*-
"""
src/data_prep/invariants.py
===========================
Standalone Data Quality and Invariant Auditor for Tabular Data in Zalo DataMate.

Guarantees:
- Zero Polars dependency (strictly uses pandas and numpy).
- 0% runtime overhead during production inference (run strictly on-demand/testing).
- Verifies conservation of row counts, date/numeric schema contracts, and summary row leakage.
"""

import re
from typing import Any, Dict, List, Optional, Pattern, Union
import numpy as np
import pandas as pd


class DataQualityAuditor:
    """
    Independent auditor for verifying data invariants before and after cleaning.
    Compatible with pandas DataFrames and DuckDB lakehouse pipelines.
    """

    SUMMARY_LEAKAGE_REGEX: Pattern = re.compile(
        r"(?:c[oộ]ng\s*ng[aà]y|t[oổ]ng\s*ng[aà]y|t[oổ]ng\s*c[oộ]ng|c[oộ]ng\s*ti[eề]n|t[oổ]ng\s*ti[eề]n|grand\s*total|"
        r"c[oộ]ng\s*th[aá]ng(?:\s*\d{1,2}[/-]\d{4})?|t[oổ]ng\s*th[aá]ng(?:\s*\d{1,2}[/-]\d{4})?|"
        r"t[oổ]ng\s*\d{1,2}[/-]\d{1,2}|c[oộ]ng\s*\d{1,2}[/-]\d{1,2}|"
        r"(?:t[oổ]ng|c[oộ]ng)\s*n[aă]m(?:\s*\d{4}|\s*:|\s*$))",
        re.IGNORECASE,
    )
    ISO_DATE_REGEX: Pattern = re.compile(r"^\d{4}-\d{2}-\d{2}$")

    # Tokens indicating lingering units or currency formats in numeric columns (non-capturing groups)
    LINGERING_UNITS_REGEX: Pattern = re.compile(
        r"(?:"
        r"(?:(?<=\d)|\b)(?:vnđ|vnd|[đkK]|triệu|tỷ|tr|kg|g|ly|hộp|chai|lon|cái|gói|bịch|đĩa|tô|suất|phần|bát|chén|thùng|lốc|cuộn|bó|cây|bao)(?=\b|\d|\W|$)"
        r")",
        re.IGNORECASE,
    )

    # Patterns indicating numeric intent in column names (non-capturing groups)
    NUMERIC_INTENT_REGEX: Pattern = re.compile(
        r"(?:"
        r"ti[eề]n|gi[aá]|t[oổ]ng|tong|"
        r"s[oố][\s_]*l[uư][oợ]ng|"
        r"chi[eế]t[\s_]*kh[aấ]u|"
        r"tr[iị][\s_]*gi[aá]|trigia|"
        r"[đd][oơ]n[\s_]*gi[aá]|"
        r"th[aà]nh[\s_]*ti[eề]n|"
        r"(?<![a-zA-Z0-9])(?:sl|sluong|slg|ck|n[oợ]|ph[ií])(?![a-zA-Z0-9])|"
        r"^sl[a-z_]"
        r")",
        re.IGNORECASE,
    )

    # Exclusions for text/date columns that might contain substrings of numeric keywords
    EXCLUDED_TEXT_REGEX: Pattern = re.compile(
        r"(?:"
        r"th[oơờò]i[\s_]*gian|giao[\s_]*d[iị]ch|di[eêẽễ]n[\s_]*gi[aả]i|"
        r"c[aá]ch[\s_]*ho[aà]n|h[iì]nh[\s_]*th[uứ]c|ph[uư][oơ]ng[\s_]*th[uứ]c|"
        r"tr[aạ]ng[\s_]*th[aá]i|ghi[\s_]*ch[uú]|^m[aã]|l[uư][oợ]t[\s_]*giao|"
        r"ti[eề]n[\s_]*t[eệ]|lo[aạ]i[\s_]*ti[eề]n|[đd][oơ]n[\s_]*v[iị]"
        r")",
        re.IGNORECASE,
    )

    @staticmethod
    def _coerce_int(val: Any, default: int = 0) -> int:
        """Safely convert any numeric / None / string value to int without crashing."""
        if val is None:
            return default
        if isinstance(val, (float, np.floating)):
            if np.isnan(val) or np.isinf(val):
                return default
        try:
            return int(val)
        except (ValueError, TypeError, OverflowError):
            return default

    @staticmethod
    def _is_invalid_number(val: Any) -> bool:
        """Check if value is NaN or Inf."""
        if isinstance(val, (float, np.floating)):
            return bool(np.isnan(val) or np.isinf(val))
        if isinstance(val, str):
            v_lower = val.strip().lower()
            if v_lower in ("nan", "inf", "-inf", "+inf", "infinity", "-infinity"):
                return True
        return False

    @classmethod
    def is_numeric_column_intent(cls, col_name: str) -> bool:
        """Check if column name indicates numeric/financial intent and should not have text units."""
        col_str = str(col_name).strip()
        if not col_str or cls.EXCLUDED_TEXT_REGEX.search(col_str):
            return False
        return bool(cls.NUMERIC_INTENT_REGEX.search(col_str))

    @classmethod
    def check_row_count_integrity(
        cls,
        original_rows: Any,
        cleaned_rows: Optional[int] = None,
        pruned_rows: Optional[int] = None,
        empty_dropped: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Verify that original_rows == cleaned_rows + summary_rows_pruned + empty_rows_dropped.

        Can be called with either:
          1. 4 explicit integers: check_row_count_integrity(orig, clean, pruned, empty)
          2. A dictionary / stats object: check_row_count_integrity(stats_dict)
        """
        if isinstance(original_rows, dict):
            s = original_rows
            orig_raw = s.get("original_rows") or 0
            clean_raw = s.get("cleaned_rows") or 0
            pruned_raw = s.get("pruned_rows") or s.get("summary_rows_pruned") or 0
            empty_raw = s.get("empty_dropped") or s.get("empty_rows_dropped") or 0
        elif hasattr(original_rows, "stats"):
            s = original_rows.stats
            orig_raw = getattr(s, "original_rows", 0) or 0
            clean_raw = getattr(s, "cleaned_rows", 0) or 0
            pruned_raw = getattr(s, "pruned_rows", getattr(s, "summary_rows_pruned", 0)) or 0
            empty_raw = getattr(s, "empty_dropped", getattr(s, "empty_rows_dropped", 0)) or 0
        else:
            orig_raw = original_rows if original_rows is not None else 0
            clean_raw = cleaned_rows if cleaned_rows is not None else 0
            pruned_raw = pruned_rows if pruned_rows is not None else kwargs.get("summary_rows_pruned", 0) or 0
            empty_raw = empty_dropped if empty_dropped is not None else kwargs.get("empty_rows_dropped", 0) or 0

        has_invalid = any(cls._is_invalid_number(v) for v in (orig_raw, clean_raw, pruned_raw, empty_raw))
        orig = cls._coerce_int(orig_raw)
        clean = cls._coerce_int(clean_raw)
        pruned = cls._coerce_int(pruned_raw)
        empty = cls._coerce_int(empty_raw)

        expected_total = clean + pruned + empty
        diff = orig - expected_total

        if has_invalid:
            return {
                "check": "row_count_integrity",
                "passed": False,
                "original_rows": orig,
                "cleaned_rows": clean,
                "expected_rows": expected_total,
                "pruned_rows": pruned,
                "summary_rows_pruned": pruned,
                "empty_dropped": empty,
                "empty_rows_dropped": empty,
                "discrepancy": diff,
                "message": "FAIL: Số dòng chứa giá trị không hợp lệ (NaN hoặc Infinity)!",
            }

        if orig < 0 or clean < 0 or pruned < 0 or empty < 0:
            return {
                "check": "row_count_integrity",
                "passed": False,
                "original_rows": orig,
                "cleaned_rows": clean,
                "expected_rows": expected_total,
                "pruned_rows": pruned,
                "summary_rows_pruned": pruned,
                "empty_dropped": empty,
                "empty_rows_dropped": empty,
                "discrepancy": diff,
                "message": f"FAIL: Số dòng không được âm (orig={orig}, clean={clean}, pruned={pruned}, empty={empty})!",
            }

        is_exact = (diff == 0)

        return {
            "check": "row_count_integrity",
            "passed": is_exact,
            "original_rows": orig,
            "cleaned_rows": clean,
            "expected_rows": expected_total,
            "pruned_rows": pruned,
            "summary_rows_pruned": pruned,
            "empty_dropped": empty,
            "empty_rows_dropped": empty,
            "discrepancy": diff,
            "message": "PASS: Hoàn toàn bảo toàn số dòng." if is_exact else f"FAIL: Lệch {diff} dòng!",
        }

    @classmethod
    def check_schema_contract(cls, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Verify column names have no control characters, no Unnamed/col_ prefixes,
        no duplicate columns, and numeric-intent columns do not contain lingering string units.
        """
        issues: List[str] = []

        if len(df.columns) == 0:
            issues.append("Bảng không có cột nào (0 columns)")

        # 0. Check duplicate column names
        if df.columns.duplicated().any():
            dup_cols = list(df.columns[df.columns.duplicated()])
            issues.append(f"Phát hiện cột trùng lặp: {dup_cols}")

        # 1. Column name checks and dirty strings
        for i, c in enumerate(df.columns):
            c_str = str(c)
            c_clean = c_str.strip().lower()
            if not c_clean:
                issues.append(f"Tên cột rỗng hoặc chỉ chứa khoảng trắng: '{c}'")
            if "\n" in c_str or "\r" in c_str or "\t" in c_str:
                issues.append(f"Cột chứa ký tự điều khiển: '{c}'")
            if c_clean.startswith("unnamed") or c_clean.startswith("col_"):
                issues.append(f"Cột chưa được đặt tên hoặc tên tự sinh: '{c}'")

            # 2. Check for dirty strings in numeric-intent columns
            series = df.iloc[:, i]
            if cls.is_numeric_column_intent(c_str) and not pd.api.types.is_numeric_dtype(series):
                non_nulls = series.dropna().astype(str).str.strip()
                valid_strings = non_nulls[~non_nulls.str.lower().isin(["", "nan", "none", "null", "nat", "-"])]
                if len(valid_strings) > 0:
                    matches = valid_strings[valid_strings.str.contains(cls.LINGERING_UNITS_REGEX, na=False)]
                    if len(matches) > 0:
                        sample_str = " ".join(matches.head(3).tolist())
                        issues.append(f"Cột '{c}' vẫn còn dính chữ/đơn vị: {sample_str[:50]}...")

        passed = (len(issues) == 0)
        return {
            "check": "schema_contract",
            "passed": passed,
            "issues": issues,
            "column_count": len(df.columns),
            "columns": list(df.columns),
            "message": "PASS: Schema và kiểu dữ liệu chuẩn." if passed else f"FAIL: Phát hiện {len(issues)} vấn đề!",
        }

    @classmethod
    def check_zero_summary_leakage(
        cls,
        df: pd.DataFrame,
        pattern: Optional[Union[str, Pattern]] = None,
    ) -> Dict[str, Any]:
        """
        Scan all text/object/category columns to ensure NO summary/total rows leaked into clean data.
        Verifies 0 rows matching SUMMARY_LEAKAGE_REGEX across all columns.
        Uses positional boolean masking to safely handle duplicate column names and duplicate index labels.
        """
        if df.empty or len(df.columns) == 0:
            return {
                "check": "zero_summary_leakage",
                "passed": True,
                "leaked_rows": 0,
                "leaked_patterns": [],
                "samples": [],
                "message": "PASS: 0 dòng rác/dòng tổng bị rò rỉ.",
            }

        pat = pattern or cls.SUMMARY_LEAKAGE_REGEX
        if isinstance(pat, re.Pattern):
            clean_pat_str = re.sub(r"(?<!\\)\((?!\?)", "(?:", pat.pattern)
            search_regex = re.compile(clean_pat_str, pat.flags)
        else:
            clean_pat_str = re.sub(r"(?<!\\)\((?!\?)", "(?:", str(pat))
            search_regex = re.compile(clean_pat_str, re.IGNORECASE)

        n_rows = len(df)
        leaked_mask = np.zeros(n_rows, dtype=bool)
        matched_patterns: List[str] = []

        for i in range(len(df.columns)):
            s = df.iloc[:, i]
            if (
                pd.api.types.is_string_dtype(s)
                or pd.api.types.is_object_dtype(s)
                or isinstance(s.dtype, pd.CategoricalDtype)
            ):
                notna_mask = s.notna().to_numpy()
                if notna_mask.any():
                    # Positional boolean match on non-null subset
                    sub = s.iloc[notna_mask]
                    matched_series = sub.astype(str).str.contains(search_regex, na=False)
                    if matched_series.any():
                        match_arr = np.zeros(n_rows, dtype=bool)
                        match_arr[notna_mask] = matched_series.to_numpy()
                        leaked_mask = leaked_mask | match_arr

                        # Extract matched strings for pattern inventory
                        matched_vals = sub.iloc[matched_series.to_numpy()].astype(str).head(10).tolist()
                        for val in matched_vals:
                            found = search_regex.findall(val)
                            for f in found:
                                f_str = f.strip() if isinstance(f, str) else str(f).strip()
                                if f_str and f_str.lower() not in [p.lower() for p in matched_patterns]:
                                    matched_patterns.append(f_str)

        leaked_count = int(np.sum(leaked_mask))
        leaked_samples: List[Dict[str, Any]] = []
        if leaked_count > 0:
            sample_df = df.iloc[leaked_mask].head(3)
            if sample_df.columns.duplicated().any():
                # Avoid UserWarning about duplicate column names when converting to records
                for r_idx in range(len(sample_df)):
                    row = sample_df.iloc[r_idx]
                    rec: Dict[str, Any] = {}
                    for col_idx, col_name in enumerate(sample_df.columns):
                        key = str(col_name) if str(col_name) not in rec else f"{col_name}_{col_idx}"
                        rec[key] = row.iloc[col_idx]
                    leaked_samples.append(rec)
            else:
                leaked_samples = sample_df.to_dict(orient="records")

        passed = (leaked_count == 0)
        return {
            "check": "zero_summary_leakage",
            "passed": passed,
            "leaked_rows": leaked_count,
            "leaked_patterns": matched_patterns,
            "samples": leaked_samples,
            "message": "PASS: 0 dòng rác/dòng tổng bị rò rỉ." if passed else f"FAIL: Còn rò rỉ {leaked_count} dòng tổng!",
        }

    @classmethod
    def audit_table(
        cls,
        table_name: str,
        df: pd.DataFrame,
        stats: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Run all invariant checks on a single cleaned table.
        """
        if stats is not None:
            res_rows = cls.check_row_count_integrity(stats)
        else:
            res_rows = cls.check_row_count_integrity(
                original_rows=len(df),
                cleaned_rows=len(df),
                pruned_rows=0,
                empty_dropped=0,
            )

        res_schema = cls.check_schema_contract(df)
        res_leakage = cls.check_zero_summary_leakage(df)

        all_passed = bool(res_rows["passed"] and res_schema["passed"] and res_leakage["passed"])

        return {
            "table_name": table_name,
            "all_passed": all_passed,
            "checks": {
                "row_integrity": res_rows,
                "schema_contract": res_schema,
                "zero_leakage": res_leakage,
            },
        }

    @classmethod
    def audit_shop(
        cls,
        business_id: str,
        cleaned_tables: Dict[str, pd.DataFrame],
        shop_stats: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Run comprehensive invariant audits across all tables of a shop.
        """
        all_table_passed = True
        total_orig = 0
        total_clean = 0
        total_pruned = 0
        total_empty = 0
        total_leaked = 0
        table_results: Dict[str, Any] = {}

        for t_name, df in cleaned_tables.items():
            t_stats = shop_stats.get(t_name) if shop_stats else None
            res = cls.audit_table(t_name, df, t_stats)

            r_info = res["checks"]["row_integrity"]
            l_info = res["checks"]["zero_leakage"]

            total_orig += r_info["original_rows"]
            total_clean += r_info["cleaned_rows"]
            total_pruned += r_info["summary_rows_pruned"]
            total_empty += r_info["empty_rows_dropped"]
            total_leaked += l_info["leaked_rows"]

            if not res["all_passed"]:
                all_table_passed = False

            table_results[t_name] = res

        return {
            "business_id": business_id,
            "all_passed": all_table_passed,
            "status": "PASS" if all_table_passed else "FAIL",
            "total_tables": len(cleaned_tables),
            "tables_count": len(cleaned_tables),
            "total_original_rows": total_orig,
            "total_cleaned_rows": total_clean,
            "total_pruned_rows": total_pruned,
            "total_empty_dropped": total_empty,
            "total_leaked_rows": total_leaked,
            "tables": table_results,
            "message": f"Shop {business_id}: {'PASS' if all_table_passed else 'FAIL'}",
        }
