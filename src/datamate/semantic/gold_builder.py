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

from datamate.semantic.binding import SHEET_YEAR, GoldBinding, SilverSource, q
from datamate.semantic.gold import ColumnSource, GoldAvailability, GoldColumn, GoldSpec, GoldType
from datamate.semantic.metadata import Vocabulary
from datamate.semantic.vn_sql import date_sql, fold_sql, number_sql, register_vn_functions

BUILT_TABLES = ("gold_order_line", "gold_order", "gold_product", "gold_customer", "gold_payment",
                "gold_purchase_line", "gold_delivery", "gold_stock_balance", "gold_unit_conversion",
                "gold_sale_lot")
_DATETIME_FORMATS = "['%d/%m/%Y %H:%M:%S', '%d/%m/%Y %H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%d/%m/%Y']"


def cast_sql(expr: str, gtype: GoldType, decimal_mark: str = "", year: str = "NULL") -> str:
    """A silver cell as the gold type: identifiers verbatim, numbers and dates via the VN parser.

    ``year`` (SQL expression) is the sheet year given to dates written without one.
    """
    if gtype is GoldType.VARCHAR:
        return f"NULLIF(TRIM(CAST({expr} AS VARCHAR)), '')"
    if gtype is GoldType.BIGINT:
        return f"CAST(ROUND({number_sql(expr, decimal_mark)}) AS BIGINT)"
    if gtype is GoldType.DOUBLE:
        return number_sql(expr, decimal_mark)
    if gtype is GoldType.DATE:
        return date_sql(expr, year)
    if gtype is GoldType.TIMESTAMP:
        return (f"COALESCE(TRY_CAST({expr} AS TIMESTAMP), "
                f"TRY_STRPTIME(CAST({expr} AS VARCHAR), {_DATETIME_FORMATS}), "
                f"CAST(vn_date(CAST({expr} AS VARCHAR), CAST({year} AS VARCHAR)) AS TIMESTAMP))")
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


# row_as_order: the id of an order that has no code in the file, from the row's provenance.
SYNTHETIC_ID = "'line-' || _src || '-' || _ord"


def _header_rows(header: SilverSource, vocab: Vocabulary) -> str:
    """Header rows with ``_hk`` (order key; synthesised per row when the file has no code) and ``_hsyn``."""
    oid = header.col("order_id")
    key = _key(q(oid)) if oid is not None else SYNTHETIC_ID
    return (f"SELECT *, {key} AS _hk, {'FALSE' if oid is not None else 'TRUE'} AS _hsyn "
            f"FROM ({data_rows_sql(header, _total_row(vocab))})")


# Silver provenance columns: where a row came from. Two lines that differ only here are one line (§8).
PROVENANCE = ("_file", "_sheet", "_row_no", "_sheet_year")

# The cells that say which order a line belongs to; when both are empty the line continues a group.
GROUP_IDENTITY = ("order_id", "order_date")


def order_level_concepts(spec: GoldSpec) -> frozenset[str]:
    """Concepts that describe a whole order (the sources of ``gold_order`` columns)."""
    return frozenset(s for c in spec.tables["gold_order"].columns.values() for s in c.sources)


# Cells that name what a row is: a total label in one of them (with no quantity) makes a total row.
LABEL_CONCEPTS = ("order_id", "product_name", "entity_name", "product_key")


QUANTITY_CONCEPTS = ("quantity", "base_quantity", "purchase_quantity", "lot_quantity")


def data_rows_sql(source: SilverSource, total_row: str | None) -> str:
    """The source's rows minus total rows: no quantity and a total label in a label cell.

    Repeated header rows are already gone (``SilverSource.sql``). Daily totals of an invoice list
    ("tổng 01/05" in the order-code column) and "Cộng" lines of a sales book are both caught here.
    """
    src = source.sql()
    labels = [c for k in LABEL_CONCEPTS if (c := source.col(k)) is not None]
    if total_row is None or not labels:
        return src
    label = " OR ".join(f"REGEXP_MATCHES({fold_sql(q(c))}, '{total_row}')" for c in labels)
    # Any quantity cell makes a goods row: "Cống bê tông" folds to "cong ..." like a "Cộng" total, and a
    # delivery or receipt list counts in base or received units, not in ``quantity``.
    quantities = [(c, k) for k in QUANTITY_CONCEPTS if (c := source.col(k)) is not None]
    no_qty = " AND ".join(f"{number_sql(q(c), source.mark(k))} IS NULL" for c, k in quantities) or "TRUE"
    # A row with a customer code is a customer, not a total: "Tống Nhung Phong" folds to "tong ..." like
    # "Tổng cộng", and a customer list has no quantity to tell them apart.
    code = source.col("customer_key")
    no_code = f" AND NULLIF(TRIM(CAST({q(code)} AS VARCHAR)), '') IS NULL" if code is not None else ""
    return f"SELECT * FROM ({src}) WHERE NOT (COALESCE({label}, FALSE) AND {no_qty}{no_code})"


