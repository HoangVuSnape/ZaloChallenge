"""Metric query: what the model emits, its validator and the JSON schema that constrains decoding (ADR 0004).

A metric query names a measure of the metric catalog, optional entity filters (values taken from the
entity candidates), an optional time label, an optional group-by and the output shape. The model never
writes SQL; the compiler turns a valid metric query into SQL over the cubes.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, cast

from datamate.semantic.metadata import MetricCatalog

OUTPUTS = ("value", "top_k", "argmax", "argmin", "compare", "share_of_total", "having_count", "is_monotonic",
           "series", "unsold_count")
# The model's other answer: the shop does not record what the question needs (rulebook §7). It names
# the concepts; code decides whether data absence is established (``semantic.absence``).
UNANSWERABLE = "unanswerable"
# Key order of a metric query, also the order guided decoding writes them in. ``output`` comes right after
# ``reasoning`` in both answer shapes (query and absence claim), so writing the ``output`` key does not
# commit the model to either: the value it picks (an output kind or ``unanswerable``) does.
QUERY_KEYS = ("reasoning", "output", "measure", "filters", "value_filters", "time", "group_by", "k",
              "compare", "having", "trend", "unmapped")
# Last key (answer-path 42): phrases of the question that narrow it (an attribute, a reason, a condition) but
# that no field above expresses. Written after every field, so the model checks the question against them;
# a non-empty list means the query answers a wider question than asked, and the answer path abstains.
UNMAPPED_MAX_ITEMS = 5
GROUP_TIME_GRAINS = ("day", "week_mon", "month")
COMPARE_OPS = ("difference", "pct_change", "ratio", "which_higher", "is_higher")
NUMERIC_COMPARE_OPS = frozenset({"difference", "pct_change", "ratio"})
HAVING_OPS = (">=", ">", "=")
VALUE_FILTER_OPS = (">=", ">", "<=", "<", "=")
TRENDS = ("increasing", "decreasing")
ADDITIVE_AGGS = frozenset({"sum", "count", "count_distinct"})
# "preceding": the same number of days right before the asked period (rulebook §2 "so với trước Tết").
# Only for periods whose length is not a calendar unit; "tháng trước" is a month label, not this.
PRECEDING = "preceding"
PRECEDING_BASES = frozenset({"day", "range", "last_n_days", "days_from", "holiday"})
# Optional fields each output requires; every other one of them must be null.
_OPTIONAL_FIELDS = ("group_by", "k", "compare", "having", "trend")
_OUTPUT_NEEDS: dict[str, frozenset[str]] = {
    "value": frozenset(), "top_k": frozenset({"group_by", "k"}), "argmax": frozenset({"group_by"}),
    "argmin": frozenset({"group_by"}), "compare": frozenset({"compare"}), "share_of_total": frozenset(),
    "having_count": frozenset({"group_by", "having"}), "is_monotonic": frozenset({"group_by", "trend"}),
    "series": frozenset({"group_by"}), "unsold_count": frozenset({"group_by"}),
}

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
    # "N ngày kể từ ngày D" (rulebook "Hiệu ứng tăng giá": D counted): code adds the days, not the model
    "days_from": (frozenset({"date", "n"}), frozenset()),
    "until": (frozenset(), frozenset({"date"})),
    "holiday": (frozenset({"name"}), frozenset({"year"})),
}
_DATE_FIELDS = frozenset({"date", "start", "end"})
_INT_FIELDS = {"year": (1900, 2100), "month": (1, 12), "quarter": (1, 4), "n": (1, 3660)}


class QueryError(ValueError):
    """A metric query the validator rejects; ``kind`` is the abstain reason code."""

    def __init__(self, kind: str, detail: str, dimension: str | None = None) -> None:
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail
        self.dimension = dimension   # the dimension a rejected filter value belongs to, if any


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
class Compare:
    """Second side of a comparison: another period (``time`` or ``preceding``) or another ``member``."""

    op: str
    time: TimeLabel | None = None
    preceding: bool = False
    member: Filter | None = None

    def to_dict(self) -> dict[str, Any]:
        if self.member is not None:
            against: dict[str, Any] = {"dimension": self.member.dimension, "value": self.member.value}
        elif self.preceding:
            against = {"kind": PRECEDING}
        else:
            against = self.time.to_dict() if self.time else {}
        return {"op": self.op, "against": against}


@dataclass(frozen=True, slots=True)
class Having:
    op: str
    threshold: float
    as_share: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {"op": self.op, "threshold": self.threshold, "as_share": self.as_share}


@dataclass(frozen=True, slots=True)
class ValueFilter:
    """Order-level filter: the order's total of ``measure`` compared with ``value``."""

    measure: str
    op: str
    value: float

    def to_dict(self) -> dict[str, Any]:
        return {"measure": self.measure, "op": self.op, "value": self.value}


