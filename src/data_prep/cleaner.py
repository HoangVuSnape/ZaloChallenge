# -*- coding: utf-8 -*-
"""
src/data_prep/cleaner.py
========================
Data Cleaning, Normalization, Header Detection, and Summary Pruning Engine for Zalo DataMate.

Guarantees:
- Zero Polars dependency (strictly uses 100% pure pandas and numpy).
- Python 3.9 compatibility with safe fixed-width regexes and non-capturing groups (0 UserWarnings).
- Header detection with keyword scoring, density weighting, and length-based title penalties.
- Summary row pruning (eliminates trap rows like the 429 'Cộng ngày' rows in biz_110).
- Forward-fill on merged Excel transaction headers (disabled on flat CSVs).
- Vietnamese date, numeric, currency, and unit normalization.
- Invariant compliance verified by DataQualityAuditor.
"""

from __future__ import annotations

import datetime
import re
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# 1. Text & Series Normalizers (Backward Compatible)
# ---------------------------------------------------------------------------

def normalize_text(text: Any) -> str:
    """Normalize Unicode to NFC form and collapse redundant whitespaces."""
    if text is None or pd.isna(text):
        return ""
    if not isinstance(text, str):
        text = str(text)
    text = unicodedata.normalize("NFC", text)
    return re.sub(r"\s+", " ", text).strip()


def clean_column_name(col: Any) -> str:
    """Sanitize a single column name."""
    cleaned = HeaderDetector.clean_column_names([col])
    return cleaned[0] if cleaned else "col_1"


def clean_numeric_series(series: pd.Series) -> pd.Series:
    """Convert an arbitrary object/text Series into clean float64 using VNNormalizer."""
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    return series.map(VNNormalizer.parse_vn_number).astype(float)


