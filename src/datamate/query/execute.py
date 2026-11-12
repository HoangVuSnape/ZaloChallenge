"""Seam ``execute_metric_query``: metric query + SME gold + as_of + rulebook -> formatted answer or failure."""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import duckdb

from datamate.linking import EntityIndex, EntitySource
from datamate.query.compiler import CompileError, compile_query, time_column, time_dimension
from datamate.query.formatter import FormatError, check_format_rule, format_value
from datamate.query.metric_query import MetricQuery, QueryError, parse_metric_query
from datamate.query.time_labels import Calendar, DateRange, TimeLabelError, resolve_time_label
from datamate.semantic.gold import GoldAvailability, GoldSpec, load_gold
from datamate.semantic.metadata import (
    Measure,
    MetricCatalog,
    RuleStatus,
    check_rules,
    load_metrics,
    load_vocabulary,
)


@dataclass(frozen=True, slots=True)
class Catalogs:
    metrics: MetricCatalog
    gold: GoldSpec

    @classmethod
    def load(cls) -> Catalogs:
        vocab = load_vocabulary()
        return cls(load_metrics(vocab), load_gold(vocab))


@dataclass(slots=True)
class SmeGold:
    """One SME's built gold: the DuckDB connection holding gold tables and cubes, and their availability."""

    con: duckdb.DuckDBPyConnection
    availability: GoldAvailability
    catalogs: Catalogs = field(default_factory=Catalogs.load)
    _index: EntityIndex | None = field(default=None, init=False, repr=False)

    def views(self) -> set[str]:
        rows = self.con.execute("SELECT table_name FROM information_schema.tables").fetchall()
        return {r[0] for r in rows}

    def covered_concepts(self) -> set[str]:
        """Concepts some available gold column reads (directly or through a derivation)."""
        covered: set[str] = set()
        for ref in self.availability.columns:
            column = self.catalogs.gold.column(ref)
            if column is not None and ref.partition(".")[0] in self.availability.tables:
                covered.update(column.sources)
        return covered

    def available_measures(self) -> list[str]:
        """Measures whose cube exists and whose concepts this SME's gold covers (the available catalog)."""
        views, covered = self.views(), self.covered_concepts()
        return [name for name, m in self.catalogs.metrics.measures.items()
                if m.cube in views and any(set(req) <= covered for req in m.requirement_sets())]

    def available_dimensions(self) -> list[str]:
        """Entity dimensions (not time) whose cube exists and whose concepts are covered."""
        views, covered = self.views(), self.covered_concepts()
        return [name for name, d in self.catalogs.metrics.dimensions.items()
                if not d.grains and d.cube in views and set(d.requires) <= covered]

    def entity_index(self) -> EntityIndex:
        if self._index is None:
            sources: list[EntitySource] = []
            for name in self.available_dimensions():
                d = self.catalogs.metrics.dimensions[name]
                sources.append(EntitySource(name, d.cube, d.column))
                if d.code:
                    sources.append(EntitySource(name, d.cube, d.code, is_code=True))
            self._index = EntityIndex.build(self.con, sources)
        return self._index

    def dimension_values(self) -> dict[str, set[str]]:
        index = self.entity_index()
        return {name: index.values(name) for name in self.available_dimensions()}


@dataclass(frozen=True, slots=True)
class Executed:
    answer_type: str
    value: Any
    sql: str
    raw_output: Any
    time_range: DateRange | None


@dataclass(frozen=True, slots=True)
class Failure:
    kind: str           # invalid_query, measure_unavailable, entity_not_linked, ambiguous_entity, rule_changed...
    detail: str
    sql: str | None = None
    time_range: DateRange | None = None

    @property
    def reason(self) -> str:
        return f"{self.kind}: {self.detail}"


