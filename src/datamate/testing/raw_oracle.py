"""Independent reader of raw files for the invariant gate (ADR 0003, gold-cleaning ticket 05).

Nothing here imports ``ingestion``, ``semantic`` or ``storage``: the oracle reads CSV / XLSX / SQLite
itself, with its own folding and its own number parser, and classifies every raw row of an order-line
table. The gate compares what the oracle expects with what gold produced. Only *data* is shared
with the pipeline: which file / sheet a table is, which raw column carries which concept, and the
``vocabulary.yaml`` conventions. A label the vocabulary misses is still caught by arithmetic (I3).
"""

from __future__ import annotations

import csv
import io
import re
import sqlite3
import statistics
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

HEADER_SCAN_ROWS = 60


# ---------------------------------------------------------------------------------------------
# Text and numbers (deliberately not shared with the pipeline)
# ---------------------------------------------------------------------------------------------

def fold(value: Any) -> str:
    """Lower-case, accent-free, alphanumerics separated by single spaces."""
    text = unicodedata.normalize("NFC", "" if value is None else str(value)).replace("đ", "d").replace("Đ", "d")
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def cell_text(value: Any) -> str:
    """A raw cell as the text a person reads: integral floats without ``.0``, others as written."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


_MULT = (("trieu", 1e6), ("tr", 1e6), ("ty", 1e9), ("ngan", 1e3), ("nghin", 1e3), ("k", 1e3))


def to_number(value: Any) -> float | None:
    """Vietnamese money / quantity text to a number; ``None`` when it is not one."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = unicodedata.normalize("NFD", str(value).replace("đ", "d").replace("Đ", "d"))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn").lower().replace("\xa0", " ")
    text = re.sub(r"[\s ]+", "", text)
    if not text:
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative, text = True, text[1:-1]
    elif text.startswith("-"):
        negative, text = True, text[1:]
    elif text.endswith("-"):
        negative, text = True, text[:-1]
    text = re.sub(r"^(vnd|\$)(?=\d)", "", text)
    text = re.sub(r"(?<=\d)(vnd|dong|d|\$)$", "", text)
    result: float | None = None
    for word, mult in _MULT:
        m = re.fullmatch(rf"(\d+){word}(\d+)", text)              # 1tr2, 25k5
        if m:
            result = float(f"{m.group(1)}.{m.group(2)}") * mult
            break
        m = re.fullmatch(rf"([\d.,]+){word}", text)
        if m:
            body = m.group(1)
            # With a unit word a single mark is the decimal one: 3,035tr = 3.035 million.
            body = body.replace(",", ".") if re.fullmatch(r"\d+[.,]\d+", body) else _plain_number(body)
            result = float(body) * mult if body else None
            break
    else:
        body = _plain_number(text)
        result = float(body) if body is not None else None
    if result is None:
        return None
    return -result if negative else result


def _plain_number(text: str) -> str | None:
    if not re.fullmatch(r"\d[\d.,]*", text or ""):
        return None
    if "." in text and "," in text:
        decimal = "." if text.rfind(".") > text.rfind(",") else ","
        thousands = "," if decimal == "." else "."
        return text.replace(thousands, "").replace(decimal, ".")
    for mark in (".", ","):
        if mark in text:
            parts = text.split(mark)
            if len(parts) > 2 or (len(parts[1]) == 3 and parts[0] != "0"):
                return text.replace(mark, "")
            return text.replace(mark, ".")
    return text


# ---------------------------------------------------------------------------------------------
# Raw tables
# ---------------------------------------------------------------------------------------------