def lines_sql(line: SilverSource, total_row: str | None = None, group_concepts: frozenset[str] = frozenset()) -> str:
    """The line source in gold-spec §2 order, with a stable order key ``_oid``.

    1. Repeated header rows and total rows are dropped (``data_rows_sql``).
    2. Row groups (§8): in a source keyed by order id, a row with goods but no order id and no order
       date continues the order of the first row of its group in the same sheet; its empty
       order-level cells take that row's values. (Other order cells, e.g. a time, may repeat on
       every line, so only the order's identity decides.)
    3. Rows with neither goods nor quantity are dropped (order-only lines, unlabelled totals).
    4. Identical lines of one order count once (§8); a line without an order id is a one-line order.
    """
    oid = line.col("order_id")
    src = data_rows_sql(line, total_row)
    names = [c for c in (line.col("product_name"), line.col("entity_name"), line.col("product_key")) if c is not None]
    qty = line.col("quantity")
    item_cols = names + ([qty] if qty is not None else [])
    group_cols = sorted({c for k in group_concepts if (c := line.col(k)) is not None})
    identity = [c for k in GROUP_IDENTITY if (c := line.col(k)) is not None]
    if oid is not None and group_cols and item_cols:
        empty = " AND ".join(f"{_key(q(c))} IS NULL" for c in identity)
        has_item = " OR ".join(f"{_key(q(c))} IS NOT NULL" for c in item_cols)
        head = "PARTITION BY _src, _grp ORDER BY _ord"
        fills = ", ".join(f"CASE WHEN _cont AND {_key(q(c))} IS NULL THEN FIRST_VALUE({q(c)}) OVER ({head}) "
                          f"ELSE {q(c)} END AS {q(c)}" for c in group_cols)
        src = (f"SELECT * EXCLUDE (_cont, _grp) REPLACE ({fills}) FROM ("
               f"SELECT *, SUM((NOT _cont)::INT) OVER (PARTITION BY _src ORDER BY _ord ROWS UNBOUNDED PRECEDING) AS _grp "
               f"FROM (SELECT *, COALESCE(({empty}) AND ({has_item}), FALSE) AS _cont FROM ({src})))")
    if item_cols:
        src = f"SELECT * FROM ({src}) WHERE NOT ({' AND '.join(f'{_key(q(c))} IS NULL' for c in item_cols)})"
    if oid is not None:
        nokey = f"CASE WHEN {_key(q(oid))} IS NULL THEN _src * 10000000000 + _ord END"
        prov = ", ".join(f"MIN({c}) AS {c}" for c in PROVENANCE)
        src = (f"SELECT * EXCLUDE (_nokey) FROM (SELECT * EXCLUDE (_src, _ord, {', '.join(PROVENANCE)}), "
               f"MIN(_src) AS _src, MIN(_ord) AS _ord, {prov} "
               f"FROM (SELECT *, {nokey} AS _nokey FROM ({src})) GROUP BY ALL)")
        oid_expr = f"COALESCE({_key(q(oid))}, {SYNTHETIC_ID})"
        syn = f"{_key(q(oid))} IS NULL"
    else:
        oid_expr, syn = SYNTHETIC_ID, "TRUE"
    return f"SELECT *, {oid_expr} AS _oid, ({syn}) AS _syn FROM ({src})"


def _lines(line: SilverSource, vocab: Vocabulary, spec: GoldSpec) -> str:
    return lines_sql(line, _total_row(vocab), order_level_concepts(spec))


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
        if column.name == "order_id_synthetic":
            return "_syn"
        if source.kind == "from":
            c = concept(source.name)
            return cast_sql(c, column.type, line.mark(source.name), q(SHEET_YEAR)) if c else None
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

    return f"SELECT\n    {cols.select(expr)}\nFROM ({_lines(line, vocab, spec)})"


