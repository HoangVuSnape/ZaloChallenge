"""Evaluate the answer path on the train split, per layer (answer-path ticket 12).

Development tool. Runs ``datamate.runtime.run`` on train questions (the same loop ``predict.sh`` runs),
then scores the submission against ``answers.jsonl`` with the ``Evaluation.md`` rules and reports:

- PA (+1 correct, -1 wrong, 0 abstain, over all questions), answer rate, abstains by reason,
  ``unanswerable`` right and wrong; the same before the calibrator (``answer_raw``) when one is loaded;
- metric query accuracy against the labels of ticket 09 (same query, ``reasoning`` ignored);
- compiler accuracy: the labelled queries executed again on today's gold still reproduce the answer;
- seconds per question (p50, p95, max) and model load time;
- every figure for all questions, non-holdout and holdout businesses separately.

Models: ``--model oracle`` answers with the labelled query of each question (no GPU; isolates linking,
compiler and formatter), ``--model <manifest name>`` loads that model with vLLM.

    python -m scripts.experiments.answer_path.eval_train --model oracle --labels data/derived/answer_path_labels/<run>
    python -m scripts.experiments.answer_path.eval_train --model qwen3-14b --labels <run> --k 3

Outputs go to ``data/derived/answer_path_eval/<run>/``: ``result/`` (submission and logs as predict.sh
writes them), ``metrics.json``, ``questions.jsonl`` (per-question scoring, input of fit_calibrator),
``fingerprint.json``, ``traces/<id>.json`` (every step of one question: candidates, prompt, schema, raw
model output and HTTP exchanges, metric query, SQL, result, reference, ``failed_at``), ``stage_report.json``
(how many questions failed at each step, with their ids) and ``progress.log``.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import logging
import statistics
import time
import uuid
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.run_logging import RunLogging
from scripts.experiments.answer_path.trace import RecordingModel, Tracer
from scripts.experiments.answer_path.label_train_queries import (
    HOLDOUT,
    ROOT,
    _jsonl,
    answer_matches,
    run_candidate,
    split_dir,
)

OUT_DIR = ROOT / "data" / "derived" / "answer_path_eval"
_log = logging.getLogger("scripts.experiments.answer_path.eval_train")
RESOURCES = ROOT / "src" / "datamate" / "resources"


def _canonical(query: Mapping[str, Any] | None) -> str | None:
    if not isinstance(query, Mapping):
        return None
    return json.dumps({k: v for k, v in query.items() if k != "reasoning"}, ensure_ascii=False, sort_keys=True)


class OracleModel:
    """Returns the labelled metric query of the question named on the prompt's last line (``Câu hỏi: ...``)."""

    model = "oracle"

    def __init__(self, labels: Mapping[str, Mapping[str, Any]], questions: Iterable[Mapping[str, Any]]) -> None:
        self._by_text: dict[str, Mapping[str, Any]] = {}
        for q in questions:
            record = labels.get(q["id"])
            if record and record.get("labels"):
                self._by_text.setdefault(q["question"], record["labels"][0])

    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        question = prompt.rsplit("Câu hỏi: ", 1)[-1].strip()
        query = self._by_text.get(question)
        return json.dumps(query, ensure_ascii=False) if query is not None else "{}"


def score(sub: Mapping[str, Any], ref: Mapping[str, Any]) -> int:
    if sub.get("type") == "abstain":
        return 0
    answer = {"type": "unanswerable"} if sub.get("type") == "unanswerable" else \
        {"type": sub.get("type"), "answer": sub.get("answer")}
    return 1 if answer_matches(answer, ref) else -1


