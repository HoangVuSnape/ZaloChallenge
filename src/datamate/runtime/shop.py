"""Build one SME's gold from its ``/data/data/<business_id>/`` folder: census -> silver -> binding -> gold -> cubes."""

from __future__ import annotations

from pathlib import Path

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.query import Catalogs, SmeGold
from datamate.semantic.absence import data_evidence
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import (
    build_cube_sales,
    build_debt_cubes,
    build_fact_cubes,
    build_master_cubes,
    build_stock_cubes,
)


def build_sme_gold(folder: Path, catalogs: Catalogs) -> SmeGold:
    """In-memory DuckDB holding the shop's gold tables and cubes; reads ``folder`` only (read-only /data)."""
    if catalogs.vocabulary is None:
        raise ValueError("catalogs need the vocabulary to bind a shop")
    tables = WorkbookCensus.ingest_sme(folder)
    con = duckdb.connect()
    loaded = load_silver(con, tables)
    readme = load_readme(folder)
    binding = bind_sme(con, tables, loaded, readme, catalogs.vocabulary, catalogs.gold)
    avail = build_gold(con, binding, catalogs.gold, catalogs.vocabulary)
    _ = build_cube_sales(con, avail, catalogs.metrics)
    _ = build_master_cubes(con, avail)
    _ = build_fact_cubes(con, avail)
    _ = build_debt_cubes(con, avail)
    _ = build_stock_cubes(con, avail)
    return SmeGold(con, avail, catalogs, data_evidence(binding, readme, catalogs.vocabulary))
