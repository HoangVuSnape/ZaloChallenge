"""Per-question traces of an evaluation run: one JSON file per question, and where each one failed.

Development tool used by ``eval_train``. ``RecordingModel`` wraps any model (oracle, local vLLM, hosted
endpoint) and keeps every call: the prompt and schema sent, the raw text back, latency, and for a hosted
endpoint the HTTP exchanges (status, retries, raw response). ``Tracer`` receives each answer from
``datamate.runtime.run`` (``on_answer``), joins it with the reference answer and the model calls of that
question, and writes ``traces/<id>.json``; ``report()`` builds ``stage_report.json``.

``failed_at`` says where a question went wrong:
- ``ok``: correct answer;
- ``wrong_answer``: an answer was computed but differs from the reference (wrong metric query, wrong
  entity, or gold / rule error: compare ``metric_query`` and ``execute`` with the reference);
- ``wrong_unanswerable``: answered ``unanswerable`` when the reference has an answer, or the reverse;
- an abstain stage: ``gold_build``, ``deadline``, ``linking``, ``model_call`` (the request failed),
  ``model_output`` (invalid JSON / query / time label), ``rulebook``, ``absence``, ``execute``,
  ``calibrator``.
"""

from __future__ import annotations

import json
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

STEPS = ("linking", "context", "model", "execute")


@dataclass(frozen=True, slots=True)
class _Out:
    text: str
    mean_logprob: float | None


