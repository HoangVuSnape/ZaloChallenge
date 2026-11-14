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

    # Regex for shorthand dd/mm or dd-mm without year (e.g. '1/2', '28/2')
    _DATE_SHORTHAND_PATTERN = re.compile(
        r"^(\d{1,2})[/-](\d{1,2})$"
    )

    # Comprehensive Vietnamese Commercial Unit Taxonomy across 6 domains (accented & unaccented)
    _VN_COMMERCIAL_UNITS = (
        r"quả|qua|trái|trai|bắp|bap|củ|cu|nải|nai|bó|bo|mớ|mo|nhánh|nhanh|tép|tep|bông|bong|"
        r"thùng|thung|hộp|hop|gói|goi|chai|lon|lốc|loc|két|ket|bao|bịch|bich|túi|tui|can|bình|binh|"
        r"hũ|hu|lọ|lo|khay|giỏ|gio|thúng|vỉ|vi|chum|vò|ly|cốc|coc|"
        r"cuộn|cuon|cục|cuc|thanh|que|tấm|tam|miếng|mieng|lát|lat|khoanh|ống|ong|tuýp|tuyp|tip|con|xe|"
        r"chiếc|chiec|cái|cai|viên|vien|đôi|doi|bộ|bo|kiện|kien|tờ|to|thẻ|the|tá|ta|"
        r"gram|gam|kg|g|lạng|lang|tấn|tan|yến|yen|tạ|ta|lít|lit|ml|m3|m2|m|l|"
        r"chén|chen|đĩa|dia|dĩa|suất|suat|phần|phan|nồi|noi|chảo|chao|bát|bat|tô|to|ổ|o|"
        r"cây|cay|set|combo|lần|lan"
    )

    # Unit suffixes often appended to quantity/price, with optional compound packaging specs
    # (e.g., '1 ly', '2 hộp', '5 cái', '3 quả', '2 lốc', '1 bao 25kg', '1 hộp 30', '2 lốc 6 lon', '5 xe 4m3')
    _UNIT_SUFFIX_PATTERN = re.compile(
        rf"^([+-]?\d+(?:[\d.,\s]*\d+)?)\s*(?:(?:{_VN_COMMERCIAL_UNITS})(?:\s+(?:\d+.*|[a-zA-Z0-9_]+)|\s*\(.*?\))?)$",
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
    def infer_column_date_format(cls, sample_values: Any) -> Tuple[str, bool]:
        """Infer column-level date format ('%d/%m/%Y' vs '%m/%d/%Y') from sample values.

        Returns:
            Tuple of (inferred_format, is_ambiguous).
            - If samples contain day > 12 in pos 1 -> ('%d/%m/%Y', False)
            - If samples contain day > 12 in pos 2 -> ('%m/%d/%Y', False)
            - If all sample days and months <= 12 -> ('%d/%m/%Y', True) (VN default)
        """
        has_pos1_gt_12 = False
        has_pos2_gt_12 = False

        if not sample_values:
            return "%d/%m/%Y", True

        for val in sample_values:
            if val is None:
                continue
            val_str = str(val).strip()
            m = cls._DATE_SLASH_PATTERN.match(val_str)
            if m:
                p1, p2 = int(m.group(1)), int(m.group(2))
                if p1 > 12:
                    has_pos1_gt_12 = True
                if p2 > 12:
                    has_pos2_gt_12 = True

        if has_pos1_gt_12 and not has_pos2_gt_12:
            return "%d/%m/%Y", False
        elif has_pos2_gt_12 and not has_pos1_gt_12:
            return "%m/%d/%Y", False
        else:
            return "%d/%m/%Y", True

    @classmethod
    def parse_vn_date(
        cls,
        val: Any,
        date_format: Optional[str] = None,
        context_year: Optional[int] = None,
    ) -> Optional[str]:
        """Convert any date representation to standard ISO format 'YYYY-MM-DD'.

        Handles:
        - Excel serial numbers (e.g. 45717.0 -> '2025-02-28')
        - Python datetime/date objects
        - Vietnamese string '1 thg 6 2025', '15 tháng 8 2024'
        - Slash formats '15/08/2024', '1/6/2025' (respects date_format '%m/%d/%Y' if provided)
        - Shorthand formats '1/2', '28/2' when context_year is supplied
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
        val_str = re.sub(r"[\xa0\u200b\t]+", " ", val_str).strip()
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

        # 4. Match dd/mm/yyyy or dd-mm-yyyy (respects date_format '%m/%d/%Y' if specified)
        m_slash = cls._DATE_SLASH_PATTERN.match(val_str)
        if m_slash:
            if date_format == "%m/%d/%Y":
                m, d, y = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
            else:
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

        # 6. Match shorthand dd/mm or dd-mm with context year (e.g. '1/2' -> 2025-02-01)
        m_short = cls._DATE_SHORTHAND_PATTERN.match(val_str)
        if m_short and context_year is not None:
            if date_format == "%m/%d":
                m, d = int(m_short.group(1)), int(m_short.group(2))
            else:
                d, m = int(m_short.group(1)), int(m_short.group(2))
            try:
                return datetime.date(context_year, m, d).strftime("%Y-%m-%d")
            except ValueError:
                pass

        return None

    @classmethod
    def parse_vn_number(cls, val: Any, decimal_mark: Optional[str] = None) -> Optional[float]:
        """Convert Vietnamese numeric / currency strings to standard float.

        ``decimal_mark`` (``","`` or ``"."``) settles the one ambiguous shape, a single separator
        followed by exactly three digits ("27,333", "27.333"): it is decided for a whole column from
        its other values, not per cell. Without it such a value reads as thousands (27333).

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
        val_str = re.sub(r"[\xa0\u200b\t]+", " ", val_str).strip()
        if not val_str or val_str.lower() in ("null", "none", "nan", "-", ""):
            return None

        # Clean accounting parentheses and trailing minus signs for negative numbers
        # e.g. (50,000) -> -50000, 15.000- -> -15000, (10 hộp) -> -10
        is_negative = False
        if val_str.startswith("(") and val_str.endswith(")"):
            is_negative = True
            val_str = val_str[1:-1].strip()
        elif val_str.startswith("-"):
            is_negative = True
            val_str = val_str[1:].strip()
        elif val_str.endswith("-"):
            is_negative = True
            val_str = val_str[:-1].strip()

        # Check unit suffix and packaging specification (e.g. "3 quả" -> "3", "1 bao 25kg" -> "1", "1.000 cái" -> "1.000")
        # Strip the unit suffix and forward the numeric part through the full number normalization logic.
        m_unit = cls._UNIT_SUFFIX_PATTERN.match(val_str)
        if m_unit:
            val_str = m_unit.group(1).strip()

        # Check multiplier words (e.g. "1.5 triệu", "500k")
        multiplier = 1.0
        lower_str = val_str.lower()
        for word, mult in cls._MULTIPLIER_MAP.items():
            if lower_str.endswith(word):
                multiplier = mult
                val_str = val_str[: -len(word)].strip()
                break

        # Remove currency markers at either end only ("1.250.000 đ", "VNĐ 500", "500d", "$5", "15%"),
        # then spaces. Letters inside a value mean it is a code ("D1", "ND5"), not a number.
        cleaned = re.sub(r"(?i)^(vn[dđ]|đ|\$)\s*|(?<=\d)\s*(vn[dđ]|đ|d|\$|%)$", "", val_str.strip())
        cleaned = re.sub(r"\s", "", cleaned)
        if not cleaned:
            return None
        # With a multiplier word a single comma is the decimal mark: "3,035tr" = 3.035 triệu.
        if multiplier != 1.0 and re.fullmatch(r"\d+,\d+", cleaned):
            res = float(cleaned.replace(",", ".")) * multiplier
            return -res if is_negative else res

        # Check infix multiplier words / abbreviations (e.g. "1tr440", "409tr663", "25k5", "-2tr150")
        m_infix = re.match(
            r"^([+-]?\d+)\s*(tr|triệu|trieu|tỷ|ty|k|nghìn|ngàn|nghin|ngan)\s*(\d+)$",
            cleaned,
            re.IGNORECASE,
        )
        if m_infix:
            int_part = m_infix.group(1)
            unit_part = m_infix.group(2).lower()
            frac_part = m_infix.group(3)
            if unit_part in ("tr", "triệu", "trieu"):
                mult = 1_000_000.0
            elif unit_part in ("tỷ", "ty"):
                mult = 1_000_000_000.0
            elif unit_part in ("k", "nghìn", "ngàn", "nghin", "ngan"):
                mult = 1_000.0
            else:
                mult = 1.0
            try:
                res = float(f"{int_part}.{frac_part}") * mult
                return -res if is_negative else res
            except ValueError:
                pass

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
            elif (len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3 and parts[0] != "0"
                  and decimal_mark != "."):
                # Ambiguous: e.g. "27.333" or "1.500" - in VN SME currency/revenue this is usually 27333 or 1500
                # If parts[0] == "0" (e.g. "0.001"), it is strictly decimal!
                cleaned = cleaned.replace(".", "")
        # Case C: Only commas present
        elif "," in cleaned:
            parts = cleaned.split(",")
            if len(parts) > 2:
                # Multiple commas: US style thousand separators -> 1,500,000 -> 1500000
                cleaned = cleaned.replace(",", "")
            elif (len(parts) == 2 and len(parts[1]) == 3 and len(parts[0]) <= 3 and parts[0] != "0"
                  and decimal_mark != ","):
                # Ambiguous: e.g. "27,333" - in a debt column such as 'Chưa trả' this is 27333
                cleaned = cleaned.replace(",", "")
            else:
                # e.g. "1,5" -> 1.5, "0,001" -> 0.001
                cleaned = cleaned.replace(",", ".")

        try:
            res = float(cleaned) * multiplier
            return -res if is_negative else res
        except ValueError:
            return None

    @classmethod
    def extract_quantity(cls, val: Any) -> Optional[float]:
        """Fallback extractor for dedicated quantity columns.

        Extracts the leading numeric float regardless of arbitrary unlisted suffixes
        (e.g. '15 cuộn', '4 tuýp', '8 thanh', '0.5 sợi').
        """
        if val is None:
            return None

        if isinstance(val, (int, float)):
            return float(val)

        val_str = str(val).strip()
        val_str = re.sub(r"[\xa0\u200b\t]+", " ", val_str).strip()
        if not val_str or val_str.lower() in ("null", "none", "nan", "-", ""):
            return None

        # Try standard parse first
        parsed = cls.parse_vn_number(val_str)
        if parsed is not None:
            return parsed

        # Clean accounting parentheses for negative numbers
        is_negative = False
        if val_str.startswith("(") and val_str.endswith(")"):
            is_negative = True
            val_str = val_str[1:-1].strip()
        elif val_str.startswith("-"):
            is_negative = True
            val_str = val_str[1:].strip()

        # Leading numeric extraction fallback
        m = re.match(r"^([+-]?\d+(?:[\d.,\s]*\d+)?)\s*(?:[^\d\s].*)?$", val_str)
        if m:
            num_part = m.group(1).strip()
            parsed_num = cls.parse_vn_number(num_part)
            if parsed_num is not None:
                return -parsed_num if is_negative else parsed_num

        return None
