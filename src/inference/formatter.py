"""
formatter.py
============
Format kết quả từ code execution thành đúng format submission.jsonl.

Rulebook §9: Mỗi dòng submission.jsonl: {"id": "...", "type": "...", "answer": ...}
  - number  : JSON number nguyên VND
  - percent : JSON number, 2 chữ số thập phân
  - date    : "YYYY-MM-DD" hoặc "YYYY-MM"
  - boolean : true / false (không phải string)
  - string  : tên nguyên văn
  - list    : mảng JSON có thứ tự
  - table   : {"columns": [...], "rows": [[...]]}
  - unanswerable: {"type": "unanswerable", "reason": "..."}
  - abstain : {"type": "abstain"}  → 0 điểm (không nộp answer)
"""
from __future__ import annotations

import datetime
import json
import math
import numbers
import re
import unicodedata
from collections import Counter
from typing import Any, Optional, Union


def normalize_eval_string(text: Any) -> str:
    """Normalize string according to official Evaluation.md rules:
    1. Unicode NFC
    2. Lowercase
    3. Replace every non-(letter, digit, whitespace) character with a space (preserving diacritics)
    4. Strip leading/trailing whitespace and collapse runs of whitespace to one space.
    """
    if text is None:
        return ""
    s = unicodedata.normalize("NFC", str(text)).lower()
    cleaned = []
    for ch in s:
        cat = unicodedata.category(ch)
        if ch.isalnum() or ch.isspace() or cat.startswith(("L", "N", "M")):
            cleaned.append(ch)
        else:
            cleaned.append(" ")
    return re.sub(r"\s+", " ", "".join(cleaned)).strip()