class RecordingModel:
    """Delegates to ``inner`` and records each call; ``drain()`` returns and clears the calls so far."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self._calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def _exchanges(self) -> list[dict[str, Any]]:
        got: list[dict[str, Any]] = list(getattr(self.inner, "exchanges", None) or [])
        if got:
            self.inner.exchanges.clear()
        return got

    def _record(self, prompts: Sequence[str], schemas: Sequence[Mapping[str, Any]], outputs: Sequence[Any] | None,
                started: float, error: BaseException | None) -> None:
        latency = int(round((time.perf_counter() - started) * 1000))
        exchanges = self._exchanges()
        with self._lock:
            for i, (prompt, schema) in enumerate(zip(prompts, schemas, strict=True)):
                out = outputs[i] if outputs is not None else None
                self._calls.append({
                    "prompt": prompt, "schema": schema,
                    "output": None if out is None else str(getattr(out, "text", out)),
                    "mean_logprob": getattr(out, "mean_logprob", None),
                    "latency_ms": latency, "batch_size": len(prompts),
                    "error": None if error is None else f"{type(error).__name__}: {error}",
                    "http": exchanges if i == 0 else [],
                })

    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        started = time.perf_counter()
        try:
            text = self.inner.generate(prompt, schema)
        except BaseException as err:
            self._record([prompt], [schema], None, started, err)
            raise
        self._record([prompt], [schema], [text], started, None)
        return text

    def generate_many(self, prompts: Sequence[str], schemas: Sequence[Mapping[str, Any]]) -> list[Any]:
        started = time.perf_counter()
        many: Callable[..., Sequence[Any]] | None = getattr(self.inner, "generate_many", None)
        try:
            outs = list(many(prompts, schemas)) if callable(many) else \
                [_Out(self.inner.generate(p, s), None) for p, s in zip(prompts, schemas, strict=True)]
        except BaseException as err:
            self._record(prompts, schemas, None, started, err)
            raise
        self._record(prompts, schemas, outs, started, None)
        return outs

    def count_tokens(self, text: str) -> int:
        return int(self.inner.count_tokens(text))

    def drain(self) -> list[dict[str, Any]]:
        with self._lock:
            calls, self._calls = self._calls, []
        return calls


def failed_at(submission: Mapping[str, Any], log: Mapping[str, Any], points: int) -> str:
    if points == 1:
        return "ok"
    if points == -1:
        return "wrong_unanswerable" if submission.get("type") == "unanswerable" else "wrong_answer"
    return str(log.get("stage") or "execute")


class Tracer:
    """Writes ``traces/<id>.json`` as answers arrive; keeps a small row per question for the report."""

    def __init__(self, folder: Path, refs: Mapping[str, Mapping[str, Any]], scorer: Callable[..., int] | None,
                 recorder: RecordingModel | None, labels: Mapping[str, Mapping[str, Any]] | None = None) -> None:
        """``scorer=None``: a split without answers (public test). ``points`` is then null and ``failed_at``
        is ``answered`` for any non-abstain answer (not a judgement of correctness), else the abstain stage."""
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self.refs, self.scorer, self.recorder, self.labels = refs, scorer, recorder, labels or {}
        self.rows: list[dict[str, Any]] = []

    def __call__(self, question: Mapping[str, Any], submission: Mapping[str, Any], log: Mapping[str, Any]) -> None:
        qid = str(question["id"])
        ref = self.refs.get(qid, {})
        if self.scorer is None:
            points = None
            where = "answered" if submission.get("type") != "abstain" else failed_at(submission, log, 0)
        else:
            points = self.scorer(submission, ref)
            where = failed_at(submission, log, points)
        label = self.labels.get(qid) or {}
        trace = {
            "id": qid, "business_id": question.get("business_id"), "question": question.get("question"),
            # set when the run read a rewritten text (eval_train --normalized): the original wording
            "question_raw": question.get("question_raw"),
            "as_of_date": question.get("as_of_date"),
            "failed_at": where, "points": points,
            "submitted": submission, "reference": ref, "answer_before_calibrator": log.get("answer_raw"),
            "reason": log.get("reason"), "reason_kind": log.get("reason_kind"),
            "timings_ms": {**(log.get("timings_ms") or {}), "shop_build": log.get("shop_build_ms"),
                           "total": log.get("elapsed_ms")},
            "steps": {
                "linking": {"candidates": log.get("entity_candidates")},
                "context": log.get("context"),
                "model": {"calls": self.recorder.drain() if self.recorder else [],
                          "thinking": log.get("thinking"), "output": log.get("model_output"),
                          "attempts": log.get("attempts")},
                "metric_query": log.get("metric_query"),
                "execute": {"time_range": log.get("time_range"), "sql": log.get("code"), "output": log.get("output")},
                "calibrator": {"p": log.get("calibrated_p"), "signals": log.get("signals")},
            },
            "labelled_queries": label.get("labels"),
        }
        path = self.folder / f"{qid}.json"
        _ = path.write_text(json.dumps(trace, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        self.rows.append({"id": qid, "business_id": trace["business_id"], "failed_at": where,
                          "reason_kind": trace["reason_kind"], "answer_type": ref.get("type"),
                          "timings_ms": trace["timings_ms"]})

    def report(self) -> dict[str, Any]:
        by_stage: dict[str, list[str]] = defaultdict(list)
        by_kind: Counter[str] = Counter()
        by_type: dict[str, Counter[str]] = defaultdict(Counter)
        for r in self.rows:
            by_stage[r["failed_at"]].append(r["id"])
            if r["reason_kind"]:
                by_kind[r["reason_kind"]] += 1
            by_type[str(r["answer_type"])][r["failed_at"]] += 1
        steps: dict[str, list[int]] = defaultdict(list)
        for r in self.rows:
            for step in (*STEPS, "total"):
                value = r["timings_ms"].get(step)
                if isinstance(value, int):
                    steps[step].append(value)
        return {
            "questions": len(self.rows),
            "failed_at": {k: {"count": len(v), "ids": v}
                          for k, v in sorted(by_stage.items(), key=lambda kv: -len(kv[1]))},
            "reason_kind": dict(by_kind.most_common()),
            "by_answer_type": {t: dict(c.most_common()) for t, c in sorted(by_type.items())},
            "mean_ms_per_step": {k: round(sum(v) / len(v)) for k, v in steps.items() if v},
            "traces": str(self.folder),
        }
