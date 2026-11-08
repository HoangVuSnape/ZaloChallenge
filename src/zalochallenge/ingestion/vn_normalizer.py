"""Vietnamese date, currency, and numeric parser and normalizer."""

import re
import datetime
from typing import Any, Optional, Tuple, Union


class VNNormalizer:
    """Parser and normalizer for Vietnamese SME business formats."""

    # Regex for Vietnamese month text, e.g. "1 thg 6 2025" or "15 tháng 8, 2024"
    _VN_MONTH_PATTERN = re.compile(
        r"(\d{1,2})\s+(?:thg|tháng)\s+(\d{1,2})(?:,|\s+)?\s+(\d{4})",
        re.IGNORECASE
    )

    # Regex for dd/mm/yyyy or dd-mm-yyyy
    _DATE_SLASH_PATTERN = re.compile(
        r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?:\s+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?$"
    )

    # Regex for ISO yyyy-mm-dd
    _DATE_ISO_PATTERN = re.compile(
        r"^(\d{4})[/-](\d{1,2})[/-](\d{1,2})(?:\s+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?$"
    )

    # Unit suffixes often appended to quantity/price (e.g., '1 ly', '2 hộp', '5 cái', '3 chai')
    _UNIT_SUFFIX_PATTERN = re.compile(
        r"^([+-]?\d+(?:[.,]\d+)?)\s*(?:ly|cốc|hộp|gói|chai|lon|bát|tô|cái|chiếc|đôi|bộ|kg|g|ml|lít|m|viên|vỉ|thùng|bao|két)$",
        re.IGNORECASE
    )

    # Currency text multiplier: triệu -> 1e6, tỷ -> 1e9, k / ngàn / nghìn -> 1e3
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
    def parse_vn_date(cls, val: Any) -> Optional[str]:
        """Convert any date representation to standard ISO format 'YYYY-MM-DD'.

        Handles:
        - Excel serial numbers (e.g. 45717.0 -> '2025-02-28')
        - Python datetime/date objects
        - Vietnamese string '1 thg 6 2025', '15 tháng 8 2024'
        - Slash formats '15/08/2024', '1/6/2025'
        - ISO string '2025-08-15'
        """
        if val is None:
            return None

        # 1. Handle Python datetime / date
        if isinstance(val, (datetime.datetime, datetime.date)):
            return val.strftime("%Y-%m-%d")

        # 2. Handle Excel Serial Float / Int (e.g. 45717.0 -> 2025-02-28)
        # Excel's epoch starts at 1899-12-30 (due to 1900 leap year bug)
        if isinstance(val, (int, float)):
            if 30000 <= val <= 60000:  # Valid date range approx 1982 to 2064
                base_date = datetime.datetime(1899, 12, 30)
                target_date = base_date + datetime.timedelta(days=float(val))
                return target_date.strftime("%Y-%m-%d")
            return None

        val_str = str(val).strip()
        if not val_str or val_str.lower() in ("null", "none", "nan", "-"):
            return None

        # Check if val_str is a float string of an Excel serial date, e.g. "45717.0"
        try:
            num_val = float(val_str)
            if 30000 <= num_val <= 60000:
                base_date = datetime.datetime(1899, 12, 30)
                target_date = base_date + datetime.timedelta(days=num_val)
                return target_date.strftime("%Y-%m-%d")
        except ValueError:
            pass

        # 3. Match Vietnamese Month String ("1 thg 6 2025")
        m_vn = cls._VN_MONTH_PATTERN.search(val_str)
        if m_vn:
            d, m, y = int(m_vn.group(1)), int(m_vn.group(2)), int(m_vn.group(3))
            try:
                return datetime.date(y, m, d).strftime("%Y-%m-%d")
            except ValueError:
                pass

        # 4. Match dd/mm/yyyy or dd-mm-yyyy
        m_slash = cls._DATE_SLASH_PATTERN.match(val_str)
        if m_slash:
            d, m, y = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
            try:
                return datetime.date(y, m, d).strftime("%Y-%m-%d")
            except ValueError:
                pass

        # 5. Match ISO yyyy-mm-dd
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
        """Convert Vietnamese numeric / currency strings to standard float.

        Handles:
        - Already numeric types (int, float)
        - Thousands dots / decimal commas: "1.500.000,00" -> 1500000.0
        - Thousands commas / decimal dots: "1,500,000.00" -> 1500000.0
        - Comma ambiguity: "27,333" -> 27333.0 or 27.333
        - Currency symbols: "1.250.000 đ", "500k", "1.5 triệu"
        - Unit suffixes: "1 ly" -> 1.0, "2 hộp" -> 2.0
        - Negative numbers: "-50.000", "(50.000)"
        - Percentages: "15%" -> 15.0
        """
        if val is None:
            return None

        if isinstance(val, (int, float)):
            return float(val)

        val_str = str(val).strip()
        if not val_str or val_str.lower() in ("null", "none", "nan", "-", ""):
            return None

        # Check unit suffix first (e.g. "1 ly" -> 1.0)
        m_unit = cls._UNIT_SUFFIX_PATTERN.match(val_str)
        if m_unit:
            num_part = m_unit.group(1).replace(",", ".")
            try:
                return float(num_part)
            except ValueError:
                pass

        # Clean accounting parentheses for negative numbers, e.g. (50,000) -> -50000
        is_negative = False
        if val_str.startswith("(") and val_str.endswith(")"):
            is_negative = True
            val_str = val_str[1:-1].strip()
        elif val_str.startswith("-"):
            is_negative = True
            val_str = val_str[1:].strip()

        # Check multiplier words (e.g. "1.5 triệu", "500k")
        multiplier = 1.0
        lower_str = val_str.lower()
        for word, mult in cls._MULTIPLIER_MAP.items():
            if lower_str.endswith(word):
                multiplier = mult
                val_str = val_str[: -len(word)].strip()
                break

        # Remove currency symbols and spaces
        cleaned = re.sub(r"[đĐvndVND\$\s%]", "", val_str)
        if not cleaned:
            return None

        # Determine thousands vs decimal separator
        # Case A: Both '.' and ',' present
        if "." in cleaned and "," in cleaned:
            last_dot = cleaned.rfind(".")
            last_comma = cleaned.rfind(",")
            if last_comma > last_dot:
                # European/VN style: 1.500.000,50 -> dot is thousand, comma is decimal
                cleaned = cleaned.replace(".", "").replace(",", ".")
            else:
                # US style: 1,500,000.50 -> comma is thousand, dot is decimal
                cleaned = cleaned.replace(",", "")
        # Case B: Only dots present
        elif "." in cleaned:
            parts = cleaned.split(".")
            if len(parts) > 2:
                # Multiple dots: definitely thousand separators -> 1.500.000 -> 1500000
                cleaned = cleaned.replace(".", "")
            elif len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3:
                # Ambiguous: e.g. "27.333" or "1.500" - in VN SME currency/revenue this is usually 27333 or 1500
                # If multiplier applied or length is 3, treat as thousands
                cleaned = cleaned.replace(".", "")
        # Case C: Only commas present
        elif "," in cleaned:
            parts = cleaned.split(",")
            if len(parts) > 2:
                # Multiple commas: US style thousand separators -> 1,500,000 -> 1500000
                cleaned = cleaned.replace(",", "")
            elif len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3:
                # Ambiguous: e.g. "27,333" - in biz_110 'Chưa trả' this is 27333
                cleaned = cleaned.replace(",", "")
            else:
                # e.g. "1,5" -> 1.5
                cleaned = cleaned.replace(",", ".")

        try:
            res = float(cleaned) * multiplier
            return -res if is_negative else res
        except ValueError:
            return None
