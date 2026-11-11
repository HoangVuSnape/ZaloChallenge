"""
vn_normalize.py
===============
Chuẩn hoá câu hỏi tiếng Việt cho DataMate:
- Mở rộng viết tắt thông thường ("dthu" → "doanh thu")
- Lowercase nhưng giữ dấu tiếng Việt
- Không xoá dấu (vì cần hiểu ngữ nghĩa đúng)
"""
import re
import unicodedata


# Bảng viết tắt hay gặp trong câu hỏi DataMate
ABBREVIATIONS = {
    # Doanh thu / tiền
    r"\bdthu\b": "doanh thu",
    r"\bdt\b": "doanh thu",
    r"\bdt\.": "doanh thu",
    r"\bdoanh thu\b": "doanh thu",

    # Thời gian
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

    # Số lượng / đơn
    r"\bbnhiu\b": "bao nhiêu",
    r"\bbao nhieu\b": "bao nhiêu",
    r"\bnhieu\b": "nhiều",
    r"\bnhiu\b": "nhiều",
    r"\bmay\b": "mấy",
    r"\bbao nhieu\b": "bao nhiêu",

    # Hàng hoá
    r"\bsp\b": "sản phẩm",
    r"\bmh\b": "mặt hàng",
    r"\bhh\b": "hàng hoá",
    r"\bsl\b": "số lượng",

    # Khách hàng
    r"\bkh\b": "khách hàng",
    r"\bkhach\b": "khách",

    # Nhân viên
    r"\bnv\b": "nhân viên",

    # Đơn hàng
    r"\bdh\b": "đơn hàng",
    r"\bdon hang\b": "đơn hàng",

    # Trạng thái
    r"\bhuy\b": "huỷ",
    r"\btra hang\b": "trả hàng",

    # Phổ biến
    r"\btt\b": "thanh toán",
    r"\bck\b": "chuyển khoản",
    r"\btm\b": "tiền mặt",
    r"\btt\b": "thanh toán",
    r"\bvc\b": "voucher",
    r"\bgiam gia\b": "giảm giá",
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
