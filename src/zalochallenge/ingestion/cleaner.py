"""Data cleaning pipeline: summary row pruning, forward-filling, and type casting."""

import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
import polars as pl

from zalochallenge.core.types import CleanedTable, CleaningStats
from zalochallenge.ingestion.header_detector import HeaderDetector
from zalochallenge.ingestion.vn_normalizer import VNNormalizer


class DataCleaner:
    """Master cleaning engine for tabular SME data."""

    # Keywords that mark a row as a summary / total row
    SUMMARY_PATTERNS = re.compile(
        r"^(tổng\s*cộng|cộng\s*ngày|cộng\s*tiền|tổng|total|grand\s*total|cộng\s*tháng|tổng\s*tiền|tổng\s*hàng|cộng)$",
        re.IGNORECASE,
    )

    # Partial match for strings like 'Cộng ngày 2024-05-01' or 'Tổng cộng quý 1'
    SUMMARY_SUBSTRING_PATTERNS = re.compile(
        r"(cộng\s*ngày|tổng\s*cộng|cộng\s*tiền|cộng\s*tháng|grand\s*total)",
        re.IGNORECASE,
    )

    # Patterns indicating invoice / transaction header columns to forward-fill
    FFILL_PATTERNS = [
        "mã đơn", "mã hóa đơn", "mã hoá đơn", "mã bill", "mã phiếu",
        "ngày", "ngày lập", "ngày tạo", "ngày bán", "thời gian",
        "khách hàng", "tên khách", "mã khách", "trạng thái"
    ]

    @classmethod
    def strip_empty_rows_and_columns(cls, df: pl.DataFrame) -> Tuple[pl.DataFrame, int, int]:
        """Drop completely empty rows and columns from DataFrame."""
        if df.is_empty():
            return df, 0, 0

        orig_rows = df.height
        orig_cols = df.width

        # 1. Drop columns where 100% of cells are null or empty strings
        cols_to_keep: List[str] = []
        for col_name in df.columns:
            series = df[col_name]
            # Check non-null count
            non_null_s = series.drop_nulls()
            if non_null_s.len() > 0:
                # Check if all non-nulls are just empty strings
                if non_null_s.dtype == pl.String:
                    non_empty_count = non_null_s.filter(non_null_s.str.strip_chars() != "").len()
                    if non_empty_count > 0:
                        cols_to_keep.append(col_name)
                else:
                    cols_to_keep.append(col_name)

        filtered_df = df.select(cols_to_keep) if cols_to_keep else df
        dropped_cols = orig_cols - len(cols_to_keep)

        # 2. Drop rows where all kept columns are null or empty
        if not filtered_df.is_empty() and filtered_df.width > 0:
            # Build condition: at least one column is non-null and not empty string
            row_cond = pl.lit(False)
            for c in filtered_df.columns:
                if filtered_df[c].dtype == pl.String:
                    row_cond = row_cond | (filtered_df[c].is_not_null() & (filtered_df[c].str.strip_chars() != ""))
                else:
                    row_cond = row_cond | filtered_df[c].is_not_null()

            filtered_df = filtered_df.filter(row_cond)

        dropped_rows = orig_rows - filtered_df.height
        return filtered_df, dropped_rows, dropped_cols

    @classmethod
    def prune_summary_rows(
        cls, df: pl.DataFrame, key_id_cols: Optional[List[str]] = None
    ) -> Tuple[pl.DataFrame, int]:
        """Detect and remove 'Cộng ngày', 'Tổng cộng', and other summary rows.

        Handles:
        - Explicit keyword match in string columns (e.g. 'Cộng ngày', 'Tổng cộng')
        - Partial matches in date/group columns (e.g. 'Cộng ngày 05/01/2024')
        - Biz_110 trap: NULL invoice code while revenue column is non-null
        """
        if df.is_empty():
            return df, 0

        orig_height = df.height
        is_summary_mask = pl.lit(False)

        # 1. Scan all string columns for summary patterns
        for col in df.columns:
            if df[col].dtype == pl.String:
                # Strip and check exact match
                clean_s = df[col].str.strip_chars()
                is_summary_mask = is_summary_mask | (
                    clean_s.str.contains(cls.SUMMARY_PATTERNS.pattern)
                    | clean_s.str.contains(cls.SUMMARY_SUBSTRING_PATTERNS.pattern)
                )

        # 2. Check for NULL invoice ID when invoice ID column is present
        # In biz_110: 'Mã bill' is NULL on 429 'Cộng ngày' rows
        if key_id_cols:
            for id_col in key_id_cols:
                if id_col in df.columns:
                    # Check if date or other text contains 'Cộng' when id_col is null
                    is_summary_mask = is_summary_mask | df[id_col].is_null()

        cleaned_df = df.filter(~is_summary_mask)
        pruned_count = orig_height - cleaned_df.height
        return cleaned_df, pruned_count

    @classmethod
    def apply_forward_fill(
        cls, df: pl.DataFrame, target_cols: Optional[List[str]] = None
    ) -> Tuple[pl.DataFrame, bool]:
        """Forward-fill merged header cells (Invoice ID, Date, Customer)."""
        if df.is_empty():
            return df, False

        cols_to_fill: List[str] = []
        if target_cols:
            cols_to_fill = [c for c in target_cols if c in df.columns]
        else:
            # Auto-detect invoice header columns
            for col in df.columns:
                lower = col.lower()
                for pat in cls.FFILL_PATTERNS:
                    if pat in lower:
                        cols_to_fill.append(col)
                        break

        if not cols_to_fill:
            return df, False

        exprs = []
        for col in df.columns:
            if col in cols_to_fill:
                exprs.append(pl.col(col).forward_fill())
            else:
                exprs.append(pl.col(col))

        return df.with_columns(exprs), True

    @classmethod
    def cast_column_types(cls, df: pl.DataFrame) -> Tuple[pl.DataFrame, Dict[str, str]]:
        """Intelligently infer and cast string columns to Float64 or standard ISO Date strings."""
        if df.is_empty():
            return df, {}

        new_columns = []
        col_type_map: Dict[str, str] = {}

        DATE_COL_KEYWORDS = {"ngay", "ngày", "date", "time", "thời gian", "thoi_gian"}

        for col_name in df.columns:
            series = df[col_name]
            dtype = series.dtype
            lower_name = col_name.lower()
            is_date_named = any(k in lower_name for k in DATE_COL_KEYWORDS)

            # Check if native temporal
            if dtype in (pl.Date, pl.Datetime):
                parsed_dates = [VNNormalizer.parse_vn_date(v) for v in series.to_list()]
                new_columns.append(pl.Series(col_name, parsed_dates, dtype=pl.String))
                col_type_map[col_name] = "date"
                continue

            # Check if numeric column is actually Excel serial date (e.g. 45717.0 in biz_107)
            if dtype in (pl.Int64, pl.Int32, pl.Float64, pl.Float32):
                sample_nums = series.drop_nulls().head(30).to_list()
                if sample_nums and (is_date_named or (len(sample_nums) >= 5 and all(30000 <= float(v) <= 60000 for v in sample_nums))):
                    parsed_dates = [VNNormalizer.parse_vn_date(v) for v in series.to_list()]
                    new_columns.append(pl.Series(col_name, parsed_dates, dtype=pl.String))
                    col_type_map[col_name] = "date"
                    continue
                else:
                    col_type_map[col_name] = "numeric"
                    new_columns.append(series)
                    continue

            # Analyze sample of non-null string values
            non_null_vals = series.drop_nulls().head(50).to_list()
            if not non_null_vals:
                col_type_map[col_name] = "string"
                new_columns.append(series)
                continue

            # 1. Test Date conversion
            date_matches = sum(1 for v in non_null_vals if VNNormalizer.parse_vn_date(v) is not None)
            if date_matches / len(non_null_vals) >= 0.70:
                parsed_dates = [VNNormalizer.parse_vn_date(v) for v in series.to_list()]
                new_columns.append(pl.Series(col_name, parsed_dates, dtype=pl.String))
                col_type_map[col_name] = "date"
                continue

            # 2. Test Numeric conversion
            num_matches = sum(1 for v in non_null_vals if VNNormalizer.parse_vn_number(v) is not None)
            if num_matches / len(non_null_vals) >= 0.70:
                parsed_nums = [VNNormalizer.parse_vn_number(v) for v in series.to_list()]
                new_columns.append(pl.Series(col_name, parsed_nums, dtype=pl.Float64))
                col_type_map[col_name] = "numeric"
                continue

            # Fallback: keep as String
            col_type_map[col_name] = "string"
            new_columns.append(series)

        return pl.DataFrame(new_columns), col_type_map

    @classmethod
    def clean_table(
        cls,
        raw_df: pl.DataFrame,
        table_name: str,
        original_file: str,
        sheet_name: str,
        is_excel: bool = True,
        ffill: bool = True,
    ) -> CleanedTable:
        """Run the comprehensive 5-step cleaning pipeline on any input DataFrame."""
        stats = CleaningStats(original_rows=raw_df.height)

        # 1. Strip completely empty rows & cols
        df, dropped_rows, dropped_cols = cls.strip_empty_rows_and_columns(raw_df)
        stats.empty_rows_dropped = dropped_rows
        stats.empty_columns_dropped = dropped_cols

        # 2. Prune summary rows ('Cộng ngày', 'Tổng cộng')
        df, summary_pruned = cls.prune_summary_rows(df)
        stats.summary_rows_pruned = summary_pruned

        # 3. Forward fill merged invoice cells if requested and is Excel
        if is_excel and ffill:
            df, applied = cls.apply_forward_fill(df)
            stats.ffill_applied = applied

        # 4. Cast column types (numeric, date, string)
        df, type_map = cls.cast_column_types(df)

        stats.cleaned_rows = df.height

        return CleanedTable(
            table_name=table_name,
            original_file=original_file,
            sheet_name=sheet_name,
            df=df,
            stats=stats,
            column_names=df.columns,
            column_types=type_map,
        )