def _status_events(binding: GoldBinding, line: SilverSource | None, header: SilverSource | None,
                   header_key: str | None, vocab: Vocabulary, spec: GoldSpec) -> list[str]:
    """SELECT order key, state for every piece of status evidence the SME has."""
    events: list[str] = []
    evidence = set(binding.status_evidence)
    for src, sql, key in ((line, _lines(line, vocab, spec) if line else "", "_oid"),
                          (header, _header_rows(header, vocab) if header else "", header_key)):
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
            events.append(f"SELECT {_key(q(rk))} AS k, 'tra_hang' AS state FROM ({data_rows_sql(r, _total_row(vocab))})")
    return events


def _order_view(binding: GoldBinding, line: SilverSource | None, header: SilverSource | None, spec: GoldSpec,
                avail: GoldAvailability, vocab: Vocabulary, lines_built: bool) -> str:
    cols = _Columns(spec, "gold_order", avail)
    ctes: list[str] = []
    if header is not None:
        ctes.append(f"hdr AS (SELECT * FROM ({_header_rows(header, vocab)}) WHERE _hk IS NOT NULL "
                    f"QUALIFY ROW_NUMBER() OVER (PARTITION BY _hk ORDER BY _src, _ord) = 1)")
    line_cols = {c.name: c for c in cols.columns.values()}
    if line is not None:
        aggs = ["_oid AS k", "BOOL_OR(_syn) AS syn"]
        for column in line_cols.values():
            for concept in column.sources:
                c = line.col(concept)
                if c is not None and column.name != "order_id":
                    aggs.append(f"ANY_VALUE({q(c)} ORDER BY _src, _ord) FILTER (WHERE {_key(q(c))} IS NOT NULL) "
                                f"AS {q('l__' + concept)}")
        aggs.append(f"ANY_VALUE({q(SHEET_YEAR)} ORDER BY _src, _ord) AS l__year")
        ctes.append(f"ln AS (SELECT {', '.join(aggs)} FROM ({_lines(line, vocab, spec)}) GROUP BY _oid)")
    id_parts = []
    if header is not None:
        id_parts.append("SELECT _hk AS k, _hsyn AS syn FROM hdr")
    if line is not None:
        id_parts.append("SELECT k, syn FROM ln")
    ctes.append(f"ids AS ({' UNION '.join(id_parts)})")

    events = _status_events(binding, line, header, "_hk" if header else None, vocab, spec)
    rank, unrank = _rank_cases(vocab)
    if events:
        ctes.append(f"ev AS ({' UNION ALL '.join(events)})")
        ctes.append(f"st AS (SELECT k, MAX(CASE state {rank} ELSE 0 END) AS r FROM ev WHERE k IS NOT NULL GROUP BY k)")
    if lines_built:
        ctes.append("sums AS (SELECT order_id AS k, SUM(line_amount) AS line_amount FROM gold_order_line GROUP BY 1)")

    def bound(concept: str, gtype: GoldType) -> str | None:
        parts: list[str] = []
        if header is not None and header.col(concept) is not None:
            parts.append(cast_sql(f"h.{q(header.col(concept) or '')}", gtype, header.mark(concept), f"h.{q(SHEET_YEAR)}"))
        if line is not None and line.col(concept) is not None:
            parts.append(cast_sql(f"ln.{q('l__' + concept)}", gtype, line.mark(concept), "ln.l__year"))
        if not parts:
            return None
        return parts[0] if len(parts) == 1 else f"COALESCE({', '.join(parts)})"

    def expr(column: GoldColumn, source: ColumnSource) -> str | None:
        if column.name == "order_id":
            return "ids.k"
        if column.name == "order_id_synthetic":
            return "ids.syn"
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
        joins.append("LEFT JOIN hdr h ON h._hk = ids.k")
    if line is not None:
        joins.append("LEFT JOIN ln ON ln.k = ids.k")
    if events:
        joins.append("LEFT JOIN st ON st.k = ids.k")
    if lines_built:
        joins.append("LEFT JOIN sums ON sums.k = ids.k")
    return (f"WITH {', '.join(ctes)}\nSELECT\n    {cols.select(expr)}\nFROM ids {' '.join(joins)}\n"
            "WHERE ids.k IS NOT NULL")


