"""Shared operation result (spec §3.9): ``items``, ``coverage``, ``issues``, continuation."""
from dataclasses import dataclass

from .source import Scope
from .values import CoverageState, IssueCategory, Lifecycle


@dataclass(frozen=True, slots=True)
class Budget:
    """Work limits for one operation.

    ``max_items`` and ``max_cells`` are deterministic and the normal stopping condition;
    ``max_wall_ms`` is a safety boundary only. ``None`` means no limit of that kind.
    """

    max_items: int | None = None
    max_cells: int | None = None
    max_wall_ms: int | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("max_items", self.max_items),
            ("max_cells", self.max_cells),
            ("max_wall_ms", self.max_wall_ms),
        ):
            if value is not None and value < 1:
                raise ValueError(f"{name} must be >= 1 when set, got {value}")


@dataclass(frozen=True, slots=True)
class Issue:
    """A failure isolated to ``scope``. Never evidence that data is absent."""

    category: IssueCategory
    detail: str
    scope: Scope | None = None
    can_continue: bool | None = None


@dataclass(frozen=True, slots=True)
class ScopeCoverage:
    scope: Scope
    state: CoverageState
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class Coverage:
    """Per-scope processing state, rolled up per operation.

    ``completed`` is limited to the declared scopes: it does not certify semantic
    correctness or recall, and an empty completed search is not proof of absence.
    """

    operation_id: str
    scopes: tuple[ScopeCoverage, ...] = ()

    @property
    def state(self) -> CoverageState:
        """``completed`` only if every scope is; mixed states are ``partial``."""
        states = {entry.state for entry in self.scopes}
        if not states or states == {CoverageState.NOT_STARTED}:
            return CoverageState.NOT_STARTED
        if states == {CoverageState.COMPLETED}:
            return CoverageState.COMPLETED
        if states == {CoverageState.FAILED}:
            return CoverageState.FAILED
        return CoverageState.PARTIAL


@dataclass(frozen=True, slots=True)
class OperationResult[T]:
    """What every Phase 1 operation returns. ``cursor`` is set only when work can continue."""

    lifecycle: Lifecycle
    items: tuple[T, ...]
    coverage: Coverage
    issues: tuple[Issue, ...] = ()
    cursor: str | None = None
    truncated: bool = False
