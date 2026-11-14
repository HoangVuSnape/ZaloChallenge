"""Synthetic SME gold, rulebook and fake model shared by the answer-path tests (ADR 0004)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import duckdb

from datamate.query import Catalogs, SmeGold
from datamate.semantic.gold import ColumnSource, GoldAvailability
from datamate.semantic.gold_cubes import build_cube_sales, build_master_cubes

CATALOGS = Catalogs.load()
RULEBOOK = (Path(__file__).resolve().parent / "fixtures" / "rulebook_synthetic.md").read_text(encoding="utf-8")


def sme_gold(statements: list[str], tables: set[str], catalogs: Catalogs = CATALOGS) -> SmeGold:
    """Run the CREATE TABLE statements, mark every column of ``tables`` available and build the cubes."""
    con = duckdb.connect()
    for sql in statements:
        _ = con.execute(sql)
    columns = {ref: ColumnSource("from", ref) for t in tables
               for ref in (c.ref for c in catalogs.gold.tables[t].columns.values())}
    avail = GoldAvailability(columns, frozenset(tables))
    _ = build_cube_sales(con, avail, catalogs.metrics)
    _ = build_master_cubes(con, avail)
    return SmeGold(con, avail, catalogs)


class FakeModel:
    """Returns a fixed metric query (or raw text) and records what it was asked."""

    def __init__(self, output: Mapping[str, Any] | str) -> None:
        self.output = output
        self.prompts: list[str] = []
        self.schemas: list[Mapping[str, Any]] = []

    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        self.prompts.append(prompt)
        self.schemas.append(schema)
        return self.output if isinstance(self.output, str) else json.dumps(self.output, ensure_ascii=False)


def query(measure: str, time: Mapping[str, Any] | None = None, reasoning: str = "r") -> dict[str, Any]:
    return {"reasoning": reasoning, "measure": measure, "time": dict(time) if time else None, "output": "value"}
