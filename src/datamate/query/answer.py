"""Seam ``answer_question``: question + SME gold + rulebook + calendar + model -> typed answer and one log record.

The model is any object satisfying ``ConstrainedModel``; ``runtime`` wires a real engine in (ADR 0002),
tests pass a fake. The model emits a metric query constrained by the schema built from this SME's
available catalog and the question's entity candidates; everything after that is deterministic.
"""

from __future__ import annotations

import datetime as dt
import json
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from datamate.linking import EntityCandidate, LinkParams, ambiguity
from datamate.query.execute import Executed, Failure, SmeGold, execute_metric_query
from datamate.query.metric_query import (
    AbsenceClaim,
    Filter,
    QueryError,
    answer_schema,
    parse_absence_claim,
    parse_metric_query,
)
from datamate.query.time_labels import Calendar


class ConstrainedModel(Protocol):
    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        """Return JSON text that conforms to ``schema``."""
        ...


@dataclass(frozen=True, slots=True)
class Answer:
    type: str               # number | percent | string | list | date | ... | abstain | unanswerable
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


def build_prompt(question: str, as_of_date: dt.date, gold: SmeGold, available: list[str],
                 candidates: list[EntityCandidate], absent: list[str] | None = None) -> str:
    """Minimal context: available measures with synonyms and entity candidates (ticket 10 grows this)."""
    measures = gold.catalogs.metrics.measures
    lines = [f"- {name}: {', '.join(measures[name].synonyms)}" for name in available]
    ents = [f"- {c.dimension} = {c.value} (điểm {c.score})" for c in candidates] or ["- (không có)"]
    parts = [
        "Chuyển câu hỏi thành metric query JSON theo schema.",
        f"Hôm nay (as_of_date): {as_of_date.isoformat()}",
        "Measure có dữ liệu:", *lines,
        "Entity tìm thấy trong câu hỏi:", *ents,
    ]
    if absent:
        parts += ['Shop không ghi các khái niệm sau; câu hỏi cần chúng thì trả {"output": "unanswerable", '
                  '"needs": [...]}:', ", ".join(absent)]
    return "\n".join([*parts, f"Câu hỏi: {question}"])


def check_absence(claim: AbsenceClaim, gold: SmeGold) -> Failure:
    """Rulebook §7 data absence, decided by code from the binding and README, never by the model alone."""
    needs = list(claim.needs)
    if gold.evidence is None:
        return Failure("absence_unverified", f"no binding evidence to check {needs}")
    if (doubt := gold.evidence.absence_failure(needs)) is not None:
        return Failure("absence_not_established", doubt)
    return Failure("data_absent", f"the shop does not record {needs}", data_absence=True)


def _ambiguous(filters: tuple[Filter, ...], candidates: list[EntityCandidate], params: LinkParams) -> Failure | None:
    """Hard abstain when a chosen value has a rival of the same dimension too close in score."""
    for f in filters:
        chosen = next(c for c in candidates if (c.dimension, c.value) == (f.dimension, f.value))
        if (rival := ambiguity(chosen, candidates, params)) is not None:
            return Failure("ambiguous_entity",
                           f"{f.dimension}: {f.value!r} ({chosen.score}) vs {rival.value!r} ({rival.score})")
    return None


def answer_question(qid: str, question: str, as_of_date: dt.date, gold: SmeGold, rulebook: str,
                    calendar: Calendar | None, model: ConstrainedModel, *,
                    normalized_question: str | None = None, link_params: LinkParams = LinkParams()) -> AnswerResult:
    """Answer one question; any failure becomes an abstain with its reason in the log."""
    started = time.perf_counter()
    log: dict[str, Any] = {"id": qid, "question": question, "as_of_date": as_of_date.isoformat(),
                           "thinking": None, "metric_query": None, "code": None, "output": None,
                           "time_range": None, "reason": None, "entity_candidates": []}
    raw_text: str | None = None
    result: Executed | Failure
    try:
        text = normalized_question or question
        available = gold.available_measures()
        candidates = gold.entity_index().candidates(text, link_params)
        log["entity_candidates"] = [{"dimension": c.dimension, "value": c.value, "score": c.score,
                                     "provenance": c.provenance} for c in candidates]
        allowed = {d: {c.value for c in candidates if c.dimension == d} for d in gold.available_dimensions()}
        absent = gold.absent_concepts()
        raw_text = model.generate(build_prompt(text, as_of_date, gold, available, candidates, absent),
                                  answer_schema(available, allowed, absent))
        decoded = json.loads(raw_text)
        if isinstance(decoded, Mapping) and isinstance(decoded.get("reasoning"), str):
            log["thinking"] = decoded["reasoning"]
        if (claim := parse_absence_claim(decoded, absent)) is not None:
            log["metric_query"] = claim.to_dict()
            result = check_absence(claim, gold)
        else:
            query = parse_metric_query(decoded, gold.catalogs.metrics, available, allowed)
            log["metric_query"] = query.to_dict()
            linked = (*query.filters, *((query.compare.member,) if query.compare and query.compare.member else ()))
            result = _ambiguous(linked, candidates, link_params) or execute_metric_query(
                query, gold, as_of_date, rulebook, calendar)
    except QueryError as err:
        result = Failure(err.kind, err.detail)
    except json.JSONDecodeError as err:
        result = Failure("invalid_query", f"model output is not JSON: {err}")
    except Exception as err:  # noqa: BLE001 - one question must never stop the run
        result = Failure("error", f"{type(err).__name__}: {err}")

    if isinstance(result, Executed):
        answer = Answer(result.answer_type, result.value)
        log.update(code=result.sql, output=result.raw_output)
    elif result.data_absence:
        answer = Answer("unanswerable", reason=result.reason)
        log.update(code=result.sql, reason=result.reason)
    else:
        answer = Answer("abstain", reason=result.reason)
        log.update(code=result.sql, reason=result.reason)
    if result.time_range is not None:
        log["time_range"] = result.time_range.to_dict()
    log["model_output"] = raw_text
    log["answer"] = answer.submission(qid)
    log["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 3)
    return AnswerResult(answer, log)
