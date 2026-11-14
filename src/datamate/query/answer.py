"""Seam ``answer_question``: question + SME gold + rulebook + calendar + model -> typed answer and one log record.

The model is any object satisfying ``ConstrainedModel``; ``runtime`` wires a real engine in (ADR 0002),
tests pass a fake. The model emits a metric query constrained by the schema built from this SME's
available catalog and the question's entity candidates; everything after that is deterministic.
When the voted answer has a context gap code can fill (``query.refine``), the model is asked again with
that context, up to ``RefineParams.max_rounds`` times.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Protocol, cast

from datamate.linking import EntityCandidate, LinkParams, ambiguity
from datamate.query.context import ContextParams, FewShotPool, QuestionContext, build_context
from datamate.query.execute import Executed, Failure, SmeGold, execute_metric_query
from datamate.query.metric_query import (
    AbsenceClaim,
    Filter,
    QueryError,
    decoding_schema,
    parse_absence_claim,
    parse_metric_query,
)
from datamate.query.question_shape import type_agrees
from datamate.query.refine import RefineParams, accepts, diagnose, relink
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


# Which step of the answer path a failure comes from, by its reason kind (log["stage"]). Any other kind is
# an execution failure. "ok" = an executed answer, "unanswerable" = established data absence.
STAGE_OF_KIND: dict[str, str] = {
    "entity_not_linked": "linking", "ambiguous_entity": "linking",
    "model_error": "model_call",
    "invalid_query": "model_output", "invalid_time_label": "model_output", "measure_unavailable": "model_output",
    "rule_changed": "rulebook", "rule_missing": "rulebook", "unsupported_answer_type": "rulebook",
    "absence_unverified": "absence", "absence_not_established": "absence",
}


def stage_of(kind: str | None) -> str:
    return STAGE_OF_KIND.get(kind or "", "execute")


class BatchModel(Protocol):
    """Optional richer interface (``engines.VllmJsonModel``): several prompts in one call, with log-probs."""

    def generate_many(self, prompts: Sequence[str], schemas: Sequence[Mapping[str, Any]]) -> Sequence[Any]:
        """Objects with ``text`` and ``mean_logprob`` (float or None), one per prompt."""
        ...


class _ModelError(RuntimeError):
    """The model call itself failed (no output to parse)."""


@dataclass(frozen=True, slots=True)
class _Setup:
    """What one prompt was built from, so a refinement round can rebuild it with more context."""

    text: str
    variant: int
    candidates: list[EntityCandidate]
    ctx: QuestionContext


@dataclass(slots=True)
class _Attempt:
    variant: int
    raw: str | None
    thinking: str | None = None
    query: dict[str, Any] | None = None
    result: Executed | Failure | None = None
    mean_logprob: float | None = None
    link_score: float = 1.0
    setup: int = 0          # index of its ``_Setup``
    round: int = 0          # 0 = first generation, n = n-th refinement round

    def vote_key(self) -> str | None:
        """Same key for the same final answer; failures (abstains) do not vote."""
        r = self.result
        if isinstance(r, Executed):
            return json.dumps({"type": r.answer_type, "answer": r.value}, ensure_ascii=False, sort_keys=True,
                              default=str)
        if isinstance(r, Failure) and r.data_absence:
            return json.dumps({"type": "unanswerable"})
        return None


# INFO: which step a question is in (progress); DEBUG: what each step produced (full run log).
_log = logging.getLogger(__name__)


def _generate(model: ConstrainedModel, prompts: list[str], schemas: list[Mapping[str, Any]]
              ) -> list[tuple[str, float | None]]:
    many = getattr(model, "generate_many", None)
    if callable(many):
        outs = cast(Sequence[Any], many(prompts, schemas))
        return [(str(o.text), o.mean_logprob) for o in outs]
    return [(model.generate(p, s), None) for p, s in zip(prompts, schemas, strict=True)]


def _run(attempt: _Attempt, gold: SmeGold, candidates: list[EntityCandidate], allowed: Mapping[str, Any],
         available: list[str], absent: list[str], link_params: LinkParams, as_of_date: dt.date, rulebook: str,
         calendar: Calendar | None) -> None:
    """Parse, validate and execute one model output, filling ``attempt``; never raises."""
    try:
        decoded = json.loads(attempt.raw or "")
        if isinstance(decoded, Mapping):
            reasoning = cast(Mapping[str, Any], decoded).get("reasoning")
            if isinstance(reasoning, str):
                attempt.thinking = reasoning
        if (claim := parse_absence_claim(decoded, absent)) is not None:
            attempt.query = claim.to_dict()
            attempt.result = check_absence(claim, gold)
            return
        query = parse_metric_query(decoded, gold.catalogs.metrics, available, allowed)
        attempt.query = query.to_dict()
        linked = (*query.filters, *((query.compare.member,) if query.compare and query.compare.member else ()))
        scores = [c.score for f in linked for c in candidates if (c.dimension, c.value) == (f.dimension, f.value)]
        attempt.link_score = min(scores, default=1.0)
        attempt.result = _ambiguous(linked, candidates, link_params) or execute_metric_query(
            query, gold, as_of_date, rulebook, calendar)
    except QueryError as err:
        attempt.result = Failure(err.kind, err.detail, dimension=err.dimension)
    except json.JSONDecodeError as err:
        attempt.result = Failure("invalid_query", f"model output is not JSON: {err}")
    except Exception as err:  # noqa: BLE001 - one question must never stop the run
        attempt.result = Failure("error", f"{type(err).__name__}: {err}")
        _log.warning("variant %d: execution raised", attempt.variant, exc_info=True)


def _vote(attempts: list[_Attempt]) -> tuple[_Attempt, float]:
    """Winner by execution result (most votes, ties to the earliest variant) and its agreement share."""
    counts: dict[str, int] = {}
    for a in attempts:
        if (key := a.vote_key()) is not None:
            counts[key] = counts.get(key, 0) + 1
    if not counts:
        return attempts[0], 0.0
    best = max(counts.values())
    winner = next(a for a in attempts if (key := a.vote_key()) is not None and counts[key] == best)
    return winner, best / len(attempts)


def _share(winner: _Attempt, attempts: list[_Attempt]) -> float:
    """Share of all attempts (refinements included) that reached the winner's answer."""
    key = winner.vote_key()
    return 0.0 if key is None else sum(a.vote_key() == key for a in attempts) / len(attempts)


