"""
vn_normalize.py
===============
Chuẩn hoá câu hỏi tiếng Việt an toàn cho DataMate:
- Bảo toàn bản gốc (raw question), giữ nguyên mã sản phẩm viết hoa / mã số (e.g. SP001, HD123).
- Mở rộng có chọn lọc các viết tắt chat/domain phi-mập-mờ (dthu -> doanh thu, bnhiu -> bao nhiêu).
- Tạo hints cho các token đa nghĩa (k, tr, sp, ck, kh) và đơn vị tiền tệ (50k, 1tr2) thay vì thay mù.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, List


# Viết tắt rõ nghĩa ít xung đột với mã/tên sản phẩm
SAFE_ABBREVIATIONS = {
    r"\bdthu\b": "doanh thu",
    r"\bbnhiu\b": "bao nhiêu",
    r"\bnhiu\b": "nhiều",
    r"\bhnay\b": "hôm nay",
    r"\bhqua\b": "hôm qua",
    r"\bthg\b": "tháng",
    r"\bko\b": "không",
    r"\bkhong\b": "không",
    r"\bdc\b": "được",
    r"\bđc\b": "được",
    r"\btks\b": "cảm ơn",
}

# Token đa nghĩa cần ngữ cảnh: giữ nguyên trong câu và gắn hint để LLM tự phân giải theo rulebook/schema
AMBIGUOUS_HINTS = {
    "sp": "sản phẩm (nếu không phải mã)",
    "sl": "số lượng",
    "kh": "khách hàng / không",
    "nv": "nhân viên",
    "dh": "đơn hàng",
    "đh": "đơn hàng",
    "hd": "hóa đơn",
    "hđ": "hóa đơn",
    "ck": "chuyển khoản / chiết khấu",
    "tm": "tiền mặt",
    "ncc": "nhà cung cấp",
    "cn": "chi nhánh",
    "dt": "doanh thu / điện thoại",
    "k": "nghìn (sau số) hoặc không",
    "tr": "triệu (sau số)",
}

# Bảng mở rộng đầy đủ giữ lại cho hàm legacy normalize_query()
ABBREVIATIONS = {
    r"\bdthu\b": "doanh thu",
    r"\bdt\b": "doanh thu",
    r"\bdt\.": "doanh thu",
    r"\bdoanh thu\b": "doanh thu",
    r"\bhnay\b": "hôm nay",
    r"\bhom nay\b": "hôm nay",
    r"\bhqua\b": "hôm qua",
    r"\bhom qua\b": "hôm qua",
    r"\bthg\b": "tháng",
    r"\bthang\b": "tháng",
    r"\bng\b(?=\s+\d)": "ngày",
    r"\bnay\b": "nay",
    r"\bquy\b": "quý",
    r"\bnam nay\b": "năm nay",
    r"\bnam ngoai\b": "năm ngoái",
    r"\bbnhiu\b": "bao nhiêu",
    r"\bbao nhieu\b": "bao nhiêu",
    r"\bnhieu\b": "nhiều",
    r"\bnhiu\b": "nhiều",
    r"\bmay\b": "mấy",
    r"\bsp\b": "sản phẩm",
    r"\bmh\b": "mặt hàng",
    r"\bhh\b": "hàng hoá",
    r"\bsl\b": "số lượng",
    r"\bkh\b": "khách hàng",
    r"\bkhach\b": "khách",
    r"\bnv\b": "nhân viên",
    r"\bdh\b": "đơn hàng",
    r"\bdon hang\b": "đơn hàng",
    r"\bhuy\b": "huỷ",
    r"\btra hang\b": "trả hàng",
    r"\btt\b": "thanh toán",
    r"\bck\b": "chuyển khoản",
    r"\btm\b": "tiền mặt",
    r"\bvc\b": "voucher",
    r"\bgiam gia\b": "giảm giá",
}


def safe_preprocess_question(text: str) -> Dict[str, object]:
    """Chuẩn hóa câu hỏi an toàn theo Spec §3.6–3.7:
    - Bảo toàn `raw` (NFC + collapse space).
    - Không lowercase/ghi đè các mã viết hoa chứa số như SP001, HD2025.
    - Trích xuất đơn vị tiền tệ (`50k`, `1tr2`) và teencode hints riêng biệt.
    """
    if not text:
        return {"raw": "", "normalized": "", "parsed_amounts": [], "teencode_hints": []}

    raw_nfc = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()

    # Tách tiền tố/hậu tố tiền tệ nhưng không sửa span gốc
    parsed_amounts: List[Dict[str, object]] = []
    for m in re.finditer(r"(?<![A-Za-z0-9_])(\d+(?:[.,]\d+)?)\s*(tr|triệu)\s*(\d{1,3})?(?![A-Za-z0-9_])", raw_nfc, re.IGNORECASE):
        g1 = m.group(1).replace(",", ".")
        g3 = m.group(3)
        val = float(f"{g1}.{g3}") * 1_000_000 if g3 else float(g1) * 1_000_000
        parsed_amounts.append({"span": m.group(0), "value": int(round(val))})
    for m in re.finditer(r"(?<![A-Za-z0-9_])(\d+(?:[.,]\d+)?)\s*k(?![A-Za-z0-9_])", raw_nfc, re.IGNORECASE):
        g1 = m.group(1).replace(",", ".")
        parsed_amounts.append({"span": m.group(0), "value": int(round(float(g1) * 1_000))})

    # Chỉ thay thế token thường khớp SAFE_ABBREVIATIONS, giữ nguyên mã viết hoa có chữ+số
    tokens = raw_nfc.split(" ")
    norm_tokens: List[str] = []
    hints: List[str] = []
    seen_hints = set()
    code_token_re = re.compile(r"^[A-Z0-9_-]{2,}$")

    for tok in tokens:
        if code_token_re.match(tok) and any(ch.isdigit() for ch in tok):
            norm_tokens.append(tok)
            continue
        m_punct = re.match(r"^([^\w]*)(.*?)([^\w]*)$", tok)
        prefix, core, suffix = m_punct.groups() if m_punct else ("", tok, "")
        core_low = core.lower()

        replaced = core
        for pat, rep in SAFE_ABBREVIATIONS.items():
            if re.fullmatch(pat, core_low):
                replaced = rep
                break
        norm_tokens.append(f"{prefix}{replaced}{suffix}")

        if core_low in AMBIGUOUS_HINTS and core_low not in seen_hints:
            seen_hints.add(core_low)
            hints.append(f"{core} -> {AMBIGUOUS_HINTS[core_low]}")

    return {
        "raw": raw_nfc,
        "normalized": " ".join(norm_tokens).strip(),
        "parsed_amounts": parsed_amounts,
        "teencode_hints": hints,
    }


def normalize_query(text: str, expand_abbrev: bool = True) -> str:
    """
    Chuẩn hoá câu hỏi tiếng Việt.

    Args:
        text: câu hỏi thô (có thể không dấu, viết tắt)
        expand_abbrev: có mở rộng viết tắt không

    Returns:
        Câu hỏi đã chuẩn hoá (lowercase, loại trailing space)
    """
    if not text:
        return ""

    # Lowercase
    text = text.lower().strip()

    # Chuẩn hoá khoảng trắng
    text = re.sub(r"\s+", " ", text)

    if expand_abbrev:
        for pattern, replacement in ABBREVIATIONS.items():
            text = re.sub(pattern, replacement, text)

    return text.strip()


def remove_diacritics(text: str) -> str:
    """Xoá dấu tiếng Việt (dùng để so sánh không phân biệt dấu)."""
    # Decompose unicode rồi lọc bỏ combining marks
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


def fuzzy_name_match(name1: str, name2: str) -> bool:
    """
    So sánh tên tiếng Việt không phân biệt:
    - Hoa/thường
    - Dấu câu
    - Khoảng trắng thừa

    Dùng cho rulebook §8: "tên cùng chỉ một thứ là cùng một thứ"
    """
    def normalize(s: str) -> str:
        s = s.lower().strip()
        s = remove_diacritics(s)
        s = re.sub(r"[^\w\s]", "", s)   # bỏ dấu câu
        s = re.sub(r"\s+", " ", s)
        return s

    return normalize(name1) == normalize(name2)
