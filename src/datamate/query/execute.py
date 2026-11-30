"""Seam ``execute_metric_query``: metric query + SME gold + as_of + rulebook -> formatted answer or failure."""

from __future__ import annotations

import dataclasses
import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import duckdb

from datamate.linking import EntityIndex, EntitySource
from datamate.query.compiler import ALIAS, CompileError, compile_query, filter_sql, time_column, time_dimension
from datamate.query.formatter import (
    PERCENT_CHANGE,
    RATIO,
    FormatError,
    check_compare_rule,
    check_format_rule,
    format_value,
)
from datamate.query.metric_query import (
    ADDITIVE_AGGS,
    NUMERIC_COMPARE_OPS,
    MetricQuery,
    QueryError,
    parse_metric_query,
)
from datamate.query.time_labels import (
    Calendar,
    DateRange,
    TimeLabelError,
    resolve_compared_period,
    resolve_time_label,
)
from datamate.semantic.absence import DataEvidence
from datamate.semantic.gold import GoldAvailability, GoldSpec, load_gold
from datamate.semantic.metadata import (
    Aggregation,
    AnswerFormat,
    Dimension,
    Measure,
    MetricCatalog,
    Predicate,
    RuleStatus,
    Vocabulary,
    check_rules,
    sql_columns,
    load_metrics,
    load_vocabulary,
)

COUNT = AnswerFormat("number", 0, "half_even")


@dataclass(frozen=True, slots=True)
class Catalogs:
    metrics: MetricCatalog
    gold: GoldSpec
    vocabulary: Vocabulary | None = None

    @classmethod
    def load(cls) -> Catalogs:
        vocab = load_vocabulary()
        return cls(load_metrics(vocab), load_gold(vocab), vocab)


# Vocabulary concepts that only structure tables; a question never needs them.
STRUCTURAL_CONCEPTS = frozenset({"empty_column", "line_no", "purchase_line_no"})


@dataclass(slots=True)
class SmeGold:
    """One SME's built gold: the DuckDB connection holding gold tables and cubes, and their availability.

    ``evidence`` (binding and README traces of each concept) lets an absence claim become
    ``unanswerable``; without it every claim abstains.
    """

    con: duckdb.DuckDBPyConnection
    availability: GoldAvailability
    catalogs: Catalogs = field(default_factory=Catalogs.load)
    evidence: DataEvidence | None = None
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

    def absent_concepts(self) -> list[str]:
        """Vocabulary concepts this shop's gold does not cover: what an absence claim may name."""
        vocab = self.catalogs.vocabulary
        if vocab is None or self.evidence is None:
            return []       # nothing to check a claim against: do not offer it
        covered = self.covered_concepts() | (self.evidence.bound if self.evidence else frozenset())
        return sorted(set(vocab.concepts) - covered - STRUCTURAL_CONCEPTS)

    def available_measures(self) -> list[str]:
        """Measures whose cube exists and whose concepts this SME's gold covers (the available catalog)."""
        views, covered = self.views(), self.covered_concepts()
        measures = self.catalogs.metrics.measures

        def computable(m: Measure) -> bool:
            if m.parts:
                return all(computable(measures[p]) for p in m.parts)
            return m.cube in views and any(set(req) <= covered for req in m.requirement_sets())

        return [name for name, m in measures.items() if computable(m)]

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
                # rows the dimension excludes (walk-in customers, service fee) are no members: not linkable
                where = " AND ".join(f"NOT COALESCE({p.sql}, FALSE)" for p in self._exclusions(d)) or None
                sources.append(EntitySource(name, d.cube, d.column, member=d.member, where=where,
                                            labels=d.labels or None))
                if d.code:
                    sources.append(EntitySource(name, d.cube, d.code, is_code=True, member=d.member, where=where))
            self._index = EntityIndex.build(self.con, sources)
        return self._index

    def _exclusions(self, d: Dimension) -> list[Predicate]:
        """The dimension's ``exclude`` predicates the linking index can evaluate: no as-of date, and every
        column present in the dimension's cube (others are skipped, the compiler refuses them anyway)."""
        cube = self.catalogs.metrics.cubes[d.cube]
        out: list[Predicate] = []
        for name in d.exclude:
            p = self.catalogs.metrics.predicates[name]
            if ":as_of_date" not in p.sql and sql_columns(p.sql) <= cube.columns:
                out.append(p)
        return out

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
    data_absence: bool = False   # rulebook §7: the data cannot answer (unanswerable), not a pipeline doubt
    dimension: str | None = None # entity_not_linked: the dimension whose value linking did not offer

    @property
    def reason(self) -> str:
        return f"{self.kind}: {self.detail}"


