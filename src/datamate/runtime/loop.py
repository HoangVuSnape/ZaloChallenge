"""Per-question run loop (answer-path ticket 11): ``/data`` -> ``/result/submission.jsonl`` + ``/result/logs/``.

- Questions are grouped by shop so each shop's gold is built once; within a shop they keep file order.
- Every answer is appended and flushed as soon as it is final, with its log record; a crash or a stop at
  the time limit keeps what is done.
- A question that raises abstains; a shop whose gold cannot be built abstains all its questions (a
  pipeline failure is never ``unanswerable``).
- Global deadline: once less than ``reserve_s`` remains, every remaining question is written as abstain.
- The calibrator (ticket 13), when packaged, turns low-confidence answers into abstains; the log keeps
  the answer it replaced.
"""

from __future__ import annotations

import datetime as dt
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import IO, Any

from datamate.linking import LinkParams
from datamate.query import Calendar, Catalogs, ConstrainedModel, ContextParams, FewShotPool, SmeGold, answer_question
from datamate.runtime.calibrator import Calibrator
from datamate.runtime.shop import build_sme_gold

SUBMISSION = "submission.jsonl"
LOG_FILE = "question_logs.jsonl"
RUN_FILE = "run.json"


@dataclass(frozen=True, slots=True)
class RunSettings:
    """Run defaults; ``predict.sh`` sets every one explicitly."""

    k: int = 1                                  # self-consistency generations; 1 = off
    deadline_s: float = 6 * 3600 - 20 * 60      # wall clock from process start, model load included
    reserve_s: float = 90.0                     # stop answering when less than this remains
    context: ContextParams = field(default_factory=ContextParams)
    link: LinkParams = field(default_factory=LinkParams)

    def record(self) -> dict[str, Any]:
        ctx = {k: v for k, v in asdict(self.context).items() if k != "count_tokens"}
        return {"k": self.k, "deadline_s": self.deadline_s, "reserve_s": self.reserve_s, "context": ctx,
                "link": asdict(self.link)}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def by_shop(questions: Sequence[Mapping[str, Any]]) -> list[tuple[str, list[Mapping[str, Any]]]]:
    """Shops in order of first appearance, each with its questions in file order."""
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for q in questions:
        groups.setdefault(str(q["business_id"]), []).append(q)
    return list(groups.items())


class _Writer:
    def __init__(self, result_dir: Path) -> None:
        (result_dir / "logs").mkdir(parents=True, exist_ok=True)
        self._sub: IO[str] = (result_dir / SUBMISSION).open("w", encoding="utf-8")
        self._log: IO[str] = (result_dir / "logs" / LOG_FILE).open("w", encoding="utf-8")
        self.counts: dict[str, int] = {}

    def write(self, submission: Mapping[str, Any], log: Mapping[str, Any]) -> None:
        _ = self._sub.write(json.dumps(submission, ensure_ascii=False) + "\n")
        self._sub.flush()
        _ = self._log.write(json.dumps(log, ensure_ascii=False, default=str) + "\n")
        self._log.flush()
        kind = str(submission.get("type"))
        self.counts[kind] = self.counts.get(kind, 0) + 1

    def close(self) -> None:
        self._sub.close()
        self._log.close()


def _abstain(q: Mapping[str, Any], reason: str, model: Mapping[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any]]:
    sub = {"id": q["id"], "type": "abstain"}
    return sub, {"id": q["id"], "business_id": q["business_id"], "answer": sub, "elapsed_ms": 0, "thinking": None,
                 "code": None, "output": None, "reason": reason, "model": model}


