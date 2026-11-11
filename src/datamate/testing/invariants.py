# -*- coding: utf-8 -*-
"""Data Quality Invariants & Auditing Rules for Preprocessing Pipeline.

Provides non-tautological, mathematically rigorous data quality invariants:
- check_zero_unexpected_nan: Verifies zero unexpected NaNs on extractable patterns.
- check_row_retention_anomaly: Detects suspicious row drops (>5% or false positives).
- check_mass_conservation: Reconciles line-item math and summary totals.
- check_zero_summary_leakage: Asserts zero summary keywords remain in cleaned data.
- check_schema_contract: Validates column names and type purity.
- check_row_count_integrity: Verifies arithmetic accountability of row counts.
"""

import math
import re
from typing import Any, Dict, List, Optional, Tuple, Union
import polars as pl

from datamate.core.types import CleanedTable
from datamate.ingestion.vn_normalizer import VNNormalizer


# Retail unit pattern for extractable quantity identification
EXTRACTABLE_UNIT_PATTERN = re.compile(
    r"(?i)\b\d+(?:[.,]\d+)?\s*(?:"
    r"quả|qua|lốc|loc|chai|hộp|hop|lon|bó|bo|bịch|bich|cây|cay|can|bình|binh|"
    r"gói|goi|thùng|thung|bao|két|ket|cục|cuc|viên|vien|túi|tui|đôi|doi|bộ|bo|"
    r"kg|g|lít|lit|ml|m|m2|m3|tuýp|tuyp|cuộn|con|xe|chiếc|chiec|cái|cai|bắp|bap|củ|cu|"
    r"nải|nai|mớ|mo|nhánh|nhanh|tép|tep|vỉ|vi|ly|cốc|coc|chén|chen|đĩa|dia|dĩa|"
    r"suất|suat|phần|phan|ổ|o|set|combo|lọ|lo|nồi|noi|tô|to|tấm|tam|tấn|tan|lần|lan)\b"
)

# Numeric / currency token pattern
EXTRACTABLE_NUMERIC_PATTERN = re.compile(
    r"(?i)(?:[+-]?\d+(?:[\d.,\s]*\d+)?)\s*(?:[đđvndVND\$kKtr]|đồng)?"
)

# Date pattern
EXTRACTABLE_DATE_PATTERN = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})\b"
)

# Summary leakage regex
SUMMARY_LEAKAGE_REGEX = re.compile(
    r"(?i)(?:^(?:tổng\s*cộng|cộng\s*ngày|tổng\s*ngày|cộng\s*tiền|grand\s*total|tổng\s*tháng|cộng\s*tháng)$|"
    r"(?:cộng\s*ngày\s*\d|tổng\s*ngày\s*\d|cộng\s*tháng\s*\d|tổng\s*tháng\s*\d|tổng\s*cộng|grand\s*total|"
    r"(?:tổng|cộng)\s*\d{1,2}/\d{1,2}))"
)


def _non_empty_rows(df: pl.DataFrame) -> pl.DataFrame:
    """Rows with at least one non-blank cell."""
    if df.is_empty() or df.width == 0:
        return df
    mask = ~pl.all_horizontal([
        pl.col(c).is_null() | (pl.col(c).cast(pl.String, strict=False).str.strip_chars() == "") for c in df.columns
    ])
    return df.filter(mask)


def _is_extractable_string(val_str: str, is_numeric_col: bool, is_date_col: bool) -> bool:
    """Determine if a non-empty raw string contains an extractable value."""
    s = val_str.strip()
    if not s or s.lower() in ("none", "null", "nan", "na", "-", "--", "n/a"):
        return False

    if is_numeric_col:
        # Check if contains commercial unit ('3 quả', '2 lốc', etc.)
        if EXTRACTABLE_UNIT_PATTERN.search(s):
            return True
        # Check standard normalizer or quantity extractor
        if VNNormalizer.extract_quantity(s) is not None:
            return True
        if VNNormalizer.parse_vn_number(s) is not None:
            return True
        # If it has digits and looks like a number/currency
        if re.search(r"\d", s):
            clean_test = re.sub(r"[^\d.,-]", "", s)
            if clean_test and any(c.isdigit() for c in clean_test):
                return True

    if is_date_col:
        if EXTRACTABLE_DATE_PATTERN.search(s):
            return True
        if VNNormalizer.parse_vn_date(s) is not None:
            return True
        # Excel serial date in string form (e.g. '45717' or '45717.0')
        try:
            f = float(s)
            if 30000 <= f <= 65000:
                return True
        except ValueError:
            pass

    return False


