"""Compile a metric query into SQL over the cubes, applying the catalog's rule predicates.

Every business rule comes from ``metrics.yaml`` (``filters`` on the measure, ``numerator`` /
``denominator`` terms); nothing here names a status or a column outside the catalog. A filter or
group-by on a dimension of another cube goes through that cube's ``key`` column.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from datamate.query.metric_query import Filter, GroupBy, MetricQuery, ValueFilter
from datamate.query.time_labels import DateRange
from datamate.semantic.metadata import Aggregation, AggTerm, Dimension, Measure, MetricCatalog, sql_columns
from datamate.semantic.vn_sql import fold_sql

AS_OF_PARAM = ":as_of_date"
ALIAS = "m"


class CompileError(ValueError):
    pass


def _lit(day: dt.date) -> str:
    return f"'{day.isoformat()}'"


def _str_lit(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def time_dimension(catalog: MetricCatalog, cube: str) -> Dimension | None:
    """The cube's time dimension (the dimension with time grains), if any."""
    for dim in catalog.dimensions.values():
        if dim.cube == cube and dim.grains:
            return dim
    return None


def time_column(catalog: MetricCatalog, cube: str) -> str | None:
    dim = time_dimension(catalog, cube)
    return dim.column if dim else None


def _predicates(catalog: MetricCatalog, names: tuple[str, ...], as_of: dt.date) -> list[str]:
    return [f"({catalog.predicates[n].sql.replace(AS_OF_PARAM, _lit(as_of))})" for n in names]


def _agg(agg: Aggregation, expr: str, where: list[str] | None = None) -> str:
    match agg:
        case Aggregation.COUNT_DISTINCT:
            sql = f"COUNT(DISTINCT {expr})"
        case Aggregation.SUM | Aggregation.COUNT | Aggregation.AVG | Aggregation.MIN | Aggregation.MAX:
            sql = f"{agg.value.upper()}({expr})"
        case _:
            raise CompileError(f"aggregation {agg} is not a plain aggregate")
    return f"{sql} FILTER (WHERE {' AND '.join(where)})" if where else sql


def _term(catalog: MetricCatalog, term: AggTerm, as_of: dt.date) -> str:
    return _agg(term.agg, term.expr, _predicates(catalog, term.filters, as_of))


def time_filter(column: str, rng: DateRange) -> str:
    if rng.start is None:
        return f"{column} <= {_lit(rng.end)}"
    return f"{column} BETWEEN {_lit(rng.start)} AND {_lit(rng.end)}"


def measure_value(catalog: MetricCatalog, measure: Measure, as_of: dt.date) -> str:
    if measure.agg is Aggregation.BUNDLE:
        raise CompileError(f"{measure.name!r} bundles {list(measure.parts)}: compile each part")
    if measure.agg is Aggregation.RATIO:
        assert measure.numerator is not None and measure.denominator is not None
        num, den = _term(catalog, measure.numerator, as_of), _term(catalog, measure.denominator, as_of)
        return f"CAST({num} AS DOUBLE) / NULLIF({den}, 0)"
    assert measure.expr is not None
    return _agg(measure.agg, measure.expr)


def _local(catalog: MetricCatalog, measure: Measure, dim: Dimension) -> bool:
    """``dim`` is read on the measure's own rows: its cube, or a cube carrying every column of the
    dimension (the debt cubes copy cube_sales's customer columns, so one customer is one member)."""
    if dim.cube == measure.cube:
        return True
    needed = {dim.column, *(c for c in (dim.member, dim.display, dim.code) if c)}
    needed |= {c for p in dim.exclude for c in sql_columns(catalog.predicates[p].sql)}
    return needed <= catalog.cubes[measure.cube].columns


def state_day(rng: DateRange | None, as_of: dt.date) -> dt.date:
    """Day a state cube is read at: the last day of the asked period, else today (rulebook §2
    "Đến hết ngày X": everything from the start of data to the end of that day)."""
    return rng.end if rng is not None else as_of


def source_sql(catalog: MetricCatalog, measure: Measure, rng: DateRange | None, as_of: dt.date) -> str:
    """FROM item of the measure's cube: a state cube is its table macro called at ``state_day``."""
    cube = catalog.cubes[measure.cube]
    if cube.state:
        return f"{cube.name}_at(DATE {_lit(state_day(rng, as_of))}) AS {ALIAS}"
    return f"{cube.name} AS {ALIAS}"


def _via_key(catalog: MetricCatalog, measure: Measure, dim: Dimension) -> str:
    """Key column joining the measure's cube to the dimension's (master) cube."""
    key = catalog.cubes[dim.cube].key
    if key is None or key not in catalog.cubes[measure.cube].columns:
        raise CompileError(f"dimension {dim.name!r} cannot be used with measure {measure.name!r}")
    return key


