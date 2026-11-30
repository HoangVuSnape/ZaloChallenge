"""Silver cleaning (ADR 0003): restore table structure, lose no information.

This step drops completely empty rows and columns and records provenance. It does not type cells,
forward-fill or drop total rows; gold interprets the text by concept."""

import re
from typing import List, Optional, Tuple
import polars as pl

from datamate.core.types import CleanedTable, CleaningStats


class DataCleaner:
    """Master cleaning engine for tabular SME data."""

    # Bookkeeping column that never makes a row or column count as non-empty.
    ROW_NO = "_row_no"

    @classmethod
    def strip_empty_rows_and_columns(cls, df: pl.DataFrame) -> Tuple[pl.DataFrame, int, int]:
        """Drop completely empty rows and columns from DataFrame (``_row_no`` is ignored)."""
        if df.is_empty():
            return df, 0, 0

        orig_rows = df.height
        orig_cols = df.width

        # 1. Drop columns where 100% of cells are null or empty strings
        cols_to_keep: List[str] = []
        for col_name in df.columns:
            series = df[col_name]
            if col_name == cls.ROW_NO:
                cols_to_keep.append(col_name)
                continue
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
            for c in (c for c in filtered_df.columns if c != cls.ROW_NO):
                if filtered_df[c].dtype == pl.String:
                    row_cond = row_cond | (filtered_df[c].is_not_null() & (filtered_df[c].str.strip_chars() != ""))
                else:
                    row_cond = row_cond | filtered_df[c].is_not_null()

            filtered_df = filtered_df.filter(row_cond)

        dropped_rows = orig_rows - filtered_df.height
        return filtered_df, dropped_rows, dropped_cols

    @staticmethod
    def as_text(series: pl.Series) -> pl.Series:
        """A column as the text a person reads in the cell: whole numbers without ``.0``, nulls kept."""
        if series.dtype == pl.String:
            return series
        if series.dtype in (pl.Float32, pl.Float64):
            whole = series.is_not_null() & series.is_finite() & (series == series.round(0)) & (series.abs() < 1e15)
            text = pl.select(
                pl.when(whole).then(series.cast(pl.Int64, strict=False).cast(pl.String))
                .otherwise(series.cast(pl.String)).alias(series.name)
            ).to_series()
            return text
        return series.cast(pl.String, strict=False)

    @staticmethod
    def sheet_year(*names: str) -> Optional[str]:
        """Year named by a sheet, file or table name ("T02-2025" -> "2025"), else None. Only recorded."""
        for name in names:
            m = re.search(r"(?:^|[_\-\sT])(20\d\d)\b", name, re.IGNORECASE)
            if m:
                return m.group(1)
        return None

    @classmethod
    def clean_table(
        cls,
        raw_df: pl.DataFrame,
        table_name: str,
        original_file: str,
        sheet_name: str,
        is_excel: bool = True,
        first_row_no: int = 1,
    ) -> CleanedTable:
        """Restore structure only (ADR 0003): drop empty rows and columns, keep every cell as text.

        Nothing is typed, forward-filled or dropped as a total here; gold does that by concept. Each
        row records where it came from: ``_file``, ``_sheet``, ``_row_no`` (``first_row_no`` + the
        row's position in the raw table, so it names the row in the source sheet) and ``_sheet_year``.
        """
        stats = CleaningStats(original_rows=raw_df.height)

        df = raw_df.with_columns([cls.as_text(raw_df[c]) for c in raw_df.columns]) if raw_df.width else raw_df
        if df.width:
            df = df.with_columns(pl.Series("_row_no", range(first_row_no, first_row_no + df.height), dtype=pl.Int64))
        df, dropped_rows, dropped_cols = cls.strip_empty_rows_and_columns(df)
        stats.empty_rows_dropped = dropped_rows
        stats.empty_columns_dropped = dropped_cols

        year = cls.sheet_year(sheet_name, original_file, table_name)
        df = df.with_columns([
            pl.lit(original_file).alias("_file"),
            pl.lit(sheet_name).alias("_sheet"),
            pl.col("_row_no").cast(pl.String),
            pl.lit(year, dtype=pl.String).alias("_sheet_year"),
        ]) if "_row_no" in df.columns else df
        stats.cleaned_rows = df.height

        return CleanedTable(
            table_name=table_name,
            original_file=original_file,
            sheet_name=sheet_name,
            df=df,
            stats=stats,
            column_names=df.columns,
            column_types={c: "string" for c in df.columns},
        )
