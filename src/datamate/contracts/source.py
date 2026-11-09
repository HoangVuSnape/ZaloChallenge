"""Source references and request scopes (spec §3.0 scope, §3.9 ``SourceRef``).

Rows and columns are 1-based sheet coordinates; CSV rows are 1-based physical records.
A reader that returns an offset window must translate to these coordinates.
"""
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal


def _positive(name: str, value: int | None) -> None:
    if value is not None and value < 1:
        raise ValueError(f"{name} is 1-based and must be >= 1, got {value}")


@dataclass(frozen=True, slots=True)
class Region:
    """Inclusive 1-based row/column bounds; an omitted bound is open."""

    first_row: int | None = None
    last_row: int | None = None
    first_col: int | None = None
    last_col: int | None = None

    def __post_init__(self) -> None:
        _positive("first_row", self.first_row)
        _positive("last_row", self.last_row)
        _positive("first_col", self.first_col)
        _positive("last_col", self.last_col)
        for first, last in ((self.first_row, self.last_row), (self.first_col, self.last_col)):
            if first is not None and last is not None and first > last:
                raise ValueError(f"region bounds are inverted: {first} > {last}")


@dataclass(frozen=True, slots=True)
class SourceRef:
    """Stable pointer to original business data.

    ``path`` is relative to the business directory and uses ``/``. ``unit_kind`` and
    ``unit_id`` name the source unit (for example a sheet or a SQLite table). Duplicate
    columns are distinguished by ``column`` position; where unique attribution is
    unavailable, leave the position unset rather than inventing a key.
    """

    path: str
    unit_kind: str
    unit_id: str | None = None
    region: Region | None = None
    row: int | None = None
    column: int | None = None
    record_id: str | None = None

    def __post_init__(self) -> None:
        pure = PurePosixPath(self.path)
        if not self.path or pure.is_absolute() or ".." in pure.parts or "\\" in self.path:
            raise ValueError(f"path must be business-relative and use '/': {self.path!r}")
        if not self.unit_kind:
            raise ValueError("unit_kind is required")
        _positive("row", self.row)
        _positive("column", self.column)


@dataclass(frozen=True, slots=True)
class Scope:
    """A business plus ``"all"`` or an explicit list of sources, with an optional region.

    The business identifier locates input; it never selects business-specific logic.
    """

    business: str
    sources: Literal["all"] | tuple[SourceRef, ...] = "all"
    region: Region | None = None

    def __post_init__(self) -> None:
        if not self.business:
            raise ValueError("business is required")
        if self.sources != "all" and not self.sources:
            raise ValueError("an empty source list is ambiguous; use 'all' or name sources")