# Master tables: (sales table they fall back to, its order for "first seen", key column, name column).
MASTER_TABLES = {
    "gold_product": ("gold_order_line", "order_date_hint, order_id, line_no", "product_key", "product_name"),
    "gold_customer": ("gold_order", "order_date, order_id", "customer_key", "customer_name"),
}
# Concept -> column of the sales table a master table falls back to.
_DERIVED_COLUMN = {"product_key": "product_key", "product_name": "product_name", "entity_name": "product_name",
                   "customer_key": "customer_key", "customer_name": "customer_name", "customer_group": "customer_group"}


def _master_sql(table: str, binding: GoldBinding, spec: GoldSpec, avail: GoldAvailability,
                built: set[str], vocab: Vocabulary) -> str | None:
    """``gold_product`` / ``gold_customer``: one row per key, first-seen values, from the shop's own
    list when it keeps one, else from the sales tables (products sold, customers named on orders).

    A key that is a real code is kept verbatim; a key taken from a name is matched ignoring case and
    spacing only (§3: names that differ in letters are different). Rows whose name is a non-item line
    (``non_item_line``) or a walk-in placeholder (``walk_in_customer``) are not products / customers.
    """
    fallback, fallback_order, key_col, name_col = MASTER_TABLES[table]
    cols = _Columns(spec, table, avail)
    list_name = binding.product_source if table == "gold_product" else binding.customer_source
    if list_name is not None:
        s = binding.sources[list_name]

        def expr(column: GoldColumn, source: ColumnSource) -> str | None:
            c = s.col(source.name) if source.kind == "from" else None
            return cast_sql(q(c), column.type, s.mark(source.name), q(SHEET_YEAR)) if c is not None else None

        rows, order = data_rows_sql(s, _total_row(vocab)), "_src, _ord"
    else:
        if table == "gold_product":
            # First seen = earliest order; lines can exist without gold_order (no parsable date).
            dated = "gold_order" in built
            fallback = ("(SELECT l.*, o.order_date AS order_date_hint FROM gold_order_line l "
                        "LEFT JOIN gold_order o USING (order_id))" if dated else
                        "(SELECT *, CAST(NULL AS DATE) AS order_date_hint FROM gold_order_line)")

        def expr(column: GoldColumn, source: ColumnSource) -> str | None:
            c = _DERIVED_COLUMN.get(source.name) if source.kind == "from" else None
            return cast_sql(q(c), column.type) if c is not None else None

        rows, order = f"SELECT * FROM {fallback}", fallback_order
    key_source = avail.columns.get(f"{table}.{key_col}")
    if key_source is None:
        return None
    key = q(key_col)
    # A code is an identity; a name stands for one only up to case and spacing.
    norm = key if key_source.name == key_col else f"LOWER(REGEXP_REPLACE(TRIM({key}), '\\s+', ' ', 'g'))"
    convention = "non_item_line" if table == "gold_product" else "walk_in_customer"
    pattern = vocab.conventions.get(convention)
    drop = ""
    if pattern is not None:
        drop = " OR ".join(f"COALESCE(REGEXP_MATCHES({fold_sql(q(c))}, '{pattern.pattern}'), FALSE)"
                           for c in dict.fromkeys((name_col, key_col)))
        drop = f" AND NOT ({drop})"
    return (f"SELECT * EXCLUDE (_k, _n, _first) FROM (\n"
            f"  SELECT *, ROW_NUMBER() OVER (PARTITION BY _k ORDER BY _n) AS _first FROM (\n"
            f"    SELECT *, {norm} AS _k FROM (\n"
            f"      SELECT {cols.select(expr)}, ROW_NUMBER() OVER (ORDER BY {order}) AS _n FROM ({rows})))\n"
            f"  WHERE _k IS NOT NULL{drop})\n"
            f"WHERE _first = 1")