def run(data_dir: Path, result_dir: Path, model: ConstrainedModel, *, settings: RunSettings | None = None,
        started: float | None = None, pool: FewShotPool | None = None, calibrator: Calibrator | None = None,
        model_record: Mapping[str, Any] | None = None, catalogs: Catalogs | None = None,
        questions: Sequence[Mapping[str, Any]] | None = None,
        on_shop: Callable[[str, SmeGold | None, Sequence[Mapping[str, Any]]], None] | None = None,
        on_answer: Callable[[Mapping[str, Any], Mapping[str, Any], Mapping[str, Any]], None] | None = None
        ) -> dict[str, Any]:
    """Answer every question of the split; returns the run summary also written to ``logs/run.json``.

    ``started`` is the ``time.monotonic()`` of process start (the deadline counts model loading).
    ``questions`` overrides the split's ``questions.jsonl`` (dev harness subsets); ``on_shop`` is called
    once per shop after its gold is built (``None`` if the build failed), before its questions.
    ``on_answer(question, submission, log)`` is called after each answer is written (dev traces).
    """
    settings = settings or RunSettings()
    started = time.monotonic() if started is None else started
    catalogs = catalogs or Catalogs.load()
    rulebook = (data_dir / "rulebook.md").read_text(encoding="utf-8")
    calendar_path = data_dir / "calendar.csv"
    calendar = Calendar.from_csv_text(calendar_path.read_text(encoding="utf-8")) if calendar_path.exists() else None
    items = list(questions) if questions is not None else read_jsonl(data_dir / "questions.jsonl")
    writer = _Writer(result_dir)
    summary: dict[str, Any] = {"started_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                               "model": dict(model_record or {}), "settings": settings.record(),
                               "few_shot_pool": len(pool.examples) if pool else 0,
                               "calibrator": dict(calibrator.meta or {"loaded": True}) if calibrator else None,
                               "questions": len(items), "shops": {}}

    def remaining() -> float:
        return settings.deadline_s - (time.monotonic() - started)

    try:
        for biz, qs in by_shop(items):
            shop_started = time.perf_counter()
            gold: SmeGold | None = None
            failure: str | None = None
            if remaining() < settings.reserve_s:
                failure = "deadline: not enough time left to build this shop"
            else:
                try:
                    gold = build_sme_gold(data_dir / "data" / biz, catalogs)
                except Exception as err:  # noqa: BLE001 - one shop must never stop the run
                    failure = f"gold_build_failed: {type(err).__name__}: {err}"
            build_ms = int(round((time.perf_counter() - shop_started) * 1000))
            summary["shops"][biz] = {"questions": len(qs), "build_ms": build_ms, "failure": failure}
            if on_shop is not None:
                on_shop(biz, gold, qs)
            for i, q in enumerate(qs):
                if gold is None or remaining() < settings.reserve_s:
                    sub, log = _abstain(q, failure or "deadline: time budget reserved", model_record)
                    log["stage"] = "gold_build" if gold is None and failure and not failure.startswith("deadline") \
                        else "deadline"
                    writer.write(sub, log)
                    if on_answer is not None:
                        on_answer(q, sub, log)
                    continue
                result = answer_question(
                    str(q["id"]), str(q["question"]), dt.date.fromisoformat(str(q["as_of_date"])), gold, rulebook,
                    calendar, model, link_params=settings.link, pool=pool, business_id=biz,
                    context_params=settings.context, k=settings.k)
                log = dict(result.log)
                sub = result.answer.submission(str(q["id"]))
                if calibrator is not None and result.answer.type != "abstain":
                    keep, p = calibrator.keeps(log.get("signals") or {})
                    log["calibrated_p"] = round(p, 4)
                    if not keep:
                        log["answer_raw"] = sub
                        log["reason"] = f"low_confidence: P(correct)={p:.3f}"
                        log["stage"] = "calibrator"
                        sub = {"id": q["id"], "type": "abstain"}
                if i == 0:
                    log["shop_build_ms"] = build_ms
                    log["elapsed_ms"] = int(log["elapsed_ms"]) + build_ms   # the shop's data reads count here
                log.update(business_id=biz, answer=sub, model=model_record)
                writer.write(sub, log)
                if on_answer is not None:
                    on_answer(q, sub, log)
    finally:
        writer.close()
        summary["answers"] = writer.counts
        summary["elapsed_s"] = round(time.monotonic() - started, 1)
        (result_dir / "logs" / RUN_FILE).write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                    encoding="utf-8")
    return summary
