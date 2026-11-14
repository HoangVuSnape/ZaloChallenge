"""Answer path (ADR 0004): metric query -> validator -> time label -> compiler -> formatted answer or abstain.

Two public seams: ``answer_question`` (with a model) and ``execute_metric_query`` (deterministic).
"""

from datamate.query.answer import Answer, AnswerResult, ConstrainedModel, answer_question, check_absence
from datamate.query.context import (
    ContextParams,
    FewShotExample,
    FewShotPool,
    QuestionContext,
    build_context,
)
from datamate.query.execute import Catalogs, Executed, Failure, SmeGold, execute_metric_query
from datamate.query.metric_query import (
    AbsenceClaim,
    MetricQuery,
    QueryError,
    TimeLabel,
    answer_schema,
    decoding_schema,
    metric_query_schema,
    parse_absence_claim,
    parse_metric_query,
)
from datamate.query.refine import RefineParams
from datamate.query.time_labels import Calendar, DateRange, TimeLabelError, resolve_time_label

__all__ = [
    "AbsenceClaim",
    "Answer",
    "AnswerResult",
    "Calendar",
    "Catalogs",
    "ConstrainedModel",
    "ContextParams",
    "DateRange",
    "Executed",
    "RefineParams",
    "Failure",
    "FewShotExample",
    "FewShotPool",
    "MetricQuery",
    "QueryError",
    "QuestionContext",
    "SmeGold",
    "TimeLabel",
    "TimeLabelError",
    "answer_question",
    "answer_schema",
    "build_context",
    "check_absence",
    "decoding_schema",
    "execute_metric_query",
    "metric_query_schema",
    "parse_absence_claim",
    "parse_metric_query",
    "resolve_time_label",
]