def _payment_sql(binding: GoldBinding, spec: GoldSpec, avail: GoldAvailability, vocab: Vocabulary) -> str | None:
    """``gold_payment``: one row per payment of an order, from the payment book; rows without an order
    id, a moment or an amount are not payments (totals, blank lines)."""
    if binding.payment_source is None:
        return None
    s = binding.sources[binding.payment_source]
    cols = _Columns(spec, "gold_payment", avail)

    def expr(column: GoldColumn, source: ColumnSource) -> str | None:
        if source.kind == "derive" and source.name == "row_number":
            return "CAST(ROW_NUMBER() OVER (ORDER BY _src, _ord) AS VARCHAR)"
        c = s.col(source.name) if source.kind == "from" else None
        return cast_sql(q(c), column.type, s.mark(source.name), q(SHEET_YEAR)) if c is not None else None

    required = " AND ".join(f"{q(c)} IS NOT NULL" for c in spec.tables["gold_payment"].required)
    return (f"SELECT * FROM (SELECT\n    {cols.select(expr)}\nFROM ({data_rows_sql(s, _total_row(vocab))}))\n"
            f"WHERE {required}")


def _merge_product_attributes(con: duckdb.DuckDBPyConnection, binding: GoldBinding, spec: GoldSpec,
                              avail: GoldAvailability, vocab: Vocabulary) -> None:
    """Fill ``gold_product`` columns the catalogue lacks from ``product_attribute_sources``, by product
    code (first row per code in file order); a value the catalogue already has is never replaced."""
    if binding.product_source is None:
        return
    own = binding.sources[binding.product_source].concepts
    for name in binding.product_attribute_sources:
        s = binding.sources[name]
        key = s.col("product_key")
        if key is None:
            continue
        for column in spec.tables["gold_product"].columns.values():
            source = avail.columns.get(column.ref)
            if source is None or source.kind != "from" or source.name in own or column.name == "product_key":
                continue
            c = s.col(source.name)
            if c is None:
                continue
            value = cast_sql(q(c), column.type, s.mark(source.name), q(SHEET_YEAR))
            _ = con.execute(
                f"UPDATE gold_product SET {q(column.name)} = x.v FROM ("
                f"SELECT {cast_sql(q(key), GoldType.VARCHAR)} AS k, FIRST({value} ORDER BY _src, _ord) AS v "
                f"FROM ({data_rows_sql(s, _total_row(vocab))}) GROUP BY 1) x "
                f"WHERE x.k = gold_product.product_key AND gold_product.{q(column.name)} IS NULL")


def _purchase_line_sql(binding: GoldBinding, spec: GoldSpec, avail: GoldAvailability, vocab: Vocabulary) -> str | None:
    """``gold_purchase_line``: one row per goods-receipt line; receipt-level cells the line table lacks
    (date, supplier, status, total) come from the receipt list by receipt id. Rows without a receipt id,
    date, product or quantity are not lines (totals, blank rows)."""
    if binding.purchase_line_source is None:
        return None
    line = binding.sources[binding.purchase_line_source]
    head = binding.sources[binding.purchase_header_source] if binding.purchase_header_source else None
    cols = _Columns(spec, "gold_purchase_line", avail)

    def concept(name: str, gtype: GoldType) -> str | None:
        for alias, s in (("l", line), ("h", head)):
            if s is not None and (c := s.col(name)) is not None:
                return cast_sql(f"{alias}.{q(c)}", gtype, s.mark(name), f"{alias}.{q(SHEET_YEAR)}")
        return None

    def expr(column: GoldColumn, source: ColumnSource) -> str | None:
        if column.name == "purchase_line_no":
            return "ROW_NUMBER() OVER (ORDER BY l._src, l._ord)"
        if source.kind == "derive":
            if source.name == "price_times_quantity":
                qty = concept("purchase_quantity", GoldType.DOUBLE)
                price = concept("purchase_unit_price", GoldType.BIGINT)
                return f"CAST(ROUND(({qty}) * ({price})) AS BIGINT)" if qty and price else None
            return None
        return concept(source.name, column.type)

    source = f"({data_rows_sql(line, _total_row(vocab))}) l"
    if head is not None and (hk := head.col("purchase_id")) is not None and (lk := line.col("purchase_id")):
        first = (f"SELECT * EXCLUDE (_rn) FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY "
                 f"{cast_sql(q(hk), GoldType.VARCHAR)} ORDER BY _src, _ord) AS _rn "
                 f"FROM ({data_rows_sql(head, _total_row(vocab))})) WHERE _rn = 1")
        source += (f" LEFT JOIN ({first}) h ON {cast_sql(f'h.{q(hk)}', GoldType.VARCHAR)} = "
                   f"{cast_sql(f'l.{q(lk)}', GoldType.VARCHAR)}")
    required = " AND ".join(f"{q(c)} IS NOT NULL" for c in spec.tables["gold_purchase_line"].required)
    return f"SELECT * FROM (SELECT\n    {cols.select(expr)}\nFROM {source})\nWHERE {required}"


