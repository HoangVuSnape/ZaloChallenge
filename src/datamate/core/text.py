"""Text folding shared by README parsing, vocabulary matching and status mapping."""

import re
import unicodedata

_NON_ALNUM = re.compile(r"[^0-9a-z]+")


def fold(text: object) -> str:
    """Fold text for matching: NFC, lower case, no accents, ``đ`` → ``d``, one space between words.

    ``"Thành tiền (sau giảm)"`` → ``"thanh tien sau giam"``; ``"HUỶ"`` and ``"hủy"`` → ``"huy"``.
    """
    if text is None:
        return ""
    s = unicodedata.normalize("NFC", str(text)).replace("đ", "d").replace("Đ", "d")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()
    return _NON_ALNUM.sub(" ", s).strip()
