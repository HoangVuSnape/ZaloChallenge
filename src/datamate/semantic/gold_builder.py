"""Build the gold sales tables (``gold_order``, ``gold_order_line``) from a ``GoldBinding``.

Every table has exactly the columns of ``gold.yaml``, in order and with its types; a column the
binding cannot fill is a typed NULL. Each filled column comes from the source ``GoldSpec.availability``
picked: a bound silver column (cast to the gold type by its concept: identifiers verbatim, numbers and
dates through the one VN parser in ``vn_sql``) or a derivation implemented here.

Rulebook §8 is applied while reading the line source: identical lines of one order count once, and
an order's status is the strongest state found on any of its rows or evidence (huỷ > trả hàng >
đang giao > hoàn thành). Business rules (§1-§7) are left to the metrics layer.
"""

from __future__ import annotations

from typing import Callable

import duckdb

from datamate.semantic.binding import GoldBinding, SilverSource, q
from datamate.semantic.gold import ColumnSource, GoldAvailability, GoldColumn, GoldSpec, GoldType
from datamate.semantic.metadata import Vocabulary
from datamate.semantic.vn_sql import date_sql, number_sql, register_vn_functions

BUILT_TABLES = ("gold_order_line", "gold_order")
_DATETIME_FORMATS = "['%d/%m/%Y %H:%M:%S', '%d/%m/%Y %H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%d/%m/%Y']"


def fold_sql(expr: str) -> str:
    """SQL twin of ``datamate.core.text.fold``."""
    return (f"TRIM(REGEXP_REPLACE(LOWER(STRIP_ACCENTS(REPLACE(REPLACE(NFC_NORMALIZE(CAST({expr} AS VARCHAR)), "
            f"'đ', 'd'), 'Đ', 'd'))), '[^a-z0-9]+', ' ', 'g'))")


def cast_sql(expr: str, gtype: GoldType, decimal_mark: str = "") -> str:
    """A silver cell as the gold type: identifiers verbatim, numbers and dates via the VN parser."""
    if gtype is GoldType.VARCHAR:
        return f"NULLIF(TRIM(CAST({expr} AS VARCHAR)), '')"
    if gtype is GoldType.BIGINT:
        return f"CAST(ROUND({number_sql(expr, decimal_mark)}) AS BIGINT)"
    if gtype is GoldType.DOUBLE:
        return number_sql(expr, decimal_mark)
    if gtype is GoldType.DATE:
        return date_sql(expr)
    if gtype is GoldType.TIMESTAMP:
        return (f"COALESCE(TRY_CAST({expr} AS TIMESTAMP), "
                f"TRY_STRPTIME(CAST({expr} AS VARCHAR), {_DATETIME_FORMATS}), "
                f"CAST(vn_date(CAST({expr} AS VARCHAR)) AS TIMESTAMP))")
    folded = fold_sql(expr)
    return (f"CASE WHEN {folded} IN ('true', '1', 'x', 'co', 'yes', 'dung') THEN TRUE "
            f"WHEN {folded} IN ('false', '0', 'khong', 'no', 'sai') THEN FALSE END")


def _null(gtype: GoldType) -> str:
    return f"CAST(NULL AS {gtype.value})"


def status_sql(vocab: Vocabulary, expr: str) -> str:
    """Canonical order state of a raw cell, from ``vocabulary.yaml`` order_status (first match wins)."""
    folded = fold_sql(expr)
    whens = " ".join(f"WHEN REGEXP_MATCHES({folded}, '{s.pattern.pattern}') THEN '{s.state}'"
                     for s in vocab.order_status)
    return f"CASE {whens} ELSE '{vocab.default_order_status}' END"


def _rank_cases(vocab: Vocabulary) -> tuple[str, str]:
    n = len(vocab.order_status)
    rank = " ".join(f"WHEN '{s.state}' THEN {n - i}" for i, s in enumerate(vocab.order_status))
    unrank = " ".join(f"WHEN {n - i} THEN '{s.state}'" for i, s in enumerate(vocab.order_status))
    return rank, unrank


def _key(expr: str) -> str:
    return f"NULLIF(TRIM(CAST({expr} AS VARCHAR)), '')"