def check_zero_unexpected_nan(
    raw_df: Union[pl.DataFrame, CleanedTable],
    cleaned_df: Optional[pl.DataFrame] = None,
    table_name: str = "table",
    key_cols: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Verify zero unexpected NaNs on extractable patterns ('3 quả', '2 lốc', etc.).

    Flags any new NaN on extractable cells with exact row index, column, raw string.

    Args:
        raw_df: Raw Polars DataFrame before cleaning, or CleanedTable object.
        cleaned_df: Cleaned Polars DataFrame (optional if raw_df is CleanedTable).
        table_name: Identifier for reporting.
        key_cols: Optional key column names for row alignment if row counts differ.

    Returns:
        Dict containing passed status, violation count, and list of violations.
    """
    if isinstance(raw_df, CleanedTable):
        cleaned_df = raw_df.df
        table_name = raw_df.table_name
        # Note: if raw_df was passed as CleanedTable without separate raw_df,
        # we check cleaned_df for internal consistency.
        raw_df = cleaned_df

    if cleaned_df is None:
        raise ValueError("cleaned_df must be provided when raw_df is a pl.DataFrame")

    violations: List[Dict[str, Any]] = []
    total_cells_checked = 0

    # Determine column mapping between raw and cleaned
    raw_cols = raw_df.columns
    clean_cols = cleaned_df.columns

    # Align rows: if row count differs, simulate the row drop tracking
    aligned_raw = raw_df
    row_idx_map: Optional[List[int]] = None

    if raw_df.height != cleaned_df.height and raw_df.height > 0:
        try:
            # Trace rows with an index column
            indexed_raw = raw_df.with_columns(
                pl.Series("__raw_row_idx__", list(range(raw_df.height)))
            )
            # Apply empty row stripping
            non_empty_mask = ~pl.all_horizontal(
                [
                    pl.col(c).is_null() | (pl.col(c).cast(pl.String, strict=False).str.strip_chars() == "")
                    for c in raw_cols
                ]
            )
            # Silver keeps every non-empty row (ADR 0003): no summary pruning to replay here.
            filtered_raw = indexed_raw.filter(non_empty_mask)

            if filtered_raw.height == cleaned_df.height:
                aligned_raw = filtered_raw
                row_idx_map = filtered_raw["__raw_row_idx__"].to_list()
        except Exception:
            # Fallback to positional alignment up to min height
            pass

    # Inspect each column in cleaned_df
    for col in clean_cols:
        # Match raw column name
        raw_col = col if col in raw_cols else None
        if raw_col is None:
            # Check case-insensitive match
            for rc in raw_cols:
                if rc.strip().lower() == col.strip().lower():
                    raw_col = rc
                    break
        if raw_col is None:
            continue

        clean_series = cleaned_df[col]
        raw_series = aligned_raw[raw_col]

        # Determine column intent
        col_lower = col.lower()
        is_identifier = any(k in col_lower for k in ("imei", "seri", "serial", "barcode", "vạch", "vach", "sdt", "phone", "điện thoại", "dien_thoai", "mst", "cccd", "cmnd", "mã", "ma_"))
        if is_identifier:
            continue

        is_date_col = any(k in col_lower for k in ("ngày", "ngay", "date", "time", "thời gian", "thoi_gian"))
        is_qty_col = any(k in col_lower for k in ("số lượng", "so_luong", "soluong", "sl", "quantity"))
        is_price_col = (not is_date_col) and any(k in col_lower for k in ("đơn giá", "don_gia", "đơn_giá", "gia_ban", "gia_nhap", "giá", "tiền", "tien", "thành tiền", "thanh_tien", "tổng tiền", "tong_tien"))
        is_numeric_type = clean_series.dtype in (pl.Float64, pl.Float32, pl.Int64, pl.Int32, pl.Int16, pl.Int8)
        is_numeric_col = is_numeric_type or is_qty_col or is_price_col

        if not (is_numeric_col or is_date_col):
            continue

        min_len = min(clean_series.len(), raw_series.len())
        for i in range(min_len):
            total_cells_checked += 1
            clean_val = clean_series[i]

            is_clean_nan = False
            if clean_val is None:
                is_clean_nan = True
            elif isinstance(clean_val, float) and math.isnan(clean_val):
                is_clean_nan = True

            if is_clean_nan:
                raw_val = raw_series[i]
                if raw_val is None:
                    continue  # Expected NaN (cell was already empty in raw data)

                raw_str = str(raw_val).strip()
                if not raw_str:
                    continue  # Expected NaN (blank string)

                # Check if raw value was extractable
                if _is_extractable_string(raw_str, is_numeric_col, is_date_col):
                    actual_raw_idx = row_idx_map[i] if row_idx_map is not None and i < len(row_idx_map) else i
                    violations.append({
                        "row_index": actual_raw_idx,
                        "cleaned_row_index": i,
                        "column": col,
                        "raw_value": raw_str,
                        "pattern_type": "quantity/numeric" if is_numeric_col else "date",
                        "reason": f"Extractable string '{raw_str}' was converted to NaN/None in cleaned data",
                    })

    passed = (len(violations) == 0)
    return {
        "check": "zero_unexpected_nan",
        "passed": passed,
        "table_name": table_name,
        "unexpected_nan_count": len(violations),
        "total_cells_checked": total_cells_checked,
        "violations": violations[:50],  # cap at 50 for reporting
        "message": (
            f"PASS: 0 unexpected NaNs on extractable patterns in table '{table_name}'."
            if passed
            else f"FAIL: Found {len(violations)} unexpected NaNs on extractable patterns in table '{table_name}'!"
        ),
    }


def check_row_retention_anomaly(
    table: CleanedTable,
    raw_df: Optional[pl.DataFrame] = None,
) -> Dict[str, Any]:
    """Detect suspicious pruning (>5% or non-summary rows dropped).

    Args:
        table: The CleanedTable to audit.
        raw_df: Optional raw DataFrame to audit dropped rows.

    Returns:
        Dict containing check results and any detected anomalies.
    """
    stats = table.stats
    orig_rows = stats.original_rows
    clean_rows = stats.cleaned_rows
    pruned_rows = stats.summary_rows_pruned
    empty_rows = stats.empty_rows_dropped

    if orig_rows == 0:
        return {
            "check": "row_retention_anomaly",
            "passed": True,
            "table_name": table.table_name,
            "original_rows": 0,
            "cleaned_rows": 0,
            "summary_rows_pruned": 0,
            "pruned_ratio": 0.0,
            "false_positive_drops": 0,
            "issues": [],
            "message": "PASS: Bảng rỗng (0 dòng).",
        }

    pruned_ratio = pruned_rows / orig_rows
    false_positives = 0
    issues: List[str] = []
    labelled_summary_rows = 0

    # If raw_df is provided and pruning occurred, inspect what was dropped
    if raw_df is not None and pruned_rows > 0:
        # Reconstruct dropped summary mask on the raw non-empty rows (no pipeline code: ADR 0003).
        non_empty = _non_empty_rows(raw_df)

        # Audit rows that were dropped by summary pruning
        # Any dropped row with valid positive quantity and price is a false positive!
        is_summary_mask = pl.Series(False for _ in range(non_empty.height))
        # Re-check summary mask on target columns
        target_cols = [
            c for c in non_empty.columns
            if any(k in c.lower() for k in (
                "mã", "ma", "ngày", "ngay", "date", "tên", "ten",
                "nội dung", "noi_dung", "diễn giải", "dien_giai", "khách", "stt"
            ))
        ]
        if not target_cols:
            target_cols = [c for c in non_empty.columns if non_empty[c].dtype == pl.String]

        for col in target_cols:
            clean_s = non_empty[col].cast(pl.String, strict=False).str.strip_chars()
            match_mask = clean_s.str.contains(r"(?i)(?:cộng\s*ngày|tổng\s*ngày|tổng\s*cộng|grand\s*total)").fill_null(False)
            is_summary_mask = is_summary_mask | match_mask

        dropped_df = non_empty.filter(is_summary_mask)
        labelled_summary_rows = dropped_df.height
        # Check if any dropped row had positive numeric transactions
        num_cols = [c for c in dropped_df.columns if dropped_df[c].dtype in (pl.Float64, pl.Int64)]
        qty_col = next((c for c in num_cols if any(k in c.lower() for k in ("số lượng", "so_luong", "sl"))), None)
        price_col = next((c for c in num_cols if any(k in c.lower() for k in ("đơn giá", "don_gia", "giá", "gia"))), None)

        if qty_col and price_col:
            for row_dict in dropped_df.iter_rows(named=True):
                q = row_dict.get(qty_col)
                p = row_dict.get(price_col)
                if q is not None and p is not None and float(q) > 0 and float(p) > 0:
                    false_positives += 1
                    issues.append(f"Dòng giao dịch hợp lệ bị lọc nhầm: Qty={q}, Price={p}")

    # Flag anomaly if > 5% pruned, unless every pruned row carries its own subtotal label
    # ("Cộng ngày", "Tổng cộng", ...): an export that interleaves daily subtotals prunes many rows legitimately.
    is_known_summary_table = (labelled_summary_rows >= pruned_rows > 0) or ("cộng ngày" in " ".join(stats.notes).lower())
    suspicious_rate = (pruned_ratio > 0.05) and not is_known_summary_table
    if suspicious_rate:
        issues.append(f"Tỷ lệ lọc dòng bất thường: {pruned_ratio:.2%} (>5.0%)")

    if false_positives > 0:
        issues.append(f"Phát hiện {false_positives} dòng hợp lệ bị lọc nhầm (false positives)!")

    # Check for complete table wipeout
    if clean_rows == 0 and orig_rows > 0:
        issues.append("Toàn bộ bảng bị xóa sạch sau tiền xử lý (0 clean rows)!")

    passed = (false_positives == 0) and not suspicious_rate and not (clean_rows == 0 and orig_rows > 0)
    return {
        "check": "row_retention_anomaly",
        "passed": passed,
        "table_name": table.table_name,
        "original_rows": orig_rows,
        "cleaned_rows": clean_rows,
        "summary_rows_pruned": pruned_rows,
        "pruned_ratio": pruned_ratio,
        "false_positive_drops": false_positives,
        "suspicious": suspicious_rate or (false_positives > 0),
        "issues": issues,
        "message": (
            f"PASS: Bảo toàn dòng hợp lệ (Pruned: {pruned_rows}/{orig_rows} = {pruned_ratio:.2%}, 0 false positives)."
            if passed
            else f"FAIL: Phát hiện bất thường bảo toàn dòng ({len(issues)} vấn đề: {'; '.join(issues[:3])})"
        ),
    }


def check_mass_conservation(
    table: CleanedTable,
    raw_df: Optional[pl.DataFrame] = None,
) -> Dict[str, Any]:
    """Verify transaction item financial sum vs totals, or daily summary consistency.

    Reconciles:
    1. Line-item math: quantity * unit_price approx total_amount.
    2. Daily summary consistency: sum of day's bills equals pruned day summary row.
    3. Finite numerical integrity of financial metrics.

    Args:
        table: CleanedTable to audit.
        raw_df: Optional raw DataFrame for summary row reconciliation.

    Returns:
        Dict containing reconciliation results and discrepancies.
    """
    df = table.df
    issues: List[str] = []
    recon_type = "aggregate_finiteness"
    discrepancy = 0.0

    if df.height == 0:
        return {
            "check": "mass_conservation",
            "passed": True,
            "table_name": table.table_name,
            "reconciliation_type": "empty_table",
            "discrepancy": 0.0,
            "issues": [],
            "message": "PASS: Bảng rỗng (0 dòng).",
        }

    # 1. Daily summary reconciliation: an export that interleaves its own "Cộng ngày dd/mm/yyyy"
    # subtotal rows must have its cleaned bills for that day add up to the subtotal it printed.
    date_col = next((c for c in df.columns if any(k in c.lower() for k in ("ngày giao dịch", "ngay_giao_dich"))), None)
    total_col = next((c for c in df.columns if c.lower() in ("tongtien", "tổng tiền", "tong_tien")), None)

    if date_col and total_col and raw_df is not None and total_col in raw_df.columns:
        day_pattern = r"(?i)cộng\s*ngày\s*(\d{1,2})/(\d{1,2})/(\d{4})"
        cleaned_days = df[date_col].cast(pl.String, strict=False).str.slice(0, 10)
        cleaned_totals = df[total_col].cast(pl.Float64, strict=False)
        for r_col in raw_df.columns:
            labels = raw_df[r_col].cast(pl.String, strict=False)
            subtotal_rows = raw_df.filter(labels.str.contains(day_pattern).fill_null(False))
            if subtotal_rows.height == 0:
                continue
            recon_type = "daily_summary_reconciliation"
            parts = subtotal_rows[r_col].cast(pl.String).str.extract_groups(day_pattern)
            printed = subtotal_rows[total_col].cast(pl.Float64, strict=False)
            for d, m, y, expected in zip(parts.struct.field("1"), parts.struct.field("2"),
                                         parts.struct.field("3"), printed):
                if expected is None:
                    continue
                day = f"{y}-{int(m):02d}-{int(d):02d}"
                actual = float(cleaned_totals.filter(cleaned_days == day).drop_nulls().sum())
                diff = abs(actual - expected)
                discrepancy = max(discrepancy, diff)
                if diff > 0.01:
                    issues.append(f"Lệch tổng ngày {day}: Thực tế {actual} vs dòng Cộng ngày {expected}")
            break

    # 2. Line-item math reconciliation: Qty * Price ~ Amount
    cols_lower = {c: c.lower() for c in df.columns}
    qty_col = next((c for c, l in cols_lower.items() if any(k in l for k in ("số lượng", "so_luong", "soluong", "slg", "quantity")) and "lẻ" not in l and "le" not in l), None)
    if not qty_col:
        qty_col = next((c for c, l in cols_lower.items() if any(k in l for k in ("số lượng", "so_luong", "soluong", "sl", "quantity"))), None)

    price_col = next((c for c, l in cols_lower.items() if any(k in l for k in ("đơn giá", "don_gia", "đơn_giá", "unit_price", "giá bán", "gia_ban", "giá nhập", "gia_nhap")) and not any(x in l for x in ("giảm", "giam", "chiết khấu", "chiet_khau"))), None)
    if not price_col:
        price_col = next((c for c, l in cols_lower.items() if any(k in l for k in ("giá", "gia")) and not any(x in l for x in ("thành tiền", "tổng", "phiếu", "mã đơn", "số đơn", "giảm", "giam", "chiết khấu", "chiet_khau", "hđ", "hd"))), None)
    
    # Strictly prioritize line-item amount ("thành tiền") over document-level grand totals ("tổng tiền phiếu", "tổng đơn")
    amount_col = next((c for c, l in cols_lower.items() if any(k in l for k in ("thành tiền", "thanh_tien", "tien_hang", "tiền hàng", "amount")) and not any(x in l for x in ("phiếu", "phieu", "hóa đơn", "hoa_don"))), None)
    if not amount_col:
        amount_col = next((c for c, l in cols_lower.items() if any(k in l for k in ("tổng tiền", "tong_tien", "tiền", "tien")) and not any(x in l for x in ("phiếu", "phieu", "hóa đơn", "hoa_don"))), None)

    if qty_col and price_col and amount_col:
        recon_type = "line_item_math"
        # Cast to float
        q_s = df[qty_col].cast(pl.Float64, strict=False)
        p_s = df[price_col].cast(pl.Float64, strict=False)
        a_s = df[amount_col].cast(pl.Float64, strict=False)

        valid_mask = q_s.is_not_null() & p_s.is_not_null() & a_s.is_not_null() & (q_s > 0) & (p_s > 0) & (a_s > 0)
        sample_df = df.filter(valid_mask)

        if sample_df.height > 10:
            q_vals = sample_df[qty_col].cast(pl.Float64).to_list()
            p_vals = sample_df[price_col].cast(pl.Float64).to_list()
            a_vals = sample_df[amount_col].cast(pl.Float64).to_list()

            matches = 0
            for q, p, a in zip(q_vals, p_vals, a_vals):
                expected = q * p
                # Allow rounding and standard discounts up to 10%
                if abs(expected - a) <= max(1.0, 0.10 * expected):
                    matches += 1

            match_rate = matches / len(q_vals)
            if match_rate < 0.70:
                issues.append(f"Tỷ lệ khớp công thức Qty * Đơn giá = Thành tiền thấp: {match_rate:.1%} (<70%)")

    # 3. Check finite numbers on all numeric columns
    for c in df.columns:
        if df[c].dtype in (pl.Float64, pl.Float32):
            non_nulls = df[c].drop_nulls()
            if non_nulls.len() > 0:
                total_val = non_nulls.sum()
                if math.isnan(total_val) or math.isinf(total_val):
                    issues.append(f"Cột '{c}' có giá trị sum không hợp lệ (NaN hoặc Inf)!")

    passed = (len(issues) == 0)
    return {
        "check": "mass_conservation",
        "passed": passed,
        "table_name": table.table_name,
        "reconciliation_type": recon_type,
        "discrepancy": discrepancy,
        "issues": issues,
        "message": (
            f"PASS: Bảo toàn khối lượng và cân đối tài chính ({recon_type})."
            if passed
            else f"FAIL: Vi phạm bảo toàn khối lượng tài chính ({'; '.join(issues[:2])})"
        ),
    }


def check_row_count_integrity(table: CleanedTable) -> Dict[str, Any]:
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


def check_schema_contract(table: CleanedTable) -> Dict[str, Any]:
    """Verify column names have no Unnamed prefixes, newlines, and types are safe."""
    df = table.df
    issues: List[str] = []

    # 1. Column name checks
    for c in df.columns:
        if "\n" in c or "\r" in c or "\t" in c:
            issues.append(f"Cột chứa ký tự điều khiển: '{c}'")

    # 2. Check for dirty strings in numeric-intent columns
    numeric_keywords = ["tiền", "tien", "giá", "gia", "số lượng", "so_luong", "sl", "tổng", "tong"]
    excluded_desc_keywords = {
        "diễn giải", "dien_giai", "diengiai", "giao dịch", "giao_dich", "giaodich",
        "loại", "loai", "tên", "ten", "mã", "ma", "ghi chú", "ghi_chu", "ghichu",
        "mô tả", "mo_ta", "mota", "trạng thái", "trang_thai", "trangthai"
    }
    for c in df.columns:
        c_lower = c.lower()
        if any(ex in c_lower for ex in excluded_desc_keywords):
            continue
        if any(kw in c_lower for kw in numeric_keywords):
            series = df[c]
            if series.dtype == pl.String:
                non_nulls = series.drop_nulls()
                if non_nulls.len() > 0:
                    sample_str = " ".join(non_nulls.head(20).to_list())
                    if re.search(r"(?:[0-9]\s*(?:[đĐvndVND\$kK]|đồng|dong|\btr\b)|\b(?:ly|hộp|chai|lon|cái|quả|lốc|bịch|gói|can|thùng|bó)\b)", sample_str, re.IGNORECASE):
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


def check_zero_summary_leakage(table: CleanedTable) -> Dict[str, Any]:
    """Scan all text columns to ensure NO summary/total rows leaked into clean data."""
    df = table.df
    leaked_count = 0
    leaked_samples: List[Dict[str, Any]] = []

    # Check text columns
    for c in df.columns:
        if df[c].dtype == pl.String:
            clean_s = df[c].str.strip_chars()
            matches = df.filter(clean_s.str.contains(SUMMARY_LEAKAGE_REGEX.pattern).fill_null(False))
            # Protect legitimate items with quantity > 0 and price > 0
            if matches.height > 0:
                for row_dict in matches.iter_rows(named=True):
                    # If this is a real product with positive qty, not a leaked summary
                    qty_val = next((row_dict[k] for k in row_dict if any(q in k.lower() for q in ("số lượng", "so_luong", "sl"))), None)
                    price_val = next((row_dict[k] for k in row_dict if any(p in k.lower() for p in ("đơn giá", "don_gia", "giá", "gia"))), None)
                    is_product = False
                    if qty_val is not None and price_val is not None:
                        try:
                            if float(qty_val) > 0 and float(price_val) > 0:
                                is_product = True
                        except (ValueError, TypeError):
                            pass
                    if not is_product:
                        leaked_count += 1
                        if len(leaked_samples) < 3:
                            leaked_samples.append(row_dict)

    passed = (leaked_count == 0)
    return {
        "check": "zero_summary_leakage",
        "passed": passed,
        "leaked_rows": leaked_count,
        "samples": leaked_samples,
        "message": "PASS: 0 dòng rác/dòng tổng bị rò rỉ." if passed else f"FAIL: Còn rò rỉ {leaked_count} dòng tổng!",
    }


class InvariantAuditor:
    """Facade class aggregating all invariant checks for a table."""

    check_row_count_integrity = staticmethod(check_row_count_integrity)
    check_schema_contract = staticmethod(check_schema_contract)
    check_zero_summary_leakage = staticmethod(check_zero_summary_leakage)
    check_zero_unexpected_nan = staticmethod(check_zero_unexpected_nan)
    check_row_retention_anomaly = staticmethod(check_row_retention_anomaly)
    check_mass_conservation = staticmethod(check_mass_conservation)

    @classmethod
    def audit_table(cls, table: CleanedTable, raw_df: Optional[pl.DataFrame] = None) -> Dict[str, Any]:
        """Run all invariant checks on a single cleaned table."""
        res_rows = cls.check_row_count_integrity(table)
        res_schema = cls.check_schema_contract(table)
        res_leakage = cls.check_zero_summary_leakage(table)
        res_retention = cls.check_row_retention_anomaly(table, raw_df=raw_df)
        res_mass = cls.check_mass_conservation(table, raw_df=raw_df)

        checks = {
            "row_integrity": res_rows,
            "schema_contract": res_schema,
            "zero_leakage": res_leakage,
            "row_retention": res_retention,
            "mass_conservation": res_mass,
        }

        if raw_df is not None:
            res_nan = cls.check_zero_unexpected_nan(raw_df=raw_df, cleaned_df=table.df, table_name=table.table_name)
            checks["zero_unexpected_nan"] = res_nan

        all_passed = all(c["passed"] for c in checks.values())

        return {
            "table_name": table.table_name,
            "all_passed": all_passed,
            "checks": checks,
        }


# Backwards compatibility: DataQualityAuditor points to the full engine in data_auditor
try:
    from datamate.testing.data_auditor import DataQualityAuditor
except ImportError:
    DataQualityAuditor = InvariantAuditor