def _name_key(catalog: MetricCatalog, measure: Measure, dim: Dimension) -> str | None:
    """Name column joining fact rows that lack the master key (e.g. sales lines without a product code)."""
    name = catalog.cubes[dim.cube].name_key
    return name if name is not None and name in catalog.cubes[measure.cube].columns else None


def _norm(expr: str) -> str:
    """Names that differ only in case, accents or spacing join (sales lines vs the product list)."""
    return fold_sql(expr)


def filter_sql(catalog: MetricCatalog, measure: Measure, f: Filter) -> str:
    dim = catalog.dimensions[f.dimension]
    columns = [dim.column, *([dim.code] if dim.code else [])]
    match = " OR ".join(f"{c} = {_str_lit(f.value)}" for c in columns)
    if _local(catalog, measure, dim):
        if dim.member is None:
            return f"({match})"
        # every row of the member the value names (e.g. all spellings of one customer)
        return (f"{ALIAS}.{dim.member} IN (SELECT {dim.member} FROM {dim.cube} "
                f"WHERE ({match}) AND {dim.member} IS NOT NULL)")
    key = _via_key(catalog, measure, dim)
    sql = f"{ALIAS}.{key} IN (SELECT {key} FROM {dim.cube} WHERE {match})"
    if name := _name_key(catalog, measure, dim):
        sql = (f"({sql} OR ({ALIAS}.{key} IS NULL AND {_norm(f'{ALIAS}.{name}')} IN "
               f"(SELECT {_norm(name)} FROM {dim.cube} WHERE {match})))")
    return sql


def exclusions(catalog: MetricCatalog, dim: Dimension, as_of: dt.date) -> list[str]:
    """WHERE terms dropping the rows the rulebook says are not members of ``dim`` (not ranked, not counted)."""
    return [f"NOT COALESCE({p}, FALSE)" for p in _predicates(catalog, dim.exclude, as_of)]


@dataclass(frozen=True, slots=True)
class GroupKey:
    key: str            # SQL grouped by: one value per member
    label: str          # SQL for the answer label of a group (an aggregate when ``key`` is not the label)
    tie: str            # SQL for the rulebook §9 tie-break (code, else the label itself)
    date_format: bool   # label is a date / month


def group_key(catalog: MetricCatalog, measure: Measure, group: GroupBy) -> GroupKey:
    if group.time_grain:
        tdim = time_dimension(catalog, measure.cube)
        if tdim is None:
            raise CompileError(f"measure {measure.name!r} has no time dimension to group by")
        day = f"CAST({tdim.column} AS DATE)"
        key = {"day": f"STRFTIME({day}, '%Y-%m-%d')", "month": f"STRFTIME({day}, '%Y-%m')",
               "week_mon": f"STRFTIME(DATE_TRUNC('week', {day}), '%Y-%m-%d')"}[group.time_grain]
        return GroupKey(key, key, key, True)
    assert group.dimension is not None
    dim = catalog.dimensions[group.dimension]
    if _local(catalog, measure, dim):
        if dim.member is not None:
            label = f"MIN({dim.display or dim.column})"    # one deterministic label per member
            return GroupKey(dim.member, label, f"MIN({dim.code})" if dim.code else label, False)
        return GroupKey(dim.column, dim.column, f"MIN({dim.code})" if dim.code else dim.column, False)
    key = _via_key(catalog, measure, dim)
    label = f"(SELECT MIN({dim.cube}.{dim.column}) FROM {dim.cube} WHERE {dim.cube}.{key} = {ALIAS}.{key})"
    if name := _name_key(catalog, measure, dim):
        label = (f"COALESCE({label}, (SELECT MIN({dim.cube}.{dim.column}) FROM {dim.cube} WHERE {ALIAS}.{key} IS NULL"
                 f" AND {_norm(f'{dim.cube}.{name}')} = {_norm(f'{ALIAS}.{name}')}))")
    tie = label
    if dim.code:
        tie = f"(SELECT MIN({dim.cube}.{dim.code}) FROM {dim.cube} WHERE {dim.cube}.{key} = {ALIAS}.{key})"
        if name:
            tie = (f"COALESCE({tie}, (SELECT MIN({dim.cube}.{dim.code}) FROM {dim.cube} WHERE {ALIAS}.{key} IS NULL"
                   f" AND {_norm(f'{dim.cube}.{name}')} = {_norm(f'{ALIAS}.{name}')}))")
    return GroupKey(label, label, tie, False)


def _value_filter_sql(catalog: MetricCatalog, measure: Measure, vf: ValueFilter, as_of: dt.date) -> str:
    """Keep lines of orders whose order-level total of ``vf.measure`` passes the threshold."""
    cube = catalog.cubes[measure.cube]
    if cube.order_key is None:
        raise CompileError(f"{cube.name} has no order key for an order-level value filter")
    m = catalog.measures[vf.measure]
    assert m.expr is not None
    where = _predicates(catalog, m.filters, as_of)
    cond = f" WHERE {' AND '.join(where)}" if where else ""
    key = cube.order_key
    return (f"{ALIAS}.{key} IN (SELECT {key} FROM {cube.name}{cond} GROUP BY {key} "
            f"HAVING {_agg(m.agg, m.expr)} {vf.op} {vf.value!r})")