def _total_row(vocab: Vocabulary) -> str | None:
    pattern = vocab.conventions.get("total_row")
    return pattern.pattern if pattern is not None else None


def lines_sql(line: SilverSource, total_row: str | None = None) -> str:
    """The line source with §8 dedup and a stable order key ``_oid`` (one-line order when no id).

    Total / subtotal rows are dropped first: a row with neither goods nor quantity, or a row with no
    quantity whose item column holds a total label (``total_row`` convention, e.g. "Cộng"). Their
    order id may be a forward-filled leftover, so they would otherwise inflate one order.
    """
    oid = line.col("order_id")
    src = line.sql()
    names = [c for c in (line.col("product_name"), line.col("entity_name"), line.col("product_key")) if c is not None]
    qty = line.col("quantity")
    item_cols = names + ([qty] if qty is not None else [])
    drops: list[str] = []
    if item_cols:
        drops.append(" AND ".join(f"{_key(q(c))} IS NULL" for c in item_cols))
    if total_row is not None and names:
        label = " OR ".join(f"REGEXP_MATCHES({fold_sql(q(c))}, '{total_row}')" for c in names)
        no_qty = f"{number_sql(q(qty), line.mark('quantity'))} IS NULL" if qty is not None else "TRUE"
        drops.append(f"(COALESCE({label}, FALSE) AND {no_qty})")
    if drops:
        src = f"SELECT * FROM ({src}) WHERE NOT ({' OR '.join(f'({d})' for d in drops)})"
    if oid is not None:
        nokey = f"CASE WHEN {_key(q(oid))} IS NULL THEN _src * 10000000000 + _ord END"
        src = (f"SELECT * EXCLUDE (_nokey) FROM (SELECT * EXCLUDE (_src, _ord), MIN(_src) AS _src, MIN(_ord) AS _ord "
               f"FROM (SELECT *, {nokey} AS _nokey FROM ({src})) GROUP BY ALL)")
        oid_expr = f"COALESCE({_key(q(oid))}, 'line-' || _src || '-' || _ord)"
    else:
        oid_expr = "'line-' || _src || '-' || _ord"
    return f"SELECT *, {oid_expr} AS _oid FROM ({src})"


class _Columns:
    """Expression per gold column for one gold table, following the availability decision."""

    def __init__(self, spec: GoldSpec, table: str, avail: GoldAvailability) -> None:
        self.columns = spec.tables[table].columns
        self.avail = avail

    def source(self, column: GoldColumn) -> ColumnSource | None:
        return self.avail.columns.get(column.ref)

    def select(self, expr_for: Callable[[GoldColumn, ColumnSource], str | None]) -> str:
        parts: list[str] = []
        for column in self.columns.values():
            source = self.source(column)
            expr = expr_for(column, source) if source is not None else None
            parts.append(f"{expr if expr is not None else _null(column.type)} AS {q(column.name)}")
        return ",\n    ".join(parts)


def _order_line_view(binding: GoldBinding, line: SilverSource, spec: GoldSpec, avail: GoldAvailability,
                     vocab: Vocabulary) -> str:
    cols = _Columns(spec, "gold_order_line", avail)

    def concept(name: str) -> str | None:
        c = line.col(name)
        return q(c) if c is not None else None

    def expr(column: GoldColumn, source: ColumnSource) -> str | None:
        if column.name == "order_id":
            return "_oid"
        if source.kind == "from":
            c = concept(source.name)
            return cast_sql(c, column.type, line.mark(source.name)) if c else None
        if source.name == "row_number":
            return "ROW_NUMBER() OVER (PARTITION BY _oid ORDER BY _src, _ord)"
        if source.name == "price_times_quantity":
            qty, price = concept("quantity"), concept("unit_price")
            if qty is None or price is None:
                return None
            disc = concept("line_discount")
            value = f"{number_sql(qty, line.mark('quantity'))} * {number_sql(price, line.mark('unit_price'))}"
            if disc:
                value += f" - COALESCE({number_sql(disc, line.mark('line_discount'))}, 0)"
            return cast_sql(f"({value})", column.type)
        if source.name == "to_base_unit":
            qty = concept("quantity")
            if qty is None:
                return None
            product = concept("product_name") or concept("entity_name")
            unit = concept("unit")
            factor = "1.0"
            if product and unit and binding.unit_factors:
                whens = " ".join(
                    f"WHEN {fold_sql(product)} = '{p}' AND {fold_sql(unit)} = '{u}' THEN {f!r}"
                    for (p, u), f in sorted(binding.unit_factors.items()) if "'" not in p + u)
                factor = f"CASE {whens} ELSE 1.0 END"
            return f"{number_sql(qty, line.mark('quantity'))} * {factor}"
        if source.name == "non_item_line":
            product = concept("product_name") or concept("entity_name")
            pattern = vocab.conventions.get("non_item_line")
            if product is None or pattern is None:
                return "FALSE"
            return f"COALESCE(REGEXP_MATCHES({fold_sql(product)}, '{pattern.pattern}'), FALSE)"
        return None

    return f"SELECT\n    {cols.select(expr)}\nFROM ({lines_sql(line, _total_row(vocab))})"


