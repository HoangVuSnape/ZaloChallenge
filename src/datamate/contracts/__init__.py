"""Shared, data-only contract types used by both preprocessing branches.

No I/O and no logic beyond field validation and the coverage roll-up. This package
imports nothing else from ``datamate``. A change here is a cross-team decision: update
the spec (§3.9), every consumer and the integration tests in the same change.
"""
from .operation import Budget, Coverage, Issue, OperationResult, ScopeCoverage
from .source import Region, Scope, SourceRef
from .values import (
    CoverageState,
    InterpretationKind,
    InterpretationStatus,
    IssueCategory,
    Lifecycle,
    ValueState,
)

__all__ = [
    "Budget",
    "Coverage",
    "CoverageState",
    "InterpretationKind",
    "InterpretationStatus",
    "Issue",
    "IssueCategory",
    "Lifecycle",
    "OperationResult",
    "Region",
    "Scope",
    "ScopeCoverage",
    "SourceRef",
    "ValueState",
]
