"""The one Vietnamese number / date parser, exposed to DuckDB (ADR 0003, ticket gold-cleaning 03).

Gold reads money, quantities and dates through these functions according to the concept a column
is bound to, never through ``TRY_CAST`` on text: ``TRY_CAST('1.500' AS DOUBLE)`` is 1.5 and
``TRY_CAST('3,035tr' AS DOUBLE)`` is NULL, while the shop meant 1500 and 3 035 000.

- ``vn_number(text, decimal_mark)``: ``VNNormalizer.parse_vn_number``; ``decimal_mark`` is the
  column-level decision for "27,333"-shaped values (see ``decimal_mark_sql``), ``''`` when unknown.
- ``vn_date(text, year)``: ``VNNormalizer.parse_vn_date`` (Excel serials, "1 thg 6 2025", d/m/Y...);
  ``year`` is the year of the sheet (silver ``_sheet_year``), used only for dates written without one.

Values that are already numeric in DuckDB skip the Python call.
"""

from __future__ import annotations

import datetime as dt

import duckdb
from duckdb.func import FunctionNullHandling
from duckdb.sqltypes import DATE, DOUBLE, VARCHAR

from datamate.ingestion.vn_normalizer import VNNormalizer

DECIMAL_MARKS = ("", ",", ".")

# A single separator followed by 1-2 or 4+ digits can only be a decimal mark ("1,5", "2.25", "0,0015").
_DECIMAL_SHAPE = r"^\s*[-(]?\s*\d+{sep}(\d{{1,2}}|\d{{4,}})\s*\)?\s*$"


def _vn_number(text: str | None, decimal_mark: str | None) -> float | None:
    if text is None:
        return None
    try:
        return VNNormalizer.parse_vn_number(text, decimal_mark=decimal_mark or None)
    except (ValueError, OverflowError):
        return None


def _vn_date(text: str | None, year: str | None) -> dt.date | None:
    if text is None:
        return None
    try:
        iso = VNNormalizer.parse_vn_date(text, context_year=int(year) if year and year.isdigit() else None)
        return dt.date.fromisoformat(iso) if iso else None
    except (ValueError, OverflowError):
        return None


def register_vn_functions(con: duckdb.DuckDBPyConnection) -> None:
    """Register ``vn_number`` and ``vn_date`` on ``con`` (no-op when already there)."""
    present = {r[0] for r in con.execute(
        "SELECT function_name FROM duckdb_functions() WHERE function_name IN ('vn_number', 'vn_date')").fetchall()}
    if "vn_number" not in present:
        _ = con.create_function("vn_number", _vn_number, [VARCHAR, VARCHAR], DOUBLE,
                                null_handling=FunctionNullHandling.SPECIAL, side_effects=False)
    if "vn_date" not in present:
        _ = con.create_function("vn_date", _vn_date, [VARCHAR, VARCHAR], DATE,
                                null_handling=FunctionNullHandling.SPECIAL, side_effects=False)


def fold_sql(expr: str) -> str:
    """SQL twin of ``datamate.core.text.fold``."""
    return (f"TRIM(REGEXP_REPLACE(LOWER(STRIP_ACCENTS(REPLACE(REPLACE(NFC_NORMALIZE(CAST({expr} AS VARCHAR)), "
            f"'đ', 'd'), 'Đ', 'd'))), '[^a-z0-9]+', ' ', 'g'))")


def number_sql(expr: str, decimal_mark: str = "") -> str:
    """SQL number of a silver cell: native numbers as they are, text through ``vn_number``."""
    if decimal_mark not in DECIMAL_MARKS:
        raise ValueError(f"decimal mark must be one of {DECIMAL_MARKS}, got {decimal_mark!r}")
    return (f"(CASE WHEN typeof({expr}) = 'VARCHAR' THEN vn_number(CAST({expr} AS VARCHAR), '{decimal_mark}') "
            f"ELSE TRY_CAST({expr} AS DOUBLE) END)")


def date_sql(expr: str, year: str = "NULL") -> str:
    """SQL date of a silver cell: ISO dates and common d/m/Y layouts, else ``vn_date``.

    ``year`` is a SQL expression for the sheet year, applied to "d/m" dates that carry none.
    """
    text = f"CAST({expr} AS VARCHAR)"
    return (f"COALESCE(TRY_CAST({expr} AS DATE), TRY_CAST(TRY_STRPTIME({text}, "
            "['%d/%m/%Y', '%d/%m/%Y %H:%M:%S', '%d/%m/%Y %H:%M', '%d-%m-%Y', '%Y/%m/%d']) AS DATE), "
            f"vn_date({text}, CAST({year} AS VARCHAR)))")


def decimal_mark_sql(expr: str) -> tuple[str, str]:
    """Two SQL counts over a column: values whose shape proves ``,`` / ``.`` is the decimal mark."""
    text = f"CAST({expr} AS VARCHAR)"
    comma, dot = (
        f"COUNT(*) FILTER (WHERE typeof({expr}) = 'VARCHAR' AND REGEXP_MATCHES({text}, "
        f"'{_DECIMAL_SHAPE.format(sep=sep)}'))"
        for sep in (",", r"\.")
    )
    return comma, dot


def decide_decimal_mark(comma_decimals: int, dot_decimals: int) -> str:
    """Column decision: a mark is the decimal one only when the column shows it and not the other."""
    if comma_decimals and not dot_decimals:
        return ","
    if dot_decimals and not comma_decimals:
        return "."
    return ""