def _pct(values: Sequence[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(q * (len(ordered) - 1))))]


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if not n:
        return {"questions": 0}
    final = Counter(r["score"] for r in rows)
    out: dict[str, Any] = {
        "questions": n,
        "pa": round((final[1] - final[-1]) / n, 4),
        "correct": final[1], "wrong": final[-1], "abstain": final[0],
        "answer_rate": round((final[1] + final[-1]) / n, 4),
        "abstain_by_reason": dict(Counter(r["reason_kind"] for r in rows if r["score"] == 0 and r["reason_kind"])
                                  .most_common()),
        "unanswerable": {"right": sum(r["type"] == "unanswerable" and r["score"] == 1 for r in rows),
                         "wrong": sum(r["type"] == "unanswerable" and r["score"] == -1 for r in rows)},
    }
    if any(r["raw_score"] != r["score"] for r in rows):
        raw = Counter(r["raw_score"] for r in rows)
        out["pa_before_calibrator"] = round((raw[1] - raw[-1]) / n, 4)
    labelled = [r for r in rows if r["query_match"] is not None]
    if labelled:
        out["metric_query_accuracy"] = {"labelled": len(labelled),
                                        "accuracy": round(sum(r["query_match"] for r in labelled) / len(labelled), 4)}
    compiled = [r for r in rows if r["compiler_ok"] is not None]
    if compiled:
        out["compiler_accuracy"] = {"labelled": len(compiled),
                                    "accuracy": round(sum(r["compiler_ok"] for r in compiled) / len(compiled), 4)}
    secs = [r["elapsed_ms"] / 1000 for r in rows if r["elapsed_ms"]]
    out["seconds_per_question"] = {"p50": _pct(secs, 0.5), "p95": _pct(secs, 0.95), "max": max(secs, default=None),
                                   "mean": round(statistics.fmean(secs), 3) if secs else None}
    return out


def _sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def read_ids(path: Path) -> list[str]:
    """Question ids, one per line; blank lines and ``#`` comments skipped."""
    lines = (line.split("#", 1)[0].strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line]


def select_ids(questions: Sequence[Mapping[str, Any]], ids: Sequence[str], split: Path) -> list[dict[str, Any]]:
    """The questions of ``ids``, in split order; an id the split does not hold stops the run."""
    wanted = set(ids)
    missing = wanted - {q["id"] for q in questions}
    if missing:
        raise SystemExit(f"{len(missing)} ids are not in {split} (or filtered out): {sorted(missing)[:5]}")
    return [dict(q) for q in questions if q["id"] in wanted]


def with_normalized_text(questions: Sequence[Mapping[str, Any]], normalized: Iterable[Mapping[str, Any]],
                         source: Path) -> list[dict[str, Any]]:
    """Same ids, ``question`` replaced by ``normalized_question``; the original kept as ``question_raw``."""
    texts = {r["id"]: r.get("normalized_question") for r in normalized}
    missing = [q["id"] for q in questions if not texts.get(q["id"])]
    if missing:
        raise SystemExit(f"{len(missing)} questions have no normalized_question in {source}: {missing[:5]}")
    return [{**q, "question": texts[q["id"]], "question_raw": q["question"]} for q in questions]