def _delivery_sql(binding: GoldBinding, spec: GoldSpec, avail: GoldAvailability, vocab: Vocabulary) -> str | None:
    """``gold_delivery``: one row per delivery batch of an order. A delivery list names each product of a
    batch on its own row, so rows are grouped by (order, batch); without a batch column a batch is one
    delivery day of the order, numbered in date order (rulebook §6 "mỗi đợt của mỗi đơn là một đợt")."""
    if binding.delivery_source is None:
        return None
    s = binding.sources[binding.delivery_source]
    cols = _Columns(spec, "gold_delivery", avail)

    def expr(column: GoldColumn, source: ColumnSource) -> str | None:
        c = s.col(source.name) if source.kind == "from" else None
        return cast_sql(q(c), column.type, s.mark(source.name), q(SHEET_YEAR)) if c is not None else None

    rows = f"SELECT {cols.select(expr)} FROM ({data_rows_sql(s, _total_row(vocab))})"
    batch = "delivery_batch" if s.col("delivery_batch") is not None else "delivery_date"
    grouped = (f"SELECT order_id, {'delivery_batch' if batch == 'delivery_batch' else 'NULL'} AS given_batch, "
               f"MIN(delivery_date) AS delivery_date, ANY_VALUE(driver) AS driver, "
               f"ANY_VALUE(vehicle_plate) AS vehicle_plate FROM ({rows}) "
               f"WHERE order_id IS NOT NULL AND delivery_date IS NOT NULL GROUP BY order_id, {batch}")
    return (f"SELECT order_id, CAST(COALESCE(given_batch, ROW_NUMBER() OVER (PARTITION BY order_id "
            f"ORDER BY delivery_date)) AS BIGINT) AS delivery_batch, delivery_date, driver, vehicle_plate "
            f"FROM ({grouped})")


def _stock_sql(binding: GoldBinding, spec: GoldSpec, avail: GoldAvailability, vocab: Vocabulary,
               built: set[str]) -> str | None:
    """``gold_stock_balance``: the stock snapshot, one row per product, dated at the README data end (the
    report is "tồn cuối ngày cuối có dữ liệu"); without that date, the last order day. A snapshot named by
    product name only takes the catalogue's code for that name when there is one."""
    if binding.stock_source is None:
        return None
    s = binding.sources[binding.stock_source]
    if binding.data_end_date is not None:
        day = f"TIMESTAMP '{binding.data_end_date.isoformat()}'"
    elif "gold_order" in built:
        day = "(SELECT CAST(MAX(order_date) AS TIMESTAMP) FROM gold_order)"
    else:
        return None
    qty = s.col("stock_on_hand")
    if qty is None:
        return None
    key_col = s.col("product_key")
    name_col = s.col("product_name") or s.col("entity_name")
    if key_col is not None:
        key = cast_sql(f"r.{q(key_col)}", GoldType.VARCHAR)
    elif name_col is not None:
        name = cast_sql(f"r.{q(name_col)}", GoldType.VARCHAR)
        key = name
        if "gold_product" in built:
            key = (f"COALESCE((SELECT MIN(g.product_key) FROM gold_product g WHERE "
                   f"LOWER(REGEXP_REPLACE(TRIM(g.product_name), '\\s+', ' ', 'g')) = "
                   f"LOWER(REGEXP_REPLACE(TRIM({name}), '\\s+', ' ', 'g'))), {name})")
    else:
        return None
    name_expr = cast_sql(f"r.{q(name_col)}", GoldType.VARCHAR) if name_col is not None else "NULL"
    amount = number_sql(f"r.{q(qty)}", s.mark("stock_on_hand"))
    return (f"SELECT * FROM (SELECT {key} AS product_key, {day} AS stock_date, "
            f"CAST({amount} AS DOUBLE) AS stock_on_hand, {name_expr} AS stock_product_name "
            f"FROM ({data_rows_sql(s, _total_row(vocab))}) r) "
            f"WHERE product_key IS NOT NULL AND stock_on_hand IS NOT NULL")