def _rule_failure(metrics: MetricCatalog, measure: Measure, query: MetricQuery, rulebook: str) -> Failure | None:
    used: set[str] = set()
    for m in (measure, *(metrics.measures[v.measure] for v in query.value_filters)):
        used.update({f"measure.{m.name}", *(f"predicate.{p}" for p in m.filters)})
        for term in (m.numerator, m.denominator):
            if term is not None:
                used.update(f"predicate.{p}" for p in term.filters)
    used.update(f"dimension.{f.dimension}" for f in query.filters)
    if query.group_by is not None:
        if query.group_by.dimension:
            used.add(f"dimension.{query.group_by.dimension}")
            used.update(f"predicate.{p}" for p in metrics.dimensions[query.group_by.dimension].exclude)
        elif query.group_by.time_grain == "week_mon" and (tdim := time_dimension(metrics, measure.cube)):
            used.add(f"dimension.{tdim.name}")    # weeks start on the weekday the rulebook names
    for key, check in sorted(check_rules(metrics, rulebook).items()):
        if key in used and check.status is not RuleStatus.VERIFIED:
            return Failure(check.status.value, f"{key}: {check.missing_phrases or 'anchor row not found'}")
    return None


def _unreachable_filter(gold: SmeGold, measure: Measure, query: MetricQuery) -> Failure | None:
    """A filter on another cube's dimension that reaches no row of the measure's cube at all is a broken
    link (e.g. sales lines without the product code the master table is keyed on), not a true 0."""
    metrics = gold.catalogs.metrics
    members = (*query.filters, *((query.compare.member,) if query.compare and query.compare.member else ()))
    for f in members:
        if metrics.dimensions[f.dimension].cube == measure.cube:
            continue
        try:
            sql = f"SELECT 1 FROM {measure.cube} AS {ALIAS} WHERE {filter_sql(metrics, measure, f)} LIMIT 1"
            if not gold.con.execute(sql).fetchall():
                return Failure("filter_unreachable", f"{f.dimension} = {f.value!r} matches no row of {measure.cube}",
                               sql)
        except CompileError as err:
            return Failure("invalid_query", str(err))
        except duckdb.Error as err:
            return Failure("sql_error", str(err))
    return None


def _data_span(con: duckdb.DuckDBPyConnection, cube: str, column: str, as_of: dt.date) -> tuple[str | None, str | None]:
    row = con.execute(f"SELECT MIN({column}), MAX({column}) FROM {cube} WHERE {column} <= ?",
                      [as_of.isoformat()]).fetchone()
    return (None, None) if row is None else (row[0], row[1])


def _overlaps(a: DateRange, b: DateRange) -> bool:
    a_start = a.start or dt.date.min
    b_start = b.start or dt.date.min
    return a_start <= b.end and b_start <= a.end