class AnswerFormatter:
    """
    Nhận kết quả thô từ code executor và format đúng submission spec.
    """

    def format(self, raw_result: Optional[dict], question_id: str) -> dict:
        """
        raw_result: dict có keys "type" và "answer" (hoặc None nếu executor lỗi)
        Trả về dict submission hoàn chỉnh.
        """
        if raw_result is None:
            return self._abstain(question_id)

        ans_type = raw_result.get("type", "").lower().strip()

        # Trường hợp đặc biệt
        if ans_type == "abstain":
            return self._abstain(question_id)

        if ans_type == "unanswerable":
            reason = raw_result.get("reason", "")
            if not isinstance(reason, str):
                reason = str(reason) if reason else ""
            return {
                "id": question_id,
                "type": "unanswerable",
                "reason": reason,
            }

        answer = raw_result.get("answer")

        try:
            formatted_answer = self._format_by_type(ans_type, answer)
        except Exception as e:
            # Nếu format lỗi → abstain an toàn
            return self._abstain(question_id, f"Format error: {e}")

        return {
            "id": question_id,
            "type": ans_type,
            "answer": formatted_answer,
        }

    # ---------------------------------------------------------------- #
    def _format_by_type(self, ans_type: str, answer: Any) -> Any:
        if ans_type == "number":
            return self._fmt_number(answer)
        elif ans_type == "percent":
            return self._fmt_percent(answer)
        elif ans_type == "date":
            return self._fmt_date(answer)
        elif ans_type == "boolean":
            return self._fmt_boolean(answer)
        elif ans_type == "string":
            return self._fmt_string(answer)
        elif ans_type == "list":
            return self._fmt_list(answer)
        elif ans_type == "table":
            return self._fmt_table(answer)
        else:
            raise ValueError(f"Unknown type: {ans_type!r}")

    # ---------------------------------------------------------------- #
    # Type-specific formatters
    # ---------------------------------------------------------------- #

    @staticmethod
    def _fmt_number(v: Any) -> Union[int, float]:
        """Numeric answer: exact int for integers/VND, or rounded to 2 decimal places."""
        if v is None or isinstance(v, bool) or type(v).__name__ == "bool_":
            raise ValueError(f"Số không hợp lệ: {v!r}")

        if isinstance(v, numbers.Real):
            f = float(v)
        else:
            s = str(v).strip()
            s = re.sub(r"(?i)\s*(?:vnđ|vnd|đ|\$)\s*$", "", s).strip()
            if not s:
                raise ValueError("Chuỗi số rỗng")
            # Vietnamese thousand separators with dots: e.g. 1.500.000 or -500.000
            if re.match(r"^[+-]?\d{1,3}(?:\.\d{3})+$", s):
                s = s.replace(".", "")
            # Comma thousand separators: e.g. 48,250,000
            elif re.match(r"^[+-]?\d{1,3}(?:,\d{3})+$", s):
                s = s.replace(",", "")
            elif "." in s and "," in s:
                if s.rfind(",") > s.rfind("."):
                    s = s.replace(".", "").replace(",", ".")
                else:
                    s = s.replace(",", "")
            elif "," in s:
                s = s.replace(",", ".")
            f = float(s)

        if math.isnan(f) or math.isinf(f):
            raise ValueError(f"Giá trị không hợp lệ: {v}")
        rounded = round(f, 2)
        if abs(rounded - round(rounded)) < 1e-9:
            return int(round(rounded))
        return rounded

    @staticmethod
    def _fmt_percent(v: Any) -> float:
        """Phần trăm: JSON number, 2 chữ số thập phân (giữ đúng dấu và thang 0..100)."""
        if v is None or isinstance(v, bool):
            raise ValueError(f"Giá trị percent không hợp lệ: {v!r}")
        if isinstance(v, str):
            s = v.strip().rstrip("%").strip().replace(",", ".")
            f = float(s)
        else:
            f = float(v)
        if math.isnan(f) or math.isinf(f):
            raise ValueError(f"Giá trị percent không hợp lệ: {v}")
        rounded = round(f, 2)
        return 0.0 if rounded == 0 else rounded

    @staticmethod
    def _fmt_date(v: Any) -> str:
        """Date: strictly normalized to 'YYYY-MM-DD' or 'YYYY-MM'."""
        if v is None or isinstance(v, bool):
            raise ValueError(f"Ngày không hợp lệ: {v!r}")
        if isinstance(v, (datetime.datetime, datetime.date)):
            return v.strftime("%Y-%m-%d")

        s = str(v).strip()
        if not s or s.lower() in ("nat", "nan", "none", "null"):
            raise ValueError(f"Ngày rỗng/NaT: {v!r}")
        # Strip time suffix e.g. '2026-08-15 00:00:00' or '2026-08-15T00:00:00Z'
        s = re.sub(r"[\sT]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?([Zz]|[+-]\d{2}:?\d{2})?$", "", s).strip()
        s = s.replace("/", "-").replace(".", "-")

        parts = [p.strip() for p in s.split("-") if p.strip()]
        if len(parts) == 3:
            if len(parts[0]) == 4 and parts[0].isdigit():
                y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
            elif len(parts[2]) == 4 and parts[2].isdigit():
                d, m, y = int(parts[0]), int(parts[1]), int(parts[2])
            else:
                raise ValueError(f"Không nhận dạng được ngày: {v!r}")
            datetime.date(y, m, d)
            return f"{y:04d}-{m:02d}-{d:02d}"
        if len(parts) == 2:
            if len(parts[0]) == 4 and parts[0].isdigit():
                y, m = int(parts[0]), int(parts[1])
            elif len(parts[1]) == 4 and parts[1].isdigit():
                m, y = int(parts[0]), int(parts[1])
            else:
                raise ValueError(f"Không nhận dạng được tháng: {v!r}")
            if not (1 <= m <= 12):
                raise ValueError(f"Tháng không hợp lệ: {v!r}")
            return f"{y:04d}-{m:02d}"

        if not re.match(r"^\d{4}-\d{2}(-\d{2})?$", s):
            raise ValueError(f"Sai format date: {v!r}")
        return s

    @staticmethod
    def _fmt_boolean(v: Any) -> bool:
        """Boolean: Python bool."""
        if isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            return bool(v)
        s = str(v).lower().strip()
        if s in ("true", "yes", "có", "1"):
            return True
        if s in ("false", "no", "không", "0"):
            return False
        raise ValueError(f"Không phân tích được boolean: {v!r}")

    @staticmethod
    def _fmt_string(v: Any) -> str:
        """String: giữ nguyên tên từ dữ liệu."""
        if v is None:
            raise ValueError("answer là None")
        return str(v).strip()

    @staticmethod
    def _to_json_scalar(val: Any) -> Any:
        """Convert numpy/pandas scalars cleanly into native JSON primitives."""
        if val is None:
            return None
        if isinstance(val, bool) or type(val).__name__ == "bool_":
            return bool(val)
        if isinstance(val, (datetime.datetime, datetime.date)):
            return val.strftime("%Y-%m-%d")
        if isinstance(val, numbers.Integral):
            return int(val)
        if isinstance(val, numbers.Real):
            f = float(val)
            if math.isnan(f) or math.isinf(f):
                return ""
            rounded = round(f, 2)
            if abs(rounded - round(rounded)) < 1e-9:
                return int(round(rounded))
            return rounded
        s = str(val).strip()
        return "" if s.lower() in ("nan", "nat", "<na>", "none") else s

    def _fmt_list(self, v: Any) -> list:
        """List: mảng JSON có thứ tự."""
        if not isinstance(v, (list, tuple)):
            raise ValueError(f"Không phải list: {type(v)}")
        return [self._to_json_scalar(item) for item in v]

    def _fmt_table(self, v: Any) -> dict:
        """Table: {"columns": [...], "rows": [[...]]}."""
        if not isinstance(v, dict):
            raise ValueError(f"Table phải là dict, nhận được: {type(v)}")
        columns = v.get("columns", [])
        rows = v.get("rows", [])

        formatted_rows = []
        for row in rows:
            fmt_row = []
            for cell in row:
                scalar = self._to_json_scalar(cell)
                fmt_row.append("" if scalar is None else scalar)
            formatted_rows.append(fmt_row)

        return {"columns": [str(c) for c in columns], "rows": formatted_rows}

    # ---------------------------------------------------------------- #
    @staticmethod
    def _abstain(question_id: str, reason: str = "") -> dict:
        result = {"id": question_id, "type": "abstain"}
        return result


