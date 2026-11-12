"""Seam ``answer_question``: question + SME gold + rulebook + calendar + model -> typed answer and one log record.

The model is any object satisfying ``ConstrainedModel``; ``runtime`` wires a real engine in (ADR 0002),
tests pass a fake. The model emits a metric query constrained by the schema built from this SME's
available catalog; everything after that is deterministic (``execute_metric_query``).
"""

from __future__ import annotations

import datetime as dt
import json
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from datamate.query.execute import Executed, Failure, SmeGold, execute_metric_query
from datamate.query.metric_query import QueryError, metric_query_schema, parse_metric_query
from datamate.query.time_labels import Calendar


class ConstrainedModel(Protocol):
    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        """Return JSON text that conforms to ``schema``."""
        ...


@dataclass(frozen=True, slots=True)
class Answer:
    type: str               # number | percent | ... | abstain | unanswerable
    value: Any = None
    reason: str | None = None

    def submission(self, qid: str) -> dict[str, Any]:
        if self.type == "abstain":
            return {"id": qid, "type": "abstain"}
        if self.type == "unanswerable":
            return {"id": qid, "type": "unanswerable", "reason": self.reason or ""}
        return {"id": qid, "type": self.type, "answer": self.value}


@dataclass(frozen=True, slots=True)
class AnswerResult:
    answer: Answer
    log: dict[str, Any]


def build_prompt(question: str, as_of_date: dt.date, gold: SmeGold, available: list[str]) -> str:
    """Minimal context: the available measures with their Vietnamese synonyms (ticket 10 grows this)."""
    measures = gold.catalogs.metrics.measures
    lines = [f"- {name}: {', '.join(measures[name].synonyms)}" for name in available]
    return "\n".join([
        "Chuyển câu hỏi thành metric query JSON theo schema.",
        f"Hôm nay (as_of_date): {as_of_date.isoformat()}",
        "Measure có dữ liệu:", *lines,
        f"Câu hỏi: {question}",
    ])


def answer_question(qid: str, question: str, as_of_date: dt.date, gold: SmeGold, rulebook: str,
                    calendar: Calendar | None, model: ConstrainedModel, *,
                    normalized_question: str | None = None) -> AnswerResult:
    """Answer one question; any failure becomes an abstain with its reason in the log."""
    started = time.perf_counter()
    log: dict[str, Any] = {"id": qid, "question": question, "as_of_date": as_of_date.isoformat(),
                           "thinking": None, "metric_query": None, "code": None, "output": None,
                           "time_range": None, "reason": None}
    available = gold.available_measures()
    raw_text: str | None = None
    result: Executed | Failure
    try:
        raw_text = model.generate(build_prompt(normalized_question or question, as_of_date, gold, available),
                                  metric_query_schema(available))
        decoded = json.loads(raw_text)
        if isinstance(decoded, Mapping) and isinstance(decoded.get("reasoning"), str):
            log["thinking"] = decoded["reasoning"]
        query = parse_metric_query(decoded, gold.catalogs.metrics, available)
        log["metric_query"] = query.to_dict()
        result = execute_metric_query(query, gold, as_of_date, rulebook, calendar)
    except QueryError as err:
        result = Failure(err.kind, err.detail)
    except json.JSONDecodeError as err:
        result = Failure("invalid_query", f"model output is not JSON: {err}")
    except Exception as err:  # noqa: BLE001 - one question must never stop the run
        result = Failure("error", f"{type(err).__name__}: {err}")

    if isinstance(result, Executed):
        answer = Answer(result.answer_type, result.value)
        log.update(code=result.sql, output=result.raw_output)
    else:
        answer = Answer("abstain", reason=result.reason)
        log.update(code=result.sql, reason=result.reason)
    if result.time_range is not None:
        log["time_range"] = result.time_range.to_dict()
    log["model_output"] = raw_text
    log["answer"] = answer.submission(qid)
    log["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 3)
    return AnswerResult(answer, log)