def _status_events(binding: GoldBinding, line: SilverSource | None, header: SilverSource | None,
                   header_key: str | None, vocab: Vocabulary) -> list[str]:
    """SELECT order key, state for every piece of status evidence the SME has."""
    events: list[str] = []
    evidence = set(binding.status_evidence)
    for src, sql, key in ((line, lines_sql(line, _total_row(vocab)) if line else "", "_oid"),
                          (header, header.sql() if header else "", header_key)):
        if src is None or key is None:
            continue
        for concept, kind in (("order_status", None), ("order_note", "note_text")):
            col = src.col(concept)
            if col is not None and (kind is None or kind in evidence):
                events.append(f"SELECT {key} AS k, {status_sql(vocab, q(col))} AS state FROM ({sql})")
        qty = src.col("quantity")
        if qty is not None and "negative_quantity" in evidence:
            events.append(f"SELECT {key} AS k, 'tra_hang' AS state FROM ({sql}) WHERE {number_sql(q(qty), src.mark('quantity'))} < 0")
        returned = src.col("returned_quantity")
        if returned is not None:
            events.append(f"SELECT {key} AS k, 'tra_hang' AS state FROM ({sql}) "
                          f"WHERE {number_sql(q(returned), src.mark('returned_quantity'))} > 0")
    for name in binding.returns_sources:
        r = binding.sources[name]
        rk = r.col("order_id")
        if rk is not None:
            events.append(f"SELECT {_key(q(rk))} AS k, 'tra_hang' AS state FROM ({r.sql()})")
    return events


