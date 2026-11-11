"""
data_loader.py
==============
Đọc tất cả định dạng dữ liệu của DataMate:
- Excel (.xlsx) - nhiều sheet, nhiều file theo tháng, header lệch
- CSV (.csv)
- SQLite (.sqlite / .db)

Trả về: dict[str, pd.DataFrame] và nội dung README.md
"""
import os
import re
import sqlite3
from pathlib import Path
from typing import Optional

import pandas as pd


# ------------------------------------------------------------------ #
#  Helpers                                                             #
# ------------------------------------------------------------------ #

def _read_text(path: Path, encodings=("utf-8-sig", "utf-8", "latin-1", "cp1258")) -> str:
    for enc in encodings:
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, FileNotFoundError):
            continue
    return ""


def _find_header_row(raw_df: pd.DataFrame, max_scan: int = 10) -> int:
    """
    Tìm dòng header đúng trong Excel có title rows ở đầu.

    Chiến lược:
    - Dòng header là dòng có nhiều ô non-NaN nhất (và >= 3 ô)
    - Và không phải toàn số (vì đó là dữ liệu)
    - Ưu tiên dòng sớm hơn nếu tốt như nhau

    Trả về index của header row (0-based).
    """
    n_scan = min(max_scan, len(raw_df))
    best_row = 0
    best_score = -1

    for i in range(n_scan):
        row = raw_df.iloc[i]
        # Đếm ô có giá trị (không NaN, không rỗng)
        non_null = row.dropna()
        non_empty = [v for v in non_null if str(v).strip() != ""]
        n_text = sum(1 for v in non_empty
                     if not _is_numeric_cell(str(v)))
        # Score = số ô text (không phải số, không phải NaN)
        score = n_text
        if score > best_score and score >= 2:
            best_score = score
            best_row = i

    return best_row


def _is_numeric_cell(s: str) -> bool:
    """Kiểm tra ô có phải số (kể cả có dấu phẩy, đơn vị tiền)."""
    s = s.strip().replace(",", "").replace(".", "").replace(" ", "")
    s = s.rstrip("đ$%").lstrip("-+")
    return s.isdigit()


def _safe_read_excel(path: Path, sheet_name=None) -> dict:
    """
    Đọc Excel an toàn, tự detect header row lệch.
    Trả về dict {sheet_name: DataFrame}.
    """
    try:
        # Đọc raw (không dùng header tự động)
        raw_sheets = pd.read_excel(
            path, sheet_name=sheet_name, header=None, dtype=str
        )
        if not isinstance(raw_sheets, dict):
            raw_sheets = {path.stem: raw_sheets}

        result = {}
        for sname, raw_df in raw_sheets.items():
            if raw_df is None or raw_df.empty:
                continue
            raw_df = raw_df.reset_index(drop=True)

            # Tìm header row
            hrow = _find_header_row(raw_df)

            # Dùng row đó làm header
            df = raw_df.iloc[hrow:].copy()
            df.columns = [str(v).strip() if str(v).strip() != "nan" else f"col_{i}"
                          for i, v in enumerate(df.iloc[0])]
            df = df.iloc[1:].reset_index(drop=True)

            # Bỏ dòng hoàn toàn rỗng
            df = df.dropna(how="all")
            df = df[~df.apply(lambda r: all(str(v).strip() in ("", "nan")
                                            for v in r), axis=1)]
            df = df.reset_index(drop=True)

            if not df.empty:
                result[sname] = df

        return result
    except Exception as e:
        print(f"  [WARN] Không đọc được {path.name}: {e}")
        return {}


