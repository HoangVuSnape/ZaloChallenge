"""Data cleaning pipeline: summary row pruning, forward-filling, and type casting."""

import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
import polars as pl

from datamate.core.types import CleanedTable, CleaningStats
from datamate.ingestion.header_detector import HeaderDetector
from datamate.ingestion.vn_normalizer import VNNormalizer


class DataCleaner:
    """Master cleaning engine for tabular SME data."""

    # Identifying columns where summary labels legitimately appear
    SUMMARY_TARGET_COL_KEYWORDS = (
        "mã", "ma", "ngày", "ngay", "date", "thời gian", "thoi_gian",
        "tên", "ten", "nội dung", "noi_dung", "diễn giải", "dien_giai", "diễn", "dien",
        "bên mua", "khách", "khach", "stt", "đối tác", "doi_tac", "đối_tác", "ct", "chứng từ", "chung_tu", "partner"
    )

    # Safe summary regex with single leading (?i) flag for Python re & Polars Rust regex engine
    SUMMARY_REGEX_SAFE = (
        r"(?i)(?:^(?:tổng\s*cộng|cộng\s*ngày|tổng\s*ngày|cộng\s*tiền|cộng\s*tháng|tổng\s*tháng|"
        r"tổng\s*tiền|tổng\s*hàng|total|grand\s*total|cộng|tổng)$|"
        r"(?:cộng\s*ngày\s*\d|tổng\s*ngày\s*\d|cộng\s*tháng\s*\d|tổng\s*tháng\s*\d|tổng\s*cộng|grand\s*total|"
        r"(?:tổng|cộng)\s*\d{1,2}/\d{1,2}))"
    )

    # Backwards-compatibility aliases
    SUMMARY_PATTERNS = re.compile(SUMMARY_REGEX_SAFE)
    SUMMARY_SUBSTRING_PATTERNS = re.compile(SUMMARY_REGEX_SAFE)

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
        """Detect and remove 'Cộng ngày', 'Tổng ngày', 'Tổng cộng', and other genuine summary rows.

        Guarantees zero false positives on valid transaction rows:
        - Scans only identifying columns (avoids scanning notes, descriptions, promotion text)
        - Always uses .fill_null(False) to prevent Polars 3-valued boolean logic null propagation
        - Compound safeguard: protects lines with valid positive quantity and price/total
        - Never drops rows solely due to NULL invoice IDs or missing optional columns
        """
        if df.is_empty():
            return df, 0

        orig_height = df.height
        is_summary_mask = pl.lit(False)

        # 1. Target strictly identifying text columns (never scan optional notes or descriptions)
        for col in df.columns:
            if df[col].dtype == pl.String:
                col_lower = col.lower()
                if any(kw in col_lower for kw in cls.SUMMARY_TARGET_COL_KEYWORDS):
                    clean_s = df[col].str.strip_chars()
                    # CRITICAL: Always use .fill_null(False) to prevent Polars 3-valued null propagation
                    col_match = clean_s.str.contains(cls.SUMMARY_REGEX_SAFE).fill_null(False)
                    is_summary_mask = is_summary_mask | col_match

        # 2. Compound verification: if a row has a valid positive quantity and price/amount,
        # it is NEVER a summary row, even if text contains summary keywords (e.g. 'Cà phê Cộng').
        qty_cols = [c for c in df.columns if any(k in c.lower() for k in ("số lượng", "so_luong", "sl", "quantity"))]
        price_cols = [
            c for c in df.columns
            if any(k in c.lower() for k in ("đơn giá", "don_gia", "giá", "gia", "thành tiền", "thanh_tien", "tổng tiền", "tong_tien", "tongtien", "total_amount", "amount", "price"))
        ]

        has_qty_and_price = pl.lit(False)
        for q_col in qty_cols:
            for p_col in price_cols:
                # Handle numeric quantity
                if df[q_col].dtype in (pl.Float64, pl.Float32, pl.Int64, pl.Int32, pl.Int16, pl.Int8):
                    has_qty = df[q_col].is_not_null() & (df[q_col] > 0)
                elif df[q_col].dtype == pl.String:
                    clean_q = df[q_col].str.strip_chars()
                    has_qty = clean_q.is_not_null() & (clean_q != "") & (clean_q != "0") & clean_q.str.contains(r"[1-9]").fill_null(False)
                else:
                    has_qty = pl.lit(False)

                # Handle numeric price/amount
                if df[p_col].dtype in (pl.Float64, pl.Float32, pl.Int64, pl.Int32, pl.Int16, pl.Int8):
                    has_price = df[p_col].is_not_null() & (df[p_col] > 0)
                elif df[p_col].dtype == pl.String:
                    clean_p = df[p_col].str.strip_chars()
                    has_price = clean_p.is_not_null() & (clean_p != "") & (clean_p != "0") & clean_p.str.contains(r"[1-9]").fill_null(False)
                else:
                    has_price = pl.lit(False)

                has_qty_and_price = has_qty_and_price | (has_qty & has_price)

        final_summary_mask = is_summary_mask & (~has_qty_and_price.fill_null(False))

        cleaned_df = df.filter(~final_summary_mask)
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
    def cast_column_types(
        cls, df: pl.DataFrame, context_year: Optional[int] = None
    ) -> Tuple[pl.DataFrame, Dict[str, str]]:
        """Intelligently infer and cast string columns to Float64 or standard ISO Date strings."""
        if df.is_empty():
            return df, {}

        new_columns = []
        col_type_map: Dict[str, str] = {}

        DATE_COL_KEYWORDS = {"ngay", "ngày", "date", "time", "thời gian", "thoi_gian"}
        DESC_COL_KEYWORDS = {"tên", "ten", "nội dung", "noi_dung", "diễn giải", "dien_giai", "ghi chú", "ghi_chu", "mô tả", "mo_ta"}
        IDENTIFIER_COL_KEYWORDS = {
            "imei", "seri", "serial", "barcode", "vạch", "vach", "sdt", "phone",
            "điện thoại", "dien_thoai", "mst", "cccd", "cmnd", "mã", "ma_", "_ma"
        }
        PRICE_QTY_KEYWORDS = {
            "giá", "don_gia", "đơn giá", "gia_ban", "gia_nhap", "gia_von", "giá đơn vị", "gia don vi",
            "tiền", "tien", "thành tiền", "thanh_tien", "tổng tiền", "tong_tien", "t.tiền", "t.tien", "ttien",
            "số lượng", "so_luong", "soluong", "sl", "quantity", "price", "amount", "cost", "phi", "phí", "thuế", "vat", "chiet_khau", "chiết khấu"
        }

        for col_name in df.columns:
            series = df[col_name]
            dtype = series.dtype
            lower_name = col_name.lower()
            is_date_named = any(k in lower_name for k in DATE_COL_KEYWORDS)
            is_desc_named = any(k in lower_name for k in DESC_COL_KEYWORDS)
            is_identifier = any(k in lower_name for k in IDENTIFIER_COL_KEYWORDS)
            is_qty_col = any(k in lower_name for k in ("số lượng", "so_luong", "soluong", "sl", "quantity"))
            is_price_or_qty = (not is_date_named) and any(k in lower_name for k in PRICE_QTY_KEYWORDS)

            # Check if native temporal
            if dtype in (pl.Date, pl.Datetime):
                parsed_dates = [VNNormalizer.parse_vn_date(v, context_year=context_year) for v in series.to_list()]
                new_columns.append(pl.Series(col_name, parsed_dates, dtype=pl.String))
                col_type_map[col_name] = "date"
                continue

            # Check if numeric column is actually Excel serial date (e.g. 45717.0 in a workbook exported with serial dates)
            if dtype in (pl.Int64, pl.Int32, pl.Float64, pl.Float32):
                sample_nums = series.drop_nulls().head(30).to_list()
                if (
                    sample_nums
                    and not is_price_or_qty
                    and (is_date_named or (len(sample_nums) >= 5 and all(30000 <= float(v) <= 60000 for v in sample_nums)))
                ):
                    parsed_dates = [VNNormalizer.parse_vn_date(v, context_year=context_year) for v in series.to_list()]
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

            # 1. Test Date conversion (only if not a price/quantity or descriptive column)
            if not is_price_or_qty and not is_desc_named and not is_identifier:
                date_matches = sum(1 for v in non_null_vals if VNNormalizer.parse_vn_date(v, context_year=context_year) is not None)
                if date_matches / len(non_null_vals) >= 0.70:
                    parsed_dates = [VNNormalizer.parse_vn_date(v, context_year=context_year) for v in series.to_list()]
                    new_columns.append(pl.Series(col_name, parsed_dates, dtype=pl.String))
                    col_type_map[col_name] = "date"
                    continue

            # 2. Test Quantity column with fallback (extract leading float regardless of unlisted unit)
            if is_qty_col:
                qty_matches = sum(1 for v in non_null_vals if VNNormalizer.extract_quantity(v) is not None)
                if qty_matches / len(non_null_vals) >= 0.50:
                    parsed_nums = [VNNormalizer.extract_quantity(v) for v in series.to_list()]
                    new_columns.append(pl.Series(col_name, parsed_nums, dtype=pl.Float64))
                    col_type_map[col_name] = "numeric"
                    continue

            # 3. Test General Numeric conversion (excluding text descriptions and identifiers)
            if not is_desc_named and not is_identifier:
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

        # 2. Forward fill merged invoice cells FIRST (for Excel spreadsheets)
        # Ensures line items 2..N inherit invoice codes and are not orphaned!
        if is_excel and ffill:
            df, applied = cls.apply_forward_fill(df)
            stats.ffill_applied = applied

        # 3. Prune genuine summary rows ('Cộng ngày', 'Tổng ngày', 'Tổng cộng')
        df, summary_pruned = cls.prune_summary_rows(df)
        stats.summary_rows_pruned = summary_pruned

        # 4. Cast column types (numeric, date, string)
        # Infer context year from sheet name, file name, or table name (e.g. 'T02-2025' -> 2025)
        context_year = None
        for name_candidate in (sheet_name, original_file, table_name):
            m_yr = re.search(r"(?:^|[_\-\sT])(20\d\d)\b", name_candidate, re.IGNORECASE)
            if m_yr:
                context_year = int(m_yr.group(1))
                break

        df, type_map = cls.cast_column_types(df, context_year=context_year)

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