def _product_key_of_name(name: str, built: set[str]) -> str:
    """The catalogue code of a product named ``name`` (case and spacing ignored), else the name itself."""
    if "gold_product" not in built:
        return name
    return (f"COALESCE((SELECT MIN(g.product_key) FROM gold_product g WHERE "
            f"LOWER(REGEXP_REPLACE(TRIM(g.product_name), '\\s+', ' ', 'g')) = "
            f"LOWER(REGEXP_REPLACE(TRIM({name}), '\\s+', ' ', 'g'))), {name})")


def _unit_conversion_sql(binding: GoldBinding, vocab: Vocabulary, built: set[str]) -> str | None:
    """``gold_unit_conversion``: one row per (product, big unit) with the base units it holds, from the unit
    list and from README items ("1 thùng = 24 lon"); the unit list wins for a pair both give."""
    parts: list[str] = []
    if binding.unit_source is not None:
        s = binding.sources[binding.unit_source]
        unit, factor = s.col("big_unit"), s.col("factor_to_base")
        key_col, name_col = s.col("product_key"), s.col("product_name")
        if unit is not None and factor is not None and (key_col or name_col):
            key = (cast_sql(f"r.{q(key_col)}", GoldType.VARCHAR) if key_col
                   else _product_key_of_name(cast_sql(f"r.{q(name_col or '')}", GoldType.VARCHAR), built))
            parts.append(f"SELECT {key} AS product_key, {cast_sql(f'r.{q(unit)}', GoldType.VARCHAR)} AS big_unit, "
                         f"CAST({number_sql(f'r.{q(factor)}', s.mark('factor_to_base'))} AS DOUBLE) AS factor_to_base, "
                         f"0 AS _pri FROM ({data_rows_sql(s, _total_row(vocab))}) r")
    if binding.unit_factors and "gold_product" in built:
        rows = ", ".join(f"('{p}', '{u}', {f})" for (p, u), f in sorted(binding.unit_factors.items())
                         if "'" not in p + u)
        if rows:
            parts.append(f"SELECT g.product_key, t.u AS big_unit, CAST(t.f AS DOUBLE) AS factor_to_base, 1 AS _pri "
                         f"FROM (VALUES {rows}) t(p, u, f) JOIN gold_product g ON {fold_sql('g.product_name')} = t.p")
    if not parts:
        return None
    union = " UNION ALL ".join(parts)
    return (f"SELECT product_key, big_unit, factor_to_base, CAST(NULL AS VARCHAR) AS base_unit FROM ("
            f"SELECT *, ROW_NUMBER() OVER (PARTITION BY product_key, LOWER(TRIM(big_unit)) ORDER BY _pri) AS _rn "
            f"FROM ({union}) WHERE product_key IS NOT NULL AND big_unit IS NOT NULL AND factor_to_base > 0) "
            f"WHERE _rn = 1")


def _sale_lot_sql(binding: GoldBinding, vocab: Vocabulary) -> str | None:
    """``gold_sale_lot``: one row per (order, lot) with the base units the sale took and the units returned."""
    if binding.sale_lot_source is None:
        return None
    s = binding.sources[binding.sale_lot_source]
    oid, lot, qty = s.col("order_id"), s.col("lot_no"), s.col("lot_quantity")
    if oid is None or lot is None or qty is None:
        return None
    ret = s.col("returned_quantity")
    returned = f"SUM({number_sql(q(ret), s.mark('returned_quantity'))})" if ret is not None else "NULL"
    return (f"SELECT {cast_sql(q(oid), GoldType.VARCHAR)} AS order_id, CAST(NULL AS VARCHAR) AS product_key, "
            f"{cast_sql(q(lot), GoldType.VARCHAR)} AS lot_no, "
            f"CAST(SUM({number_sql(q(qty), s.mark('lot_quantity'))}) AS DOUBLE) AS lot_quantity, "
            f"CAST({returned} AS DOUBLE) AS returned_quantity "
            f"FROM ({data_rows_sql(s, _total_row(vocab))}) GROUP BY 1, 3 HAVING order_id IS NOT NULL "
            f"AND lot_no IS NOT NULL")


