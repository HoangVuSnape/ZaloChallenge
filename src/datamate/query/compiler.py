"""Compile a measure and a date range into SQL over the cubes, applying the catalog's rule predicates.

Every business rule comes from ``metrics.yaml`` (``filters`` on the measure, ``numerator`` /
``denominator`` terms); nothing here names a status or a column outside the catalog.
"""

from __future__ import annotations

import datetime as dt

from datamate.query.time_labels import DateRange
from datamate.semantic.metadata import Aggregation, AggTerm, Measure, MetricCatalog

AS_OF_PARAM = ":as_of_date"


def _lit(day: dt.date) -> str:
    return f"'{day.isoformat()}'"


def time_column(catalog: MetricCatalog, cube: str) -> str | None:
    """Column of the cube's time dimension (the dimension with time grains), if any."""
    for dim in catalog.dimensions.values():
        if dim.cube == cube and dim.grains:
            return dim.column
    return None


def _predicates(catalog: MetricCatalog, names: tuple[str, ...], as_of: dt.date) -> list[str]:
    return [f"({catalog.predicates[n].sql.replace(AS_OF_PARAM, _lit(as_of))})" for n in names]


def _agg(agg: Aggregation, expr: str, where: list[str] | None = None) -> str:
    match agg:
        case Aggregation.COUNT_DISTINCT:
            sql = f"COUNT(DISTINCT {expr})"
        case Aggregation.SUM | Aggregation.COUNT | Aggregation.AVG | Aggregation.MIN | Aggregation.MAX:
            sql = f"{agg.value.upper()}({expr})"
        case _:
            raise ValueError(f"aggregation {agg} is not a plain aggregate")
    return f"{sql} FILTER (WHERE {' AND '.join(where)})" if where else sql


def _term(catalog: MetricCatalog, term: AggTerm, as_of: dt.date) -> str:
    return _agg(term.agg, term.expr, _predicates(catalog, term.filters, as_of))


def time_filter(column: str, rng: DateRange) -> str:
    if rng.start is None:
        return f"{column} <= {_lit(rng.end)}"
    return f"{column} BETWEEN {_lit(rng.start)} AND {_lit(rng.end)}"


def compile_measure(catalog: MetricCatalog, measure: Measure, rng: DateRange | None, as_of: dt.date) -> str:
    """One-row, one-column SELECT (``value``) for ``measure`` over ``rng``, as of ``as_of``."""
    where = _predicates(catalog, measure.filters, as_of)
    if rng is not None:
        column = time_column(catalog, measure.cube)
        if column is None:
            raise ValueError(f"measure {measure.name!r} has no time dimension")
        where.append(time_filter(column, rng))
    if measure.agg is Aggregation.RATIO:
        assert measure.numerator is not None and measure.denominator is not None
        num, den = _term(catalog, measure.numerator, as_of), _term(catalog, measure.denominator, as_of)
        value = f"CAST({num} AS DOUBLE) / NULLIF({den}, 0)"
    else:
        assert measure.expr is not None
        value = _agg(measure.agg, measure.expr)
    sql = f"SELECT {value} AS value FROM {measure.cube}"
    return f"{sql} WHERE {' AND '.join(where)}" if where else sql
