"""Bind an SME's silver tables to gold concepts: which table and column carries what.

Steps, all driven by the global vocabulary and the SME's own README (never by business id):

1. **Silver sources.** Tables that are one logical source (monthly files, the same README section)
   are grouped and read as one ``UNION ALL BY NAME`` with ``_src`` / ``_ord`` keeping file order.
2. **Column concepts.** Each column gets a concept from its README description (longest phrase),
   else from its header; a value check then rejects columns whose contents contradict the concept
   (amounts that are mostly zero, dates that do not parse, ...). One column per concept per source.
3. **Gold sources.** Vocabulary grains decide which source feeds ``gold_order_line``, which is the
   order header for ``gold_order`` (covering the line source's order ids) and which lists returns.

The result, ``GoldBinding``, is plain data with ``to_dict()`` for logs; ``gold_builder`` turns it
into DuckDB views. Design: docs/01_architecture/cube_specs/08_gold_layer_spec.md.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping, Sequence

import duckdb

from datamate.core.text import fold
from datamate.core.types import CleanedTable
from datamate.ingestion.readme_parser import ReadmeDoc
from datamate.semantic.gold import GoldSpec
from datamate.semantic.metadata import ConceptType, Grain, Vocabulary, readme_facts
from datamate.semantic.temporal_unifier import TemporalUnifier
from datamate.semantic.vn_sql import (
    date_sql,
    decide_decimal_mark,
    decimal_mark_sql,
    fold_sql,
    number_sql,
    register_vn_functions,
)
from datamate.storage.duckdb_manager import DuckDBManager

# Value checks: a bound column must look like its concept.
MIN_CAST_SHARE = 0.8            # numeric / date concepts: share of non-null cells that cast
MAX_ZERO_SHARE = 0.5            # amounts that are real values, not optional discounts
MAX_STATUS_DISTINCT = 50        # a status column is a short code list...
MIN_HEADER_KEY_COVERAGE = 0.5   # an order header must cover this share of the line source's orders
ZERO_SENSITIVE = frozenset({
    "line_amount", "order_goods_amount", "order_total_payable", "unit_price", "quantity",
    "payment_amount", "purchase_line_amount",
})
NUMERIC_TYPES = frozenset({ConceptType.MONEY, ConceptType.NUMBER})
# Grains more specific than "order": a source satisfying one of them is not an order header.
NOT_ORDER_HEADER = ("order_line", "payment", "delivery", "purchase_line", "customer", "product", "stock",
                    "sale_lot", "price_change", "expense", "unit_conversion")
_IGNORED_COLUMNS = re.compile(r"^(col_\d+|_source_sheet|_inferred_month|_file|_sheet|_row_no|_sheet_year)$")
_PART_NO = re.compile(r"_(\d{1,2}|(19|20)\d\d)(?=_|$)")   # export_1, export_2, sales_2026


# Concepts gold_product / gold_customer take from the sales tables when there is no catalogue: the
# gold_order_line / gold_order columns with the same meaning (entity_name is not a customer there).
DERIVED_PRODUCT_CONCEPTS = frozenset({"product_key", "product_name", "entity_name"})
DERIVED_CUSTOMER_CONCEPTS = frozenset({"customer_key", "customer_name", "customer_group"})

# Silver provenance column holding the year of the sheet, for dates written without one.
SHEET_YEAR = "_sheet_year"


def q(name: str) -> str:
    """Quote a SQL identifier."""
    return '"' + name.replace('"', '""') + '"'


def _literal(text: str) -> str:
    """Quote a SQL string literal."""
    return "'" + text.replace("'", "''") + "'"


@dataclass(frozen=True, slots=True)
class ColumnBinding:
    column: str
    concept: str
    via: str                 # "readme" | "header"
    detail: str              # README description or header text
    decimal_mark: str = ""   # numeric concepts: "," / "." when the column shows it is the decimal mark
    nonnull: int = 0         # numeric / date concepts: non-empty cells...
    parse_failures: int = 0  # ...and how many of them the VN parser could not read


@dataclass(frozen=True, slots=True)
class Rejected:
    column: str
    concept: str
    reason: str


@dataclass
class SilverSource:
    name: str
    tables: tuple[str, ...]                      # DuckDB table names
    files: tuple[str, ...]
    rows: int
    columns: tuple[str, ...]
    readme_described: bool
    concepts: dict[str, ColumnBinding] = field(default_factory=lambda: {})
    rejected: list[Rejected] = field(default_factory=lambda: [])
    repeated_header_share: float | None = None   # vocabulary convention; None keeps every row

    def sql(self) -> str:
        """All rows of the source with ``_src`` (table) / ``_ord`` (row), minus repeated header rows."""
        parts = [f"SELECT *, {i} AS _src, rowid AS _ord FROM {q(t)}" for i, t in enumerate(self.tables)]
        union = " UNION ALL BY NAME ".join(parts)
        if self.repeated_header_share is None or not self.columns:
            return union
        cols = [c for c in self.columns if not _IGNORED_COLUMNS.match(c)]
        filled = " + ".join(f"(NULLIF(TRIM(CAST({q(c)} AS VARCHAR)), '') IS NOT NULL)::INT" for c in cols)
        same = " + ".join(
            f"COALESCE({fold_sql(q(c))} = {fold_sql(_literal(c))} AND {fold_sql(_literal(c))} <> '', FALSE)::INT"
            for c in cols)
        return (f"SELECT * EXCLUDE (_hdr_same, _hdr_filled) FROM (SELECT *, {same} AS _hdr_same, "
                f"{filled} AS _hdr_filled FROM ({union})) "
                f"WHERE NOT (_hdr_same >= 2 AND _hdr_same >= {self.repeated_header_share} * _hdr_filled)")

    def col(self, concept: str) -> str | None:
        b = self.concepts.get(concept)
        return b.column if b else None

    def mark(self, concept: str) -> str:
        """Column-level decimal mark of the column bound to ``concept`` (``''`` when unknown)."""
        b = self.concepts.get(concept)
        return b.decimal_mark if b else ""

    def satisfies(self, grain: Grain) -> bool:
        if any(f in self.concepts for f in grain.forbids):
            return False
        return any(all(c in self.concepts for c in group) for group in grain.requires_any)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tables": list(self.tables), "files": list(self.files), "rows": self.rows,
            "readme_described": self.readme_described,
            "concepts": {k: {"column": b.column, "via": b.via, "detail": b.detail,
                             **({"decimal_mark": b.decimal_mark} if b.decimal_mark else {}),
                             **({"nonnull": b.nonnull, "parse_failures": b.parse_failures} if b.nonnull else {})}
                         for k, b in self.concepts.items()},
            "rejected": [{"column": r.column, "concept": r.concept, "reason": r.reason} for r in self.rejected],
        }


@dataclass
class GoldBinding:
    sources: dict[str, SilverSource]
    line_source: str | None = None
    header_source: str | None = None
    header_coverage: float | None = None
    returns_sources: list[str] = field(default_factory=lambda: [])
    product_source: str | None = None      # product catalogue; None: gold_product comes from the lines
    # other product-grain lists keyed by product code that add catalogue attributes (DanhSachThuoc: hoạt
    # chất, thuốc kê đơn); merged into gold_product by code
    product_attribute_sources: list[str] = field(default_factory=lambda: [])
    customer_source: str | None = None     # customer list; None: gold_customer comes from the orders
    payment_source: str | None = None      # one row per payment of an order (sổ quỹ, phiếu thu): công nợ
    purchase_line_source: str | None = None    # goods-receipt lines (sổ nhập hàng, chi tiết phiếu nhập)
    purchase_header_source: str | None = None  # receipts by id: date, supplier, status, total (phiếu nhập)
    delivery_source: str | None = None         # delivery list (sổ giao hàng, bảng kê phiếu giao hàng)
    stock_source: str | None = None            # stock snapshot per product (báo cáo tồn kho), at data end
    unit_source: str | None = None             # big unit -> base units per product (đơn vị quy đổi)
    sale_lot_source: str | None = None         # which lots each sale took goods from (đơn hàng - lô)
    data_end_date: dt.date | None = None       # README "Dữ liệu có đến hết ..." (a snapshot's day)
    status_evidence: tuple[str, ...] = ()
    unit_factors: dict[tuple[str, str], float] = field(default_factory=lambda: {})   # (folded product, folded unit)
    notes: list[str] = field(default_factory=lambda: [])

    def bound(self, gold: GoldSpec) -> dict[str, frozenset[str]]:
        """Concepts available per gold table, for ``GoldSpec.availability``."""
        line = self.sources[self.line_source] if self.line_source else None
        header = self.sources[self.header_source] if self.header_source else None
        result: dict[str, frozenset[str]] = {}
        if line is not None:
            # Lines without an order id become one-line orders through ``row_as_order`` (gold.yaml).
            result["gold_order_line"] = frozenset(line.concepts)
        order_concepts = {s for col in gold.tables["gold_order"].columns.values() for s in col.sources}
        order_bound = set(header.concepts) if header else set()
        if line is not None:
            order_bound |= set(line.concepts) & order_concepts
        if order_bound:
            result["gold_order"] = frozenset(order_bound)
        # Master data: the catalogue / customer list when the shop keeps one, else what the sales
        # tables carry (built from gold_order_line / gold_order, see gold_builder).
        if self.product_source:
            concepts = set(self.sources[self.product_source].concepts)
            for name in self.product_attribute_sources:
                concepts |= set(self.sources[name].concepts) & product_concepts(gold)
            result["gold_product"] = frozenset(concepts)
        elif line is not None:
            result["gold_product"] = frozenset(set(line.concepts) & DERIVED_PRODUCT_CONCEPTS)
        if self.customer_source:
            result["gold_customer"] = frozenset(self.sources[self.customer_source].concepts)
        elif order_bound:
            result["gold_customer"] = frozenset(order_bound & DERIVED_CUSTOMER_CONCEPTS)
        if self.payment_source:
            result["gold_payment"] = frozenset(self.sources[self.payment_source].concepts)
        if self.purchase_line_source:
            concepts = set(self.sources[self.purchase_line_source].concepts)
            if self.purchase_header_source:
                concepts |= set(self.sources[self.purchase_header_source].concepts) & PURCHASE_HEADER_CONCEPTS
            result["gold_purchase_line"] = frozenset(concepts)
        if self.delivery_source:
            result["gold_delivery"] = frozenset(self.sources[self.delivery_source].concepts)
        if self.stock_source:
            result["gold_stock_balance"] = frozenset(self.sources[self.stock_source].concepts)
        if self.sale_lot_source:
            result["gold_sale_lot"] = frozenset(self.sources[self.sale_lot_source].concepts)
        if self.unit_source:
            result["gold_unit_conversion"] = frozenset(self.sources[self.unit_source].concepts)
        elif self.unit_factors:   # README "1 thùng = 24 lon" items only
            result["gold_unit_conversion"] = frozenset({"product_name", "big_unit", "factor_to_base"})
        return result

    def to_dict(self) -> dict[str, Any]:
        return {
            "line_source": self.line_source, "header_source": self.header_source,
            "header_coverage": self.header_coverage, "returns_sources": self.returns_sources,
            "product_source": self.product_source, "customer_source": self.customer_source,
            "payment_source": self.payment_source, "product_attribute_sources": list(self.product_attribute_sources),
            "purchase_line_source": self.purchase_line_source, "purchase_header_source": self.purchase_header_source,
            "delivery_source": self.delivery_source, "stock_source": self.stock_source,
            "unit_source": self.unit_source, "sale_lot_source": self.sale_lot_source,
            "data_end_date": self.data_end_date.isoformat() if self.data_end_date else None,
            "status_evidence": list(self.status_evidence),
            "unit_factors": {f"{p} | {u}": f for (p, u), f in self.unit_factors.items()},
            "notes": self.notes,
            "sources": {k: s.to_dict() for k, s in self.sources.items()},
        }


# ---------------------------------------------------------------------------------------------
# 1. Silver sources
# ---------------------------------------------------------------------------------------------

def _section_index(doc: ReadmeDoc | None, table: CleanedTable) -> int | None:
    if doc is None:
        return None
    for i, section in enumerate(doc.sections):
        if section.matches(table.original_file, table.sheet_name):
            return i
    return None


def _readme_descriptions(doc: ReadmeDoc | None, table: CleanedTable) -> dict[str, str]:
    """Folded column name -> README text. Section columns win over notes, table notes over global ones."""
    if doc is None:
        return {}
    found: dict[str, str] = {}
    for note in doc.column_notes:
        if note.table is None:
            found[fold(note.column)] = note.text
    for key in (table.sheet_name, Path(table.original_file).stem):
        found.update({fold(c): t for c, t in doc.notes_for_table(key).items()})
    found.update({fold(c): d for c, d in doc.columns_for(table.original_file, table.sheet_name).items()})
    return found


def silver_sources(tables: Mapping[str, CleanedTable], loaded: Mapping[str, str],
                   doc: ReadmeDoc | None) -> dict[str, SilverSource]:
    """Group loaded silver tables into logical sources. ``loaded`` maps table name -> DuckDB name."""
    groups: dict[tuple[int | None, str], list[CleanedTable]] = {}
    for name, table in tables.items():
        if name not in loaded or table.df.width == 0 or table.df.height == 0:
            continue
        key = (_section_index(doc, table), TemporalUnifier.strip_temporal_tag(table.table_name))
        groups.setdefault(key, []).append(table)
    # The same columns and either the same README section (sheets T1, T2...) or the same name once
    # part numbers are dropped (export_1, export_2): one source.
    merged: dict[tuple[int | None, str], list[CleanedTable]] = {}
    for (section, tag), members in groups.items():
        signature = frozenset(fold(c) for c in members[0].df.columns)
        target = next((k for k, v in merged.items()
                       if frozenset(fold(c) for c in v[0].df.columns) == signature
                       and ((section is not None and k[0] == section) or _PART_NO.sub("", k[1]) == _PART_NO.sub("", tag))),
                      None)
        merged.setdefault(target or (section, tag), []).extend(members)

    sources: dict[str, SilverSource] = {}
    for (section, tag), members in merged.items():
        members.sort(key=lambda t: t.table_name)
        columns: list[str] = []
        for t in members:
            columns.extend(c for c in t.df.columns if c not in columns)
        name = tag if tag not in sources else f"{tag}_{len(sources)}"
        sources[name] = SilverSource(
            name=name, tables=tuple(loaded[t.table_name] for t in members),
            files=tuple(dict.fromkeys(t.original_file for t in members)),
            rows=sum(t.df.height for t in members), columns=tuple(columns),
            readme_described=section is not None or any(_readme_descriptions(doc, t) for t in members),
        )
    return sources


# ---------------------------------------------------------------------------------------------
# 2. Column concepts
# ---------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class _Candidate:
    column: str
    concept: str
    via: str
    detail: str
    span: int


def _candidates(source: SilverSource, members: Sequence[CleanedTable], doc: ReadmeDoc | None,
                vocab: Vocabulary) -> list[_Candidate]:
    descriptions: dict[str, str] = {}
    for t in members:
        for k, v in _readme_descriptions(doc, t).items():
            descriptions.setdefault(k, v)
    found: list[_Candidate] = []
    for column in source.columns:
        if _IGNORED_COLUMNS.match(column):
            continue
        text = descriptions.get(fold(column))
        if text is not None:
            hit = vocab.match_readme(text)
            if hit is not None:
                found.append(_Candidate(column, hit.concept, "readme", text, hit.span))
                continue
        concept = vocab.match_header(column)
        if concept is not None:
            found.append(_Candidate(column, concept, "header", column, 0))
    return [c for c in found if c.concept != "empty_column"]


def _decimal_marks(con: duckdb.DuckDBPyConnection, source: SilverSource, cands: list[_Candidate],
                   vocab: Vocabulary) -> dict[str, str]:
    """Column -> decimal mark, decided once per numeric column from all its values."""
    columns = sorted({c.column for c in cands if vocab.concepts[c.concept].type in NUMERIC_TYPES})
    if not columns:
        return {}
    exprs = [e for c in columns for e in decimal_mark_sql(q(c))]
    row = con.execute(f"SELECT {', '.join(exprs)} FROM ({source.sql()})").fetchone() or ()
    return {c: decide_decimal_mark(int(row[2 * i] or 0), int(row[2 * i + 1] or 0)) for i, c in enumerate(columns)}


def _value_check(con: duckdb.DuckDBPyConnection, source: SilverSource, cands: list[_Candidate],
                 vocab: Vocabulary, marks: Mapping[str, str]) -> tuple[dict[tuple[str, str], str],
                                                                       dict[tuple[str, str], dict[str, int]]]:
    """Reasons a candidate is rejected, keyed (column, concept) (absent = accepted), and the counts."""
    checks: list[tuple[_Candidate, str]] = []
    exprs: list[str] = []
    for c in cands:
        ctype = vocab.concepts[c.concept].type
        col = q(c.column)
        exprs.append(f"COUNT(NULLIF(TRIM(CAST({col} AS VARCHAR)), ''))")
        checks.append((c, "nonnull"))
        if ctype in NUMERIC_TYPES:
            num = number_sql(col, marks.get(c.column, ""))
            exprs += [f"COUNT({num})", f"COUNT(*) FILTER (WHERE {num} = 0)"]
            checks += [(c, "numeric"), (c, "zero")]
        elif ctype is ConceptType.DATE:
            exprs.append(f"COUNT({date_sql(col, SHEET_YEAR)})")
            checks.append((c, "date"))
    if not exprs:
        return {}, {}
    row = con.execute(f"SELECT {', '.join(exprs)} FROM ({source.sql()})").fetchone() or ()
    stats: dict[tuple[str, str], dict[str, int]] = {}
    for (c, kind), value in zip(checks, row):
        stats.setdefault((c.column, c.concept), {})[kind] = int(value or 0)

    reasons: dict[tuple[str, str], str] = {}
    for c in cands:
        s = stats.get((c.column, c.concept), {})
        nonnull = s.get("nonnull", 0)
        ctype = vocab.concepts[c.concept].type
        if nonnull == 0:
            reasons[(c.column, c.concept)] = "empty"
        elif ctype in NUMERIC_TYPES and s.get("numeric", 0) < MIN_CAST_SHARE * nonnull:
            reasons[(c.column, c.concept)] = f"not numeric ({s.get('numeric', 0)}/{nonnull})"
        elif c.concept in ZERO_SENSITIVE and s.get("zero", 0) > MAX_ZERO_SHARE * nonnull:
            reasons[(c.column, c.concept)] = f"mostly zero ({s.get('zero', 0)}/{nonnull})"
        elif ctype is ConceptType.DATE and s.get("date", 0) < MIN_CAST_SHARE * nonnull:
            reasons[(c.column, c.concept)] = f"not dates ({s.get('date', 0)}/{nonnull})"
        elif c.concept == "order_status":
            values = [r[0] for r in con.execute(
                f"SELECT DISTINCT CAST({q(c.column)} AS VARCHAR) FROM ({source.sql()}) LIMIT {MAX_STATUS_DISTINCT + 1}"
            ).fetchall()]
            if len(values) > MAX_STATUS_DISTINCT and all(
                    vocab.canonical_status(v) == vocab.default_order_status for v in values):
                reasons[(c.column, c.concept)] = "free text, no status values"
    return reasons, stats


def bind_columns(con: duckdb.DuckDBPyConnection, source: SilverSource, members: Sequence[CleanedTable],
                 doc: ReadmeDoc | None, vocab: Vocabulary) -> None:
    """Fill ``source.concepts`` / ``source.rejected``: one checked column per concept."""
    cands = _candidates(source, members, doc, vocab)
    marks = _decimal_marks(con, source, cands, vocab)
    reasons, stats = _value_check(con, source, cands, vocab, marks)
    by_concept: dict[str, list[_Candidate]] = {}
    for c in cands:
        if (c.column, c.concept) in reasons:
            source.rejected.append(Rejected(c.column, c.concept, reasons[(c.column, c.concept)]))
        else:
            by_concept.setdefault(c.concept, []).append(c)
    taken: set[str] = set()
    for concept, options in by_concept.items():
        options.sort(key=lambda c: (c.via != "readme", -c.span, source.columns.index(c.column)))
        winner = next((o for o in options if o.column not in taken), None)
        if winner is None:
            continue
        taken.add(winner.column)
        s = stats.get((winner.column, concept), {})
        parsed = s.get("numeric", s.get("date"))
        nonnull = s.get("nonnull", 0) if parsed is not None else 0
        source.concepts[concept] = ColumnBinding(
            winner.column, concept, winner.via, winner.detail, decimal_mark=marks.get(winner.column, ""),
            nonnull=nonnull, parse_failures=nonnull - parsed if parsed is not None else 0)
        for loser in options:
            if loser is not winner:
                source.rejected.append(Rejected(loser.column, concept, f"lost to {winner.column}"))


# ---------------------------------------------------------------------------------------------
# 3. Gold sources
# ---------------------------------------------------------------------------------------------

def _coverage(con: duckdb.DuckDBPyConnection, line: SilverSource, header: SilverSource) -> float:
    lk = f"NULLIF(TRIM(CAST({q(line.col('order_id') or '')} AS VARCHAR)), '')"
    hk = f"NULLIF(TRIM(CAST({q(header.col('order_id') or '')} AS VARCHAR)), '')"
    row = con.execute(f"""
        WITH l AS (SELECT DISTINCT {lk} AS k FROM ({line.sql()}) WHERE {lk} IS NOT NULL),
             h AS (SELECT DISTINCT {hk} AS k FROM ({header.sql()}) WHERE {hk} IS NOT NULL)
        SELECT COUNT(*) FILTER (WHERE k IN (SELECT k FROM h)), COUNT(*) FROM l""").fetchone() or (0, 0)
    return (row[0] / row[1]) if row[1] else 0.0


def choose_sources(con: duckdb.DuckDBPyConnection, binding: GoldBinding, vocab: Vocabulary, gold: GoldSpec) -> None:
    line_concepts = {s for c in gold.tables["gold_order_line"].columns.values() for s in c.sources}
    order_concepts = {s for c in gold.tables["gold_order"].columns.values() for s in c.sources}
    sources = binding.sources

    lines = [s for s in sources.values() if s.satisfies(vocab.grains["order_line"])]
    if not lines:
        # A sales book with no order ids: each row is a sale (one-line order), if it is dated.
        grain = vocab.grains["order_line"]
        lines = [s for s in sources.values()
                 if ("order_date" in s.concepts or "order_datetime" in s.concepts)
                 and not any(f in s.concepts for f in grain.forbids)
                 and any(all(c in s.concepts or c == "order_id" for c in g) for g in grain.requires_any)]
        if lines:
            binding.notes.append("line source has no order ids: each row is one order")
    lines.sort(key=lambda s: (s.readme_described, len(line_concepts & set(s.concepts)), s.rows), reverse=True)
    line = lines[0] if lines else None
    binding.line_source = line.name if line else None
    row_orders: list[SilverSource] = []
    if len(lines) > 1:
        binding.notes.append(f"other line candidates: {[s.name for s in lines[1:]]}")

    pattern = vocab.conventions.get("returns_table")

    def is_returns(s: SilverSource) -> bool:
        return pattern is not None and any(pattern.search(fold(t)) for t in (s.name, *s.tables))

    specific = [vocab.grains[g] for g in NOT_ORDER_HEADER if g in vocab.grains]
    headers = [s for s in sources.values() if s is not line and s.satisfies(vocab.grains["order"])
               and not any(s.satisfies(g) for g in specific) and not is_returns(s)]
    best: tuple[float, int, int, SilverSource] | None = None
    for h in headers:
        cov = _coverage(con, line, h) if line is not None and line.col("order_id") else 1.0
        if cov < MIN_HEADER_KEY_COVERAGE:
            binding.notes.append(f"header {h.name} skipped: covers {cov:.0%} of line orders")
            continue
        rank = (cov, len(order_concepts & set(h.concepts)), h.rows, h)
        if best is None or rank[:3] > best[:3]:
            best = rank
    if best is not None:
        binding.header_source, binding.header_coverage = best[3].name, round(best[0], 4)

    if line is None and binding.header_source is None:
        # row_as_order: dated rows carrying money but no order code are orders by themselves
        # (a repair log, a handwritten ledger). The id is synthesised in gold and flagged.
        row_orders = [s for s in sources.values()
                      if "order_id" not in s.concepts and not is_returns(s)
                      and ("order_date" in s.concepts or "order_datetime" in s.concepts)
                      and ("order_total_payable" in s.concepts or "line_amount" in s.concepts)
                      and not any(s.satisfies(g) for g in specific)]
        row_orders.sort(key=lambda s: (s.readme_described, len(order_concepts & set(s.concepts)), s.rows),
                        reverse=True)
        if row_orders:
            binding.header_source = row_orders[0].name
            binding.header_coverage = 1.0
            binding.notes.append("row_as_order: no order code, each row of the source is one order")

    binding.returns_sources = [
        s.name for s in sources.values()
        if s.name not in (binding.line_source, binding.header_source) and "order_id" in s.concepts and is_returns(s)
    ]

    used = {binding.line_source, binding.header_source, *binding.returns_sources}
    for grain, attr in (("product", "product_source"), ("customer", "customer_source")):
        if grain not in vocab.grains:
            continue
        table = gold.tables[f"gold_{grain}"]
        wanted = {s for c in table.columns.values() for s in c.sources}
        # A price history or stock report also names every product; the list itself comes first.
        other = [vocab.grains[g] for g in NOT_ORDER_HEADER if g != grain and g in vocab.grains]
        lists = [s for s in sources.values() if s.name not in used and s.satisfies(vocab.grains[grain])]
        lists.sort(key=lambda s: (not any(s.satisfies(g) for g in other), s.readme_described,
                                  len(wanted & set(s.concepts)), s.rows), reverse=True)
        if lists:
            setattr(binding, attr, lists[0].name)
            if len(lists) > 1:
                binding.notes.append(f"other {grain} lists: {[s.name for s in lists[1:]]}")


def _payment_time_fallback(con: duckdb.DuckDBPyConnection, source: SilverSource) -> str | None:
    """The one unbound column of a payment source whose cells are dates (a bare "Thời gian").

    A payment book has one moment per row; when no header or README names it, a single date-like
    column left over is that moment. Two or more candidates are ambiguous: none is taken.
    """
    bound = {b.column for b in source.concepts.values()}
    rejected = {r.column for r in source.rejected}
    free = [c for c in source.columns if c not in bound and c not in rejected and not _IGNORED_COLUMNS.match(c)]
    if not free:
        return None
    exprs = [e for c in free for e in (f"COUNT(NULLIF(TRIM(CAST({q(c)} AS VARCHAR)), ''))",
                                        f"COUNT({date_sql(q(c), SHEET_YEAR)})")]
    row = con.execute(f"SELECT {', '.join(exprs)} FROM ({source.sql()})").fetchone() or ()
    dated = [c for i, c in enumerate(free)
             if int(row[2 * i] or 0) > 0 and int(row[2 * i + 1] or 0) >= MIN_CAST_SHARE * int(row[2 * i] or 0)]
    return dated[0] if len(dated) == 1 else None


def choose_payment_source(con: duckdb.DuckDBPyConnection, binding: GoldBinding, vocab: Vocabulary) -> None:
    """The payment book (grain ``payment``): order id and amount per row, outside the sales sources."""
    grain = vocab.grains.get("payment")
    if grain is None:
        return
    used = {binding.line_source, binding.header_source, binding.product_source, binding.customer_source,
            *binding.returns_sources}
    books = [s for s in binding.sources.values() if s.name not in used and s.satisfies(grain)]
    books.sort(key=lambda s: ("payment_time" in s.concepts, s.readme_described, s.rows), reverse=True)
    if not books:
        return
    book = books[0]
    if len(books) > 1:
        binding.notes.append(f"other payment books: {[s.name for s in books[1:]]}")
    if "payment_time" not in book.concepts and (column := _payment_time_fallback(con, book)) is not None:
        book.concepts["payment_time"] = ColumnBinding(column, "payment_time", "fallback",
                                                      "only date column of the payment book")
    binding.payment_source = book.name


# In a goods-receipt table (it has a receipt id and no order id) the generic sales concepts mean the
# receipt's own: "Số lượng" is the quantity received, "Đơn giá" the purchase price, "Trạng thái" the
# receipt status. Headers name them alike in sales and purchase exports.
PURCHASE_ALIASES = {"quantity": "purchase_quantity", "unit": "purchase_unit", "unit_price": "purchase_unit_price",
                    "line_amount": "purchase_line_amount", "order_status": "purchase_status",
                    "line_no": "purchase_line_no", "order_date": "purchase_date"}
# Receipt-level concepts a header table (phiếu nhập) gives every line of the receipt.
PURCHASE_HEADER_CONCEPTS = frozenset({"purchase_date", "purchase_status", "supplier", "purchase_total"})
_PURCHASE_MONEY = frozenset({"purchase_unit_price", "purchase_line_amount"})


def _used_sources(binding: GoldBinding) -> set[str | None]:
    return {binding.line_source, binding.header_source, binding.product_source, binding.customer_source,
            binding.payment_source, *binding.returns_sources, *binding.product_attribute_sources}


# A table whose cells are all purchase facts but whose receipt number matched the sales "số phiếu"
# header: its order id is the receipt id (sổ tay nhập hàng: Số phiếu, Ngày nhập, SL nhập, Giá nhập).
_PURCHASE_FACTS = frozenset({"purchase_date", "purchase_quantity", "purchase_unit_price", "purchase_line_amount",
                             "supplier", "purchase_unit"})
# Facts only a sale has; "Thành tiền" / "Đơn giá" (line_amount, unit_price) also head purchase books and are
# renamed by PURCHASE_ALIASES once the table is read as one.
_SALES_FACTS = frozenset({"order_date", "order_datetime", "customer_name", "customer_key", "order_goods_amount"})


def choose_purchase_sources(con: duckdb.DuckDBPyConnection, binding: GoldBinding, vocab: Vocabulary) -> None:
    """Goods-receipt lines, and the receipt list that dates them when the lines carry no date.

    Lines: a receipt-id table (no order id) of grain ``purchase_line`` naming the product; a table with
    prices beats a lot list of the same receipts, then the dated one, then the larger. Header: another
    receipt-id table without quantities that carries receipt-level concepts, the dated one first.
    """
    grain = vocab.grains.get("purchase_line")
    if grain is None:
        return
    used = _used_sources(binding)
    for s in binding.sources.values():
        concepts = set(s.concepts)
        if (s.name not in used and "order_id" in concepts and "purchase_id" not in concepts
                and len(concepts & _PURCHASE_FACTS) >= 2 and not concepts & _SALES_FACTS
                and s.name != binding.line_source):
            s.concepts["purchase_id"] = replace(s.concepts.pop("order_id"), concept="purchase_id")
            binding.notes.append(f"{s.name}: order id read as receipt id (only purchase facts)")
    books = [s for s in binding.sources.values()
             if s.name not in used and "purchase_id" in s.concepts and "order_id" not in s.concepts]
    for s in books:
        for old, new in PURCHASE_ALIASES.items():
            if old in s.concepts and new not in s.concepts:
                s.concepts[new] = replace(s.concepts.pop(old), concept=new)
    lines = [s for s in books if s.satisfies(grain) and {"product_key", "product_name"} & set(s.concepts)]
    lines.sort(key=lambda s: (bool(_PURCHASE_MONEY & set(s.concepts)), "purchase_date" in s.concepts,
                              s.readme_described, s.rows), reverse=True)
    if not lines:
        return
    line = lines[0]
    binding.purchase_line_source = line.name
    if len(lines) > 1:
        binding.notes.append(f"other purchase line tables: {[s.name for s in lines[1:]]}")
    heads = [s for s in books if s is not line and "purchase_quantity" not in s.concepts
             and PURCHASE_HEADER_CONCEPTS & set(s.concepts)]
    heads.sort(key=lambda s: ("purchase_date" in s.concepts, len(PURCHASE_HEADER_CONCEPTS & set(s.concepts)),
                              s.rows), reverse=True)
    if heads:
        head = heads[0]
        binding.purchase_header_source = head.name
        if ("purchase_date" not in line.concepts and "purchase_date" not in head.concepts
                and (column := _payment_time_fallback(con, head)) is not None):
            # a receipt list dated by a bare "Thời gian": its only date column is the receipt date
            head.concepts["purchase_date"] = ColumnBinding(column, "purchase_date", "fallback",
                                                           "only date column of the receipt list")


def choose_delivery_source(binding: GoldBinding, vocab: Vocabulary) -> None:
    """The delivery list (grain ``delivery``): order id and delivery date or batch per row."""
    grain = vocab.grains.get("delivery")
    if grain is None:
        return
    used = _used_sources(binding) | {binding.purchase_line_source, binding.purchase_header_source}
    lists = [s for s in binding.sources.values() if s.name not in used and s.satisfies(grain)
             and "delivery_date" in s.concepts]
    lists.sort(key=lambda s: ("delivery_batch" in s.concepts, s.readme_described, s.rows), reverse=True)
    if lists:
        binding.delivery_source = lists[0].name


def choose_stock_source(binding: GoldBinding, vocab: Vocabulary) -> None:
    """The stock snapshot (grain ``stock``): one row per product with what is on hand at the data end.

    A stock card (thẻ kho: one row per movement, with the voucher's order id) is not a snapshot and is not
    taken; neither is a source already read as sales, purchases or the catalogue.
    """
    grain = vocab.grains.get("stock")
    if grain is None:
        return
    used = _used_sources(binding) | {binding.purchase_line_source, binding.purchase_header_source,
                                     binding.delivery_source}
    snapshots = [s for s in binding.sources.values() if s.name not in used and s.satisfies(grain)
                 and not {"order_id", "purchase_id"} & set(s.concepts)]
    snapshots.sort(key=lambda s: ("product_key" in s.concepts, s.readme_described, s.rows), reverse=True)
    if snapshots:
        binding.stock_source = snapshots[0].name


def choose_unit_source(binding: GoldBinding, vocab: Vocabulary) -> None:
    """The unit list (grain ``unit_conversion``): product, big unit and how many base units it holds."""
    grain = vocab.grains.get("unit_conversion")
    if grain is None:
        return
    used = _used_sources(binding) | {binding.purchase_line_source, binding.purchase_header_source,
                                     binding.delivery_source, binding.stock_source}
    lists = [s for s in binding.sources.values() if s.name not in used and s.satisfies(grain)
             and {"product_key", "product_name"} & set(s.concepts)]
    lists.sort(key=lambda s: ("product_key" in s.concepts, s.readme_described, s.rows), reverse=True)
    if lists:
        binding.unit_source = lists[0].name


def choose_sale_lot_source(binding: GoldBinding, vocab: Vocabulary) -> None:
    """The sales-by-lot list (grain ``sale_lot``): order id, lot and the base units taken from it."""
    grain = vocab.grains.get("sale_lot")
    if grain is None:
        return
    used = _used_sources(binding) | {binding.purchase_line_source, binding.purchase_header_source,
                                     binding.delivery_source, binding.stock_source, binding.unit_source}
    lists = [s for s in binding.sources.values() if s.name not in used and s.satisfies(grain)]
    lists.sort(key=lambda s: (s.readme_described, s.rows), reverse=True)
    if lists:
        binding.sale_lot_source = lists[0].name


def product_concepts(gold: GoldSpec) -> frozenset[str]:
    """Concepts the ``gold_product`` columns are read from."""
    return frozenset(s for col in gold.tables["gold_product"].columns.values() for s in col.sources)


def choose_product_attribute_sources(binding: GoldBinding, gold: GoldSpec) -> None:
    """Product lists besides the catalogue that only add catalogue attributes, keyed by product code.

    A source qualifies when it binds ``product_key``, every concept it binds is a ``gold_product``
    concept (no stock count, purchase or sale), and it brings a concept the catalogue lacks. A stock
    report (``stock_on_hand``) or a purchase line therefore never feeds the catalogue.
    """
    if binding.product_source is None:
        return
    allowed = product_concepts(gold)
    have = set(binding.sources[binding.product_source].concepts)
    for name, s in sorted(binding.sources.items()):
        concepts = set(s.concepts)
        if name == binding.product_source or "product_key" not in concepts or not concepts <= allowed:
            continue
        if concepts - have - {"product_name", "entity_name"}:
            binding.product_attribute_sources.append(name)
            binding.notes.append(f"gold_product attributes {sorted(concepts - have)} from {name}")


def bind_sme(con: duckdb.DuckDBPyConnection, tables: Mapping[str, CleanedTable], loaded: Mapping[str, str],
             doc: ReadmeDoc | None, vocab: Vocabulary, gold: GoldSpec) -> GoldBinding:
    """Discover the gold binding of one SME whose silver tables are already loaded in ``con``."""
    register_vn_functions(con)
    sources = silver_sources(tables, loaded, doc)
    for source in sources.values():
        source.repeated_header_share = vocab.repeated_header_share
    by_db = {loaded[n]: t for n, t in tables.items() if n in loaded}
    for source in sources.values():
        bind_columns(con, source, [by_db[t] for t in source.tables], doc, vocab)
    binding = GoldBinding(sources)
    if doc is not None:
        facts = readme_facts(doc, vocab)
        binding.status_evidence = facts.status_evidence
        binding.data_end_date = facts.data_end_date
        binding.unit_factors = {(fold(u.product), fold(u.big_unit)): u.factor for u in doc.unit_conversions}
    choose_sources(con, binding, vocab, gold)
    choose_product_attribute_sources(binding, gold)
    choose_payment_source(con, binding, vocab)
    choose_purchase_sources(con, binding, vocab)
    choose_delivery_source(binding, vocab)
    choose_stock_source(binding, vocab)
    choose_unit_source(binding, vocab)
    choose_sale_lot_source(binding, vocab)
    return binding


def load_silver(con: duckdb.DuckDBPyConnection, tables: Mapping[str, CleanedTable]) -> dict[str, str]:
    """Load cleaned tables as physical DuckDB tables; returns table name -> DuckDB name."""
    return DuckDBManager.load_tables(con, dict(tables), create_normalized_views=False)