def _order_view(binding: GoldBinding, line: SilverSource | None, header: SilverSource | None, spec: GoldSpec,
                avail: GoldAvailability, vocab: Vocabulary, lines_built: bool) -> str:
    cols = _Columns(spec, "gold_order", avail)
    hk = _key(f"h.{q(header.col('order_id') or '')}") if header else None
    ctes: list[str] = []
    if header is not None:
        raw_key = _key(q(header.col("order_id") or ""))
        ctes.append(f"hdr AS (SELECT * FROM ({header.sql()}) WHERE {raw_key} IS NOT NULL "
                    f"QUALIFY ROW_NUMBER() OVER (PARTITION BY {raw_key} ORDER BY _src, _ord) = 1)")
    line_cols = {c.name: c for c in cols.columns.values()}
    if line is not None:
        aggs = ["_oid AS k"]
        for column in line_cols.values():
            for concept in column.sources:
                c = line.col(concept)
                if c is not None and column.name != "order_id":
                    aggs.append(f"ANY_VALUE({q(c)} ORDER BY _src, _ord) FILTER (WHERE {_key(q(c))} IS NOT NULL) "
                                f"AS {q('l__' + concept)}")
        ctes.append(f"ln AS (SELECT {', '.join(aggs)} FROM ({lines_sql(line, _total_row(vocab))}) GROUP BY _oid)")
    id_parts = []
    if header is not None:
        id_parts.append(f"SELECT {_key(q(header.col('order_id') or ''))} AS k FROM hdr")
    if line is not None:
        id_parts.append("SELECT k FROM ln")
    ctes.append(f"ids AS ({' UNION '.join(id_parts)})")

    events = _status_events(binding, line, header, _key(q(header.col("order_id") or "")) if header else None, vocab)
    rank, unrank = _rank_cases(vocab)
    if events:
        ctes.append(f"ev AS ({' UNION ALL '.join(events)})")
        ctes.append(f"st AS (SELECT k, MAX(CASE state {rank} ELSE 0 END) AS r FROM ev WHERE k IS NOT NULL GROUP BY k)")
    if lines_built:
        ctes.append("sums AS (SELECT order_id AS k, SUM(line_amount) AS line_amount FROM gold_order_line GROUP BY 1)")

    def bound(concept: str, gtype: GoldType) -> str | None:
        parts: list[str] = []
        if header is not None and header.col(concept) is not None:
            parts.append(cast_sql(f"h.{q(header.col(concept) or '')}", gtype, header.mark(concept)))
        if line is not None and line.col(concept) is not None:
            parts.append(cast_sql(f"ln.{q('l__' + concept)}", gtype, line.mark(concept)))
        if not parts:
            return None
        return parts[0] if len(parts) == 1 else f"COALESCE({', '.join(parts)})"

    def expr(column: GoldColumn, source: ColumnSource) -> str | None:
        if column.name == "order_id":
            return "ids.k"
        if source.kind == "from":
            value = bound(source.name, column.type)
            if column.type is GoldType.TIMESTAMP and value is not None:
                day = bound("order_date", GoldType.DATE)
                raw = bound(source.name, GoldType.VARCHAR)
                if day is not None and raw is not None:
                    value = f"COALESCE({value}, {day} + TRY_CAST({raw} AS TIME))"
            return value
        if source.name == "order_status":
            if not events:
                return f"'{vocab.default_order_status}'"
            return f"CASE COALESCE(st.r, 0) {unrank} ELSE '{vocab.default_order_status}' END"
        if source.name == "sum_lines" and lines_built:
            return cast_sql("sums.line_amount", column.type)
        return None

    joins = []
    if header is not None:
        joins.append(f"LEFT JOIN hdr h ON {hk} = ids.k")
    if line is not None:
        joins.append("LEFT JOIN ln ON ln.k = ids.k")
    if events:
        joins.append("LEFT JOIN st ON st.k = ids.k")
    if lines_built:
        joins.append("LEFT JOIN sums ON sums.k = ids.k")
    return (f"WITH {', '.join(ctes)}\nSELECT\n    {cols.select(expr)}\nFROM ids {' '.join(joins)}\n"
            "WHERE ids.k IS NOT NULL")


def build_gold(con: duckdb.DuckDBPyConnection, binding: GoldBinding, spec: GoldSpec,
               vocab: Vocabulary) -> GoldAvailability:
    """Create the gold sales tables the binding supports; returns what is available.

    Tables, not views: values go through the Python VN parser once, not on every query.
    """
    register_vn_functions(con)
    avail = spec.availability(binding.bound(spec))
    line = binding.sources[binding.line_source] if binding.line_source else None
    header = binding.sources[binding.header_source] if binding.header_source else None
    lines_built = False
    if line is not None and "gold_order_line" in avail.tables:
        _ = con.execute(f"CREATE OR REPLACE TABLE gold_order_line AS {_order_line_view(binding, line, spec, avail, vocab)}")
        lines_built = True
    if "gold_order" in avail.tables and (line is not None or header is not None):
        sql = _order_view(binding, line if lines_built or line is not None else None, header, spec, avail, vocab,
                          lines_built)
        _ = con.execute(f"CREATE OR REPLACE TABLE gold_order AS {sql}")
    built = {t for t in BUILT_TABLES if t in avail.tables}
    if not lines_built:
        built.discard("gold_order_line")
    # Only the sales tables are built so far: report the others as unavailable.
    return GoldAvailability({k: v for k, v in avail.columns.items() if k.partition(".")[0] in built},
                            frozenset(built))