@dataclass(frozen=True, slots=True)
class MetricQuery:
    reasoning: str
    measure: str
    time: TimeLabel | None
    output: str
    filters: tuple[Filter, ...] = ()
    group_by: GroupBy | None = None
    k: int | None = None
    compare: Compare | None = None
    having: Having | None = None
    trend: str | None = None
    value_filters: tuple[ValueFilter, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {"reasoning": self.reasoning, "output": self.output, "measure": self.measure,
                "filters": [{"dimension": f.dimension, "value": f.value} for f in self.filters],
                "value_filters": [v.to_dict() for v in self.value_filters],
                "time": self.time.to_dict() if self.time else None,
                "group_by": self.group_by.to_dict() if self.group_by else None,
                "k": self.k,
                "compare": self.compare.to_dict() if self.compare else None,
                "having": self.having.to_dict() if self.having else None, "trend": self.trend}


@dataclass(frozen=True, slots=True)
class AbsenceClaim:
    """Model output ``{"reasoning", "output": "unanswerable", "needs": [concept, ...]}``."""

    reasoning: str
    needs: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {"reasoning": self.reasoning, "output": UNANSWERABLE, "needs": list(self.needs)}


def parse_absence_claim(value: object, absent_concepts: Iterable[str]) -> AbsenceClaim | None:
    """The claim when ``value`` is one (``None`` for a metric query); concepts must be ones this shop lacks."""
    if not isinstance(value, Mapping) or value.get("output") != UNANSWERABLE:  # pyright: ignore[reportUnknownMemberType]
        return None
    raw: Mapping[str, Any] = value  # pyright: ignore[reportUnknownVariableType]
    if set(raw) != {"reasoning", "output", "needs"}:
        raise QueryError("invalid_query", "an unanswerable claim is {reasoning, output, needs}")
    if not isinstance(raw["reasoning"], str):
        raise QueryError("invalid_query", "reasoning must be a string")
    needs = raw["needs"]
    allowed = set(absent_concepts)
    if not isinstance(needs, list) or not needs:
        raise QueryError("invalid_query", "needs must be a non-empty list of concepts")
    for concept in needs:  # pyright: ignore[reportUnknownVariableType]
        if not isinstance(concept, str) or concept not in allowed:
            raise QueryError("invalid_query", f"{concept!r} is not a concept this shop lacks")
    return AbsenceClaim(raw["reasoning"], tuple(dict.fromkeys(needs)))  # pyright: ignore[reportUnknownArgumentType]


# Bounds that vLLM's xgrammar backend does not support. With any of them in a guided-decoding schema, vLLM
# falls back to the outlines backend, which compiles the schema to an automaton on one CPU thread: the
# 600-character reasoning bound alone takes minutes, the GPU idles and requests time out. The bounds are
# re-checked after decoding (parse_metric_query / parse_absence_claim reject what they forbid), so the
# decoder gets the schema without them; max_tokens still bounds the reasoning.
XGRAMMAR_UNSUPPORTED = frozenset({
    "minLength", "maxLength", "pattern", "format",
    "minItems", "maxItems", "uniqueItems", "contains", "minContains", "maxContains",
    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
    "minProperties", "maxProperties", "propertyNames", "patternProperties",
})


def decoding_schema(schema: Mapping[str, Any]) -> dict[str, Any]:
    """``schema`` without the keywords in ``XGRAMMAR_UNSUPPORTED`` (property names are kept, only
    keywords are dropped), for guided decoding."""
    def strip(node: Any, *, names: bool = False) -> Any:
        if isinstance(node, Mapping):
            items = cast(Mapping[str, Any], node).items()
            if names:                                  # {"field name": subschema}
                return {k: strip(v) for k, v in items}
            return {k: strip(v, names=k in ("properties", "$defs", "definitions")) for k, v in items
                    if k not in XGRAMMAR_UNSUPPORTED}
        if isinstance(node, list):
            return [strip(v) for v in cast(list[Any], node)]
        return node
    return cast(dict[str, Any], strip(schema))


def answer_schema(available: Iterable[str], dimension_values: Mapping[str, Iterable[str]] | None = None,
                  absent_concepts: Iterable[str] = (), reasoning_max_chars: int = 600) -> dict[str, Any]:
    """Schema of the model's output: a metric query, or an absence claim over ``absent_concepts``."""
    query = metric_query_schema(available, dimension_values, reasoning_max_chars)
    concepts = sorted(set(absent_concepts))
    if not concepts:
        return query
    claim = {"type": "object",
             "properties": {"reasoning": {"type": "string", "maxLength": reasoning_max_chars},
                            "output": {"const": UNANSWERABLE},
                            "needs": {"type": "array", "minItems": 1, "items": {"enum": concepts}}},
             "required": ["reasoning", "output", "needs"], "additionalProperties": False}
    return {"anyOf": [query, claim]}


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
        if not isinstance(dim, str) or dim not in dimension_values:
            raise QueryError("invalid_query", f"unknown or unavailable dimension {dim!r}")
        if not isinstance(val, str) or val not in set(dimension_values[dim]):
            raise QueryError("entity_not_linked", f"{val!r} is not a linked value of {dim!r}", dimension=dim)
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


def _number(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or value != value:
        raise QueryError("invalid_query", f"{where} must be a number, got {value!r}")
    return float(value)


def _object(value: object, keys: set[str], where: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value) != keys:  # pyright: ignore[reportUnknownArgumentType]
        raise QueryError("invalid_query", f"{where} is {{{', '.join(sorted(keys))}}}")
    return value  # pyright: ignore[reportUnknownVariableType]


def _compare(value: object, dimension_values: Mapping[str, Iterable[str]]) -> Compare | None:
    if value is None:
        return None
    raw = _object(value, {"op", "against"}, "compare")
    op = raw["op"]
    if op not in COMPARE_OPS:
        raise QueryError("invalid_query", f"unknown compare op {op!r}")
    against = raw["against"]
    if isinstance(against, Mapping) and "dimension" in against:
        member = _filters([against], dimension_values)[0]
        return Compare(op, member=member)
    if isinstance(against, Mapping) and against.get("kind") == PRECEDING:
        if set(against) != {"kind"}:  # pyright: ignore[reportUnknownArgumentType]
            raise QueryError("invalid_time_label", f"{PRECEDING} takes no other field")
        return Compare(op, preceding=True)
    return Compare(op, time=_time_label(against))


def _having(value: object) -> Having | None:
    if value is None:
        return None
    raw = _object(value, {"op", "threshold", "as_share"}, "having")
    if raw["op"] not in HAVING_OPS:
        raise QueryError("invalid_query", f"having op must be one of {HAVING_OPS}, got {raw['op']!r}")
    threshold = _number(raw["threshold"], "having.threshold")
    # Members with no row in the period are not counted, so a threshold that a zero would pass is unsafe.
    if threshold < 0 or (threshold == 0 and raw["op"] != ">"):
        raise QueryError("invalid_query", f"having {raw['op']} {threshold} would need members without data")
    if not isinstance(raw["as_share"], bool):
        raise QueryError("invalid_query", "having.as_share must be a boolean")
    return Having(raw["op"], threshold, raw["as_share"])


def _value_filters(value: object, catalog: MetricCatalog, available: set[str], cube: str) -> tuple[ValueFilter, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise QueryError("invalid_query", "value_filters must be a list")
    out: list[ValueFilter] = []
    for item in value:  # pyright: ignore[reportUnknownVariableType]
        raw = _object(item, {"measure", "op", "value"}, "each value filter")
        name = raw["measure"]
        if name not in catalog.measures or name not in available:
            raise QueryError("invalid_query", f"value filter measure {name!r} is unknown or has no data")
        m = catalog.measures[name]
        if m.cube != cube or m.agg.value not in ADDITIVE_AGGS:
            raise QueryError("invalid_query", f"value filter measure {name!r} is not an additive measure of {cube}")
        if raw["op"] not in VALUE_FILTER_OPS:
            raise QueryError("invalid_query", f"value filter op must be one of {VALUE_FILTER_OPS}")
        out.append(ValueFilter(name, raw["op"], _number(raw["value"], "value filter value")))
    return tuple(out)


def _check_combination(q: MetricQuery, catalog: MetricCatalog) -> None:
    """Reject operator combinations the compiler does not define."""
    needs = _OUTPUT_NEEDS[q.output]
    for name in _OPTIONAL_FIELDS:
        present = getattr(q, name) is not None
        if name in needs and not present:
            raise QueryError("invalid_query", f"output {q.output!r} needs {name}")
        if name not in needs and present:
            raise QueryError("invalid_query", f"output {q.output!r} takes no {name}")
    if q.output == "top_k" and (isinstance(q.k, bool) or not isinstance(q.k, int) or not 1 <= q.k <= 100):
        raise QueryError("invalid_query", f"top_k needs an integer k in 1..100, got {q.k!r}")
    additive = catalog.measures[q.measure].agg.value in ADDITIVE_AGGS
    if q.output == "share_of_total":
        if not q.filters and not q.value_filters:
            raise QueryError("invalid_query", "share_of_total needs a filter or value filter for its numerator")
        if not additive:
            raise QueryError("invalid_query", f"share_of_total needs an additive measure, not {q.measure!r}")
    if q.output == "unsold_count":
        # members of a dimension with nothing of the measure in the period ("mặt hàng ế", answer-path 44)
        if q.group_by is None or q.group_by.dimension is None:
            raise QueryError("invalid_query", "unsold_count needs group_by.dimension (e.g. mat_hang)")
        if q.time is None:
            raise QueryError("invalid_query", "unsold_count needs the period in time")
        if q.value_filters:
            raise QueryError("invalid_query", "unsold_count takes no value_filters")
    if q.output in ("is_monotonic", "series"):
        if q.group_by is None or q.group_by.time_grain is None:
            raise QueryError("invalid_query", f"{q.output} needs group_by.time_grain")
        if q.time is None:
            raise QueryError("invalid_query", f"{q.output} needs a time label covering the series")
    if q.compare is not None:
        c = q.compare
        if c.member is None and q.time is None:
            raise QueryError("invalid_query", "comparing periods needs the asked period in time")
        if c.preceding and (q.time is None or q.time.kind not in PRECEDING_BASES):
            raise QueryError("invalid_query", f"{PRECEDING} needs an asked period of kind {sorted(PRECEDING_BASES)}")
        if c.op == "which_higher" and c.member is None:
            raise QueryError("invalid_query", "which_higher compares two members of a dimension")
        if c.member is not None:
            asked = [f for f in q.filters if f.dimension == c.member.dimension]
            if len(asked) != 1 or asked[0].value == c.member.value:
                raise QueryError("invalid_query", f"compare needs one filter on {c.member.dimension!r} "
                                                  "with a different value than the compared member")


def repair_query(value: object) -> tuple[Any, tuple[str, ...]]:
    """Fix field combinations that have one meaning only (answer-path 19); anything else is returned as is.

    Runs on the decoded model output before ``parse_metric_query``. Each rule drops or moves a field
    whose intent is unambiguous; the notes name the rules applied (calibrator signal ``repaired``):

    - ``drop_group_by``: a dimension group-by on an output without one, when a filter already fixes that
      dimension to one value. Without such a filter it is kept: dropping it would answer the whole shop.
    - ``value_filter_to_having``: ``having_count`` over time buckets with no ``having`` and a single value
      filter on the query's own measure ("có mấy ngày doanh thu từ X trở lên"). Not done for a dimension
      group-by, where the value filter may mean orders, not members.

    Not repaired here: a stray ``k`` (``argmax`` with ``k: 1``). On train logs dropping it gave as many
    wrong answers as right ones, because the stray k came with a wrong group-by ("tháng nào" grouped by
    customer); the model repair round sees the whole query instead.
    """
    if not isinstance(value, Mapping) or value.get("output") not in _OUTPUT_NEEDS:  # pyright: ignore[reportUnknownMemberType]
        return value, ()
    q: dict[str, Any] = dict(cast(Mapping[str, Any], value))
    needs = _OUTPUT_NEEDS[q["output"]]
    notes: list[str] = []
    group = q.get("group_by")
    filters = q.get("filters")
    if "group_by" not in needs and isinstance(group, Mapping) and isinstance(filters, list):
        dim = cast(Mapping[str, Any], group).get("dimension")
        filtered = {cast(Mapping[str, Any], f).get("dimension") for f in cast(list[Any], filters)
                    if isinstance(f, Mapping)}
        if dim is not None and dim in filtered:
            q["group_by"] = None
            notes.append("drop_group_by")
    vfs = q.get("value_filters")
    if (q["output"] == "having_count" and q.get("having") is None and isinstance(group, Mapping)
            and cast(Mapping[str, Any], group).get("time_grain") is not None
            and isinstance(vfs, list) and len(cast(list[Any], vfs)) == 1):
        vf = cast(list[Any], vfs)[0]
        if (isinstance(vf, Mapping) and vf.get("measure") == q.get("measure")  # pyright: ignore[reportUnknownMemberType]
                and vf.get("op") in HAVING_OPS):  # pyright: ignore[reportUnknownMemberType]
            vf = cast(Mapping[str, Any], vf)
            q["having"] = {"op": vf["op"], "threshold": vf.get("value"), "as_share": False}
            q["value_filters"] = []
            notes.append("value_filter_to_having")
    if _zero_members_to_unsold(q):
        notes.append("zero_to_unsold")
    return (q, tuple(notes)) if notes else (value, ())


def _is_zero_condition(op: object, number: object) -> bool:
    return op in ("=", "<=") and isinstance(number, int | float) and not isinstance(number, bool) and number == 0


def _zero_members_to_unsold(q: dict[str, Any]) -> bool:
    """``zero_to_unsold`` (answer-path 44): members of a dimension whose measure is 0 in the period, written as
    ``having = 0`` or a value filter ``= 0`` on the query's own measure, is ``unsold_count``. Members without a
    sale have no row, so ``having_count`` can never count them; the zero condition itself is dropped."""
    group = q.get("group_by")
    if q.get("output") not in ("having_count", "unsold_count") or not isinstance(group, Mapping) \
            or cast(Mapping[str, Any], group).get("dimension") is None:
        return False
    having = q.get("having")
    zero_having = isinstance(having, Mapping) and _is_zero_condition(
        cast(Mapping[str, Any], having).get("op"), cast(Mapping[str, Any], having).get("threshold"))
    vfs = [v for v in cast(list[Any], q.get("value_filters") or []) if isinstance(v, Mapping)]
    zero_vfs = [v for v in vfs if cast(Mapping[str, Any], v).get("measure") == q.get("measure")
                and _is_zero_condition(cast(Mapping[str, Any], v).get("op"), cast(Mapping[str, Any], v).get("value"))]
    if not (zero_having or zero_vfs) or (having is not None and not zero_having):
        return False
    q["output"] = "unsold_count"
    q["having"] = None
    q["value_filters"] = [v for v in vfs if v not in zero_vfs]
    return True


def output_rules(output: str) -> str:
    """One line on which optional fields ``output`` needs and which must be null (repair prompt)."""
    needs = _OUTPUT_NEEDS.get(output)
    if needs is None:
        return f"output phải là một trong {list(OUTPUTS)}"
    must = [f for f in _OPTIONAL_FIELDS if f in needs]
    null = [f for f in _OPTIONAL_FIELDS if f not in needs]
    return (f"output \"{output}\" cần: {', '.join(must) if must else '(không trường nào)'}; "
            f"phải để null: {', '.join(null)}")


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
    allowed = {"reasoning", "measure", "time", "output", "filters", "group_by", "k",
               "compare", "having", "trend", "value_filters", "unmapped"}
    if extra := set(raw) - allowed:
        raise QueryError("invalid_query", f"unexpected fields {sorted(extra)}")
    for key in ("reasoning", "measure", "output"):
        if not isinstance(raw.get(key), str):
            raise QueryError("invalid_query", f"{key} must be a string")
    unmapped = raw.get("unmapped")
    if unmapped is not None and (not isinstance(unmapped, list)
                                 or not all(isinstance(u, str) for u in cast(list[Any], unmapped))):
        raise QueryError("invalid_query", "unmapped must be a list of strings")
    measure: str = raw["measure"]
    if measure not in catalog.measures:
        raise QueryError("invalid_query", f"unknown measure {measure!r}")
    available = set(available)
    if measure not in available:
        raise QueryError("measure_unavailable", f"measure {measure!r} has no data in this shop")
    output: str = raw["output"]
    if output not in OUTPUTS:
        raise QueryError("invalid_query", f"unknown output {output!r}")
    trend = raw.get("trend")
    if trend is not None and trend not in TRENDS:
        raise QueryError("invalid_query", f"trend must be one of {TRENDS}, got {trend!r}")
    time = raw.get("time")
    query = MetricQuery(
        raw["reasoning"], measure, None if time is None else _time_label(time), output,
        _filters(raw.get("filters"), dims), _group_by(raw.get("group_by"), dims), raw.get("k"),
        _compare(raw.get("compare"), dims), _having(raw.get("having")), trend,
        _value_filters(raw.get("value_filters"), catalog, available, catalog.measures[measure].cube))
    _check_combination(query, catalog)
    return query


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
    preceding = {"type": "object", "properties": {"kind": {"const": PRECEDING}}, "required": ["kind"],
                 "additionalProperties": False}
    compare = {"type": "object", "properties": {"op": {"enum": list(COMPARE_OPS)},
                                                "against": {"anyOf": [*variants, preceding, *filter_items]}},
               "required": ["op", "against"], "additionalProperties": False}
    having = {"type": "object", "properties": {"op": {"enum": list(HAVING_OPS)}, "threshold": {"type": "number"},
                                               "as_share": {"type": "boolean"}},
              "required": ["op", "threshold", "as_share"], "additionalProperties": False}
    value_filter = {"type": "object", "properties": {"measure": {"enum": measures},
                                                     "op": {"enum": list(VALUE_FILTER_OPS)},
                                                     "value": {"type": "number"}},
                    "required": ["measure", "op", "value"], "additionalProperties": False}
    return {
        "type": "object",
        "properties": {
            "reasoning": {"type": "string", "maxLength": reasoning_max_chars},
            "output": {"enum": list(OUTPUTS)},
            "measure": {"enum": measures},
            # no linked value: filters can only be empty. ``const`` survives ``decoding_schema``; the former
            # ``maxItems: 0`` was stripped for xgrammar and left filters free-form (answer-path 25)
            "filters": ({"type": "array", "items": {"anyOf": filter_items}} if filter_items
                        else {"type": "array", "const": []}),
            "time": {"anyOf": [{"type": "null"}, *variants]},
            "group_by": {"anyOf": group_items},
            "k": {"anyOf": [{"type": "null"}, {"type": "integer", "minimum": 1, "maximum": 100}]},
            "value_filters": {"type": "array", "items": value_filter},
            "compare": {"anyOf": [{"type": "null"}, compare]},
            "having": {"anyOf": [{"type": "null"}, having]},
            "trend": {"anyOf": [{"type": "null"}, {"enum": list(TRENDS)}]},
            "unmapped": {"type": "array", "maxItems": UNMAPPED_MAX_ITEMS,
                         "items": {"type": "string", "maxLength": 80}},
        },
        "required": list(QUERY_KEYS),
        "additionalProperties": False,
    }
