"""Metric query: what the model emits, its validator and the JSON schema that constrains decoding (ADR 0004).

A metric query names a measure of the metric catalog, optional entity filters (values taken from the
entity candidates), an optional time label, an optional group-by and the output shape. The model never
writes SQL; the compiler turns a valid metric query into SQL over the cubes.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from datamate.semantic.metadata import MetricCatalog

OUTPUTS = ("value", "top_k", "argmax", "argmin")
GROUP_TIME_GRAINS = ("day", "week_mon", "month")

# Time label kinds -> (required fields, optional fields). Absolute kinds come first; the relative
# ones are resolved against ``as_of_date`` with the rulebook's §2 definitions (see ``time_labels``).
TIME_KINDS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "day": (frozenset({"date"}), frozenset()),
    "month": (frozenset({"month"}), frozenset({"year"})),
    "quarter": (frozenset({"quarter"}), frozenset({"year"})),
    "year": (frozenset({"year"}), frozenset()),
    "range": (frozenset({"start", "end"}), frozenset()),
    "today": (frozenset(), frozenset()),
    "yesterday": (frozenset(), frozenset()),
    "this_week": (frozenset(), frozenset()),
    "last_week": (frozenset(), frozenset()),
    "this_month": (frozenset(), frozenset()),
    "last_month": (frozenset(), frozenset()),
    "this_quarter": (frozenset(), frozenset()),
    "last_quarter": (frozenset(), frozenset()),
    "this_year": (frozenset(), frozenset()),
    "last_year": (frozenset(), frozenset()),
    "year_to_date": (frozenset(), frozenset()),
    "last_n_days": (frozenset({"n"}), frozenset()),
    "until": (frozenset(), frozenset({"date"})),
    "holiday": (frozenset({"name"}), frozenset({"year"})),
}
_DATE_FIELDS = frozenset({"date", "start", "end"})
_INT_FIELDS = {"year": (1900, 2100), "month": (1, 12), "quarter": (1, 4), "n": (1, 3660)}


class QueryError(ValueError):
    """A metric query the validator rejects; ``kind`` is the abstain reason code."""

    def __init__(self, kind: str, detail: str) -> None:
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail


@dataclass(frozen=True, slots=True)
class TimeLabel:
    kind: str
    date: dt.date | None = None
    start: dt.date | None = None
    end: dt.date | None = None
    year: int | None = None
    month: int | None = None
    quarter: int | None = None
    n: int | None = None
    name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"kind": self.kind}
        for key in ("date", "start", "end", "year", "month", "quarter", "n", "name"):
            value = getattr(self, key)
            if value is not None:
                out[key] = value.isoformat() if isinstance(value, dt.date) else value
        return out


@dataclass(frozen=True, slots=True)
class Filter:
    dimension: str
    value: str


@dataclass(frozen=True, slots=True)
class GroupBy:
    dimension: str | None = None      # exactly one of dimension / time_grain
    time_grain: str | None = None

    def to_dict(self) -> dict[str, str]:
        return {"dimension": self.dimension} if self.dimension else {"time_grain": self.time_grain or ""}


@dataclass(frozen=True, slots=True)
class MetricQuery:
    reasoning: str
    measure: str
    time: TimeLabel | None
    output: str
    filters: tuple[Filter, ...] = ()
    group_by: GroupBy | None = None
    k: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"reasoning": self.reasoning, "measure": self.measure,
                "filters": [{"dimension": f.dimension, "value": f.value} for f in self.filters],
                "time": self.time.to_dict() if self.time else None,
                "group_by": self.group_by.to_dict() if self.group_by else None,
                "output": self.output, "k": self.k}


def _time_label(value: object) -> TimeLabel:
    if not isinstance(value, Mapping):
        raise QueryError("invalid_time_label", f"time must be an object, got {type(value).__name__}")
    raw: Mapping[str, Any] = value  # pyright: ignore[reportUnknownVariableType]
    kind = raw.get("kind")
    if kind not in TIME_KINDS:
        raise QueryError("invalid_time_label", f"unknown time kind {kind!r}")
    required, optional = TIME_KINDS[kind]
    present = {k for k, v in raw.items() if k != "kind" and v is not None}
    if missing := required - present:
        raise QueryError("invalid_time_label", f"{kind}: missing {sorted(missing)}")
    if extra := present - required - optional:
        raise QueryError("invalid_time_label", f"{kind}: unexpected {sorted(extra)}")
    fields: dict[str, Any] = {}
    for key in present:
        v = raw[key]
        if key in _DATE_FIELDS:
            try:
                fields[key] = dt.date.fromisoformat(v) if isinstance(v, str) and len(v) == 10 else None
            except ValueError:
                fields[key] = None
            if fields[key] is None:
                raise QueryError("invalid_time_label", f"{kind}.{key}: not a YYYY-MM-DD date: {v!r}")
        elif key in _INT_FIELDS:
            low, high = _INT_FIELDS[key]
            if isinstance(v, bool) or not isinstance(v, int) or not low <= v <= high:
                raise QueryError("invalid_time_label", f"{kind}.{key}: expected integer {low}..{high}, got {v!r}")
            fields[key] = v
        elif key == "name":
            if not isinstance(v, str) or not v.strip():
                raise QueryError("invalid_time_label", f"{kind}.name: expected a non-empty string")
            fields[key] = v.strip()
    label = TimeLabel(kind, **fields)
    if label.start and label.end and label.start > label.end:
        raise QueryError("invalid_time_label", f"range start {label.start} is after end {label.end}")
    return label


def _filters(value: object, dimension_values: Mapping[str, Iterable[str]]) -> tuple[Filter, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise QueryError("invalid_query", "filters must be a list")
    out: list[Filter] = []
    for item in value:  # pyright: ignore[reportUnknownVariableType]
        if not isinstance(item, Mapping) or set(item) != {"dimension", "value"}:  # pyright: ignore[reportUnknownArgumentType]
            raise QueryError("invalid_query", "each filter is {dimension, value}")
        dim, val = item["dimension"], item["value"]  # pyright: ignore[reportUnknownVariableType]
        if dim not in dimension_values:
            raise QueryError("invalid_query", f"unknown or unavailable dimension {dim!r}")
        if not isinstance(val, str) or val not in set(dimension_values[dim]):
            raise QueryError("entity_not_linked", f"{val!r} is not a linked value of {dim!r}")
        out.append(Filter(dim, val))
    return tuple(out)


def _group_by(value: object, dimension_values: Mapping[str, Iterable[str]]) -> GroupBy | None:
    if value is None:
        return None
    if not isinstance(value, Mapping) or len(value) != 1:  # pyright: ignore[reportUnknownArgumentType]
        raise QueryError("invalid_query", "group_by is {dimension} or {time_grain}")
    raw: Mapping[str, Any] = value  # pyright: ignore[reportUnknownVariableType]
    if "dimension" in raw:
        if raw["dimension"] not in dimension_values:
            raise QueryError("invalid_query", f"unknown or unavailable dimension {raw['dimension']!r}")
        return GroupBy(dimension=raw["dimension"])
    if raw.get("time_grain") in GROUP_TIME_GRAINS:
        return GroupBy(time_grain=raw["time_grain"])
    raise QueryError("invalid_query", f"group_by must name a dimension or a time grain {GROUP_TIME_GRAINS}")


def parse_metric_query(value: object, catalog: MetricCatalog, available: Iterable[str],
                       dimension_values: Mapping[str, Iterable[str]] | None = None) -> MetricQuery:
    """Validate a decoded model output against the catalog and what this SME can serve.

    ``dimension_values`` maps each available dimension to the values a filter may take (the entity
    candidates when answering a question, every gold value when executing a stored query).
    """
    if not isinstance(value, Mapping):
        raise QueryError("invalid_query", f"metric query must be an object, got {type(value).__name__}")
    raw: Mapping[str, Any] = value  # pyright: ignore[reportUnknownVariableType]
    dims: Mapping[str, Iterable[str]] = dimension_values or {}
    allowed = {"reasoning", "measure", "time", "output", "filters", "group_by", "k"}
    if extra := set(raw) - allowed:
        raise QueryError("invalid_query", f"unexpected fields {sorted(extra)}")
    for key in ("reasoning", "measure", "output"):
        if not isinstance(raw.get(key), str):
            raise QueryError("invalid_query", f"{key} must be a string")
    measure: str = raw["measure"]
    if measure not in catalog.measures:
        raise QueryError("invalid_query", f"unknown measure {measure!r}")
    if measure not in set(available):
        raise QueryError("measure_unavailable", f"measure {measure!r} has no data in this shop")
    output: str = raw["output"]
    if output not in OUTPUTS:
        raise QueryError("invalid_query", f"unknown output {output!r}")
    group_by = _group_by(raw.get("group_by"), dims)
    k = raw.get("k")
    if output == "value" and (group_by is not None or k is not None):
        raise QueryError("invalid_query", "output 'value' takes no group_by and no k")
    if output != "value" and group_by is None:
        raise QueryError("invalid_query", f"output {output!r} needs group_by")
    if output == "top_k":
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 100:
            raise QueryError("invalid_query", f"top_k needs an integer k in 1..100, got {k!r}")
    elif k is not None:
        raise QueryError("invalid_query", f"output {output!r} takes no k")
    time = raw.get("time")
    return MetricQuery(raw["reasoning"], measure, None if time is None else _time_label(time), output,
                       _filters(raw.get("filters"), dims), group_by, k)


def metric_query_schema(available: Iterable[str], dimension_values: Mapping[str, Iterable[str]] | None = None,
                        reasoning_max_chars: int = 600) -> dict[str, Any]:
    """JSON schema for constrained decoding; enums hold only what this SME can serve and the candidates."""
    measures = sorted(set(available))
    dims = {d: sorted(set(v)) for d, v in (dimension_values or {}).items()}
    filter_items = [{"type": "object", "properties": {"dimension": {"const": d}, "value": {"enum": v}},
                     "required": ["dimension", "value"], "additionalProperties": False}
                    for d, v in sorted(dims.items()) if v]
    group_items: list[dict[str, Any]] = [{"type": "null"}]
    if dims:
        group_items.append({"type": "object", "properties": {"dimension": {"enum": sorted(dims)}},
                            "required": ["dimension"], "additionalProperties": False})
    group_items.append({"type": "object", "properties": {"time_grain": {"enum": list(GROUP_TIME_GRAINS)}},
                        "required": ["time_grain"], "additionalProperties": False})
    date = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
    props_of = {"date": date, "start": date, "end": date, "year": {"type": "integer"},
                "month": {"type": "integer"}, "quarter": {"type": "integer"},
                "n": {"type": "integer"}, "name": {"type": "string"}}
    variants: list[dict[str, Any]] = []
    for kind, (required, optional) in TIME_KINDS.items():
        props: dict[str, Any] = {"kind": {"const": kind}}
        props.update({f: props_of[f] for f in sorted(required | optional)})
        variants.append({"type": "object", "properties": props, "required": ["kind", *sorted(required)],
                         "additionalProperties": False})
    return {
        "type": "object",
        "properties": {
            "reasoning": {"type": "string", "maxLength": reasoning_max_chars},
            "measure": {"enum": measures},
            "filters": ({"type": "array", "items": {"anyOf": filter_items}} if filter_items
                        else {"type": "array", "maxItems": 0}),
            "time": {"anyOf": [{"type": "null"}, *variants]},
            "group_by": {"anyOf": group_items},
            "output": {"enum": list(OUTPUTS)},
            "k": {"anyOf": [{"type": "null"}, {"type": "integer", "minimum": 1, "maximum": 100}]},
        },
        "required": ["reasoning", "measure", "filters", "time", "group_by", "output", "k"],
        "additionalProperties": False,
    }