def _stock_from_lots_sql(binding: GoldBinding, built: set[str]) -> str | None:
    """Stock at the data end from lots, when the shop keeps no stock report: every lot received by then,
    minus what sales took from it, plus what customers returned into it (README: "Hàng khách trả về lại
    lô đã bán"), summed per product. Needs receipt lines with lots and the sales-by-lot list."""
    if binding.data_end_date is None or not {"gold_purchase_line", "gold_sale_lot", "gold_order"} <= built:
        return None
    end = f"DATE '{binding.data_end_date.isoformat()}'"
    return f"""
        WITH lots AS (
            SELECT lot_no, MIN(product_key) AS product_key, SUM(COALESCE(purchase_base_quantity, purchase_quantity))
                   AS received
            FROM gold_purchase_line WHERE lot_no IS NOT NULL AND purchase_date <= {end} GROUP BY lot_no),
        taken AS (
            SELECT s.lot_no, SUM(s.lot_quantity) AS sold, SUM(COALESCE(s.returned_quantity, 0)) AS returned
            FROM gold_sale_lot s JOIN gold_order o ON o.order_id = s.order_id
            WHERE o.order_date <= {end} GROUP BY s.lot_no)
        SELECT l.product_key, CAST({end} AS TIMESTAMP) AS stock_date,
               CAST(SUM(l.received - COALESCE(t.sold, 0) + COALESCE(t.returned, 0)) AS DOUBLE) AS stock_on_hand,
               CAST(NULL AS VARCHAR) AS stock_product_name
        FROM lots l LEFT JOIN taken t ON t.lot_no = l.lot_no
        WHERE l.product_key IS NOT NULL GROUP BY l.product_key"""


def build_gold(con: duckdb.DuckDBPyConnection, binding: GoldBinding, spec: GoldSpec,
               vocab: Vocabulary) -> GoldAvailability:
    """Create the gold sales and master tables the binding supports; returns what is available.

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
    for table, (needs, *_) in MASTER_TABLES.items():
        own = binding.product_source if table == "gold_product" else binding.customer_source
        sql = None
        if table in built and (own is not None or needs in built):
            sql = _master_sql(table, binding, spec, avail, built, vocab)
        if sql is None:
            built.discard(table)
            continue
        _ = con.execute(f"CREATE OR REPLACE TABLE {table} AS {sql}")
    if "gold_product" in built:
        _merge_product_attributes(con, binding, spec, avail, vocab)
    units = _unit_conversion_sql(binding, vocab, built) if "gold_unit_conversion" in built else None
    if units is None:
        built.discard("gold_unit_conversion")
    else:
        _ = con.execute(f"CREATE OR REPLACE TABLE gold_unit_conversion AS {units}")
    for table, make in (("gold_purchase_line", _purchase_line_sql), ("gold_delivery", _delivery_sql)):
        sql = make(binding, spec, avail, vocab) if table in built else None
        if sql is None:
            built.discard(table)
        else:
            _ = con.execute(f"CREATE OR REPLACE TABLE {table} AS {sql}")
    lots = _sale_lot_sql(binding, vocab) if "gold_sale_lot" in built else None
    if lots is None:
        built.discard("gold_sale_lot")
    else:
        _ = con.execute(f"CREATE OR REPLACE TABLE gold_sale_lot AS {lots}")
    stock = _stock_sql(binding, spec, avail, vocab, built) if "gold_stock_balance" in built else None
    derived: dict[str, ColumnSource] = {}
    if stock is None and (stock := _stock_from_lots_sql(binding, built)) is not None:
        derived = {f"gold_stock_balance.{c}": ColumnSource("derive", "stock_from_lots")
                   for c in ("product_key", "stock_date", "stock_on_hand")}
    if stock is None:
        built.discard("gold_stock_balance")
    else:
        _ = con.execute(f"CREATE OR REPLACE TABLE gold_stock_balance AS {stock}")
        built.add("gold_stock_balance")
    payments = _payment_sql(binding, spec, avail, vocab) if "gold_payment" in built else None
    if payments is None:
        built.discard("gold_payment")
    else:
        _ = con.execute(f"CREATE OR REPLACE TABLE gold_payment AS {payments}")
    # Only the sales and master tables are built so far: report the others as unavailable.
    columns = {k: v for k, v in avail.columns.items() if k.partition(".")[0] in built}
    return GoldAvailability({**columns, **derived}, frozenset(built))