def _rule_failure(metrics: MetricCatalog, measure: Measure, query: MetricQuery, rulebook: str) -> Failure | None:
    used = {f"measure.{measure.name}", *(f"predicate.{p}" for p in measure.filters)}
    for term in (measure.numerator, measure.denominator):
        if term is not None:
            used.update(f"predicate.{p}" for p in term.filters)
    used.update(f"dimension.{f.dimension}" for f in query.filters)
    if query.group_by is not None:
        if query.group_by.dimension:
            used.add(f"dimension.{query.group_by.dimension}")
        elif query.group_by.time_grain == "week_mon" and (tdim := time_dimension(metrics, measure.cube)):
            used.add(f"dimension.{tdim.name}")    # weeks start on the weekday the rulebook names
    for key, check in sorted(check_rules(metrics, rulebook).items()):
        if key in used and check.status is not RuleStatus.VERIFIED:
            return Failure(check.status.value, f"{key}: {check.missing_phrases or 'anchor row not found'}")
    return None


def _data_span(con: duckdb.DuckDBPyConnection, cube: str, column: str, as_of: dt.date) -> tuple[str | None, str | None]:
    row = con.execute(f"SELECT MIN({column}), MAX({column}) FROM {cube} WHERE {column} <= ?",
                      [as_of.isoformat()]).fetchone()
    return (None, None) if row is None else (row[0], row[1])


def _grouped_answer(query: MetricQuery, rows: list[tuple[Any, ...]], rulebook: str) -> tuple[str, Any]:
    labels = [str(r[0]) for r in rows]
    if query.output == "top_k":
        check_format_rule("list", rulebook)
        return "list", labels
    atype = "date" if query.group_by is not None and query.group_by.time_grain else "string"
    check_format_rule(atype, rulebook)
    return atype, labels[0]


def execute_metric_query(query: MetricQuery | Mapping[str, Any], gold: SmeGold, as_of_date: dt.date, rulebook: str,
                         calendar: Calendar | None = None) -> Executed | Failure:
    """Validate, resolve time, compile, run and format one metric query. Never raises for bad input."""
    metrics = gold.catalogs.metrics
    try:
        if not isinstance(query, MetricQuery):
            query = parse_metric_query(query, metrics, gold.available_measures(), gold.dimension_values())
        elif query.measure not in gold.available_measures():
            return Failure("measure_unavailable", f"measure {query.measure!r} has no data in this shop")
    except QueryError as err:
        return Failure(err.kind, err.detail)
    measure = metrics.measures[query.measure]
    if failure := _rule_failure(metrics, measure, query, rulebook):
        return failure

    rng: DateRange | None = None
    if query.time is not None:
        column = time_column(metrics, measure.cube)
        if column is None:
            return Failure("invalid_query", f"measure {measure.name!r} takes no time label")
        try:
            rng = resolve_time_label(query.time, as_of_date, rulebook, calendar)
        except TimeLabelError as err:
            return Failure(err.kind, err.detail)
        first, last = _data_span(gold.con, measure.cube, column, as_of_date)
        if first is None or last is None:
            return Failure("empty", f"{measure.cube} has no row up to {as_of_date}", time_range=rng)
        if rng.end.isoformat() < first or (rng.start is not None and rng.start.isoformat() > last):
            return Failure("out_of_data_range", f"{rng.to_dict()} is outside data {first}..{last}", time_range=rng)

    try:
        sql = compile_query(metrics, query, rng, as_of_date)
    except CompileError as err:
        return Failure("invalid_query", str(err), time_range=rng)
    try:
        rows = gold.con.execute(sql).fetchall()
    except duckdb.Error as err:
        return Failure("sql_error", str(err), sql, rng)

    if query.group_by is not None:
        if not rows:
            return Failure("empty", f"no group has a value for {rng.to_dict() if rng else 'all data'}", sql, rng)
        try:
            atype, value = _grouped_answer(query, rows, rulebook)
        except FormatError as err:
            return Failure(err.kind, err.detail, sql, rng)
        return Executed(atype, value, sql, [list(r[:2]) for r in rows], rng)

    raw = rows[0][0] if rows else None
    if raw is None:
        # SUM/COUNT over no row in a period that overlaps the data is a meaningful 0 (rulebook §7);
        # a ratio with an empty denominator has no value.
        if measure.agg.value in {"sum", "count", "count_distinct"}:
            raw = 0
        else:
            return Failure("empty", f"{measure.name} has no value for {rng.to_dict() if rng else 'all data'}", sql, rng)
    try:
        value = format_value(float(raw), measure.answer, rulebook)
    except FormatError as err:
        return Failure(err.kind, err.detail, sql, rng)
    return Executed(measure.answer.type, value, sql, raw, rng)
