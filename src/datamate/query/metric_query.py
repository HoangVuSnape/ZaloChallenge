"""Metric query: what the model emits, its validator and the JSON schema that constrains decoding (ADR 0004).

A metric query names a measure of the metric catalog, an optional time label and the output shape.
The model never writes SQL; the compiler turns a valid metric query into SQL over the cubes.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from datamate.semantic.metadata import MetricCatalog

OUTPUTS = ("value",)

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
class MetricQuery:
    reasoning: str
    measure: str
    time: TimeLabel | None
    output: str

    def to_dict(self) -> dict[str, Any]:
        return {"reasoning": self.reasoning, "measure": self.measure,
                "time": self.time.to_dict() if self.time else None, "output": self.output}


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


def parse_metric_query(value: object, catalog: MetricCatalog, available: Iterable[str]) -> MetricQuery:
    """Validate a decoded model output against the catalog and the measures this SME can serve."""
    if not isinstance(value, Mapping):
        raise QueryError("invalid_query", f"metric query must be an object, got {type(value).__name__}")
    raw: Mapping[str, Any] = value  # pyright: ignore[reportUnknownVariableType]
    allowed = {"reasoning", "measure", "time", "output"}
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
    if raw["output"] not in OUTPUTS:
        raise QueryError("invalid_query", f"unknown output {raw['output']!r}")
    time = raw.get("time")
    return MetricQuery(raw["reasoning"], measure, None if time is None else _time_label(time), raw["output"])


def metric_query_schema(available: Iterable[str], reasoning_max_chars: int = 600) -> dict[str, Any]:
    """JSON schema for constrained decoding; enums hold only what this SME can serve."""
    measures = sorted(set(available))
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
            "time": {"anyOf": [{"type": "null"}, *variants]},
            "output": {"enum": list(OUTPUTS)},
        },
        "required": ["reasoning", "measure", "time", "output"],
        "additionalProperties": False,
    }
