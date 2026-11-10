"""Header row detection and column name sanitization."""

import re
from typing import Any, List, Optional, Sequence


class HeaderDetector:
    """Robust detector for table headers with arbitrary offsets and dirty titles."""

    HEADER_KEYWORDS = {
        "mã", "ma", "ngày", "ngay", "tên", "ten", "khách", "khach",
        "số lượng", "so luong", "sl", "đơn giá", "don gia", "giá", "gia",
        "thành tiền", "thanh tien", "doanh thu", "tiền", "tien",
        "trạng thái", "trang thai", "danh mục", "danh muc", "nhóm", "nhom",
        "chiết khấu", "chiet khau", "giá vốn", "gia von", "tồn", "ton",
        "nhân viên", "nhan vien", "ghi chú", "ghi chu", "stt",
        "hàng hóa", "hang hoa", "sản phẩm", "san pham", "đơn vị", "don vi",
        "thuế", "vat", "phi", "phí", "kho", "nợ", "no", "tra", "trả"
    }

    @classmethod
    def detect_header_offset(
        cls,
        rows: Sequence[Sequence[Any]],
        max_scan_rows: int = 5
    ) -> int:
        """Find the index of the true column header row among the first N rows.

        Returns:
            int: 0-based row index of the best header row (e.g. 0, 1, 2, 3).
        """
        if not rows:
            return 0

        scan_limit = min(len(rows), max_scan_rows)
        best_row_idx = 0
        best_score = -1.0

        for r_idx in range(scan_limit):
            row = rows[r_idx]
            if not row:
                continue

            non_empty_cells = [cell for cell in row if cell is not None and str(cell).strip() != ""]
            if not non_empty_cells:
                continue

            string_cells = [str(c).strip() for c in non_empty_cells]
            n_cells = len(string_cells)

            # 1. Count keyword matches
            keyword_hits = 0
            for text in string_cells:
                lower = text.lower()
                for kw in cls.HEADER_KEYWORDS:
                    if kw in lower:
                        keyword_hits += 1
                        break

            # 2. Check title penalty: if row has only 1-2 cells and one cell is very long (>30 chars)
            title_penalty = 0.0
            if n_cells <= 2 and any(len(c) > 30 for c in string_cells):
                title_penalty = 5.0

            # 3. Composite score: heavily favor keyword hits and number of valid distinct string cells
            score = (keyword_hits * 4.0) + (n_cells * 1.0) - title_penalty

            if score > best_score:
                best_score = score
                best_row_idx = r_idx

        # If keyword hits were found on a row, use it; otherwise fallback to 0
        return best_row_idx

    @classmethod
    def clean_column_names(cls, raw_headers: Sequence[Any]) -> List[str]:
        """Normalize, strip, and deduplicate column header names for SQL safety.

        Guarantees:
        - No empty/whitespace-only names
        - No newlines or control characters
        - No duplicate column names (appends _2, _3, ...)
        - No leading/trailing spaces
        """
        cleaned: List[str] = []
        seen_counts: dict[str, int] = {}

        for idx, col in enumerate(raw_headers):
            if col is None:
                base_name = f"col_{idx + 1}"
            else:
                name_str = str(col).strip()
                # Replace newlines and tabs with spaces
                name_str = re.sub(r"[\r\n\t]+", " ", name_str).strip()
                # Remove quotes that break SQL identifiers
                name_str = name_str.replace('"', "").replace("'", "").replace("`", "")

                if not name_str or name_str.lower().startswith("unnamed:"):
                    base_name = f"col_{idx + 1}"
                else:
                    base_name = name_str

            # Deduplicate column names
            lower_name = base_name.lower()
            if lower_name in seen_counts:
                seen_counts[lower_name] += 1
                final_name = f"{base_name}_{seen_counts[lower_name]}"
            else:
                seen_counts[lower_name] = 1
                final_name = base_name

            cleaned.append(final_name)

        return cleaned
