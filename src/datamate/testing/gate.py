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
from datamate.testing.raw_oracle import LineColumns, classify_lines, magnitude_outliers, read_rows

INVARIANTS = ("I1_rows", "I2_codes", "I3_totals", "I4_money", "I5_magnitude", "unlocated", "crash")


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
        if "gold_order_line" not in avail.tables or binding.line_source is None:
            result.detail["skipped"] = "no gold_order_line"
            return result
        line = binding.sources[binding.line_source]
        amount_kind = avail.columns.get("gold_order_line.line_amount")
        cols = LineColumns(
            items=tuple(c for k in ("product_name", "entity_name", "product_key") if (c := line.col(k))),
            quantity=line.col("quantity"), order_id=line.col("order_id"), order_date=line.col("order_date"),
            amount=line.col("line_amount") if amount_kind is not None and amount_kind.kind == "from" else None)
        raw = []
        for label, path, sheet in _raw_tables(folder, tables, loaded, line.tables):
            try:
                raw.append((label, read_rows(path, sheet)))
            except Exception as exc:  # noqa: BLE001
                result.detail.setdefault("read_errors", []).append(f"{label}: {type(exc).__name__}")
        total = vocab.conventions.get("total_row")
        oracle = classify_lines(raw, cols, total, vocab.repeated_header_share)

        row = con.execute("""SELECT COUNT(*), COALESCE(SUM(line_amount), 0),
                             COUNT(*) FILTER (WHERE order_id LIKE 'line-%') FROM gold_order_line""").fetchone()
        assert row is not None
        gold_lines, gold_amount, synthetic = int(row[0]), float(row[1]), int(row[2])
        gold_ids = {r[0] for r in con.execute(
            "SELECT DISTINCT order_id FROM gold_order_line WHERE order_id NOT LIKE 'line-%'").fetchall()}
        amounts = [r[0] for r in con.execute("SELECT line_amount FROM gold_order_line").fetchall()]

        result.counts["unlocated"] = len(oracle.tables_unlocated)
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
        return result
    finally:
        con.close()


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
