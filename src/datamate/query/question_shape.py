"""Answer type the wording of a question asks for, by regex (a calibrator signal, answer-path ticket 13).

Not a fast path (ADR 0004): every question still goes through the model -> metric query. This only
says, from the folded question text, which answer type the question asks for ("có tăng liên tục
không" -> boolean, "ngày nào" -> date, "top 3" -> list...). The calibrator reads whether that guess
agrees with the type of the executed answer. ``None`` when no pattern fires: no opinion.

Patterns are hand-written from the README answer formats and the rulebook's question phrasings; they
hold for every shop (no business names) and include common teencode spellings (bn, bnhiu, ko, hok).
"""

from __future__ import annotations

import re

from datamate.core.text import fold

_HOW_MUCH = r"(bao nhieu|bao nhiu|bnhiu|bn|nhiu|nhieu|may|dem|tinh)"
_ENTITY = r"(khach hang|khach|mat hang|hang|san pham|sp|mon|nhan vien|nv|nha cung cap|ncc|nhom hang|nhom|thuoc|kenh|ca)"

# Checked in order; the first match wins.
_SHAPES: tuple[tuple[str, re.Pattern[str]], ...] = (
    # "... kèm số tiền còn nợ", "mỗi người còn nợ bao nhiêu", "cho bảng ...": one row per entity
    ("table", re.compile(r"\b(cho bang|kem so|moi nguoi|cua tung (nguoi|khach)|tung (khach|mat hang)\b.*\b"
                         + _HOW_MUCH + r")\b")),
    # "có tăng liên tục không", "có phải ... không", "... ko vậy": yes / no (exclude 'kg' to avoid kilogram clash)
    ("boolean", re.compile(r"\b(co|phai)\b(?!.*\b" + _HOW_MUCH + r"\b).*\b(khong|ko|hok|hong|hem)\b")),
    # "top 3", "3 khách nào", "liệt kê", "lần lượt", "mỗi tháng / mỗi loại bao nhiêu", "mấy hộp chẵn mấy
    # cái lẻ": an ordered list ("tính mọi loại" is one total). The count is one or two digits that are not
    # a day or month ("tháng 3 2026 hàng", "09 08 2025", or date slashes "1/26").
    ("list", re.compile(r"\b(top \d+|liet ke|lan luot|nhung( \w+){1,2} nao|(?<!tinh )moi (thang|loai|ngay|tuan)"
                        + r"|chan\b.*\ble)\b|(?<!/)(?<!/\d)(?<!thang )(?<!ngay )(?<![^\d]\d )(?<![^\d]\d\d )\b\d{1,2} "
                        + _ENTITY + r"\b")),
    # "ngày nào", "tháng nào": a date / month
    ("date", re.compile(r"\b(ngay|thang|tuan) nao\b")),
    # "bao nhiêu phần trăm", "tỉ lệ", "tỉ trọng", "chiếm / đóng góp bao nhiêu", "tăng trưởng", "tăng giảm mấy", "so
    # cùng kỳ", "bằng bao nhiêu tổng", N ngày quanh ngày đổi giá (rulebook §2 / §6): a percentage
    ("percent", re.compile(r"\b(phan tram|ti le|ty le|ti trong|ty trong|chiem|dong gop|tang truong|tang giam|so cung ky|phan cua"
                           + r"|(tang|doi|len) gia|thay doi " + _HOW_MUCH + r"|bang " + _HOW_MUCH + r" tong)\b")),
    # "khách nào", "mặt hàng nào", "là ai", "ai mua": one name
    ("string", re.compile(r"\b(" + _ENTITY + r" nao|la ai|ai la|ai (mua|ban|lam|no|co)|ai la (nguoi|khach|nv)|la gi)\b")),
    ("number", re.compile(r"\b(" + _HOW_MUCH + r"|tong|tong cong|doanh thu|dthu|tien ban|tien|gia tri)\b")),
)


def expected_answer_type(question: str) -> str | None:
    """README answer type the question's wording asks for, or ``None`` when no pattern applies."""
    if "%" in question:
        return "percent"
    text = fold(question.replace("%", " phan tram "))
    for answer_type, pattern in _SHAPES:
        if pattern.search(text):
            return answer_type
    return None


def type_agrees(question: str, answer_type: str) -> float | None:
    """1.0 / 0.0 whether ``answer_type`` is what the wording asks for; ``None`` if no opinion.

    ``unanswerable`` and ``abstain`` carry no shape, so they get no opinion either.
    """
    if answer_type in ("unanswerable", "abstain"):
        return None
    guess = expected_answer_type(question)
    return None if guess is None else float(guess == answer_type)