def main(argv: Sequence[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description="Run the answer path on a train split and score it.")
    _ = parser.add_argument("--split", type=Path)
    _ = parser.add_argument("--model", default="oracle", help="'oracle' or a model name of models/manifest.toml")
    _ = parser.add_argument("--labels", type=Path, help="labelling run of ticket 09 (labels.jsonl)")
    _ = parser.add_argument("--few-shot-pool", type=Path, help="few_shot_pool.jsonl (default: the labels run's)")
    _ = parser.add_argument("--calibrator", type=Path, help="calibrator JSON to apply (soft abstain)")
    _ = parser.add_argument("--business", nargs="*")
    _ = parser.add_argument("--limit", type=int)
    _ = parser.add_argument("--ids", type=Path,
                            help="file of question ids (one per line, '#' comments): run exactly these")
    _ = parser.add_argument("--normalized", type=Path,
                            help="questions.jsonl holding normalized_question per id: the model reads that text "
                                 "instead of question (the original is kept as question_raw in traces)")
    _ = parser.add_argument("--tag", default="", help="suffix of the run folder name, e.g. raw / normalized")
    _ = parser.add_argument("--verbose", action="store_true",
                            help="terminal shows DEBUG too (prompts, raw outputs, SQL); run.log always has it")
    _ = parser.add_argument("--stall-s", type=float, default=30.0,
                            help="warn when no progress line arrives for this many seconds")
    _ = parser.add_argument("--k", type=int, default=1)
    _ = parser.add_argument("--repair-rounds", type=int, default=1)
    _ = parser.add_argument("--refine-rounds", type=int, default=2, help="context-gap loop rounds; 0 = off")
    _ = parser.add_argument("--token-budget", type=int, default=4000)
    _ = parser.add_argument("--reasoning-max-chars", type=int, default=600)
    _ = parser.add_argument("--few-shot-k", type=int, default=4)
    _ = parser.add_argument("--max-candidates", type=int, default=20)
    _ = parser.add_argument("--out", type=Path, default=OUT_DIR)
    _ = parser.add_argument("--models-dir", type=Path, default=ROOT / "models",
                            help="folder holding manifest.toml and the weights folders")
    _ = parser.add_argument("--weights", type=Path,
                            help="weights folder of --model anywhere (e.g. /kaggle/input/...); manifest from --models-dir")
    _ = parser.add_argument("--skip-weight-hash", action="store_true",
                            help="dev only: do not hash the weights (manifest sha256 not filled yet)")
    remote = parser.add_argument_group("hosted model (OpenAI-compatible HTTP endpoint, dev only)")
    _ = remote.add_argument("--endpoint", help="base URL, e.g. https://xxxx.ngrok-free.app/v1")
    _ = remote.add_argument("--endpoint-model", default="qwen3-8b",
                            help="model name the server serves (the Kaggle notebook serves qwen3-8b)")
    _ = remote.add_argument("--api-key-env", default="VLLM_API_KEY",
                            help="variable holding the endpoint's API key, read from the environment or the "
                                 "repo's .env (never written to any output)")
    _ = remote.add_argument("--structured", default="guided_json",
                            choices=("guided_json", "structured_outputs", "response_format", "none"))
    _ = remote.add_argument("--max-tokens", type=int, default=1024)
    _ = remote.add_argument("--concurrency", type=int, default=4, help="parallel requests when --k > 1")
    _ = remote.add_argument("--no-logprobs", action="store_true", help="server rejects logprobs=true")
    args = parser.parse_args(argv)

    from datamate.query import Calendar, ContextParams, FewShotPool, RefineParams
    from datamate.runtime import LOG_FILE, Calibrator, RunSettings, run

    split = split_dir(args.split)
    refs = {a["id"]: a for a in _jsonl(split / "answers.jsonl")}
    questions = [q for q in _jsonl(split / "questions.jsonl") if not args.business or q["business_id"] in args.business]
    if args.ids:
        questions = select_ids(questions, read_ids(args.ids), split)
    questions = questions[: args.limit] if args.limit else questions
    if args.normalized:
        questions = with_normalized_text(questions, _jsonl(args.normalized), args.normalized)
    labels = {r["id"]: r for r in _jsonl(args.labels / "labels.jsonl")} if args.labels else {}

    started = time.monotonic()
    model_record: dict[str, Any] = {"name": args.model}
    if args.endpoint:
        from scripts.experiments.answer_path.remote_model import RemoteJsonModel, RemoteSettings, env_value

        remote_settings = RemoteSettings(args.endpoint, args.endpoint_model, structured=args.structured,
                                         max_tokens=args.max_tokens, concurrency=args.concurrency,
                                         logprobs=not args.no_logprobs)
        model = RemoteJsonModel(remote_settings, env_value(args.api_key_env, ROOT / ".env"))
        try:
            _ = model.check()             # fail fast: an offline tunnel would otherwise abstain every question
        except RuntimeError as err:
            raise SystemExit(f"endpoint not usable: {err}") from err
        model_record = {"name": args.endpoint_model, "hosted": remote_settings.record()}
        count_tokens = model.count_tokens
    elif args.model == "oracle":
        if not labels:
            raise SystemExit("--model oracle needs --labels")
        model: Any = OracleModel(labels, questions)
        count_tokens = None
    else:
        from datamate.engines import load_manifest, verify_selection
        from datamate.engines.vllm_engine import VllmJsonModel

        manifest = load_manifest(args.models_dir / "manifest.toml")
        entry = manifest.models[args.model]
        weights_root = args.models_dir
        if args.weights is not None:          # licence, release date and size are still checked
            weights_root = args.weights.resolve().parent
            entry = dataclasses.replace(entry, path=args.weights.resolve().name)
            manifest = dataclasses.replace(manifest, models={**manifest.models, entry.name: entry})
        manifest = dataclasses.replace(manifest, select={entry.role: entry.name})
        (entry, weights), = verify_selection(manifest, [entry.role], weights_root,
                                             check_hash=not args.skip_weight_hash).values()
        model = VllmJsonModel(weights)
        model_record = entry.record()
        count_tokens = model.count_tokens
    load_s = round(time.monotonic() - started, 1)
    model_record["model_load_s"] = load_s

    pool_path = args.few_shot_pool or (args.labels / "few_shot_pool.jsonl" if args.labels else None)
    pool = FewShotPool.load(pool_path) if pool_path and pool_path.exists() else None
    if pool is None and args.few_shot_k > 0:
        _log.warning("no few-shot pool (%s): prompts carry no examples; pass --few-shot-pool or --labels",
                     pool_path or "none given")
    calibrator = Calibrator.load(args.calibrator) if args.calibrator else None
    ctx = ContextParams(token_budget=args.token_budget, reasoning_max_chars=args.reasoning_max_chars,
                        few_shot_k=args.few_shot_k, max_candidates=args.max_candidates,
                        **({"count_tokens": count_tokens} if count_tokens else {}))
    settings = RunSettings(k=args.k, repair_rounds=args.repair_rounds,
                           deadline_s=30 * 24 * 3600.0,   # "no deadline"; inf would write Infinity (invalid JSON) to run.json
                           context=ctx, refine=RefineParams(max_rounds=args.refine_rounds))

    run_dir = args.out / (f"{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
                          + (f"-{args.tag}" if args.tag else ""))
    result_dir = run_dir / "result"
    run_dir.mkdir(parents=True, exist_ok=True)
    progress = (run_dir / "progress.log").open("a", encoding="utf-8")
    logs_on = RunLogging(run_dir, console_level=logging.DEBUG if args.verbose else logging.INFO,
                         stall_s=args.stall_s)

    def say(line: str) -> None:
        _log.info(line)                       # terminal + run.log
        _ = progress.write(line + "\n")       # short summary file, as before
        progress.flush()

    say(f"run {run_dir.name}: {len(questions)} questions of {split}, model {model_record.get('name')}")
    say(f"full log: {logs_on.path}")
    recorder = RecordingModel(model)
    tracer = Tracer(run_dir / "traces", refs, score, recorder, labels)
    done = [0]

    def on_answer(q: Mapping[str, Any], sub: Mapping[str, Any], log: Mapping[str, Any]) -> None:
        tracer(q, sub, log)
        done[0] += 1
        row = tracer.rows[-1]
        ref = refs.get(q["id"], {})
        say(f"  {done[0]}/{len(questions)} {row['id']} {row['failed_at']}"
            f"{' (' + str(row['reason_kind']) + ')' if row['reason_kind'] else ''}"
            f" | got {json.dumps(sub.get('answer', sub.get('type')), ensure_ascii=False)[:80]}"
            f" | ref {json.dumps(ref.get('answer', ref.get('type')), ensure_ascii=False)[:80]}")
    rulebook = (split / "rulebook.md").read_text(encoding="utf-8")
    calendar = Calendar.from_csv_text((split / "calendar.csv").read_text(encoding="utf-8"))
    compiler_ok: dict[str, bool] = {}

    def check_compiler(biz: str, gold: Any, qs: Sequence[Mapping[str, Any]]) -> None:
        """Labelled queries executed on today's gold must still reproduce the reference answer."""
        if gold is None:
            return
        for q in qs:
            record = labels.get(q["id"])
            if not record or not record.get("labels"):
                continue
            outcome = run_candidate(record["labels"][0], gold, dt.date.fromisoformat(q["as_of_date"]), rulebook,
                                    calendar)
            compiler_ok[q["id"]] = outcome["answer"] is not None and answer_matches(outcome["answer"], refs[q["id"]])

    shops_seen: list[str] = []
    n_shops = len({q["business_id"] for q in questions})

    def on_shop(biz: str, gold: Any, qs: Sequence[Mapping[str, Any]]) -> None:
        shops_seen.append(biz)
        state = "gold ok" if gold is not None else "gold FAILED (its questions abstain)"
        say(f"[{len(shops_seen)}/{n_shops}] {biz}: {len(qs)} questions, {state}, "
            f"{time.monotonic() - started:.0f}s elapsed")
        if labels:
            check_compiler(biz, gold, qs)

    try:
        summary = run(split, result_dir, recorder, settings=settings, started=started, pool=pool,
                      calibrator=calibrator, model_record=model_record, questions=questions, on_shop=on_shop,
                      on_answer=on_answer)
    except BaseException as err:     # Ctrl+C included: say where it stopped, then stop
        _log.warning("run stopped after %d/%d questions: %s", done[0], len(questions), type(err).__name__,
                     exc_info=not isinstance(err, KeyboardInterrupt))
        logs_on.close()
        raise
    finally:     # a stopped run still leaves the report of what it finished
        stage_report = tracer.report()
        (run_dir / "stage_report.json").write_text(json.dumps(stage_report, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")

    logs = {r["id"]: r for r in _jsonl(result_dir / "logs" / LOG_FILE)}
    rows: list[dict[str, Any]] = []
    for q in questions:
        log = logs.get(q["id"], {})
        sub = log.get("answer") or {"type": "abstain"}
        raw = log.get("answer_raw") or sub
        record = labels.get(q["id"])
        gold_queries = {_canonical(x) for x in (record or {}).get("labels") or []}
        reason = log.get("reason")
        rows.append({
            "id": q["id"], "business_id": q["business_id"], "holdout": q["business_id"] in HOLDOUT,
            "type": sub.get("type"), "score": score(sub, refs[q["id"]]), "raw_score": score(raw, refs[q["id"]]),
            "reason_kind": str(reason).split(":", 1)[0] if reason else None,
            "query_match": (_canonical(log.get("metric_query")) in gold_queries) if gold_queries else None,
            "compiler_ok": compiler_ok.get(q["id"]),
            "elapsed_ms": log.get("elapsed_ms") or 0, "signals": log.get("signals"),
            "calibrated_p": log.get("calibrated_p"), "stage": log.get("stage"),
            "timings_ms": log.get("timings_ms"),
        })

    metrics = {"all": summarize(rows), "non_holdout": summarize([r for r in rows if not r["holdout"]]),
               "holdout": summarize([r for r in rows if r["holdout"]]), "model_load_s": load_s,
               "run": {k: summary[k] for k in ("answers", "elapsed_s")}}
    fingerprint = {"model": model_record, "settings": settings.record(), "split": str(split),
                   "labels": str(args.labels) if args.labels else None,
                   "few_shot_pool": str(pool_path) if pool else None,
                   "calibrator": str(args.calibrator) if args.calibrator else None,
                   "catalog_sha256": {n: _sha(RESOURCES / "semantic" / n)
                                      for n in ("metrics.yaml", "gold.yaml", "vocabulary.yaml")},
                   "holdout": list(HOLDOUT),
                   "question_text": "normalized_question" if args.normalized else "question",
                   "normalized": ({"path": str(args.normalized), "sha256": _sha(args.normalized)}
                                  if args.normalized else None),
                   "ids": ({"path": str(args.ids), "sha256": _sha(args.ids)} if args.ids else None),
                   "split_record": (json.loads((split / "SPLIT.json").read_text(encoding="utf-8"))
                                    if (split / "SPLIT.json").exists() else None)}
    with (run_dir / "questions.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            _ = fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    failed = {k: v["count"] for k, v in stage_report["failed_at"].items()}
    metrics["failed_at"] = failed
    metrics["mean_ms_per_step"] = stage_report["mean_ms_per_step"]
    (run_dir / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "fingerprint.json").write_text(json.dumps(fingerprint, ensure_ascii=False, indent=2), encoding="utf-8")
    overview: dict[str, Any] = dict(summarize(rows))
    overview |= {"failed_at": failed, "mean_ms_per_step": stage_report["mean_ms_per_step"]}
    say(json.dumps(overview, ensure_ascii=False, indent=2))
    say(f"-> {run_dir}")
    progress.close()
    logs_on.close()
    return run_dir


if __name__ == "__main__":
    _ = main()