def clean_datetime_series(series: pd.Series) -> pd.Series:
    """Convert an arbitrary Series into datetime64[ns] using VNNormalizer."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    parsed = series.map(VNNormalizer.parse_vn_date)
    return pd.to_datetime(parsed, format="%Y-%m-%d", errors="coerce")


# ---------------------------------------------------------------------------
# 2. HeaderDetector
# ---------------------------------------------------------------------------

class HeaderDetector:
    """Robust detector for table headers with arbitrary offsets and dirty titles."""

    HEADER_KEYWORDS = {
        "mã", "ma", "ngày", "ngay", "tên", "ten", "khách", "khach",
        "số lượng", "so luong", "sl", "đơn giá", "don gia", "giá", "gia",
        "thành tiền", "thanh tien", "doanh thu", "tiền", "tien",
        "trạng thái", "trang thai", "danh mục", "danh muc", "nhóm", "nhom",
        "chiết khấu", "chiet khau", "giá vốn", "gia von", "tồn", "ton",
        "nhân viên", "nhan vien", "ghi chú", "ghi chu", "stt",
        "hàng hóa", "hang hoa", "sản phẩm", "san pham", "đơn vị", "don vi",
        "thuế", "vat", "phi", "phí", "kho", "nợ", "no", "tra", "trả",
    }

    @classmethod
    def detect_header_offset(
        cls,
        rows: Any,
        max_scan_rows: int = 5,
    ) -> int:
        """Find the index of the true column header row among the first N rows.

        Args:
            rows: Sequence of rows (list of lists/tuples) or a pandas DataFrame.
            max_scan_rows: Maximum rows to scan (default: 5).

        Returns:
            0-based integer row index of the best header row.
        """
        if rows is None:
            return 0

        if isinstance(rows, pd.DataFrame):
            if rows.empty:
                return 0
            scan_limit = min(len(rows), max_scan_rows)
            row_list = rows.iloc[:scan_limit].values.tolist()
        else:
            if not rows:
                return 0
            scan_limit = min(len(rows), max_scan_rows)
            row_list = [rows[i] for i in range(scan_limit)]

        best_row_idx = 0
        best_score = -1.0

        for r_idx, row in enumerate(row_list):
            if not row:
                continue

            non_empty_cells = [
                cell for cell in row
                if cell is not None and str(cell).strip() != "" and str(cell).strip().lower() != "nan"
            ]
            if not non_empty_cells:
                continue

            string_cells = [str(c).strip() for c in non_empty_cells]
            n_cells = len(string_cells)

            # 1. Count keyword matches (at most 1 match per cell)
            keyword_hits = 0
            for text in string_cells:
                lower = text.lower()
                for kw in cls.HEADER_KEYWORDS:
                    if kw in lower:
                        keyword_hits += 1
                        break

            # 2. Check title penalty: 1-2 cells and one cell > 30 chars
            title_penalty = 5.0 if (n_cells <= 2 and any(len(c) > 30 for c in string_cells)) else 0.0

            # 3. Composite score
            score = (keyword_hits * 4.0) + (n_cells * 1.0) - title_penalty

            if score > best_score:
                best_score = score
                best_row_idx = r_idx

        return best_row_idx

    @classmethod
    def clean_column_names(cls, raw_headers: Sequence[Any]) -> List[str]:
        """Normalize, strip, and deduplicate column header names for SQL safety."""
        cleaned: List[str] = []
        allocated_lower: Set[str] = set()
        seen_counts: Dict[str, int] = {}

        for idx, col in enumerate(raw_headers):
            if col is None:
                base_name = f"col_{idx + 1}"
            else:
                name_str = str(col).strip()
                name_str = unicodedata.normalize("NFC", name_str)
                name_str = re.sub(r"[\r\n\t]+", " ", name_str).strip()
                name_str = name_str.replace('"', "").replace("'", "").replace("`", "")
                name_str = re.sub(r"\s+", " ", name_str).strip()

                if not name_str or name_str.lower().startswith("unnamed:"):
                    base_name = f"col_{idx + 1}"
                else:
                    base_name = name_str

            lower_base = base_name.lower()
            if lower_base not in allocated_lower:
                seen_counts[lower_base] = 1
                final_name = base_name
            else:
                count = seen_counts.get(lower_base, 1) + 1
                candidate = f"{base_name}_{count}"
                while candidate.lower() in allocated_lower:
                    count += 1
                    candidate = f"{base_name}_{count}"
                seen_counts[lower_base] = count
                final_name = candidate

            allocated_lower.add(final_name.lower())
            cleaned.append(final_name)

        return cleaned


# ---------------------------------------------------------------------------
# 3. VNNormalizer
# ---------------------------------------------------------------------------

class VNNormalizer:
    """Parser and normalizer for Vietnamese SME business formats."""

    _VN_MONTH_PATTERN = re.compile(
        r"(\d{1,2})\s+(?:thg|tháng)\s+(\d{1,2})(?:,|\s+)?\s+(\d{4})",
        re.IGNORECASE,
    )
    _DATE_SLASH_PATTERN = re.compile(
        r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?:\s+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?$"
    )
    _DATE_ISO_PATTERN = re.compile(
        r"^(\d{4})[/-](\d{1,2})[/-](\d{1,2})(?:\s+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?$"
    )
    _UNIT_SUFFIX_PATTERN = re.compile(
        r"^([+-]?\d+(?:[.,]\d+)?)\s*(?:ly|cốc|hộp|gói|chai|lon|bát|tô|cái|chiếc|đôi|bộ|kg|g|ml|lít|m|viên|vỉ|thùng|bao|két|lốc|set|tuýp|can|lọ|cuộn|bịch|bó|cây|suất|phần|đĩa)$",
        re.IGNORECASE,
    )
    _MULTIPLIER_MAP = {
        "tỷ": 1_000_000_000.0,
        "ty": 1_000_000_000.0,
        "triệu": 1_000_000.0,
        "trieu": 1_000_000.0,
        "tr": 1_000_000.0,
        "nghìn": 1_000.0,
        "ngàn": 1_000.0,
        "nghin": 1_000.0,
        "ngan": 1_000.0,
        "k": 1_000.0,
    }

    @classmethod
    def infer_column_date_order(cls, series: pd.Series) -> Tuple[str, bool]:
        """Infer column-level DMY vs MDY date order and whether dates are ambiguous.

        Scans valid slash/dash date strings across the entire column:
          - If any row has pos_1 > 12 (and none have pos_2 > 12) -> ("DMY", False)
          - If any row has pos_2 > 12 (and none have pos_1 > 12) -> ("MDY", False)
          - If slash/dash dates exist with all pos_1 <= 12 and pos_2 <= 12 -> ("DMY", True)
          - If only ISO dates or Excel serials exist -> ("DMY", False)
        """
        has_pos1_gt12 = False
        has_pos2_gt12 = False
        slash_matches = 0

        for val in series.dropna():
            if isinstance(val, (datetime.datetime, datetime.date, pd.Timestamp, int, float, np.integer, np.floating)):
                continue
            val_str = str(val).strip()
            if not val_str:
                continue
            m_slash = cls._DATE_SLASH_PATTERN.match(val_str)
            if m_slash:
                slash_matches += 1
                p1, p2 = int(m_slash.group(1)), int(m_slash.group(2))
                if p1 > 12:
                    has_pos1_gt12 = True
                if p2 > 12:
                    has_pos2_gt12 = True

        if slash_matches == 0:
            return "DMY", False
        if has_pos2_gt12 and not has_pos1_gt12:
            return "MDY", False
        if has_pos1_gt12 and not has_pos2_gt12:
            return "DMY", False
        return "DMY", True

    @classmethod
    def parse_vn_date(cls, val: Any, date_order: str = "DMY") -> Optional[str]:
        """Convert date representation to standard ISO 'YYYY-MM-DD'."""
        if val is None or pd.isna(val):
            return None

        if isinstance(val, (datetime.datetime, datetime.date, pd.Timestamp)):
            return val.strftime("%Y-%m-%d")

        if isinstance(val, (int, float, np.integer, np.floating)):
            num_val = float(val)
            if 30000 <= num_val <= 60000:
                base_date = datetime.datetime(1899, 12, 30)
                return (base_date + datetime.timedelta(days=num_val)).strftime("%Y-%m-%d")
            return None

        val_str = str(val).strip()
        if not val_str or val_str.lower() in ("null", "none", "nan", "-", "nat", ""):
            return None

        try:
            num_val = float(val_str)
            if 30000 <= num_val <= 60000:
                base_date = datetime.datetime(1899, 12, 30)
                return (base_date + datetime.timedelta(days=num_val)).strftime("%Y-%m-%d")
        except ValueError:
            pass

        m_vn = cls._VN_MONTH_PATTERN.search(val_str)
        if m_vn:
            d, m, y = int(m_vn.group(1)), int(m_vn.group(2)), int(m_vn.group(3))
            try:
                return datetime.date(y, m, d).strftime("%Y-%m-%d")
            except ValueError:
                pass

        m_slash = cls._DATE_SLASH_PATTERN.match(val_str)
        if m_slash:
            p1, p2, y = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
            if date_order == "MDY":
                m, d = p1, p2
            else:
                d, m = p1, p2
            try:
                return datetime.date(y, m, d).strftime("%Y-%m-%d")
            except ValueError:
                # Fallback swap only if inferred order fails on a dirty mixed row
                alt_d, alt_m = (p1, p2) if date_order == "MDY" else (p2, p1)
                try:
                    return datetime.date(y, alt_m, alt_d).strftime("%Y-%m-%d")
                except ValueError:
                    pass

        m_iso = cls._DATE_ISO_PATTERN.match(val_str)
        if m_iso:
            y, m, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
            try:
                return datetime.date(y, m, d).strftime("%Y-%m-%d")
            except ValueError:
                pass

        return None

    @classmethod
    def parse_vn_number(cls, val: Any) -> Optional[float]:
        """Convert Vietnamese numeric / currency / unit strings to standard float."""
        if val is None or pd.isna(val):
            return None

        if isinstance(val, (int, float, np.integer, np.floating)):
            if np.isnan(val) or np.isinf(val):
                return None
            return float(val)

        val_str = str(val).strip()
        if not val_str or val_str.lower() in ("null", "none", "nan", "-", "n/a", ""):
            return None

        is_negative = False
        if val_str.startswith("(") and val_str.endswith(")"):
            is_negative = True
            val_str = val_str[1:-1].strip()
        elif val_str.endswith("-") and len(val_str) > 1 and val_str[:-1].strip():
            is_negative = True
            val_str = val_str[:-1].strip()
        elif val_str.startswith("-"):
            is_negative = True
            val_str = val_str[1:].strip()

        m_unit = cls._UNIT_SUFFIX_PATTERN.match(val_str)
        if m_unit:
            num_part = m_unit.group(1).replace(",", ".")
            try:
                res = float(num_part)
                return -res if is_negative else res
            except ValueError:
                pass

        # Compound Vietnamese notation: e.g. "12tr460" (= 12,460,000), "1tr200" (= 1,200,000), "28,585tr" (= 28,585,000), "18400k" (= 18,400,000), "5k5" (= 5,500)
        m_compound_tr = re.match(r"^([+-]?\d+(?:[.,]\d+)?)\s*(?:tr|triệu)\s*(\d{1,3})?$", val_str, re.IGNORECASE)
        if m_compound_tr:
            g1 = m_compound_tr.group(1).replace(",", ".")
            g2 = m_compound_tr.group(2)
            try:
                if g2 is not None:
                    res = float(f"{g1}.{g2}") * 1_000_000.0
                else:
                    res = float(g1) * 1_000_000.0
                return -res if is_negative else res
            except ValueError:
                pass

        m_compound_k = re.match(r"^([+-]?\d+(?:[.,]\d+)?)\s*k\s*(\d{1,3})?$", val_str, re.IGNORECASE)
        if m_compound_k:
            g1 = m_compound_k.group(1).replace(",", ".")
            g2 = m_compound_k.group(2)
            try:
                if g2 is not None:
                    res = float(f"{g1}.{g2}") * 1_000.0
                else:
                    res = float(g1) * 1_000.0
                return -res if is_negative else res
            except ValueError:
                pass

        multiplier = 1.0
        val_str = re.sub(r"(?i)\s*(?:vnđ|vnd|đ|\$)\s*$", "", val_str).strip()
        val_str = val_str.replace("%", "").strip()

        lower_str = val_str.lower()
        for word, mult in cls._MULTIPLIER_MAP.items():
            if lower_str.endswith(word):
                multiplier = mult
                val_str = val_str[:-len(word)].strip()
                break

        cleaned = re.sub(r"[đĐvndVND\$\s%]", "", val_str)
        if not cleaned:
            return None

        if multiplier > 1.0:
            cleaned = cleaned.replace(",", ".")

        if "." in cleaned and "," in cleaned:
            last_dot = cleaned.rfind(".")
            last_comma = cleaned.rfind(",")
            if last_comma > last_dot:
                cleaned = cleaned.replace(".", "").replace(",", ".")
            else:
                cleaned = cleaned.replace(",", "")
        elif "." in cleaned:
            if "e" not in cleaned.lower():
                parts = cleaned.split(".")
                if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3):
                    cleaned = cleaned.replace(".", "")
        elif "," in cleaned:
            if "e" not in cleaned.lower():
                parts = cleaned.split(",")
                if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3):
                    cleaned = cleaned.replace(",", "")
                else:
                    cleaned = cleaned.replace(",", ".")
            else:
                cleaned = cleaned.replace(",", ".")

        try:
            res = float(cleaned) * multiplier
            return -res if is_negative else res
        except ValueError:
            return None


# ---------------------------------------------------------------------------
# 4. DataCleaner
# ---------------------------------------------------------------------------

class DataCleaner:
    """Master cleaning engine for tabular SME data."""

    SUMMARY_PATTERNS = re.compile(
        r"^(?:t[oổ]ng\s*c[oộ]ng|c[oộ]ng\s*ng[aà]y|t[oổ]ng\s*ng[aà]y|c[oộ]ng\s*ti[eề]n|t[oổ]ng|total|grand\s*total|"
        r"c[oộ]ng\s*th[aá]ng(?:\s*\d{1,2}[/-]\d{4})?|t[oổ]ng\s*th[aá]ng(?:\s*\d{1,2}[/-]\d{4})?|"
        r"c[oộ]ng\s*n[aă]m(?:\s*\d{4})?|t[oổ]ng\s*n[aă]m(?:\s*\d{4})?|"
        r"t[oổ]ng\s*ti[eề]n|t[oổ]ng\s*h[aà]ng|c[oộ]ng|"
        r"t[oổ]ng\s*\d{1,2}[/-]\d{1,2}|c[oộ]ng\s*\d{1,2}[/-]\d{1,2})$",
        re.IGNORECASE,
    )
    SUMMARY_SUBSTRING_PATTERNS = re.compile(
        r"(?:c[oộ]ng\s*ng[aà]y|t[oổ]ng\s*ng[aà]y|t[oổ]ng\s*c[oộ]ng|c[oộ]ng\s*ti[eề]n|t[oổ]ng\s*ti[eề]n|grand\s*total|"
        r"c[oộ]ng\s*th[aá]ng(?:\s*\d{1,2}[/-]\d{4})?|t[oổ]ng\s*th[aá]ng(?:\s*\d{1,2}[/-]\d{4})?|"
        r"t[oổ]ng\s*\d{1,2}[/-]\d{1,2}|c[oộ]ng\s*\d{1,2}[/-]\d{1,2}|"
        r"(?:t[oổ]ng|c[oộ]ng)\s*n[aă]m(?:\s*\d{4}|\s*:|\s*$))",
        re.IGNORECASE,
    )
    FFILL_PATTERNS = [
        "mã đơn", "mã hóa đơn", "mã hoá đơn", "mã bill", "mã phiếu",
        "ngày", "ngày lập", "ngày tạo", "ngày bán", "thời gian",
        "khách hàng", "tên khách", "mã khách", "trạng thái",
    ]
    DATE_COL_KEYWORDS = {"ngay", "ngày", "date", "thời gian", "thoi_gian"}
    NUM_COL_KEYWORDS = {
        "tiền", "tien", "đơn giá", "don gia", "giá bán", "gia ban", "giá vốn", "gia von",
        "số lượng", "so luong", "soluong", "sl", "chiết khấu", "chiet khau", "công nợ", "cong no",
        "phí ship", "phi ship", "phí vận chuyển", "phi van chuyen", "phí dịch vụ", "phi dich vu",
        "thành tiền", "thanh tien", "hoa hồng", "hoa hong", "hệ số", "tồn",
        "tổng", "tong", "amount", "price", "discount", "fee", "quantity", "qty",
    }
    NUM_COL_STANDALONE_REGEX = re.compile(
        r"(?<![a-zA-Z0-9_])(?:sl|ck|phí|nợ|giá|cộng)(?![a-zA-Z0-9_])",
        re.IGNORECASE,
    )

    def __init__(self, dfs: Optional[Dict[str, pd.DataFrame]] = None):
        self.raw_dfs = dfs or {}
        self.cleaned_dfs: Dict[str, pd.DataFrame] = {}
        self.stats: Dict[str, Dict[str, int]] = {}
        self.table_roles: Dict[str, str] = {}

    @classmethod
    def strip_empty_rows_and_columns(cls, df: pd.DataFrame) -> Tuple[pd.DataFrame, int, int]:
        """Drop completely empty rows and columns."""
        if df.empty:
            return df.copy(), 0, 0
        orig_rows, orig_cols = df.shape

        cols_to_keep = []
        for col in df.columns:
            s = df[col]
            non_null = s.dropna()
            if len(non_null) == 0:
                continue
            if pd.api.types.is_string_dtype(s) or pd.api.types.is_object_dtype(s):
                non_empty = non_null.astype(str).str.strip()
                if (non_empty != "").any():
                    cols_to_keep.append(col)
            else:
                cols_to_keep.append(col)

        filtered_df = df[cols_to_keep].copy() if cols_to_keep else df.copy()
        dropped_cols = orig_cols - len(cols_to_keep)

        if not filtered_df.empty and len(filtered_df.columns) > 0:
            is_non_empty = np.zeros(len(filtered_df), dtype=bool)
            for i in range(len(filtered_df.columns)):
                s = filtered_df.iloc[:, i]
                not_na = s.notna().to_numpy()
                if pd.api.types.is_string_dtype(s) or pd.api.types.is_object_dtype(s):
                    valid_str = (s.astype(str).str.strip() != "").to_numpy()
                    is_non_empty = is_non_empty | (not_na & valid_str)
                else:
                    is_non_empty = is_non_empty | not_na

            filtered_df = filtered_df.iloc[is_non_empty].reset_index(drop=True)

        dropped_rows = orig_rows - len(filtered_df)
        return filtered_df, dropped_rows, dropped_cols

    @classmethod
    def prune_summary_rows(
        cls, df: pd.DataFrame, key_id_cols: Optional[List[str]] = None
    ) -> Tuple[pd.DataFrame, int]:
        """Detect and remove 'Cộng ngày', 'Tổng cộng', and other summary rows."""
        if df.empty:
            return df.copy(), 0

        orig_len = len(df)
        is_summary = np.zeros(orig_len, dtype=bool)

        for i in range(len(df.columns)):
            s = df.iloc[:, i]
            if pd.api.types.is_string_dtype(s) or pd.api.types.is_object_dtype(s):
                notna_mask = s.notna().to_numpy()
                if notna_mask.any():
                    sub = s.iloc[notna_mask].astype(str).str.strip()
                    m_exact = sub.str.contains(cls.SUMMARY_PATTERNS, regex=True, na=False)
                    m_sub = sub.str.contains(cls.SUMMARY_SUBSTRING_PATTERNS, regex=True, na=False)
                    matched_series = m_exact | m_sub
                    if matched_series.any():
                        match_arr = np.zeros(orig_len, dtype=bool)
                        match_arr[notna_mask] = matched_series.to_numpy()
                        is_summary = is_summary | match_arr

        # Detect repeated header rows (e.g. from concatenated CSV exports or multi-page reports)
        col_names_lower = {str(c).strip().lower() for c in df.columns}
        is_header_repeat = np.zeros(orig_len, dtype=bool)
        if len(df.columns) >= 2:
            match_counts = np.zeros(orig_len, dtype=int)
            non_empty_counts = np.zeros(orig_len, dtype=int)
            for c in df.columns:
                s_c = df[c]
                if pd.api.types.is_string_dtype(s_c) or pd.api.types.is_object_dtype(s_c):
                    s_clean = s_c.astype(str).str.strip().str.lower()
                    non_empty = s_c.notna().to_numpy() & (s_clean != "") & (s_clean != "nan")
                    non_empty_counts += non_empty.astype(int)
                    is_match = non_empty & s_clean.isin(col_names_lower).to_numpy()
                    match_counts += is_match.astype(int)
            is_header_repeat = (match_counts >= 2) & (match_counts >= np.maximum(1, non_empty_counts * 0.5))

        is_summary = is_summary | is_header_repeat

        if key_id_cols:
            has_valid_id = np.zeros(orig_len, dtype=bool)
            for id_col in key_id_cols:
                if id_col in df.columns:
                    s_id = df[id_col]
                    valid_id = s_id.notna().to_numpy()
                    if pd.api.types.is_string_dtype(s_id) or pd.api.types.is_object_dtype(s_id):
                        str_cleaned = s_id.astype(str).str.strip().str.lower()
                        is_null_str = str_cleaned.isin(["", "nan", "none", "null", "n/a", "na", "-"])
                        is_summary_str = str_cleaned.str.contains(cls.SUMMARY_PATTERNS, regex=True, na=False) | str_cleaned.str.contains(cls.SUMMARY_SUBSTRING_PATTERNS, regex=True, na=False)
                        valid_id = valid_id & (~is_null_str.to_numpy()) & (~is_summary_str.to_numpy())
                    has_valid_id = has_valid_id | valid_id
            is_summary = (is_summary & (~has_valid_id)) | is_header_repeat

        is_summary_arr = np.asarray(is_summary, dtype=bool)
        keep_indices = np.where(~is_summary_arr)[0]
        cleaned_df = df.iloc[keep_indices].reset_index(drop=True)
        pruned_count = orig_len - len(cleaned_df)
        return cleaned_df, pruned_count

    @classmethod
    def apply_forward_fill(
        cls, df: pd.DataFrame, target_cols: Optional[List[str]] = None
    ) -> Tuple[pd.DataFrame, bool]:
        """Forward-fill merged header cells (Invoice ID, Date, Customer)."""
        if df.empty:
            return df.copy(), False

        cols_to_fill: List[str] = []
        if target_cols:
            cols_to_fill = [c for c in target_cols if c in df.columns]
        else:
            for col in df.columns:
                lower = str(col).lower()
                for pat in cls.FFILL_PATTERNS:
                    if pat in lower:
                        cols_to_fill.append(col)
                        break

        if not cols_to_fill:
            return df.copy(), False

        df = df.copy()
        for col in cols_to_fill:
            if pd.api.types.is_string_dtype(df[col]) or pd.api.types.is_object_dtype(df[col]):
                mask_empty = df[col].astype(str).str.strip().isin(["", "nan", "none", "null", "NaN", "None"])
                df.loc[mask_empty, col] = np.nan
            df[col] = df[col].ffill()

        return df, True

    @classmethod
    def cast_column_types(cls, df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str]]:
        """Infer and cast columns to Float64 or standard ISO Date strings."""
        if df.empty:
            return df.copy(), {}

        df = df.copy()
        col_type_map: Dict[str, str] = {}

        for col in df.columns:
            if str(col).startswith("_"):
                continue
            series = df[col]
            lower_name = str(col).lower()
            is_date_named = any(k in lower_name for k in cls.DATE_COL_KEYWORDS)
            is_num_named = any(k in lower_name for k in cls.NUM_COL_KEYWORDS) or bool(
                cls.NUM_COL_STANDALONE_REGEX.search(lower_name)
            )

            if pd.api.types.is_datetime64_any_dtype(series):
                df[col] = series.dt.strftime("%Y-%m-%d")
                col_type_map[col] = "date"
                continue

            if pd.api.types.is_numeric_dtype(series):
                non_nulls = series.dropna()
                sample_nums = non_nulls.head(30).tolist()
                if sample_nums and (is_date_named or (len(sample_nums) >= 5 and all(30000 <= float(v) <= 60000 for v in sample_nums))):
                    df[col] = series.map(VNNormalizer.parse_vn_date)
                    col_type_map[col] = "date"
                    continue
                else:
                    col_type_map[col] = "numeric"
                    continue

            non_null_vals = series.dropna().head(50).tolist()
            if not non_null_vals:
                col_type_map[col] = "string"
                continue

            # 1. Date check first: if column has date intent and sample values parse as dates
            if is_date_named:
                date_order, is_amb = VNNormalizer.infer_column_date_order(series)
                date_matches = sum(
                    1 for v in non_null_vals
                    if VNNormalizer.parse_vn_date(v, date_order=date_order) is not None
                )
                if date_matches / len(non_null_vals) >= 0.50:
                    df[col] = series.map(lambda v: VNNormalizer.parse_vn_date(v, date_order=date_order))
                    col_type_map[col] = "date"
                    if "_is_date_ambiguous" not in df.columns:
                        df["_is_date_ambiguous"] = bool(is_amb)
                    else:
                        df["_is_date_ambiguous"] = df["_is_date_ambiguous"] | bool(is_amb)
                    continue

            is_id_name = any(
                k in lower_name
                for k in [
                    "mã", "ma", "code", "id", "bill", "phiếu", "phieu", "so", "số",
                    "inv", "invoice", "doc", "ref", "order", "receipt",
                    "note", "ghi chú", "ghi chu", "diễn giải", "dien_giai",
                    "công ty", "cong_ty", "trạng thái", "trang thai", "status",
                    "tên", "ten", "khách", "khach", "nhóm", "nhom", "danh mục", "danh muc",
                    "mặt hàng", "giao dịch", "giao_dich",
                ]
            )

            num_matches = sum(1 for v in non_null_vals if VNNormalizer.parse_vn_number(v) is not None)

            # 2. Protect ID, code, status, note, description columns from being cast to float
            # But do NOT protect quantity or price columns (e.g. SoLuong, DonGia, ThanhTien)
            if is_id_name and not any(k in lower_name for k in ["luong", "lượng", "gia", "giá", "tien", "tiền"]):
                if (not is_num_named) or ((num_matches / len(non_null_vals)) < 0.50):
                    df[col] = series.apply(
                        lambda v: unicodedata.normalize("NFC", str(v).strip())
                        if pd.notna(v) and str(v).strip() not in ("nan", "None", "null")
                        else np.nan
                    )
                    col_type_map[col] = "string"
                    continue

            if is_num_named:
                if (num_matches / len(non_null_vals)) >= 0.50:
                    df[col] = series.map(VNNormalizer.parse_vn_number).astype(float)
                    col_type_map[col] = "numeric"
                    continue

            date_order, is_amb = VNNormalizer.infer_column_date_order(series)
            date_matches = sum(
                1 for v in non_null_vals
                if VNNormalizer.parse_vn_date(v, date_order=date_order) is not None
            )
            if date_matches / len(non_null_vals) >= 0.70:
                df[col] = series.map(lambda v: VNNormalizer.parse_vn_date(v, date_order=date_order))
                col_type_map[col] = "date"
                if "_is_date_ambiguous" not in df.columns:
                    df["_is_date_ambiguous"] = bool(is_amb)
                else:
                    df["_is_date_ambiguous"] = df["_is_date_ambiguous"] | bool(is_amb)
                continue

            if (num_matches / len(non_null_vals)) >= 0.70:
                df[col] = series.map(VNNormalizer.parse_vn_number).astype(float)
                col_type_map[col] = "numeric"
                continue

            df[col] = series.apply(
                lambda v: unicodedata.normalize("NFC", str(v).strip())
                if pd.notna(v) and str(v).strip() not in ("nan", "None", "null")
                else np.nan
            )
            col_type_map[col] = "string"

        return df, col_type_map

    @classmethod
    def clean_single_table(
        cls,
        table_name: Union[str, pd.DataFrame],
        df: Optional[Union[pd.DataFrame, str]] = None,
        is_excel: bool = False,
    ) -> pd.DataFrame:
        """Clean and normalize a single DataFrame conforming to competition contracts.

        Supports both (table_name, df, is_excel) and legacy (df, table_name).
        """
        if isinstance(table_name, pd.DataFrame):
            df = table_name
            table_name = str(df if df is not None else "table")
        elif df is None:
            return pd.DataFrame()
        else:
            table_name = str(table_name)

        if df.empty:
            return df.copy()

        df = df.copy()

        # Step 0: Strip completely empty rows and columns
        df, _, _ = cls.strip_empty_rows_and_columns(df)
        if df.empty:
            return df

        # Step 1: Header detection & clean column names
        dummy_count = sum(
            1 for c in df.columns
            if str(c).isdigit()
            or str(c).lower().startswith("unnamed")
            or str(c).lower().startswith("col_")
            or str(c).strip() == ""
            or str(c).lower() == "nan"
        )
        total_cols = len(df.columns)
        has_dummy_majority = (total_cols > 0) and ((dummy_count / total_cols) >= 0.5)

        if (has_dummy_majority or is_excel) and len(df) > 0:
            full_scan_rows = [list(df.columns)] + df.iloc[: min(len(df), 5)].values.tolist()
            h_offset = HeaderDetector.detect_header_offset(full_scan_rows, max_scan_rows=6)
            if h_offset > 0:
                raw_headers = df.iloc[h_offset - 1].tolist()
                df = df.iloc[h_offset:].reset_index(drop=True)
                df.columns = HeaderDetector.clean_column_names(raw_headers)
            else:
                df.columns = HeaderDetector.clean_column_names(df.columns)
        else:
            df.columns = HeaderDetector.clean_column_names(df.columns)

        # Step 2: Prune summary rows (BEFORE forward fill!)
        # Auto-detect key ID columns to protect valid transactions
        id_candidates = [
            c for c in df.columns
            if any(
                k in str(c).lower()
                for k in [
                    "mã", "ma", "code", "id", "bill", "phiếu", "phieu",
                    "inv", "invoice", "so", "số", "ref", "doc", "order", "receipt",
                ]
            )
            and not any(
                ex in str(c).lower()
                for ex in ["lượng", "luong", "tiền", "tien", "dư", "du", "giá", "gia"]
            )
        ]
        df, _ = cls.prune_summary_rows(df, key_id_cols=id_candidates if id_candidates else None)

        # Step 3: Forward-fill merged cells (Excel only)
        if is_excel:
            df, _ = cls.apply_forward_fill(df)

        # Step 4: Add Rulebook business flags (captures raw hour & shift before date truncation)
        df = cls._add_rulebook_flags(df, table_name)

        # Step 5: Cast column types (numeric, date, string)
        df, _ = cls.cast_column_types(df)

        return df

    @classmethod
    def _add_rulebook_flags(cls, df: pd.DataFrame, table_name: str = "") -> pd.DataFrame:
        """Add domain flags (_is_cancelled, _is_returned, _is_valid_sales, time attributes)."""
        df = df.copy()

        status_col = None
        for col in df.columns:
            if str(col).startswith("_"):
                continue
            if any(k in str(col).lower() for k in ["trạng thái", "trang thai", "tình trạng", "status", "xử lý", "xu ly", "tiến độ", "kết quả"]):
                status_col = col
                break

        if status_col is not None:
            status_vals = df[status_col].astype(str).str.lower().str.strip()
            is_cancel = status_vals.str.contains(r"h[uủ][yỷ]|cancel", regex=True)
            is_return = status_vals.str.contains(r"tr[aả]\s*h[aà]ng|tr[aả]\s*l[aạ]i|return", regex=True)
            df["_is_cancelled"] = is_cancel
            df["_is_returned"] = is_return
            df["_is_valid_sales"] = (~is_cancel) & (~is_return)
        else:
            has_order_col = any(
                any(k in str(c).lower() for k in [
                    "mã đơn", "mã hóa đơn", "mã hoá đơn", "mã bill", "ngày", "ngay", "date",
                    "ma don", "mã chứng từ", "ma chung tu", "số ct", "so ct", "số hđ", "so hd"
                ])
                for c in df.columns
                if not str(c).startswith("_")
            )
            if has_order_col:
                df["_is_cancelled"] = False
                df["_is_returned"] = False
                df["_is_valid_sales"] = True

        date_col = None
        for col in df.columns:
            if str(col).startswith("_"):
                continue
            col_l = str(col).lower()
            if any(k in col_l for k in ["ngày", "ngay", "date", "thời gian", "thoi_gian"]):
                date_col = col
                break

        if date_col is not None:
            raw_dates = df[date_col]
            date_order, is_amb = VNNormalizer.infer_column_date_order(raw_dates)
            df["_is_date_ambiguous"] = bool(is_amb)
            dt_series = pd.to_datetime(
                raw_dates, format="mixed", dayfirst=(date_order == "DMY"), errors="coerce"
            )
            if dt_series.isna().any():
                mask = dt_series.isna() & raw_dates.notna()
                if mask.any():
                    parsed_dates = raw_dates.loc[mask].map(
                        lambda v: VNNormalizer.parse_vn_date(v, date_order=date_order)
                    )
                    fallback_dt = pd.to_datetime(parsed_dates, errors="coerce")
                    dt_series = dt_series.fillna(fallback_dt)

            if dt_series.notna().any():
                df["_date_str"] = dt_series.dt.strftime("%Y-%m-%d")
                df["_year"] = dt_series.dt.year
                df["_month"] = dt_series.dt.month
                df["_day"] = dt_series.dt.day
                df["_weekday"] = dt_series.dt.weekday
                df["_hour"] = dt_series.dt.hour.fillna(0).astype(int)
                is_morning = (df["_hour"] >= 6) & (df["_hour"] < 14)
                is_afternoon = (df["_hour"] >= 14) & (df["_hour"] < 22)
                df["_shift"] = np.where(is_morning, "morning", np.where(is_afternoon, "afternoon", "other"))

        return df

    AGGREGATE_REPORT_PATTERN = re.compile(
        r"(?:^|__|_)(?:tong_?hop|bao_?cao|luy_?ke|dashboard|thong_?ke)(?:_|__|$|\d)",
        re.IGNORECASE,
    )

    @classmethod
    def classify_table_role(cls, table_name: str, df: Optional[pd.DataFrame] = None) -> str:
        """Classify a table into AGGREGATE_REPORT or TRANSACTION_DATA to prevent double counting."""
        norm = unicodedata.normalize("NFKD", str(table_name))
        norm = "".join(c for c in norm if not unicodedata.combining(c)).lower()
        norm = norm.replace("đ", "d").replace(" ", "_")
        if cls.AGGREGATE_REPORT_PATTERN.search(norm):
            return "AGGREGATE_REPORT"
        return "TRANSACTION_DATA"

    def clean_all(self) -> Dict[str, pd.DataFrame]:
        """Clean all loaded DataFrames for an entire business."""
        for name, df in self.raw_dfs.items():
            orig_rows = len(df)
            is_excel = any(ext in name.lower() for ext in [".xls", ".xlsx"]) or ("__" in name and not name.lower().endswith(".csv"))
            cleaned = self.clean_single_table(table_name=name, df=df, is_excel=is_excel)
            self.cleaned_dfs[name] = cleaned
            self.table_roles[name] = self.classify_table_role(name, cleaned)
            self.stats[name] = {
                "original_rows": orig_rows,
                "cleaned_rows": len(cleaned),
                "summary_rows_pruned": orig_rows - len(cleaned),
                "empty_rows_dropped": 0,
            }

        self._consolidate_monthly_tables()
        return self.cleaned_dfs

    def _consolidate_monthly_tables(self) -> None:
        """Consolidate monthly partitioned tables (e.g. BanHang_T01, BanHang_T02),
        while isolating AGGREGATE_REPORT tables to prevent double-counting.
        """
        month_regex = re.compile(
            r'(?:(?<![a-zA-Z])(?:th[aá]ng|t)[_ -]*0?([1-9]|1[0-2])[-_ ]*(?:202[4-6])?(?=[^0-9]|$)|(?<![0-9])0?([1-9]|1[0-2])\.(?:202[4-6])(?=[^0-9]|$))',
            re.IGNORECASE,
        )
        matches: Dict[str, int] = {}
        for name in list(self.cleaned_dfs.keys()):
            if self.table_roles.get(name) == "AGGREGATE_REPORT":
                continue
            m = month_regex.search(name)
            if m:
                val = m.group(1) if m.group(1) is not None else m.group(2)
                matches[name] = int(val)

        if len(matches) >= 2:
            sorted_tables = sorted(matches.items(), key=lambda x: x[1])
            all_dfs = []
            for name, month in sorted_tables:
                m_df = self.cleaned_dfs[name].copy()
                m_df["_source_table"] = name
                m_df["_source_month"] = month
                all_dfs.append(m_df)

            try:
                consolidated = pd.concat(all_dfs, ignore_index=True)
                self.cleaned_dfs["_consolidated_monthly_sales"] = consolidated
            except Exception:
                pass
        else:
            # Check for multi-part or multi-year partitioned sales tables
            # e.g. BanHang_TongHop_2025 and BanHang_TongHop_2026, or ChiTietHoaDon_1 and ChiTietHoaDon_2
            part_regex = re.compile(r'^(.*?)(?:[_\s-]*202[4-6]|[_\s-]*[0-9]+)(?:__(.*))?$', re.IGNORECASE)
            grouped_tables: Dict[Tuple[str, str], List[str]] = {}
            for name in list(self.cleaned_dfs.keys()):
                df_candidate = self.cleaned_dfs[name]
                if len(df_candidate) < 100:
                    continue
                m = part_regex.match(name)
                if m:
                    base_prefix = m.group(1).lower().strip("_ ")
                    sheet_name = (m.group(2) or "").lower().strip("_ ")
                    grouped_tables.setdefault((base_prefix, sheet_name), []).append(name)

            for (prefix, sheet), tbls in grouped_tables.items():
                if len(tbls) >= 2:
                    col_sets = [set(self.cleaned_dfs[t].columns) for t in tbls]
                    first_cols = col_sets[0]
                    if all(len(first_cols & cs) / max(len(first_cols), len(cs)) >= 0.8 for cs in col_sets[1:]):
                        all_dfs = []
                        for t in sorted(tbls):
                            p_df = self.cleaned_dfs[t].copy()
                            p_df["_source_table"] = t
                            all_dfs.append(p_df)
                        try:
                            consolidated = pd.concat(all_dfs, ignore_index=True)
                            self.cleaned_dfs["_consolidated_monthly_sales"] = consolidated
                            break
                        except Exception:
                            pass