def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    """Chuẩn hoá DataFrame: strip whitespace tên cột và giá trị string."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].apply(
                lambda x: x.strip() if isinstance(x, str) else x
            )
    return df


# ------------------------------------------------------------------ #
#  Business Data Loader                                                #
# ------------------------------------------------------------------ #

class BusinessDataLoader:
    """
    Load toàn bộ dữ liệu của một cơ sở kinh doanh.

    Usage:
        loader = BusinessDataLoader("public_test/data")
        dfs, readme = loader.load_all("dev_002")
        # dfs = {"BanHang_T10_2025__DonHang_ChiTiet": DataFrame, ...}
    """

    def __init__(self, data_root: str):
        self.data_root = Path(data_root)

    def load_all(self, business_id: str, force_raw: bool = False) -> tuple[dict[str, pd.DataFrame], str]:
        """
        Đọc tất cả dữ liệu của một shop.
        Nếu force_raw=True: bỏ qua cache Lakehouse và đọc trực tiếp từ các file gốc Excel/CSV.

        Returns:
            dfs    : dict key="<file_stem>__<sheet_name>" → DataFrame
            readme : nội dung README.md
        """
        biz_path = self.data_root / business_id
        if not biz_path.exists():
            raise FileNotFoundError(f"Không tìm thấy: {biz_path}")

        readme = self._load_readme(biz_path)

        # Ưu tiên đọc từ Lakehouse (Parquet sạch, siêu tốc < 0.05s) nếu không yêu cầu force_raw
        if not force_raw:
            lakehouse_shop_dir = Path(os.getenv("DATAMATE_CACHE_DIR", "data/lakehouse")) / business_id
            if lakehouse_shop_dir.exists():
                parquet_files = list(lakehouse_shop_dir.glob("*.parquet"))
                if parquet_files:
                    dfs = {}
                    for p in sorted(parquet_files):
                        dfs[p.stem] = pd.read_parquet(p, engine="pyarrow")
                    return dfs, readme

        dfs: dict[str, pd.DataFrame] = {}

        for file in sorted(biz_path.iterdir()):
            suffix = file.suffix.lower()
            before_keys = set(dfs.keys())
            if suffix in (".xlsx", ".xls"):
                self._load_excel(file, dfs)
                fmt = "excel"
            elif suffix == ".csv":
                self._load_csv(file, dfs)
                fmt = "csv"
            elif suffix in (".sqlite", ".db", ".sqlite3"):
                self._load_sqlite(file, dfs)
                fmt = "sqlite"
            else:
                continue
            for new_k in set(dfs.keys()) - before_keys:
                dfs[new_k].attrs["source_format"] = fmt

        return dfs, readme

    def _load_readme(self, biz_path: Path) -> str:
        for name in ("README.md", "readme.md", "Readme.md"):
            p = biz_path / name
            if p.exists():
                return _read_text(p)
        return ""

    def _load_excel(self, path: Path, dfs: dict):
        sheets = _safe_read_excel(path, sheet_name=None)
        for sheet_name, df in sheets.items():
            df = _normalize_df(df)
            if df.empty:
                continue
            key = f"{path.stem}__{sheet_name}"
            dfs[key] = df

    def _load_csv(self, path: Path, dfs: dict):
        for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1258"):
            try:
                df = pd.read_csv(path, dtype=str, encoding=enc)
                df = _normalize_df(df)
                df = df.dropna(how="all").reset_index(drop=True)
                if not df.empty:
                    dfs[path.stem] = df
                return
            except (UnicodeDecodeError, pd.errors.ParserError):
                continue
        print(f"  [WARN] Không đọc được CSV: {path.name}")

    def _load_sqlite(self, path: Path, dfs: dict):
        try:
            conn = sqlite3.connect(path)
            tables = pd.read_sql(
                "SELECT name FROM sqlite_master WHERE type='table'", conn
            )
            for tname in tables["name"].tolist():
                df = pd.read_sql(f"SELECT * FROM [{tname}]", conn, dtype=str)
                df = _normalize_df(df)
                df = df.dropna(how="all").reset_index(drop=True)
                if not df.empty:
                    df.attrs["source_format"] = "sqlite"
                    key = f"{path.stem}__{tname}"
                    dfs[key] = df
            conn.close()
        except Exception as e:
            print(f"  [WARN] Không đọc được SQLite {path.name}: {e}")


# ------------------------------------------------------------------ #
#  Schema Cache                                                         #
# ------------------------------------------------------------------ #

class SchemaCache:
    """Cache dữ liệu đã load của mỗi shop trong RAM."""

    def __init__(self, data_root: str):
        self._loader = BusinessDataLoader(data_root)
        self._cache: dict[str, tuple] = {}

    def get(self, business_id: str) -> tuple[dict[str, pd.DataFrame], str]:
        if business_id not in self._cache:
            self._cache[business_id] = self._loader.load_all(business_id)
        return self._cache[business_id]

    def clear(self):
        self._cache.clear()


# ------------------------------------------------------------------ #
#  Schema Compressor                                                    #
# ------------------------------------------------------------------ #

def compress_schema(dfs: dict[str, pd.DataFrame], readme: str = "",
                    max_rows_sample: int = 3,
                    max_unique_vals: int = 15,
                    max_total_chars: int = 8000) -> str:
    """
    Tóm tắt schema cho LLM prompt.
    Với mỗi DataFrame: tên bảng, số dòng, tên cột, mẫu dữ liệu, unique values.
    """
    parts = []

    if readme:
        parts.append(f"## README\n{readme[:2000]}")

    for key, df in dfs.items():
        lines = [f"### Bang: `{key}` ({len(df):,} dong x {len(df.columns)} cot)"]

        # Tên cột + gợi ý dtype
        col_hints = []
        for col in df.columns:
            sample_vals = df[col].dropna().head(20)
            hint = _infer_dtype_hint(col, sample_vals)
            col_hints.append(f"  - `{col}` [{hint}]")
        lines.append("**Cot:**\n" + "\n".join(col_hints))

        # Mẫu dữ liệu (dùng str để tránh encode error)
        sample_rows = df.head(max_rows_sample)
        sample_str = sample_rows.to_string(index=False, max_cols=15)
        lines.append(f"**Mau {max_rows_sample} dong:**\n```\n{sample_str}\n```")

        # Unique values cho cột categorical
        cat_info = []
        for col in df.columns:
            series = df[col].dropna()
            n_unique = series.nunique()
            if 0 < n_unique <= 30 and _is_categorical_col(col):
                vals = series.unique()[:max_unique_vals].tolist()
                cat_info.append(f"  - `{col}`: {vals}")
        if cat_info:
            lines.append("**Gia tri dac biet:**\n" + "\n".join(cat_info))

        parts.append("\n".join(lines))

    result = "\n\n---\n\n".join(parts)

    if len(result) > max_total_chars:
        result = result[:max_total_chars] + "\n\n[... bi cat ngan ...]"

    return result


def _infer_dtype_hint(col_name: str, series: pd.Series) -> str:
    col_lower = col_name.lower()
    if any(k in col_lower for k in ("ngay", "ng\u00e0y", "date", "th\u1eddi gian", "gi\u1edd")):
        return "date/datetime"
    if any(k in col_lower for k in ("tien", "ti\u1ec1n", "gia", "gi\u00e1", "sl",
                                     "luong", "l\u01b0\u1ee3ng", "amount", "price", "qty")):
        return "number"
    if any(k in col_lower for k in ("ma", "m\u00e3", "id", "code", "so ", "s\u1ed1 ")):
        return "id/code"
    if any(k in col_lower for k in ("trang thai", "tr\u1ea1ng th\u00e1i", "status",
                                     "k\u1ebft qu\u1ea3", "ket qua")):
        return "status"
    return "text"


def _is_categorical_col(col_name: str) -> bool:
    col_lower = col_name.lower()
    keywords = (
        "trang thai", "tr\u1ea1ng th\u00e1i", "status", "k\u1ebft qu\u1ea3",
        "lo\u1ea1i", "loai", "nh\u00f3m", "nhom",
        "h\u00ecnh th\u1ee9c", "hinh thuc", "\u0111\u01a1n v\u1ecb", "don vi",
        "ca ", "shift", "type", "category", "phan loai"
    )
    return any(k in col_lower for k in keywords)