def read_rows(path: Path, sheet: str | None) -> list[list[Any]]:
    """Every row of one raw table, header rows included, as plain Python values."""
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb[sheet] if sheet in wb.sheetnames else wb.worksheets[0]
            return [list(r) for r in ws.iter_rows(values_only=True)]
        finally:
            wb.close()
    if suffix in (".db", ".sqlite", ".sqlite3"):
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            cur = con.execute(f'SELECT * FROM "{(sheet or "").replace(chr(34), chr(34) * 2)}"')
            return [[d[0] for d in cur.description], *[list(r) for r in cur.fetchall()]]
        finally:
            con.close()
    data = path.read_bytes()
    text = data.decode("latin-1")  # never fails: the fallback when no better encoding fits
    for encoding in ("utf-8-sig", "cp1258"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    sample = text[:20000]
    delimiter = max((",", ";", "\t", "|"), key=sample.count)
    return [list(r) for r in csv.reader(io.StringIO(text), delimiter=delimiter)]


def locate_header(rows: Sequence[Sequence[Any]], wanted: Iterable[str]) -> tuple[int, dict[str, int]] | None:
    """First row (within ``HEADER_SCAN_ROWS``) whose folded cells contain every wanted column name."""
    targets = {fold(w): w for w in wanted}
    for i, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        folded = {}
        for j, cell in enumerate(row):
            folded.setdefault(fold(cell), j)
        if all(t in folded for t in targets):
            return i, {targets[t]: folded[t] for t in targets} | {"__all__": -1}
    return None


# ---------------------------------------------------------------------------------------------
# Order-line table classification
# ---------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class LineColumns:
    """Raw column names (as the pipeline's silver tables call them) of an order-line source."""
    items: tuple[str, ...]              # product name / key, entity name
    quantity: str | None
    order_id: str | None
    order_date: str | None
    amount: str | None                  # line amount, when bound to a column


@dataclass
class OracleLines:
    tables_read: int = 0
    tables_unlocated: list[str] = field(default_factory=lambda: [])
    data_rows: int = 0
    repeated_headers: int = 0
    label_totals: int = 0
    arithmetic_totals: int = 0
    itemless: int = 0
    duplicates: int = 0
    expected_lines: int = 0
    order_ids: set[str] = field(default_factory=lambda: set())
    amount_sum: float = 0.0
    amount_unparsed: int = 0
    total_amounts: list[float] = field(default_factory=lambda: [])


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def classify_lines(tables: Sequence[tuple[str, list[list[Any]]]], cols: LineColumns, total_label: re.Pattern[str] | None,
                   repeated_share: float | None) -> OracleLines:
    """Walk every raw row of the line source and count what gold should keep."""
    out = OracleLines()
    wanted = [c for c in (*cols.items, cols.quantity, cols.order_id, cols.order_date, cols.amount) if c]
    seen: set[tuple[Any, ...]] = set()
    for name, rows in tables:
        found = locate_header(rows, wanted)
        if found is None:
            out.tables_unlocated.append(name)
            continue
        out.tables_read += 1
        h, idx = found
        header = [fold(c) for c in rows[h]]
        width = len(header)

        def get(row: Sequence[Any], col: str | None) -> Any:
            if col is None:
                return None
            j = idx[col]
            return row[j] if j < len(row) else None

        head_id: str | None = None
        group_amount = 0.0
        group_lines = 0
        for row in rows[h + 1:]:
            cells = list(row) + [None] * (width - len(row))
            filled = [c for c in cells[:width] if not _is_empty(c)]
            if not filled:
                continue
            out.data_rows += 1
            same = sum(1 for j, c in enumerate(cells[:width]) if not _is_empty(c) and header[j] and fold(c) == header[j])
            if repeated_share is not None and same >= 2 and same >= repeated_share * len(filled):
                out.repeated_headers += 1
                continue
            qty = get(cells, cols.quantity)
            has_qty = not _is_empty(qty)
            amount = to_number(get(cells, cols.amount)) if cols.amount else None
            labels = [get(cells, c) for c in (cols.order_id, *cols.items) if c]
            if total_label is not None and not has_qty and any(total_label.search(fold(v)) for v in labels if not _is_empty(v)):
                out.label_totals += 1
                group_amount, group_lines = 0.0, 0
                continue
            if (not has_qty and amount is not None and group_lines >= 2
                    and abs(amount - group_amount) <= max(1.0, 1e-9 * abs(group_amount))):
                out.arithmetic_totals += 1
                out.total_amounts.append(amount)
                group_amount, group_lines = 0.0, 0
                continue
            has_item = any(not _is_empty(get(cells, c)) for c in cols.items) or has_qty
            oid = cell_text(get(cells, cols.order_id)) if cols.order_id else ""
            day = cell_text(get(cells, cols.order_date)) if cols.order_date else ""
            if cols.order_id:
                if has_item and not oid and not day:
                    oid = head_id or ""
                else:
                    head_id = oid or None
            if not has_item:
                out.itemless += 1
                continue
            if cols.order_id and oid:
                key = (oid, tuple(sorted((header[j], cell_text(c)) for j, c in enumerate(cells[:width])
                                         if header[j] and header[j] != fold(cols.order_id))))
                if key in seen:
                    out.duplicates += 1
                    continue
                seen.add(key)
                out.order_ids.add(oid)
            out.expected_lines += 1
            if cols.amount:
                if amount is None:
                    if not _is_empty(get(cells, cols.amount)):
                        out.amount_unparsed += 1
                else:
                    out.amount_sum += amount
                    group_amount += amount
                    group_lines += 1
    return out


def magnitude_outliers(amounts: Sequence[float], factor: float = 1000.0) -> int:
    """I5: amounts larger than ``factor`` times the median of the positive amounts."""
    positive = [a for a in amounts if a and a > 0]
    if len(positive) < 10:
        return 0
    median = statistics.median(positive)
    return sum(1 for a in amounts if a is not None and abs(a) > factor * median)


# ---------------------------------------------------------------------------------------------
# Order-header and returns table classification (gold-cleaning ticket 10)
# ---------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class OrderColumns:
    """Raw column names of an order-level source: an invoice list, an order header, a returns list."""
    order_id: str | None
    labels: tuple[str, ...] = ()        # other cells a total label can sit in (item names...)
    order_date: str | None = None
    amount: str | None = None           # the order's money (total payable / goods amount)


@dataclass
class OracleOrders:
    tables_read: int = 0
    tables_unlocated: list[str] = field(default_factory=lambda: [])
    data_rows: int = 0
    repeated_headers: int = 0
    label_totals: int = 0
    arithmetic_totals: int = 0
    no_id: int = 0                      # rows without an order code (kept only by row_as_order)
    orders: int = 0                     # expected orders: distinct codes, or dated rows when no code column
    order_ids: set[str] = field(default_factory=lambda: set())


def classify_orders(tables: Sequence[tuple[str, list[list[Any]]]], cols: OrderColumns,
                    total_label: re.Pattern[str] | None, repeated_share: float | None) -> OracleOrders:
    """Walk every raw row of an order-level source and count the orders gold should have.

    Dropped: repeated header rows, rows with a total label in the code or a label cell, and rows
    without a code whose amount equals the sum of the >= 2 orders above them since the last total
    and no date (a daily total line without a label). With no code column every remaining dated row is
    an order.
    """
    out = OracleOrders()
    wanted = [c for c in (cols.order_id, *cols.labels, cols.order_date, cols.amount) if c]
    for name, rows in tables:
        found = locate_header(rows, wanted)
        if found is None:
            out.tables_unlocated.append(name)
            continue
        out.tables_read += 1
        h, idx = found
        header = [fold(c) for c in rows[h]]
        width = len(header)

        def get(row: Sequence[Any], col: str | None) -> Any:
            if col is None:
                return None
            j = idx[col]
            return row[j] if j < len(row) else None

        group_amount, group_rows = 0.0, 0
        for row in rows[h + 1:]:
            cells = list(row) + [None] * (width - len(row))
            filled = [c for c in cells[:width] if not _is_empty(c)]
            if not filled:
                continue
            out.data_rows += 1
            same = sum(1 for j, c in enumerate(cells[:width]) if not _is_empty(c) and header[j] and fold(c) == header[j])
            if repeated_share is not None and same >= 2 and same >= repeated_share * len(filled):
                out.repeated_headers += 1
                continue
            labels = [get(cells, c) for c in (cols.order_id, *cols.labels) if c]
            if total_label is not None and any(total_label.search(fold(v)) for v in labels if not _is_empty(v)):
                out.label_totals += 1
                group_amount, group_rows = 0.0, 0
                continue
            oid = cell_text(get(cells, cols.order_id)) if cols.order_id else ""
            amount = to_number(get(cells, cols.amount)) if cols.amount else None
            # A dated row is an order even when its amount happens to equal the rows above it.
            undated = cols.order_date is None or _is_empty(get(cells, cols.order_date))
            if (not oid and undated and amount is not None and group_rows >= 2
                    and abs(amount - group_amount) <= max(1.0, 1e-9 * abs(group_amount))):
                out.arithmetic_totals += 1
                group_amount, group_rows = 0.0, 0
                continue
            if cols.order_id is None:
                if cols.order_date is None or not _is_empty(get(cells, cols.order_date)):
                    out.orders += 1
            elif oid:
                out.order_ids.add(oid)
            else:
                out.no_id += 1
                continue
            if amount is not None:
                group_amount += amount
                group_rows += 1
    if cols.order_id is not None:
        out.orders = len(out.order_ids)
    return out
