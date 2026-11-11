# -*- coding: utf-8 -*-
"""
src/context/shop_card.py
========================
Builds a compact, information-dense Shop Card from cleaned Lakehouse DataFrames,
canonical views, and the shop README. Detects structural/date coverage gaps for
advisory unanswerable checks.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

import pandas as pd

from src.data_prep.cleaner import DataCleaner


class ShopCardBuilder:
    """Summarize a shop's Lakehouse tables and business README concisely."""

    _DEBT_COL_KEYWORDS = ("nợ", "no", "con no", "còn nợ", "dư nợ", "du no", "trả góp", "tra gop", "chưa trả", "chua tra", "đã trả", "da tra")
    _STOCK_COL_KEYWORDS = ("tồn", "ton", "kho", "stock", "hạn", "han", "lô", "lo", "nhập", "nhap", "giá vốn", "gia von", "cost")

    @staticmethod
    def _strip_accents(text: str) -> str:
        s = str(text).replace("đ", "d").replace("Đ", "D")
        s = unicodedata.normalize("NFD", s.lower())
        return "".join(c for c in s if unicodedata.category(c) != "Mn")

    @staticmethod
    def _distill_readme(readme: str, max_chars: int = 1000) -> str:
        if not readme:
            return ""
        lines = [ln.strip() for ln in readme.splitlines() if ln.strip()]
        text = "\n".join(lines)
        if len(text) > max_chars:
            text = text[:max_chars].rstrip() + "\n[...]"
        return text

    @classmethod
    def build(
        cls,
        business_id: str,
        dfs: Dict[str, pd.DataFrame],
        readme: str = "",
        table_roles: Optional[Dict[str, str]] = None,
        has_canonical_views: bool = True,
        max_chars: int = 5500,
    ) -> Dict[str, Any]:
        """Build a compact Shop Card dictionary with metadata and prompt text."""
        roles = dict(table_roles or {})
        date_mins: List[str] = []
        date_maxs: List[str] = []
        is_date_ambiguous = False
        all_columns_lower: List[str] = []
        all_table_names_lower: List[str] = []

        sections: List[str] = [f"# Shop Card: {business_id}"]
        distilled_readme = cls._distill_readme(readme)
        if distilled_readme:
            sections.append(f"## Shop README\n{distilled_readme}")

        if has_canonical_views:
            sections.append(
                "## DuckDB Canonical Views (`con` & `dfs`)\n"
                "- `v_sales`: order_id, order_date, order_time, customer_name, customer_group, payment_method, status, total_amount, is_valid_revenue\n"
                "- `v_order_items`: order_id, order_date, product_name, category, qty_sold, unit_price, line_total, is_valid_revenue\n"
                "- `v_products`: product_name, base_unit, cost_price, selling_price, stock_qty"
            )

        table_blocks: List[str] = []
        for tname, df in dfs.items():
            if df is None:
                continue
            role = roles.get(tname) or DataCleaner.classify_table_role(tname, df)
            all_table_names_lower.append(cls._strip_accents(tname).replace("_", " "))

            if "_is_date_ambiguous" in df.columns and not df.empty:
                try:
                    if bool(df["_is_date_ambiguous"].iloc[0]):
                        is_date_ambiguous = True
                except Exception:
                    pass

            # Collect global min/max ISO dates from non-aggregate tables
            if role != "AGGREGATE_REPORT" and not df.empty:
                for col in df.columns:
                    col_low = str(col).lower()
                    if col == "_date_str" or ("ngay" in cls._strip_accents(col_low) or "date" in col_low):
                        vals = df[col].dropna().astype(str)
                        iso_vals = vals[vals.str.match(r"^\d{4}-\d{2}-\d{2}$")]
                        if not iso_vals.empty:
                            date_mins.append(str(iso_vals.min()))
                            date_maxs.append(str(iso_vals.max()))

            # Describe visible user columns + key internal flags concisely
            visible_cols = [c for c in df.columns if not str(c).startswith("_")]
            internal_cols = [c for c in df.columns if str(c).startswith("_")]
            all_columns_lower.extend(cls._strip_accents(c).replace("_", " ") for c in visible_cols)

            role_tag = f" [AGGREGATE_REPORT: chi doi soat, KHONG cong vao bang chi tiet]" if role == "AGGREGATE_REPORT" else ""
            lines = [f"### `{tname}` ({len(df):,} rows x {len(visible_cols)} cols){role_tag}"]
            col_desc = [f"`{c}` ({df[c].dtype})" for c in visible_cols[:20]]
            if len(visible_cols) > 20:
                col_desc.append(f"... +{len(visible_cols) - 20} cols")
            lines.append("- Columns: " + ", ".join(col_desc))
            if internal_cols:
                useful_flags = [c for c in internal_cols if c in ("_is_valid_sales", "_is_cancelled", "_is_returned", "_date_str", "_hour", "_shift")]
                if useful_flags:
                    lines.append("- Pre-cleaned flags: " + ", ".join(useful_flags))

            # Unique values for low-cardinality categorical/status columns
            for col in visible_cols:
                s = df[col].dropna()
                if 0 < s.nunique() <= 15:
                    col_l = cls._strip_accents(col).replace("_", " ")
                    if any(k in col_l for k in ("trang thai", "status", "loai", "nhom", "hinh thuc", "don vi", "thanh toan", "kenh")):
                        lines.append(f"  - `{col}` values: {s.unique()[:10].tolist()}")

            if not df.empty and visible_cols:
                sample_df = df[visible_cols[:10]].head(2)
                lines.append(f"```tsv\n{sample_df.to_string(index=False)}\n```")

            table_blocks.append("\n".join(lines))

        date_min = min(date_mins) if date_mins else None
        date_max = max(date_maxs) if date_maxs else None
        if date_min and date_max:
            sections.append(f"## Coverage\n- Date range in data: `{date_min}` .. `{date_max}` | Date ambiguous: `{is_date_ambiguous}`")

        sections.extend(table_blocks)
        prompt_text = "\n\n".join(sections)
        if len(prompt_text) > max_chars:
            prompt_text = prompt_text[:max_chars] + "\n[... truncated ...]"

        return {
            "business_id": business_id,
            "date_min": date_min,
            "date_max": date_max,
            "is_date_ambiguous": is_date_ambiguous,
            "all_columns_norm": set(all_columns_lower),
            "all_tables_norm": set(all_table_names_lower),
            "prompt_text": prompt_text,
        }

    @classmethod
    def detect_question_gaps(cls, question: str, as_of_date: str, card: Dict[str, Any]) -> List[str]:
        """Return advisory gap warnings to help detect unanswerable questions without guessing."""
        q_norm = cls._strip_accents(question)
        cols_joined = " ".join(card.get("all_columns_norm", ()))
        tables_joined = " ".join(card.get("all_tables_norm", ()))
        schema_corpus = f"{cols_joined} {tables_joined}"

        warnings: List[str] = []

        # 1. Explicit debt query with no debt-related schema clues
        if any(kw in q_norm for kw in ("con no", "cong no", "tuoi no", "no nhieu", "tra no", "thu no")):
            if not any(cls._strip_accents(k) in schema_corpus for k in cls._DEBT_COL_KEYWORDS):
                warnings.append("Cảnh báo dữ liệu: Shop không thấy cột/bảng công nợ (nợ/đã trả/còn nợ) rõ ràng -> kiểm tra kỹ trước khi kết luận.")

        # 2. Explicit stock / expiry / cost query with no inventory schema clues
        if any(kw in q_norm for kw in ("ton kho", "con trong kho", "het han", "gia von", "nhap hang")):
            if not any(cls._strip_accents(k) in schema_corpus for k in cls._STOCK_COL_KEYWORDS):
                warnings.append("Cảnh báo dữ liệu: Shop không thấy cột/bảng tồn kho, hạn dùng hoặc giá vốn/nhập hàng -> kiểm tra kỹ trước khi trả về unanswerable.")

        # 3. Question month/year completely outside data range or after as_of_date
        dmin = card.get("date_min")
        dmax = card.get("date_max")
        if dmin and dmax:
            m_my = re.search(r"(?:thang|thg)\s*0?(\d{1,2})\s*(?:/|nam\s*)(\d{4})", q_norm)
            if m_my:
                month, year = int(m_my.group(1)), int(m_my.group(2))
                if 1 <= month <= 12:
                    q_ym = f"{year:04d}-{month:02d}"
                    if q_ym < dmin[:7] or q_ym > dmax[:7]:
                        warnings.append(f"Cảnh báo khoảng ngày: Tháng {month:02d}/{year} nằm ngoài khoảng dữ liệu ({dmin} .. {dmax}) -> nếu hoàn toàn không có bản ghi hợp lệ, cân nhắc unanswerable.")

        return warnings