# ------------------------------------------------------------------ #
#  Answer Comparator (dùng cho evaluation trên train set)              #
# ------------------------------------------------------------------ #

def compare_answers(pred: dict, true: dict) -> bool:
    """
    So sánh đáp án dự đoán với ground truth.
    Dùng cho validation synthetic traces và evaluation.

    Các luật so sánh từ rulebook §9.
    """
    if pred.get("type") != true.get("type"):
        # Unanswerable khác biệt đặc biệt
        if true.get("type") == "unanswerable":
            return pred.get("type") == "unanswerable"
        return False

    p_ans = pred.get("answer")
    t_ans = true.get("answer")
    t_type = true.get("type")

    if t_type == "unanswerable":
        return True  # Nếu đúng type thì đúng

    if t_type == "number":
        try:
            pf, tf = float(p_ans), float(t_ans)
            if math.isnan(pf) or math.isnan(tf):
                return False
            return abs(round(pf, 2) - round(tf, 2)) < 0.005
        except (TypeError, ValueError):
            return False

    elif t_type == "percent":
        try:
            pf = float(p_ans)
            tf = float(t_ans)
            return abs(round(pf, 2) - round(tf, 2)) < 0.005
        except (TypeError, ValueError):
            return False

    elif t_type == "boolean":
        if isinstance(p_ans, bool) and isinstance(t_ans, bool):
            return p_ans == t_ans
        return False

    elif t_type == "date":
        return str(p_ans).strip() == str(t_ans).strip()

    elif t_type == "string":
        p_norm = normalize_eval_string(p_ans)
        if p_norm == normalize_eval_string(t_ans):
            return True
        aliases = true.get("alias") or []
        return any(p_norm == normalize_eval_string(a) for a in aliases if isinstance(a, str))

    elif t_type == "list":
        if not isinstance(p_ans, list) or not isinstance(t_ans, list):
            return False
        if len(p_ans) != len(t_ans):
            return False
        aliases = true.get("alias") or []
        for idx, (p, t) in enumerate(zip(p_ans, t_ans)):
            if _items_equal(p, t):
                continue
            item_aliases = aliases[idx] if isinstance(aliases, list) and idx < len(aliases) and isinstance(aliases[idx], list) else []
            if not any(_items_equal(p, a) for a in item_aliases):
                return False
        return True

    elif t_type == "table":
        if not isinstance(p_ans, dict) or not isinstance(t_ans, dict):
            return False
        p_cols = [normalize_eval_string(c) for c in p_ans.get("columns", [])]
        t_cols = [normalize_eval_string(c) for c in t_ans.get("columns", [])]
        p_raw_rows = p_ans.get("rows", [])
        t_raw_rows = t_ans.get("rows", [])
        if len(p_raw_rows) != len(t_raw_rows):
            return False
        if p_cols and t_cols and len(p_cols) != len(t_cols):
            return False

        # Reorder predicted columns to match truth column names if same column set
        col_order = list(range(len(t_cols)))
        if p_cols and t_cols and p_cols != t_cols and Counter(p_cols) == Counter(t_cols):
            used = set()
            reordered = []
            for tc in t_cols:
                for idx, pc in enumerate(p_cols):
                    if pc == tc and idx not in used:
                        reordered.append(idx)
                        used.add(idx)
                        break
            if len(reordered) == len(t_cols):
                col_order = reordered

        def _norm_cell(val: Any) -> Any:
            if isinstance(val, bool) or type(val).__name__ == "bool_":
                return ("b", bool(val))
            if isinstance(val, numbers.Real) and not (isinstance(val, float) and math.isnan(val)):
                return ("n", round(float(val), 2))
            s = str(val).strip()
            try:
                num = float(s)
                if not math.isnan(num) and not math.isinf(num):
                    return ("n", round(num, 2))
            except ValueError:
                pass
            return ("s", normalize_eval_string(s))

        p_norm_rows = [
            tuple(_norm_cell(row[idx]) for idx in col_order) if len(row) >= len(col_order) else tuple(_norm_cell(c) for c in row)
            for row in p_raw_rows
        ]
        t_norm_rows = [tuple(_norm_cell(c) for c in row) for row in t_raw_rows]

        # Direct multiset match when no row aliases or exact match succeeds
        if Counter(p_norm_rows) == Counter(t_norm_rows):
            return True

        aliases = true.get("alias") or []
        if not aliases or len(aliases) != len(t_norm_rows):
            return False

        # Each row i may match its canonical row OR any alias replacing column 0 (entity key/code)
        accepted_per_row: list[set] = []
        for i, t_row in enumerate(t_norm_rows):
            opts = {t_row}
            row_aliases = aliases[i] if isinstance(aliases[i], list) else []
            if t_row and row_aliases:
                for al in row_aliases:
                    opts.add((_norm_cell(al),) + t_row[1:])
            accepted_per_row.append(opts)

        # Backtracking bipartite match (tables are small result sets)
        used_p = [False] * len(p_norm_rows)

        def _bt(r_idx: int) -> bool:
            if r_idx == len(accepted_per_row):
                return True
            opts = accepted_per_row[r_idx]
            for p_idx, p_row in enumerate(p_norm_rows):
                if not used_p[p_idx] and p_row in opts:
                    used_p[p_idx] = True
                    if _bt(r_idx + 1):
                        return True
                    used_p[p_idx] = False
            return False

        return _bt(0)

    return str(p_ans) == str(t_ans)


def _items_equal(a: Any, b: Any) -> bool:
    """So sánh một phần tử trong list."""
    if isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
        return abs(round(float(a), 2) - round(float(b), 2)) < 0.005
    return normalize_eval_string(a) == normalize_eval_string(b)