def _span_failure(gold: SmeGold, measure: Measure, rng: DateRange, as_of: dt.date) -> Failure | None:
    """Rulebook §7: a period entirely outside the shop's data is not 0."""
    column = time_column(gold.catalogs.metrics, measure.cube)
    assert column is not None
    if gold.catalogs.metrics.cubes[measure.cube].state:
        rng = DateRange(None, rng.end)    # a state is read at the period's last day, from the start of data
    first, last = _data_span(gold.con, measure.cube, column, as_of)
    if first is None or last is None:
        return Failure("empty", f"{measure.cube} has no row up to {as_of}", time_range=rng)
    if rng.end.isoformat() < first or (rng.start is not None and rng.start.isoformat() > last):
        # §7: a period wholly outside the shop's dates is not 0, the question cannot be answered. A period
        # that starts after today is more likely a misread time label than a question about the future.
        future = rng.start is not None and rng.start > as_of
        return Failure("out_of_data_range", f"{rng.to_dict()} is outside data {first}..{last}", time_range=rng,
                       data_absence=not future)
    return None


def _grouped_answer(query: MetricQuery, rows: list[tuple[Any, ...]], rulebook: str,
                    display: Mapping[str, str] | None = None, measure: Measure | None = None) -> tuple[str, Any]:
    """``display``: the grouped dimension's answer labels for coded members (``size_l`` -> "Size L").

    A measure with ``answer.ranked_table`` answers top_k as a table: the grouped dimension, then the value
    (rulebook §9 ``table``, e.g. columns ``khach_hang``, ``so_tien_no``).
    """
    display = display or {}
    labels = [display.get(str(r[0]), str(r[0])) for r in rows]
    if (query.output == "top_k" and measure is not None and measure.answer.ranked_table
            and query.group_by is not None and query.group_by.dimension):
        check_format_rule("table", rulebook)
        values = [format_value(float(r[1]), measure.answer, rulebook) for r in rows]
        return "table", {"columns": [query.group_by.dimension, measure.answer.ranked_table],
                         "rows": [[label, value] for label, value in zip(labels, values)]}
    if query.output == "top_k":
        check_format_rule("list", rulebook)
        return "list", labels
    atype = "date" if query.group_by is not None and query.group_by.time_grain else "string"
    check_format_rule(atype, rulebook)
    return atype, labels[0]


@dataclass(frozen=True, slots=True)
class _Scalar:
    value: float
    sql: str


def _scalar(gold: SmeGold, query: MetricQuery, rng: DateRange | None, as_of: dt.date) -> _Scalar | Failure:
    """Raw value of ``query`` compiled as output ``value`` (also each side of compare / share_of_total)."""
    metrics = gold.catalogs.metrics
    measure = metrics.measures[query.measure]
    plain = dataclasses.replace(query, output="value", group_by=None, k=None, compare=None, having=None, trend=None)
    sql: str | None = None
    try:
        sql = compile_query(metrics, plain, rng, as_of)
        rows = gold.con.execute(sql).fetchall()
    except CompileError as err:
        return Failure("invalid_query", str(err), time_range=rng)
    except duckdb.Error as err:
        return Failure("sql_error", str(err), sql, rng)
    raw = rows[0][0] if rows else None
    if raw is None:
        # SUM/COUNT over no row in a period that overlaps the data is a meaningful 0 (rulebook §7);
        # a ratio with an empty denominator has no value.
        if measure.agg.value not in ADDITIVE_AGGS:
            return Failure("empty", f"{measure.name} has no value for {rng.to_dict() if rng else 'all data'}",
                           sql, rng)
        raw = 0
    return _Scalar(float(raw), sql)


