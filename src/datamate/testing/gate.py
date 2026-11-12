"""Invariant gate: gold of one SME checked against an independent read of its raw files.

ADR 0003 / gold-cleaning ticket 05. The pipeline (silver -> binding -> gold) runs as it will at
inference; ``raw_oracle`` then reads the raw files of the order-line source on its own and the
gate counts, per invariant, how far gold is from what the raw rows say:

- **I1 rows**: gold lines vs raw item rows, minus total rows, repeated headers and §8 duplicates.
- **I2 codes**: order codes in gold vs the raw cells, verbatim (missing + invented codes).
- **I3 totals**: raw rows that are arithmetic totals of the rows above them but are gold lines.
- **I4 money**: gold line amounts vs the raw amount cells of the expected lines (1 when they differ
  by more than one dong per line).
- **I5 magnitude**: gold line amounts above 1000 times the median line amount.
- **I6 orders** (ticket 10): order codes in ``gold_order`` vs the codes of the raw order header
  (minus repeated headers and daily total rows) and of the raw lines; with no code column, the number
  of synthesised orders vs the dated raw rows.
- **I7 returns** (ticket 10): orders listed in a returns table that gold does not mark returned
  (``tra_hang``, or ``huy`` which outranks it).

Plus ``unlocated`` (raw tables whose bound columns the oracle could not find) and ``crash``.
Every count is 0 on a clean SME; the regression test compares them with a committed baseline.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold import GoldSpec
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.metadata import Vocabulary
from datamate.testing.raw_oracle import (
    LineColumns,
    OrderColumns,
    classify_lines,
    classify_orders,
    magnitude_outliers,
    read_rows,
)

INVARIANTS = ("I1_rows", "I2_codes", "I3_totals", "I4_money", "I5_magnitude", "I6_orders", "I7_returns",
              "unlocated", "crash")
# Cells that name what a row is (item, code): a total label can sit in any of them.
LABELS = ("product_name", "entity_name", "product_key", "order_id")


@dataclass
class GateResult:
    sme: str
    counts: dict[str, int] = field(default_factory=lambda: {k: 0 for k in INVARIANTS})
    detail: dict[str, Any] = field(default_factory=lambda: {})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _raw_tables(folder: Path, tables: dict[str, Any], loaded: dict[str, str],
                db_names: tuple[str, ...]) -> list[tuple[str, Path, str | None]]:
    """(label, file path, sheet / SQLite table) of every silver table in a source."""
    by_db = {loaded[n]: t for n, t in tables.items() if n in loaded}
    out: list[tuple[str, Path, str | None]] = []
    for db in db_names:
        t = by_db[db]
        path = next(iter(sorted(folder.rglob(t.original_file))), folder / t.original_file)
        sheet = None if path.suffix.lower() == ".csv" else t.sheet_name
        out.append((db, path, sheet))
    return out


def gate_sme(folder: Path, vocab: Vocabulary, gold: GoldSpec) -> GateResult:
    """Run the pipeline on one SME folder and count invariant violations."""
    result = GateResult(folder.name)
    try:
        tables = WorkbookCensus.ingest_sme(folder)
        con = duckdb.connect()
        loaded = load_silver(con, tables)
        binding = bind_sme(con, tables, loaded, load_readme(folder), vocab, gold)
        avail = build_gold(con, binding, gold, vocab)
    except Exception as exc:  # noqa: BLE001 - a crash is a gate result, not a test error
        result.counts["crash"] = 1
        result.detail["crash"] = f"{type(exc).__name__}: {exc}"[:300]
        return result
    try:
        total = vocab.conventions.get("total_row")
        share = vocab.repeated_header_share
        line_ids: set[str] | None = None
        if "gold_order_line" in avail.tables and binding.line_source is not None:
            line_ids = _gate_lines(con, folder, tables, loaded, binding, avail, total, share, result)
        else:
            result.detail["lines_skipped"] = "no gold_order_line"
        if "gold_order" in avail.tables:
            _gate_orders(con, folder, tables, loaded, binding, line_ids, total, share, result)
        return result
    finally:
        con.close()


def _read(folder: Path, tables: dict[str, Any], loaded: dict[str, str], names: tuple[str, ...],
          result: GateResult) -> list[tuple[str, list[list[Any]]]]:
    raw = []
    for label, path, sheet in _raw_tables(folder, tables, loaded, names):
        try:
            raw.append((label, read_rows(path, sheet)))
        except Exception as exc:  # noqa: BLE001
            result.detail.setdefault("read_errors", []).append(f"{label}: {type(exc).__name__}")
    return raw


def _gate_lines(con: duckdb.DuckDBPyConnection, folder: Path, tables: dict[str, Any], loaded: dict[str, str],
                binding: Any, avail: Any, total: Any, share: float | None, result: GateResult) -> set[str] | None:
    """I1-I5 on the order-line source; returns the raw order codes of the lines when every table was read."""
    line = binding.sources[binding.line_source]
    amount_kind = avail.columns.get("gold_order_line.line_amount")
    cols = LineColumns(
        items=tuple(c for k in LABELS if k != "order_id" and (c := line.col(k))),
        quantity=line.col("quantity"), order_id=line.col("order_id"), order_date=line.col("order_date"),
        amount=line.col("line_amount") if amount_kind is not None and amount_kind.kind == "from" else None)
    oracle = classify_lines(_read(folder, tables, loaded, line.tables, result), cols, total, share)

    row = con.execute("""SELECT COUNT(*), COALESCE(SUM(line_amount), 0),
                         COUNT(*) FILTER (WHERE order_id_synthetic) FROM gold_order_line""").fetchone()
    assert row is not None
    gold_lines, gold_amount, synthetic = int(row[0]), float(row[1]), int(row[2])
    gold_ids = {r[0] for r in con.execute(
        "SELECT DISTINCT order_id FROM gold_order_line WHERE NOT COALESCE(order_id_synthetic, FALSE)").fetchall()}
    amounts = [r[0] for r in con.execute("SELECT line_amount FROM gold_order_line").fetchall()]

    result.counts["unlocated"] += len(oracle.tables_unlocated)
    if oracle.tables_read:
        result.counts["I1_rows"] = abs(gold_lines - oracle.expected_lines)
        if cols.order_id:
            result.counts["I2_codes"] = len(oracle.order_ids - gold_ids) + len(gold_ids - oracle.order_ids)
        if oracle.total_amounts:
            kept = con.execute(
                "SELECT COUNT(*) FROM gold_order_line WHERE (quantity IS NULL OR quantity = 0) "
                f"AND line_amount IN ({', '.join(str(round(a)) for a in oracle.total_amounts)})").fetchone()
            result.counts["I3_totals"] = int(kept[0]) if kept else 0
        if cols.amount and not oracle.tables_unlocated:
            result.counts["I4_money"] = int(abs(gold_amount - oracle.amount_sum) > max(1.0, gold_lines))
    result.counts["I5_magnitude"] = magnitude_outliers([a for a in amounts if a is not None])
    result.detail.update(
        gold_lines=gold_lines, expected_lines=oracle.expected_lines, synthetic_ids=synthetic,
        gold_amount=gold_amount, raw_amount=round(oracle.amount_sum, 2), amount_unparsed=oracle.amount_unparsed,
        data_rows=oracle.data_rows, repeated_headers=oracle.repeated_headers, label_totals=oracle.label_totals,
        arithmetic_totals=oracle.arithmetic_totals, itemless=oracle.itemless, duplicates=oracle.duplicates,
        unlocated=oracle.tables_unlocated,
        missing_ids=sorted(oracle.order_ids - gold_ids)[:5], invented_ids=sorted(gold_ids - oracle.order_ids)[:5])
    if not oracle.tables_read or oracle.tables_unlocated:
        return None
    return oracle.order_ids if cols.order_id else set()


def _order_columns(source: Any) -> OrderColumns:
    return OrderColumns(
        order_id=source.col("order_id"),
        labels=tuple(c for k in LABELS if k != "order_id" and (c := source.col(k))),
        order_date=source.col("order_date") or source.col("order_datetime"),
        amount=source.col("order_total_payable") or source.col("order_goods_amount"))


def _gate_orders(con: duckdb.DuckDBPyConnection, folder: Path, tables: dict[str, Any], loaded: dict[str, str],
                 binding: Any, line_ids: set[str] | None, total: Any, share: float | None,
                 result: GateResult) -> None:
    """I6 on the order header (codes, or one order per dated row) and I7 on the returns lists."""
    status = dict(con.execute("SELECT order_id, status FROM gold_order").fetchall())
    syn_row = con.execute("SELECT COUNT(*) FILTER (WHERE order_id_synthetic) FROM gold_order").fetchone()
    synthetic = int(syn_row[0]) if syn_row else 0
    real_ids = {r[0] for r in con.execute(
        "SELECT order_id FROM gold_order WHERE NOT COALESCE(order_id_synthetic, FALSE)").fetchall()}
    header = binding.sources[binding.header_source] if binding.header_source else None
    if header is not None:
        cols = _order_columns(header)
        oh = classify_orders(_read(folder, tables, loaded, header.tables, result), cols, total, share)
        result.counts["unlocated"] += len(oh.tables_unlocated)
        result.detail.update(
            header_rows=oh.data_rows, header_repeated=oh.repeated_headers, header_label_totals=oh.label_totals,
            header_arithmetic_totals=oh.arithmetic_totals, header_no_id=oh.no_id, expected_orders=oh.orders,
            gold_orders=len(status), header_unlocated=oh.tables_unlocated)
        if oh.tables_read and not oh.tables_unlocated:
            if cols.order_id is None:
                result.counts["I6_orders"] = abs(synthetic - oh.orders)
            elif binding.line_source is None or line_ids is not None:
                expected = oh.order_ids | (line_ids or set())
                result.counts["I6_orders"] = len(expected - real_ids) + len(real_ids - expected)
                result.detail.update(missing_orders=sorted(expected - real_ids)[:5],
                                     invented_orders=sorted(real_ids - expected)[:5])
    returned_ok = {"tra_hang", "huy"}
    for name in binding.returns_sources:
        source = binding.sources[name]
        cols = _order_columns(source)
        orr = classify_orders(_read(folder, tables, loaded, source.tables, result), cols, total, share)
        result.counts["unlocated"] += len(orr.tables_unlocated)
        wrong = sorted(oid for oid in orr.order_ids if oid in status and status[oid] not in returned_ok)
        result.counts["I7_returns"] += len(wrong)
        result.detail.setdefault("returns", []).append(
            {"source": name, "ids": len(orr.order_ids), "in_gold": sum(1 for o in orr.order_ids if o in status),
             "not_returned": wrong[:5]})


def gate_split(data_dir: Path, vocab: Vocabulary, gold: GoldSpec) -> list[GateResult]:
    """``gate_sme`` for every business folder under ``data_dir``."""
    logging.disable(logging.CRITICAL)
    try:
        return [gate_sme(f, vocab, gold) for f in sorted(p for p in data_dir.iterdir() if p.is_dir())]
    finally:
        logging.disable(logging.NOTSET)


def regressions(results: list[GateResult], baseline: dict[str, dict[str, int]]) -> dict[str, dict[str, tuple[int, int]]]:
    """Counts above the baseline, as ``{sme: {invariant: (baseline, now)}}``."""
    worse: dict[str, dict[str, tuple[int, int]]] = {}
    for r in results:
        base = baseline.get(r.sme, {})
        for k, v in r.counts.items():
            if v > base.get(k, 0):
                worse.setdefault(r.sme, {})[k] = (base.get(k, 0), v)
    return worse
