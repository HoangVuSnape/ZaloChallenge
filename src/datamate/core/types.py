"""Data contracts and immutable data structures for DataMate."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
import polars as pl


class AnswerType(str, Enum):
    """Supported answer types conforming to competition evaluation rules."""
    NUMBER = "number"
    PERCENT = "percent"
    STRING = "string"
    BOOLEAN = "boolean"
    DATE = "date"
    LIST = "list"
    TABLE = "table"
    UNANSWERABLE = "unanswerable"
    ABSTAIN = "abstain"


@dataclass(frozen=True)
class RawFileInfo:
    """Metadata of an ingested raw file."""
    file_path: str
    filename: str
    extension: str  # .xlsx, .csv, .sqlite
    file_size_bytes: int
    sheet_names: List[str] = field(default_factory=list)


@dataclass
class CleaningStats:
    """Audit metrics produced during table cleaning."""
    original_rows: int = 0
    cleaned_rows: int = 0
    summary_rows_pruned: int = 0
    header_offset: int = 0
    empty_rows_dropped: int = 0
    empty_columns_dropped: int = 0
    ffill_applied: bool = False
    notes: List[str] = field(default_factory=list)


@dataclass
class CleanedTable:
    """A cleaned table ready to be registered into DuckDB."""
    table_name: str
    original_file: str
    sheet_name: str
    df: pl.DataFrame
    stats: CleaningStats
    column_names: List[str] = field(default_factory=list)
    column_types: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Question:
    """A question item from the competition dataset."""
    id: str
    business_id: str
    question_text: str
    as_of_date: Optional[str] = None
    target_type: Optional[AnswerType] = None


@dataclass
class QueryFrame:
    """Parsed semantic frame of a business question."""
    question_id: str
    entity: Optional[str] = None
    metric: Optional[str] = None
    date_window: Optional[Dict[str, str]] = None
    is_temporal: bool = False
    requires_cross_table: bool = False
    detected_answer_type: Optional[AnswerType] = None


@dataclass
class ExecutionResult:
    """Outcome of running SQL query in DuckDB."""
    sql_text: str
    success: bool
    raw_value: Any = None
    row_count: int = 0
    column_names: List[str] = field(default_factory=list)
    execution_time_ms: float = 0.0
    error_message: Optional[str] = None
    flags: List[str] = field(default_factory=list)


@dataclass
class Prediction:
    """Final serialized prediction output conforming to submission schema."""
    id: str
    answer_type: AnswerType
    value: Any = None
    confidence_score: float = 1.0
    decision_reason: str = ""
    execution_sql: Optional[str] = None

    def to_submission_dict(self) -> Dict[str, Any]:
        """Convert to official submission JSONL dictionary."""
        return {
            "id": self.id,
            "type": self.answer_type.value,
            "answer": self.value,
        }