def _compare(gold: SmeGold, query: MetricQuery, rng: DateRange | None, as_of: dt.date, rulebook: str,
             calendar: Calendar | None) -> Executed | Failure:
    """Two sides: the asked one (the query itself) and the compared one (another period or member)."""
    metrics = gold.catalogs.metrics
    measure = metrics.measures[query.measure]
    cmp = query.compare
    assert cmp is not None
    other, other_rng = query, rng
    labels: tuple[str, str] = ("", "")
    if cmp.member is not None:
        dim = metrics.dimensions[cmp.member.dimension]
        asked = next(f for f in query.filters if f.dimension == dim.name)
        other = dataclasses.replace(query, filters=tuple(cmp.member if f is asked else f for f in query.filters))
        labels = (asked.value, cmp.member.value)
        # Rulebook §2 "So ca chiều với ca sáng: mốc là ca sáng": the baseline member is the compared side.
        if dim.compare_base is not None and cmp.op in NUMERIC_COMPARE_OPS and asked.value == dim.compare_base:
            query, other, labels = other, query, (labels[1], labels[0])
        labels = (dim.labels.get(labels[0], labels[0]), dim.labels.get(labels[1], labels[1]))
    else:
        assert query.time is not None and rng is not None
        try:
            other_rng = resolve_compared_period(query.time, rng, cmp, as_of, rulebook, calendar)
        except TimeLabelError as err:
            return Failure(err.kind, err.detail, time_range=rng)
        if _overlaps(rng, other_rng):
            # Two periods of one comparison never share a day: an overlap is a mislabelled query
            # (e.g. the asked period spanning both months), whose number would be wrong.
            return Failure("invalid_query", f"asked period {rng.to_dict()} overlaps the compared period "
                           f"{other_rng.to_dict()}", time_range=rng)
        if failure := _span_failure(gold, measure, other_rng, as_of):
            return Failure(failure.kind, f"compared period: {failure.detail}", time_range=rng,
                           data_absence=failure.data_absence)
    a = _scalar(gold, query, rng, as_of)
    if isinstance(a, Failure):
        return a
    b = _scalar(gold, other, other_rng, as_of)
    if isinstance(b, Failure):
        return b
    sql = f"{a.sql};\n{b.sql}"
    raw = {"asked": a.value, "compared": b.value,
           "compared_range": other_rng.to_dict() if other_rng else None, "labels": list(labels)}
    try:
        check_compare_rule(cmp.op, rulebook)
        match cmp.op:
            case "difference":
                value = format_value(a.value - b.value, measure.answer, rulebook)
                return Executed(measure.answer.type, value, sql, raw, rng)
            case "pct_change" | "ratio":
                if b.value == 0:
                    return Failure("zero_base", f"compared side is 0, {cmp.op} is undefined", sql, rng)
                if cmp.op == "pct_change":
                    value = format_value((a.value - b.value) / b.value, PERCENT_CHANGE, rulebook)
                    return Executed("percent", value, sql, raw, rng)
                return Executed("number", format_value(a.value / b.value, RATIO, rulebook), sql, raw, rng)
            case "is_higher":
                check_format_rule("boolean", rulebook)
                return Executed("boolean", a.value > b.value, sql, raw, rng)
            case _:  # which_higher
                check_format_rule("string", rulebook)
                if a.value == b.value:
                    return Failure("tie", f"both sides equal {a.value}", sql, rng)
                return Executed("string", labels[0] if a.value > b.value else labels[1], sql, raw, rng)
    except FormatError as err:
        return Failure(err.kind, err.detail, sql, rng)


def _share(gold: SmeGold, query: MetricQuery, rng: DateRange | None, as_of: dt.date,
           rulebook: str) -> Executed | Failure:
    """Numerator: the filtered query; denominator: the whole shop, same measure and period."""
    num = _scalar(gold, query, rng, as_of)
    if isinstance(num, Failure):
        return num
    den = _scalar(gold, dataclasses.replace(query, filters=(), value_filters=()), rng, as_of)
    if isinstance(den, Failure):
        return den
    sql = f"{num.sql};\n{den.sql}"
    if den.value == 0:
        return Failure("zero_base", "the period's total is 0", sql, rng)
    try:
        value = format_value(num.value / den.value, PERCENT_CHANGE, rulebook)
    except FormatError as err:
        return Failure(err.kind, err.detail, sql, rng)
    return Executed("percent", value, sql, {"part": num.value, "total": den.value}, rng)


