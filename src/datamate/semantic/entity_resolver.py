"""Canonical Entity Resolution and Product Synonym Resolver for Vietnamese SME Retail."""

import re
import unicodedata
from typing import Dict, List, Optional, Sequence, Set, Tuple


class EntityResolver:
    """Resolves free-text Vietnamese retail product names, slang, and abbreviations to canonical entities."""

    # Common brand aliases and abbreviations in Vietnamese retail
    CANONICAL_BRAND_ALIASES: Dict[str, str] = {
        "ken": "heineken",
        "ken bac": "heineken silver",
        "hh": "hao hao",
        "hh tcc": "hao hao tom chua cay",
        "0 do": "tra xanh 0 do",
        "khong do": "tra xanh 0 do",
        "simply": "dau an simply",
        "nam ngu": "nuoc mam nam ngu",
        "3 co gai": "ca hop 3 co gai",
        "ba co gai": "ca hop 3 co gai",
        "chinsu": "tuong ot chinsu",
        "chin su": "tuong ot chinsu",
        "milo": "sua milo",
        "vinamilk": "sua vinamilk",
        "vifon": "pho vifon",
        "alpenliebe": "keo alpenliebe",
        "aquafina": "nuoc suoi aquafina",
        "lavie": "nuoc khoang lavie",
        "tiger": "bia tiger",
        "sai gon": "bia sai gon",
        "redbull": "nuoc tang luc redbull",
        "bo huc": "nuoc tang luc redbull",
    }

    # Packaging words and specs to strip for core product identity matching
    _PACKAGING_SPECS = re.compile(
        r"\b(?:\d+(?:[.,]\d+)?\s*(?:ml|l|g|kg|lon|chai|hop|thung|loc|bich|can|qua|cai|goi|vi)\b|\b\d+\s*ml\b|\b\d+\s*g\b|\b\d+\s*kg\b|\b\d+\s*l\b)",
        re.IGNORECASE,
    )

    @classmethod
    def strip_accents(cls, text: str) -> str:
        """Strip Vietnamese diacritics / accents for robust matching."""
        if not text:
            return ""
        # Handle Vietnamese đ / Đ specifically
        s = text.replace("đ", "d").replace("Đ", "D")
        s = unicodedata.normalize("NFD", s)
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return s

    @classmethod
    def normalize_product_name(cls, name: str, strip_packaging: bool = True) -> str:
        """Standardize a Vietnamese product name: lowercase, strip accents, optionally strip volume/packaging."""
        if not name:
            return ""
        s = cls.strip_accents(name.lower().strip())
        # Replace punctuation with space
        s = re.sub(r"[^\w\s]", " ", s)
        if strip_packaging:
            s = cls._PACKAGING_SPECS.sub(" ", s)
        s = re.sub(r"\s+", " ", s).strip()
        return s

    @classmethod
    def get_canonical_tokens(cls, name: str) -> Set[str]:
        """Get set of normalized product tokens, expanding common slang/aliases."""
        norm = cls.normalize_product_name(name, strip_packaging=True)
        tokens = set(norm.split())

        # Expand brand aliases if exact alias is a token or sub-phrase
        expanded = set(tokens)
        for alias, canonical in cls.CANONICAL_BRAND_ALIASES.items():
            if alias in norm:
                expanded.update(canonical.split())
        return expanded

    @classmethod
    def calculate_similarity(cls, name1: str, name2: str) -> float:
        """Calculate token-overlap Jaccard similarity between two product names with alias expansion."""
        t1 = cls.get_canonical_tokens(name1)
        t2 = cls.get_canonical_tokens(name2)
        if not t1 or not t2:
            return 0.0
        intersection = len(t1.intersection(t2))
        union = len(t1.union(t2))
        return intersection / union

    @classmethod
    def match_product(cls, query_name: str, candidate_name: str, threshold: float = 0.5) -> Tuple[bool, float]:
        """Check if query product name matches candidate name with similarity >= threshold."""
        sim = cls.calculate_similarity(query_name, candidate_name)
        return (sim >= threshold, sim)

    @classmethod
    def resolve_product(
        cls, query_name: str, candidates: Sequence[str], threshold: float = 0.5
    ) -> Optional[Tuple[str, float]]:
        """Find the best matching candidate name from a list of candidates."""
        best_candidate = None
        best_score = 0.0

        for cand in candidates:
            is_match, score = cls.match_product(query_name, cand, threshold=threshold)
            if is_match and score > best_score:
                best_score = score
                best_candidate = cand

        if best_candidate is not None:
            return (best_candidate, best_score)
        return None