def answer_question(qid: str, question: str, as_of_date: dt.date, gold: SmeGold, rulebook: str,
                    calendar: Calendar | None, model: ConstrainedModel, *,
                    normalized_question: str | None = None, link_params: LinkParams = LinkParams(),
                    pool: FewShotPool | None = None, business_id: str | None = None,
                    context_params: ContextParams | None = None, k: int = 1,
                    refine: RefineParams | None = None) -> AnswerResult:
    """Answer one question; any failure becomes an abstain with its reason in the log.

    ``pool`` holds labelled train questions for few-shot; ``business_id`` keeps the asked shop's own
    questions out of it. ``k`` > 1 turns on self-consistency (ticket 13): up to ``k`` greedy generations
    whose prompts differ by few-shot order and by raw vs normalised question; identical prompts are
    generated once. The answer is the execution result with most votes; ``log["signals"]`` carries the
    agreement and the other calibrator inputs. ``refine`` bounds the context-gap loop (default
    ``RefineParams()``; ``max_rounds=0`` turns it off); ``log["refine"]`` lists its rounds.
    """
    refine = refine if refine is not None else RefineParams()
    context_params = context_params or ContextParams()
    started = time.perf_counter()
    log: dict[str, Any] = {"id": qid, "question": question, "as_of_date": as_of_date.isoformat(),
                           "thinking": None, "metric_query": None, "code": None, "output": None,
                           "time_range": None, "reason": None, "entity_candidates": [], "context": None,
                           "signals": None, "refine": []}
    attempts: list[_Attempt] = []
    agreement = 0.0
    timings: dict[str, int] = {}
    clock = time.perf_counter()

    def lap(step: str) -> int:
        nonlocal clock
        now = time.perf_counter()
        ms = int(round((now - clock) * 1000))
        timings[step] = timings.get(step, 0) + ms
        clock = now
        return ms

    def run_attempt(attempt: _Attempt, setup: _Setup) -> None:
        _run(attempt, gold, setup.candidates, setup.ctx.allowed, list(setup.ctx.available), list(setup.ctx.absent),
             link_params, as_of_date, rulebook, calendar)

    def refine_loop(winner: _Attempt) -> _Attempt:
        """Ask again while the current answer has a context gap code can fill (``query.refine``)."""
        feedback: list[str] = []
        seen: set[str] = set()
        for rnd in range(1, refine.max_rounds + 1):
            gap = diagnose(question, winner.result, winner.raw)
            if gap is None:
                break
            step: dict[str, Any] = {"round": rnd, "gap": gap.kind, "detail": gap.detail}
            log["refine"].append(step)
            if gap.key in seen:
                step["action"] = "stop: same gap again"
                break
            seen.add(gap.key)
            base = setups[winner.setup]
            candidates = base.candidates
            if gap.relink_dimension is not None:
                extra, why = relink(gold, base.text, gap.relink_dimension, candidates, link_params, refine)
                if why is not None:
                    step["action"] = f"stop: {why}"
                    break
                candidates = sorted([*candidates, *extra], key=lambda c: (-c.score, c.dimension, c.value))
                step["added"] = [{"dimension": c.dimension, "value": c.value, "score": c.score} for c in extra]
            feedback.append(gap.feedback)
            params = replace(context_params, max_candidates=max(context_params.max_candidates, refine.max_candidates))
            ctx = build_context(base.text, as_of_date, gold, rulebook, candidates, pool=pool,
                                business_id=business_id, params=params, variant=base.variant, feedback=feedback)
            _log.info("%s step refine %d: %s", qid, rnd, gap.key)
            _log.debug("%s refine prompt %d (%d chars):\n%s", qid, rnd, len(ctx.prompt), ctx.prompt)
            try:
                (raw, logprob), = _generate(model, [ctx.prompt], [decoding_schema(ctx.schema)])
            except Exception as err:  # noqa: BLE001 - keep the answer we have
                lap("refine")
                step["action"] = f"stop: model failed ({type(err).__name__})"
                break
            setups.append(_Setup(base.text, base.variant, candidates, ctx))
            attempt = _Attempt(base.variant, raw, mean_logprob=logprob, setup=len(setups) - 1, round=rnd)
            run_attempt(attempt, setups[-1])
            attempts.append(attempt)
            lap("refine")
            res = attempt.result
            step["result"] = "ok" if isinstance(res, Executed) else res.kind if res is not None else None
            if not accepts(gap, res):
                step["action"] = "kept the first answer"
                break
            step["action"] = "replaced"
            winner = attempt
        return winner

    try:
        prompts: list[str] = []
        setups: list[_Setup] = []
        two_texts = bool(normalized_question) and normalized_question != question
        for v in range(max(1, k)):
            # Odd variants read the raw question when a normalised one differs; few-shot order rotates.
            text = question if two_texts and v % 2 else (normalized_question or question)
            _log.info("%s step linking (variant %d)", qid, v)
            candidates = gold.entity_index().candidates(text, link_params)
            ms = lap("linking")
            _log.debug("%s linking done in %d ms: %s", qid, ms,
                       [(c.dimension, c.value, round(c.score, 3)) for c in candidates])
            _log.info("%s step context", qid)
            variant = v // 2 if two_texts else v
            ctx = build_context(text, as_of_date, gold, rulebook, candidates, pool=pool, business_id=business_id,
                                params=context_params, variant=variant)
            ms = lap("context")
            _log.debug("%s context done in %d ms: %s", qid, ms, ctx.log())
            if v == 0:
                log["entity_candidates"] = [{"dimension": c.dimension, "value": c.value, "score": c.score,
                                             "provenance": c.provenance} for c in candidates]
                log["context"] = ctx.log()
            if ctx.prompt in prompts:
                continue                       # greedy decoding: the same prompt gives the same output
            prompts.append(ctx.prompt)
            setups.append(_Setup(text, variant, candidates, ctx))
        _log.info("%s step model: %d prompt(s), waiting for the model", qid, len(prompts))
        for n, p in enumerate(prompts):
            _log.debug("%s prompt %d (%d chars):\n%s", qid, n, len(p), p)
        try:
            # xgrammar-compatible: bounds are re-checked by the parser, see decoding_schema
            outputs = _generate(model, prompts, [decoding_schema(s.ctx.schema) for s in setups])
        except Exception as err:  # noqa: BLE001 - endpoint down, timeout, engine error: abstain this question
            ms = lap("model")
            _log.warning("%s model failed after %.1f s: %s: %s", qid, ms / 1000, type(err).__name__, err)
            raise _ModelError(f"{type(err).__name__}: {err}") from err
        ms = lap("model")
        _log.info("%s model answered in %.1f s", qid, ms / 1000)
        for n, (raw, logprob) in enumerate(outputs):
            _log.debug("%s model output %d (mean logprob %s):\n%s", qid, n, logprob, raw)
        _log.info("%s step execute", qid)
        for v, (setup, (raw, logprob)) in enumerate(zip(setups, outputs, strict=True)):
            attempt = _Attempt(v, raw, mean_logprob=logprob, setup=v)
            run_attempt(attempt, setup)
            attempts.append(attempt)
            res = attempt.result
            _log.debug("%s variant %d metric query: %s", qid, v, json.dumps(attempt.query, ensure_ascii=False))
            if isinstance(res, Executed):
                _log.debug("%s variant %d SQL:\n%s\n-> %s", qid, v, res.sql, res.raw_output)
            elif res is not None:
                _log.debug("%s variant %d failed: %s (SQL: %s)", qid, v, res.reason, res.sql)
        ms = lap("execute")
        _log.debug("%s execute done in %d ms", qid, ms)
        winner, _ = _vote(attempts)
        winner = refine_loop(winner)
        agreement = _share(winner, attempts)
    except _ModelError as err:
        winner = _Attempt(0, None, result=Failure("model_error", str(err)))
        attempts = [winner]
    except Exception as err:  # noqa: BLE001 - one question must never stop the run
        _log.warning("%s raised", qid, exc_info=True)
        winner = _Attempt(0, None, result=Failure("error", f"{type(err).__name__}: {err}"))
        attempts = attempts or [winner]

    result = winner.result or Failure("error", "no model output")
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
    log["metric_query"] = winner.query
    if len(attempts) == 1:
        log["thinking"] = winner.thinking
        log["model_output"] = winner.raw
    else:
        log["thinking"] = [a.thinking if a.thinking is not None else (a.raw or "") for a in attempts]
        log["model_output"] = [a.raw for a in attempts]
        log["attempts"] = [{"variant": a.variant, "round": a.round, "metric_query": a.query,
                            "answer": json.loads(key) if (key := a.vote_key()) else None,
                            "reason": a.result.reason if isinstance(a.result, Failure) else None}
                           for a in attempts]
    shape = type_agrees(question, answer.type)     # regex on the wording; None = no opinion
    log["signals"] = {"k": max(1, k), "variants": len(attempts), "agreement": round(agreement, 4),
                      "refine_rounds": winner.round,
                      "link_score": winner.link_score, "mean_logprob": winner.mean_logprob,
                      "answer_type": answer.type, "regex_agrees": shape == 1.0, "regex_disagrees": shape == 0.0}
    if isinstance(result, Executed):
        log["stage"] = "ok"
    elif result.data_absence:
        log["stage"] = "unanswerable"
    else:
        log["stage"] = stage_of(result.kind)
    log["reason_kind"] = None if isinstance(result, Executed) else result.kind
    log["timings_ms"] = timings
    log["answer"] = answer.submission(qid)
    log["elapsed_ms"] = int(round((time.perf_counter() - started) * 1000))
    return AnswerResult(answer, log)