def _series_labels(grain: str, rng: DateRange) -> list[str] | None:
    """Every period label of ``grain`` tiling ``rng`` exactly, or None when ``rng`` cuts a period."""
    assert rng.start is not None
    one_day = dt.timedelta(days=1)
    if grain == "day":
        return [(rng.start + i * one_day).isoformat() for i in range((rng.end - rng.start).days + 1)]
    if grain == "week_mon":
        if rng.start.weekday() != 0 or rng.end.weekday() != 6:
            return None
        return [(rng.start + 7 * i * one_day).isoformat() for i in range(((rng.end - rng.start).days + 1) // 7)]
    if rng.start.day != 1 or (rng.end + one_day).day != 1:
        return None
    out: list[str] = []
    day = rng.start
    while day <= rng.end:
        out.append(day.strftime("%Y-%m"))
        day = dt.date(day.year + (day.month == 12), day.month % 12 + 1, 1)
    return out


def _series_values(query: MetricQuery, rows: list[tuple[Any, ...]], rng: DateRange | None, as_of: dt.date,
                   sql: str) -> list[float] | Failure:
    """The value of every whole period of the range, in time order; a missing or unfinished period abstains."""
    assert query.group_by is not None and query.group_by.time_grain is not None
    if rng is None or rng.start is None:
        return Failure("invalid_query", f"{query.output} needs a bounded period", sql, rng)
    if rng.end > as_of:
        return Failure("partial_period", f"series ends after today {as_of}", sql, rng)
    expected = _series_labels(query.group_by.time_grain, rng)
    if expected is None or len(expected) < 2:
        return Failure("invalid_query", f"{rng.to_dict()} is not two or more whole {query.group_by.time_grain}s",
                       sql, rng)
    labels = [str(r[0]) for r in rows]
    if labels != expected:
        return Failure("incomplete_series", f"periods with a value {labels} != {expected}", sql, rng)
    return [float(r[1]) for r in rows]


def _series(query: MetricQuery, measure: Measure, rows: list[tuple[Any, ...]], rng: DateRange | None,
            as_of: dt.date, sql: str, rulebook: str) -> Executed | Failure:
    """The measure of each period (``doanh thu từng tháng``), oldest first, as a list of numbers."""
    values = _series_values(query, rows, rng, as_of, sql)
    if isinstance(values, Failure):
        return values
    try:
        out = [format_value(v, measure.answer, rulebook) for v in values]
        check_format_rule("list", rulebook)
    except FormatError as err:
        return Failure(err.kind, err.detail, sql, rng)
    return Executed("list", out, sql, [list(r) for r in rows], rng)


def _monotonic(query: MetricQuery, rows: list[tuple[Any, ...]], rng: DateRange | None, as_of: dt.date,
               sql: str, rulebook: str) -> Executed | Failure:
    """Strictly increasing / decreasing over every period of the range; a missing period abstains."""
    values = _series_values(query, rows, rng, as_of, sql)
    if isinstance(values, Failure):
        return values
    pairs = list(zip(values, values[1:]))
    ok = all(b > a for a, b in pairs) if query.trend == "increasing" else all(b < a for a, b in pairs)
    try:
        check_format_rule("boolean", rulebook)
    except FormatError as err:
        return Failure(err.kind, err.detail, sql, rng)
    return Executed("boolean", ok, sql, [list(r) for r in rows], rng)


def _having(query: MetricQuery, rows: list[tuple[Any, ...]], rng: DateRange | None, sql: str,
            rulebook: str) -> Executed | Failure:
    assert query.having is not None
    hits, members = (int(rows[0][0]), int(rows[0][1])) if rows else (0, 0)
    raw = {"hits": hits, "members": members}
    try:
        if query.having.as_share:
            if members == 0:
                return Failure("zero_base", "no member has a value in the period", sql, rng)
            return Executed("percent", format_value(hits / members, PERCENT_CHANGE, rulebook), sql, raw, rng)
        return Executed("number", format_value(float(hits), COUNT, rulebook), sql, raw, rng)
    except FormatError as err:
        return Failure(err.kind, err.detail, sql, rng)


def _bundle(gold: SmeGold, query: MetricQuery, measure: Measure, rng: DateRange | None, as_of: dt.date,
            rulebook: str) -> Executed | Failure:
    """A bundle measure (``[nợ thêm, trả nợ]``): every part as a ``value`` over the same filters and
    period, in ``parts`` order. Only ``value`` makes sense for a list of several measures."""
    if query.output != "value" or query.group_by is not None or query.compare is not None:
        return Failure("invalid_query", f"{measure.name!r} answers a list of values: output must be value",
                       time_range=rng)
    metrics = gold.catalogs.metrics
    values: list[int | float] = []
    sqls: list[str] = []
    raws: list[float] = []
    for name in measure.parts:
        part = metrics.measures[name]
        if rng is not None and time_column(metrics, part.cube) is None:
            return Failure("invalid_query", f"part {name!r} takes no time label", time_range=rng)
        scalar = _scalar(gold, dataclasses.replace(query, measure=name), rng, as_of)
        if isinstance(scalar, Failure):
            return scalar
        try:
            values.append(format_value(scalar.value, part.answer, rulebook))
        except FormatError as err:
            return Failure(err.kind, err.detail, scalar.sql, rng)
        sqls.append(scalar.sql)
        raws.append(scalar.value)
    try:
        check_format_rule("list", rulebook)
    except FormatError as err:
        return Failure(err.kind, err.detail, ";\n".join(sqls), rng)
    return Executed("list", values, ";\n".join(sqls), raws, rng)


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
    if failure := _rule_failure(metrics, measure, query, rulebook) or _unreachable_filter(gold, measure, query):
        return failure

    rng: DateRange | None = None
    if query.time is not None:
        if time_column(metrics, measure.cube) is None:
            return Failure("invalid_query", f"measure {measure.name!r} takes no time label")
        try:
            rng = resolve_time_label(query.time, as_of_date, rulebook, calendar)
        except TimeLabelError as err:
            return Failure(err.kind, err.detail)
        if failure := _span_failure(gold, measure, rng, as_of_date):
            return failure

    if measure.agg is Aggregation.BUNDLE:
        return _bundle(gold, query, measure, rng, as_of_date, rulebook)
    if query.output == "compare":
        return _compare(gold, query, rng, as_of_date, rulebook, calendar)
    if query.output == "share_of_total":
        return _share(gold, query, rng, as_of_date, rulebook)
    if query.output == "value":
        scalar = _scalar(gold, query, rng, as_of_date)
        if isinstance(scalar, Failure):
            return scalar
        try:
            value = format_value(scalar.value, measure.answer, rulebook)
        except FormatError as err:
            return Failure(err.kind, err.detail, scalar.sql, rng)
        return Executed(measure.answer.type, value, scalar.sql, scalar.value, rng)

    try:
        sql = compile_query(metrics, query, rng, as_of_date)
    except CompileError as err:
        return Failure("invalid_query", str(err), time_range=rng)
    try:
        rows = gold.con.execute(sql).fetchall()
    except duckdb.Error as err:
        return Failure("sql_error", str(err), sql, rng)
    if query.output == "having_count":
        return _having(query, rows, rng, sql, rulebook)
    if query.output == "unsold_count":
        count = int(rows[0][0]) if rows and rows[0][0] is not None else 0
        return Executed("number", count, sql, count, rng)
    if query.output == "is_monotonic":
        return _monotonic(query, rows, rng, as_of_date, sql, rulebook)
    if query.output == "series":
        return _series(query, measure, rows, rng, as_of_date, sql, rulebook)
    if not rows:
        return Failure("empty", f"no group has a value for {rng.to_dict() if rng else 'all data'}", sql, rng)
    try:
        grouped = query.group_by.dimension if query.group_by is not None else None
        display = metrics.dimensions[grouped].labels if grouped else None
        atype, value = _grouped_answer(query, rows, rulebook, display, measure)
    except FormatError as err:
        return Failure(err.kind, err.detail, sql, rng)
    return Executed(atype, value, sql, [list(r[:2]) for r in rows], rng)
