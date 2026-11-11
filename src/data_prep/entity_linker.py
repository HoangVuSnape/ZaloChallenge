# -*- coding: utf-8 -*-
"""
src/data_prep/entity_linker.py
==============================
Canonical Entity Resolution and Product/Customer/Category matching for Vietnamese SME data.
Synthesizes accent-stripped matching and brand alias expansion without overwriting raw values.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Set

import pandas as pd


class EntityLinker:
    """Resolve noisy/abbreviated entity mentions in questions to exact spellings in shop DataFrames."""

    CANONICAL_BRAND_ALIASES: Dict[str, str] = {
        "ken": "heineken",
        "ken bac": "heineken silver",
        "hh": "hao hao",
        "0 do": "tra xanh 0 do",
        "khong do": "tra xanh 0 do",
        "simply": "dau an simply",
        "nam ngu": "nuoc mam nam ngu",
        "3 co gai": "ca hop 3 co gai",
        "ba co gai": "ca hop 3 co gai",
        "chinsu": "tuong ot chinsu",
        "chin su": "tuong ot chinsu",
        "bo huc": "redbull",
        "aquafina": "nuoc suoi aquafina",
        "lavie": "nuoc khoang lavie",
        "milo": "sua milo",
    }

    _PACKAGING_SPECS = re.compile(
        r"\b(?:\d+(?:[.,]\d+)?\s*(?:ml|l|g|kg|lon|chai|hop|thung|loc|bich|can|qua|cai|goi|vi))\b",
        re.IGNORECASE,
    )

    _ENTITY_COL_HINTS = (
        "tên hàng", "ten hang", "sản phẩm", "san pham", "mặt hàng", "mat hang",
        "product", "khách", "khach", "customer", "danh mục", "danh muc", "category",
        "nhóm", "nhom", "chi nhánh", "chi nhanh", "branch", "nhân viên", "nhan vien",
        "staff", "ncc", "nhà cung cấp", "nha cung cap", "hãng", "hang", "dòng", "dong",
    )

    @staticmethod
    def strip_accents(text: str) -> str:
        if not text:
            return ""
        s = str(text).replace("đ", "d").replace("Đ", "D")
        s = unicodedata.normalize("NFD", s)
        return "".join(c for c in s if unicodedata.category(c) != "Mn")

    @classmethod
    def normalize_tokens(cls, text: str, strip_packaging: bool = True) -> Set[str]:
        s = cls.strip_accents(str(text).lower().strip())
        s = re.sub(r"[^\w\s]", " ", s)
        if strip_packaging:
            s = cls._PACKAGING_SPECS.sub(" ", s)
        s = re.sub(r"\s+", " ", s).strip()
        tokens = set(s.split())
        expanded = set(tokens)
        for alias, canonical in cls.CANONICAL_BRAND_ALIASES.items():
            if re.search(rf"\b{re.escape(alias)}\b", s):
                expanded.update(canonical.split())
        return expanded

    @classmethod
    def find_candidates(
        cls,
        question: str,
        dfs: Dict[str, pd.DataFrame],
        top_k: int = 8,
        min_score: float = 0.25,
    ) -> List[Dict[str, Any]]:
        """Return exact entity values from shop tables matching tokens/aliases in the question."""
        q_norm = cls.strip_accents(question.lower())
        q_tokens = cls.normalize_tokens(question, strip_packaging=False)
        if not q_tokens:
            return []

        seen_values: Dict[str, Dict[str, Any]] = {}
        for tname, df in dfs.items():
            if df is None or df.empty:
                continue
            for col in df.columns:
                col_str = str(col)
                if col_str.startswith("_"):
                    continue
                col_low = col_str.lower()
                if not any(h in col_low for h in cls._ENTITY_COL_HINTS):
                    continue
                vals = df[col].dropna().astype(str).unique()[:400]
                for raw_val in vals:
                    val = raw_val.strip()
                    if not val or len(val) < 2 or val.lower() in ("nan", "none", "null"):
                        continue
                    v_norm = cls.strip_accents(val.lower())
                    v_tokens = cls.normalize_tokens(val, strip_packaging=True)
                    if not v_tokens:
                        continue
                    overlap = q_tokens & v_tokens
                    if not overlap:
                        continue
                    # Boost exact phrase containment and alias token hits
                    score = len(overlap) / max(len(v_tokens), 1)
                    if v_norm in q_norm:
                        score += 1.0
                    score += 0.1 * len(overlap)
                    if score < min_score:
                        continue
                    key = f"{col_str}::{val}"
                    if key not in seen_values or score > seen_values[key]["score"]:
                        seen_values[key] = {
                            "table": tname,
                            "column": col_str,
                            "value": val,
                            "score": round(score, 3),
                        }

        ranked = sorted(seen_values.values(), key=lambda x: (-x["score"], len(x["value"]), x["value"]))
        return ranked[:top_k]
