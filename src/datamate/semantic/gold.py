"""Gold layer contract: the fixed business tables every SME is bound to.

``resources/semantic/gold.yaml`` declares the tables (order, order line, payment, product, stock...),
their columns, types, keys and where each column comes from: a vocabulary concept bound from a
silver column, or a named derivation from ``DERIVATIONS``. The file is global and never names a
business; per-SME bindings decide which sources exist, and ``GoldSpec.availability`` turns those into
the tables and columns that can answer questions (the rest abstains).

Gold applies only rulebook §8 (how files are written). Business rules stay in ``metrics.yaml``.
Design: docs/01_architecture/cube_specs/08_gold_layer_spec.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Mapping

from datamate.semantic.metadata import (
    RESOURCE_DIR,
    ConceptType,
    MetadataError,
    MetricCatalog,
    Vocabulary,
    _keys,  # pyright: ignore[reportPrivateUsage]
    _mapping,  # pyright: ignore[reportPrivateUsage]
    _read_yaml,  # pyright: ignore[reportPrivateUsage]
    _str,  # pyright: ignore[reportPrivateUsage]
    _str_list,  # pyright: ignore[reportPrivateUsage]
)


class GoldType(StrEnum):
    VARCHAR = "VARCHAR"
    BIGINT = "BIGINT"
    DOUBLE = "DOUBLE"
    DATE = "DATE"
    TIMESTAMP = "TIMESTAMP"
    BOOLEAN = "BOOLEAN"


# Gold types a concept of each vocabulary type may be loaded into.
COMPATIBLE: Mapping[ConceptType, frozenset[GoldType]] = {
    ConceptType.KEY: frozenset({GoldType.VARCHAR, GoldType.BIGINT}),
    ConceptType.TEXT: frozenset({GoldType.VARCHAR}),
    ConceptType.CATEGORY: frozenset({GoldType.VARCHAR}),
    ConceptType.NUMBER: frozenset({GoldType.DOUBLE, GoldType.BIGINT}),
    ConceptType.MONEY: frozenset({GoldType.BIGINT, GoldType.DOUBLE}),
    ConceptType.DATE: frozenset({GoldType.DATE, GoldType.TIMESTAMP}),
    ConceptType.DATETIME: frozenset({GoldType.TIMESTAMP, GoldType.DATE}),
    ConceptType.BOOLEAN: frozenset({GoldType.BOOLEAN}),
}


@dataclass(frozen=True, slots=True)
class Derivation:
    """A computation the gold builder implements; gold.yaml only names it and wires its inputs."""

    name: str
    description: str
    outputs: frozenset[GoldType]


DERIVATIONS: Mapping[str, Derivation] = {d.name: d for d in (
    Derivation("row_number", "sequence within the key's parent (or the table) in file order",
               frozenset({GoldType.BIGINT, GoldType.VARCHAR})),
    Derivation("order_status", "§8 four states from the status column, else README status evidence "
               "(note text, negative or returned quantities, a returns table); default hoan_thanh",
               frozenset({GoldType.VARCHAR})),
    Derivation("row_as_order", "a source with a date and money but no order id: each data row is one order, "
               "its id synthesised from the row's provenance and flagged as synthetic",
               frozenset({GoldType.VARCHAR, GoldType.BOOLEAN})),
    Derivation("sum_lines", "sum of the input line column per order", frozenset({GoldType.BIGINT, GoldType.DOUBLE})),
    Derivation("price_times_quantity", "quantity x unit price, minus the optional discount",
               frozenset({GoldType.BIGINT, GoldType.DOUBLE})),
    Derivation("to_base_unit", "quantity x conversion factor of the line's unit; unchanged for the base unit",
               frozenset({GoldType.DOUBLE})),
    Derivation("non_item_line", "line is a voucher, points, shipping or service fee, per README notes",
               frozenset({GoldType.BOOLEAN})),
    Derivation("data_end_date", "the README 'Dữ liệu có đến hết' date", frozenset({GoldType.DATE, GoldType.TIMESTAMP})),
)}


@dataclass(frozen=True, slots=True)
class DeriveSpec:
    name: str
    inputs: tuple[str, ...]     # all must be available
    optional: tuple[str, ...]   # used when available


@dataclass(frozen=True, slots=True)
class GoldColumn:
    table: str
    name: str
    type: GoldType
    required: bool
    sources: tuple[str, ...]            # vocabulary concepts, tried in order
    derive: DeriveSpec | None
    enum: tuple[str, ...]
    references: str | None              # "<table>.<column>"
    description: str | None

    @property
    def ref(self) -> str:
        return f"{self.table}.{self.name}"


@dataclass(frozen=True, slots=True)
class GoldTable:
    name: str
    grain: str
    description: str
    key: tuple[str, ...]
    columns: Mapping[str, GoldColumn]

    @property
    def required(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.columns.values() if c.required)


@dataclass(frozen=True, slots=True)
class ColumnSource:
    """How an available column is filled: ``from`` a bound concept or ``derive`` a computation."""

    kind: str          # "from" | "derive"
    name: str          # concept or derivation name


@dataclass(frozen=True, slots=True)
class GoldAvailability:
    columns: Mapping[str, ColumnSource]     # "<table>.<column>" -> chosen source
    tables: frozenset[str]

    def missing_required(self, table: GoldTable) -> tuple[str, ...]:
        return tuple(c for c in table.required if f"{table.name}.{c}" not in self.columns)


@dataclass(frozen=True, slots=True)
class GoldSpec:
    tables: Mapping[str, GoldTable]

    def column(self, ref: str) -> GoldColumn | None:
        table, _, column = ref.partition(".")
        t = self.tables.get(table)
        return t.columns.get(column) if t else None

    def concepts_used(self) -> frozenset[str]:
        """Every vocabulary concept some gold column reads, directly or as a derivation input."""
        used: set[str] = set()
        for t in self.tables.values():
            for c in t.columns.values():
                used.update(c.sources)
                if c.derive:
                    used.update(r for r in (*c.derive.inputs, *c.derive.optional) if "." not in r)
        return frozenset(used)

    def availability(self, bound: Mapping[str, set[str] | frozenset[str]]) -> GoldAvailability:
        """Available columns and tables given the concepts bound per gold table.

        ``bound`` maps a gold table name to the concepts an SME binding found for it. A derivation
        input written ``<table>.<column>`` counts only when that column is available and its table
        is available, so availability is computed to a fixed point.
        """
        chosen: dict[str, ColumnSource] = {}
        tables: set[str] = set()
        changed = True
        while changed:
            changed = False
            for t in self.tables.values():
                concepts = bound.get(t.name, frozenset())

                def ok(r: str, concepts: set[str] | frozenset[str] = concepts) -> bool:
                    if "." in r:
                        return r in chosen and r.partition(".")[0] in tables
                    return r in concepts

                for c in t.columns.values():
                    if c.ref in chosen:
                        continue
                    source = next((ColumnSource("from", s) for s in c.sources if s in concepts), None)
                    if source is None and c.derive and all(ok(r) for r in c.derive.inputs):
                        source = ColumnSource("derive", c.derive.name)
                    if source is not None:
                        chosen[c.ref] = source
                        changed = True
                if t.name not in tables and all(f"{t.name}.{r}" in chosen for r in t.required):
                    tables.add(t.name)
                    changed = True
        return GoldAvailability(chosen, frozenset(tables))


def _gold_type(value: object, where: str) -> GoldType:
    try:
        return GoldType(str(value))
    except ValueError as exc:
        raise MetadataError(f"{where}: unknown gold type {value!r}") from exc


def load_gold(vocabulary: Vocabulary, path: Path | None = None) -> GoldSpec:
    path = path or RESOURCE_DIR / "gold.yaml"
    data = _read_yaml(path)
    _keys(data, path.name, {"version", "tables"})

    tables: dict[str, GoldTable] = {}
    for tname, raw in _mapping(data["tables"], "tables").items():
        where = f"tables.{tname}"
        if not tname.startswith("gold_"):
            raise MetadataError(f"{where}: gold table names start with 'gold_'")
        body = _mapping(raw, where)
        _keys(body, where, {"grain", "description", "key", "columns"})
        grain = _str(body["grain"], f"{where}.grain")
        if grain not in vocabulary.grains:
            raise MetadataError(f"{where}.grain: unknown grain {grain!r}")
        columns: dict[str, GoldColumn] = {}
        for cname, craw in _mapping(body["columns"], f"{where}.columns").items():
            cw = f"{where}.columns.{cname}"
            cb = _mapping(craw, cw)
            _keys(cb, cw, {"type"}, {"required", "from", "derive", "enum", "references", "description"})
            ctype = _gold_type(cb["type"], f"{cw}.type")
            required = cb.get("required", False)
            if not isinstance(required, bool):
                raise MetadataError(f"{cw}.required: expected true or false")
            if "from" in cb:
                sources = _str_list(cb["from"], f"{cw}.from")
            else:
                sources = (cname,) if cname in vocabulary.concepts else ()
            for s in sources:
                concept = vocabulary.concepts.get(s)
                if concept is None:
                    raise MetadataError(f"{cw}.from: unknown concept {s!r}")
                if ctype not in COMPATIBLE[concept.type]:
                    raise MetadataError(f"{cw}.from: concept {s!r} ({concept.type}) cannot load into {ctype}")
            derive = None
            if "derive" in cb:
                db = _mapping(cb["derive"], f"{cw}.derive")
                _keys(db, f"{cw}.derive", {"name"}, {"inputs", "optional"})
                dname = _str(db["name"], f"{cw}.derive.name")
                spec = DERIVATIONS.get(dname)
                if spec is None:
                    raise MetadataError(f"{cw}.derive.name: unknown derivation {dname!r}")
                if ctype not in spec.outputs:
                    raise MetadataError(f"{cw}.derive: {dname} cannot produce {ctype}")
                derive = DeriveSpec(dname, _str_list(db.get("inputs"), f"{cw}.derive.inputs"),
                                    _str_list(db.get("optional"), f"{cw}.derive.optional"))
            if not sources and derive is None:
                raise MetadataError(f"{cw}: no source (name is not a concept; add from or derive)")
            enum = _str_list(cb.get("enum"), f"{cw}.enum")
            if enum and ctype is not GoldType.VARCHAR:
                raise MetadataError(f"{cw}.enum: only VARCHAR columns take an enum")
            references = _str(cb["references"], f"{cw}.references") if "references" in cb else None
            description = _str(cb["description"], f"{cw}.description") if "description" in cb else None
            columns[cname] = GoldColumn(tname, cname, ctype, required, sources, derive, enum, references, description)
        key = _str_list(body["key"], f"{where}.key")
        if not key:
            raise MetadataError(f"{where}.key: needs at least one column")
        for k in key:
            if k not in columns:
                raise MetadataError(f"{where}.key: unknown column {k!r}")
            if not columns[k].required:
                raise MetadataError(f"{where}.key: key column {k!r} must be required")
        tables[tname] = GoldTable(tname, grain, _str(body["description"], f"{where}.description"), key, columns)

    spec = GoldSpec(tables)
    # Cross-table references resolve only once every table is read.
    for t in tables.values():
        for c in t.columns.values():
            if c.references is not None:
                target = spec.column(c.references)
                if target is None:
                    raise MetadataError(f"{c.ref}.references: unknown column {c.references!r}")
                if target.type is not c.type:
                    raise MetadataError(f"{c.ref}.references: type {c.type} differs from {target.ref} ({target.type})")
            if c.derive is not None:
                for r in (*c.derive.inputs, *c.derive.optional):
                    if "." in r:
                        if spec.column(r) is None:
                            raise MetadataError(f"{c.ref}.derive: unknown gold column {r!r}")
                    elif r not in vocabulary.concepts:
                        raise MetadataError(f"{c.ref}.derive: unknown concept {r!r}")
    return spec


def uncovered_measure_concepts(spec: GoldSpec, catalog: MetricCatalog) -> dict[str, tuple[str, ...]]:
    """Measures whose required concepts no gold column reads (they could never become available)."""
    used = spec.concepts_used()
    gaps: dict[str, tuple[str, ...]] = {}
    for name, measure in catalog.measures.items():
        missing = tuple(c for group in measure.requirement_sets() for c in group if c not in used)
        if missing:
            gaps[name] = tuple(dict.fromkeys(missing))
    return gaps