def _where(catalog: MetricCatalog, query: MetricQuery, measure: Measure, rng: DateRange | None,
           as_of: dt.date) -> list[str]:
    where = _predicates(catalog, measure.filters, as_of)
    where += [filter_sql(catalog, measure, f) for f in query.filters]
    where += [_value_filter_sql(catalog, measure, v, as_of) for v in query.value_filters]
    if rng is not None and not catalog.cubes[measure.cube].state:   # a state cube takes rng as its day
        column = time_column(catalog, measure.cube)
        if column is None:
            raise CompileError(f"measure {measure.name!r} has no time dimension")
        where.append(time_filter(column, rng))
    return where


def compile_query(catalog: MetricCatalog, query: MetricQuery, rng: DateRange | None, as_of: dt.date) -> str:
    """SELECT for ``query``.

    ``value`` (and the sides of ``compare`` / ``share_of_total``, compiled as ``value``): one row ``value``.
    ``top_k`` / ``argmax`` / ``argmin``: ranked rows ``label, value, tie``. ``having_count``: one row
    ``hits, members``. ``is_monotonic``, ``series``: rows ``label, value`` in time order. ``unsold_count``:
    one row ``value``, the members of the group-by dimension seen in the data up to ``as_of`` (any order
    status, the dimension's exclusions and the query filters applied) whose measure in the period is not > 0.
    """
    measure = catalog.measures[query.measure]
    where = _where(catalog, query, measure, rng, as_of)
    value = measure_value(catalog, measure, as_of)
    source = source_sql(catalog, measure, rng, as_of)
    if query.group_by is None:
        sql = f"SELECT {value} AS value FROM {source}"
        return f"{sql} WHERE {' AND '.join(where)}" if where else sql
    g = group_key(catalog, measure, query.group_by)
    where.append(f"{g.key} IS NOT NULL")
    if query.group_by.dimension:
        where += exclusions(catalog, catalog.dimensions[query.group_by.dimension], as_of)
    if query.output == "unsold_count":
        return _unsold_count(catalog, query, measure, g, where, value, source, as_of)
    groups = (f"SELECT {g.label} AS label, {value} AS value, {g.tie} AS tie FROM {source} "
              f"WHERE {' AND '.join(where)} GROUP BY {g.key} HAVING {value} IS NOT NULL")
    if query.output == "having_count":
        assert query.having is not None
        threshold = query.having.threshold / 100 if measure.answer.type == "percent" else query.having.threshold
        return (f"SELECT COUNT(*) FILTER (WHERE value {query.having.op} {threshold!r}) AS hits, "
                f"COUNT(*) AS members FROM ({groups})")
    if query.output in ("is_monotonic", "series"):
        return f"SELECT label, value FROM ({groups}) ORDER BY label ASC"
    direction = "ASC" if query.output == "argmin" else "DESC"
    limit = query.k if query.output == "top_k" else 1
    return f"{groups} ORDER BY value {direction}, tie ASC, label ASC LIMIT {limit}"


def _unsold_count(catalog: MetricCatalog, query: MetricQuery, measure: Measure, g: GroupKey, where: list[str],
                  value: str, source: str, as_of: dt.date) -> str:
    assert query.group_by is not None and query.group_by.dimension is not None
    sold = f"SELECT {g.key} AS key FROM {source} WHERE {' AND '.join(where)} GROUP BY {g.key} HAVING {value} > 0"
    seen = [f"{g.key} IS NOT NULL", *exclusions(catalog, catalog.dimensions[query.group_by.dimension], as_of),
            *(filter_sql(catalog, measure, f) for f in query.filters)]
    if column := time_column(catalog, measure.cube):
        seen.append(f"{column} <= {_lit(as_of)}")      # rulebook: records after today have not happened yet
    universe = f"SELECT DISTINCT {g.key} AS key FROM {catalog.cubes[measure.cube].name} AS {ALIAS} WHERE {' AND '.join(seen)}"
    return (f"SELECT COUNT(*) AS value FROM ({universe}) AS u "
            f"WHERE u.key NOT IN (SELECT key FROM ({sold}) AS s WHERE key IS NOT NULL)")


def compile_measure(catalog: MetricCatalog, measure: Measure, rng: DateRange | None, as_of: dt.date) -> str:
    """One-row, one-column SELECT (``value``) for ``measure`` over ``rng``, as of ``as_of``."""
    return compile_query(catalog, MetricQuery("", measure.name, None, "value"), rng, as_of)
