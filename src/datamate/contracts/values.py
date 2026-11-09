"""Fixed value sets of the Phase 1 contract (spec §3.0, "Minimum contract values").

The sets may be extended only by adding values; existing values never change meaning.
"""
from enum import StrEnum


class CoverageState(StrEnum):
    """Processing state of a requested scope or, rolled up, of a whole operation."""

    NOT_STARTED = "not_started"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class Lifecycle(StrEnum):
    RUNNING = "running"
    FINISHED = "finished"


class InterpretationStatus(StrEnum):
    CANDIDATE = "candidate"
    PREFERRED = "preferred"
    AMBIGUOUS = "ambiguous"
    UNKNOWN = "unknown"
    REJECTED = "rejected"
    INVALID = "invalid"


class ValueState(StrEnum):
    PRESENT = "present"
    EMPTY = "empty"
    UNPROCESSED = "unprocessed"
    READ_FAILURE = "read_failure"
    PARSE_FAILURE = "parse_failure"


class InterpretationKind(StrEnum):
    REGION = "region"
    HEADER = "header"
    ROW_ROLE = "row_role"
    SHEET_RELATIONSHIP = "sheet_relationship"
    VIEW = "view"
    NUMBER = "number"
    DATE = "date"
    COLUMN_ROLE = "column_role"
    RELATIONSHIP = "relationship"
    CONVERSION = "conversion"


class IssueCategory(StrEnum):
    UNSUPPORTED_SOURCE = "unsupported_source"
    UNREADABLE_SOURCE = "unreadable_source"
    RESOURCE_LIMIT = "resource_limit"
    INVALID_CURSOR = "invalid_cursor"
    VALIDATION_REQUIRED = "validation_required"
    CORRUPT_CACHE = "corrupt_cache"
    STORAGE_EXHAUSTED = "storage_exhausted"
    INTERNAL_ERROR = "internal_error"
