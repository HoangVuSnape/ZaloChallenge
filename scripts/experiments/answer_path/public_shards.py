"""Run the public test on several hosted endpoints in parallel, then merge (development tool, ticket 31).

Three steps, all from the repo root:

    # 1. split the public test into 2 shards (by business, balanced question counts)
    uv run python -m scripts.experiments.answer_path.public_shards split

    # 2. one terminal per shard, each with its own Kaggle endpoint (and API key variable in .env)
    uv run python -m scripts.experiments.answer_path.public_shards run --shard 1 \\
        --endpoint https://<domain-1>/v1 --api-key-env VLLM_API_KEY
    uv run python -m scripts.experiments.answer_path.public_shards run --shard 2 \\
        --endpoint https://<domain-2>/v1 --api-key-env VLLM_API_KEY_2

    # 3. merge every shard into one submission.jsonl
    uv run python -m scripts.experiments.answer_path.public_shards merge

A shard folder is laid out like ``/data`` (questions.jsonl, rulebook.md, calendar.csv, data/<shop>), so the
real runtime (``datamate.runtime.run``, what predict.sh calls) reads it unchanged. Each ``run`` writes a new
``result/attempt-<utc>/`` and answers only the ids no earlier attempt answered, so a dead tunnel costs nothing:
start the same command again. The public test has no answers: nothing here scores or fits on it.
"""

from __future__ import annotations

import argparse
import io
import datetime as dt
import json
import logging
import shutil
import sys
import time
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "data" / "public_test" / "public_test"
OUT = ROOT / "data" / "derived" / "public_test_shards"
SHARDS_FILE = "SHARDS.json"
COPY_FILES = ("rulebook.md", "calendar.csv")
SUBMISSION = "submission.jsonl"
LOG_FILE = "question_logs.jsonl"        # datamate.runtime.LOG_FILE; kept literal so split/merge need no torch

_log = logging.getLogger("scripts.public_shards")   # under "scripts": RunLogging captures it


# -- helpers --------------------------------------------------------------------------------------
def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> int:
    n = 0
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            _ = fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


def assign_shops(counts: Mapping[str, int], n_shards: int) -> list[list[str]]:
    """Largest shop first into the lightest shard; ties go to the lower shard number. Deterministic."""
    shards: list[list[str]] = [[] for _ in range(n_shards)]
    loads = [0] * n_shards
    for shop, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        i = min(range(n_shards), key=lambda j: (loads[j], j))
        shards[i].append(shop)
        loads[i] += n
    return [sorted(s) for s in shards]


def shard_dir(out: Path, shard: int) -> Path:
    return out / f"shard{shard}"


def default_pool() -> Path | None:
    """The packaged pool if present, else the newest train labelling run's pool (train data only)."""
    packaged = ROOT / "src" / "datamate" / "resources" / "answer_path" / "few_shot_pool.jsonl"
    if packaged.is_file():
        return packaged
    runs = sorted((ROOT / "data" / "derived" / "answer_path_labels").glob("*/few_shot_pool.jsonl"))
    return runs[-1] if runs else None


RETRY_STAGES = frozenset({"gold_build", "model_call"})   # abstained because the shop build failed (e.g. Ctrl+C) or the endpoint was down, not the model


def answered_ids(result_root: Path, retry_stages: frozenset[str] = RETRY_STAGES) -> set[str]:
    """Ids that some earlier attempt answered for good. An abstain whose log stage is in ``retry_stages``
    does not count, so the next run asks it again (and merge lets that later answer win)."""
    done: set[str] = set()
    for attempt in sorted(result_root.glob("attempt-*")):
        res = result_of(attempt)
        retry = {r["id"] for r in read_jsonl(res / "logs" / LOG_FILE)
                 if "id" in r and r.get("stage") in retry_stages}
        done |= {r["id"] for r in read_jsonl(res / SUBMISSION) if "id" in r} - retry
    return done


def result_of(attempt: Path) -> Path:
    """``attempt/result/`` (eval_train-like layout); an attempt holding submission.jsonl directly also counts."""
    return attempt if (attempt / SUBMISSION).is_file() else attempt / "result"


# -- split ----------------------------------------------------------------------------------------
def split(source: Path, out: Path, n_shards: int, force: bool = False) -> dict[str, Any]:
    questions = read_jsonl(source / "questions.jsonl")
    if not questions:
        raise SystemExit(f"no questions in {source / 'questions.jsonl'}")
    if out.exists() and any(out.glob("shard*/result/attempt-*")) and not force:
        raise SystemExit(f"{out} already has run results; pass --force to split again (results are kept)")
    counts = Counter(q["business_id"] for q in questions)
    missing = [b for b in counts if not (source / "data" / b).is_dir()]
    if missing:
        raise SystemExit(f"no data folder for {missing} in {source / 'data'}")

    plan: dict[str, Any] = {"source": str(source), "created_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                            "questions": len(questions), "shards": {}}
    for i, shops in enumerate(assign_shops(counts, n_shards), start=1):
        d = shard_dir(out, i)
        d.mkdir(parents=True, exist_ok=True)
        if (d / "data").exists():
            shutil.rmtree(d / "data")
        for shop in shops:
            _ = shutil.copytree(source / "data" / shop, d / "data" / shop)
        for name in COPY_FILES:
            if (source / name).is_file():
                _ = shutil.copy2(source / name, d / name)
        keep = set(shops)
        n = write_jsonl(d / "questions.jsonl", (q for q in questions if q["business_id"] in keep))
        plan["shards"][str(i)] = {"dir": str(d), "questions": n, "shops": {s: counts[s] for s in shops}}
    (out / SHARDS_FILE).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return plan


# -- run ------------------------------------------------------------------------------------------
def run_shard(args: argparse.Namespace) -> int:
    from scripts.experiments.answer_path.remote_model import RemoteJsonModel, RemoteSettings, env_value
    from scripts.experiments.answer_path.run_logging import RunLogging
    from scripts.experiments.answer_path.trace import RecordingModel, Tracer

    from datamate.query import ContextParams, FewShotPool
    from datamate.runtime import Calibrator, RunSettings, read_jsonl as rt_read, run

    d = shard_dir(args.out, args.shard)
    if not (d / "questions.jsonl").is_file():
        raise SystemExit(f"{d} has no questions.jsonl: run `split` first")
    result_root = d / "result"
    # --retry-model-output: ask invalid-query abstains again, e.g. after the repair round (answer-path 19)
    done = answered_ids(result_root, RETRY_STAGES | ({"model_output"} if getattr(args, "retry_model_output", False)
                                                      else set()))
    todo = [q for q in rt_read(d / "questions.jsonl") if q["id"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        print(f"shard {args.shard}: every question already answered ({len(done)}); run `merge`")
        return 0

    api_key = env_value(args.api_key_env, ROOT / ".env")
    if not api_key:
        raise SystemExit(f"{args.api_key_env} is not set (environment or .env)")
    remote = RemoteSettings(args.endpoint, args.endpoint_model, structured=args.structured,
                            max_tokens=args.max_tokens, concurrency=args.concurrency, logprobs=not args.no_logprobs)
    model = RemoteJsonModel(remote, api_key)
    try:
        _ = model.check()                 # fail fast: an offline tunnel would otherwise abstain every question
    except RuntimeError as err:
        raise SystemExit(f"endpoint not usable: {err}") from err

    started = time.monotonic()
    attempt = result_root / f"attempt-{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}"
    attempt.mkdir(parents=True, exist_ok=True)
    # Same files as an eval_train run folder, minus the scored ones (no answers on the public test).
    logs_on = RunLogging(attempt, stall_s=args.stall_s)
    progress = (attempt / "progress.log").open("a", encoding="utf-8")

    def say(line: str) -> None:
        _log.info(line)                       # terminal + run.log
        _ = progress.write(line + "\n")
        progress.flush()

    pool_path = args.few_shot_pool or default_pool()
    pool = FewShotPool.load(pool_path) if pool_path and pool_path.exists() else None
    if pool is None and args.few_shot_k > 0:
        _log.warning("few-shot pool %s not found: prompts carry no examples", pool_path)
    calibrator = Calibrator.load(args.calibrator) if args.calibrator.exists() else None
    recorder = RecordingModel(model)
    ctx = ContextParams(token_budget=args.token_budget, reasoning_max_chars=args.reasoning_max_chars,
                        few_shot_k=args.few_shot_k, max_candidates=args.max_candidates,
                        count_tokens=model.count_tokens)
    settings = RunSettings(k=args.k, repair_rounds=args.repair_rounds, deadline_s=30 * 24 * 3600.0, context=ctx)   # "no deadline"; inf would write Infinity (invalid JSON) to run.json
    record = {"name": args.endpoint_model, "hosted": remote.record()}
    fingerprint = {"model": record, "settings": settings.record(), "shard": args.shard, "split": str(d),
                   "few_shot_pool": str(pool_path) if pool else None,
                   "calibrator": str(args.calibrator) if calibrator else None,
                   "questions": len(todo), "already_answered": len(done)}
    (attempt / "fingerprint.json").write_text(json.dumps(fingerprint, ensure_ascii=False, indent=2),
                                              encoding="utf-8")
    tracer = Tracer(attempt / "traces", {}, None, recorder)
    total = len(todo)
    count = [0]

    def on_answer(q: Mapping[str, Any], sub: Mapping[str, Any], log: Mapping[str, Any]) -> None:
        tracer(q, sub, log)
        count[0] += 1
        row = tracer.rows[-1]
        got = json.dumps(sub.get("answer", sub.get("type")), ensure_ascii=False)[:80]
        kind = f" ({row['reason_kind']})" if row["reason_kind"] else ""
        say(f"  [shard {args.shard}] {count[0]}/{total} {q['id']} {row['failed_at']}{kind}"
            f" {log.get('elapsed_ms', 0)}ms | {got}")

    def on_shop(biz: str, gold: Any, qs: Sequence[Mapping[str, Any]]) -> None:
        state = "gold ok" if gold is not None else "gold FAILED (its questions abstain)"
        say(f"[shard {args.shard}] {biz}: {len(qs)} questions, {state}, {time.monotonic() - started:.0f}s elapsed")

    say(f"shard {args.shard}: {total} to answer ({len(done)} already done) -> {attempt}")
    say(f"few-shot pool: {pool_path if pool else 'NONE'}")
    say(f"full log: {logs_on.path}")
    try:
        summary = run(d, attempt / "result", recorder, settings=settings, started=started, pool=pool,
                      calibrator=calibrator, model_record=record, questions=todo, on_shop=on_shop,
                      on_answer=on_answer)
        say(f"shard {args.shard}: {summary.get('answers')} answers in {summary.get('elapsed_s')}s -> {attempt}")
    except BaseException as err:          # Ctrl+C included: what finished is kept, the next run resumes
        _log.warning("stopped after %d/%d questions: %s; run the same command again to resume",
                     count[0], total, type(err).__name__, exc_info=not isinstance(err, KeyboardInterrupt))
        raise
    finally:
        report = tracer.report() | {"note": "public test has no answers: 'answered' means not abstained, "
                                            "not correct; other keys are the stage where it abstained"}
        (attempt / "stage_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")
        progress.close()
        logs_on.close()
    return 0


# -- merge ----------------------------------------------------------------------------------------
def merge(out: Path, source: Path) -> dict[str, Any]:
    """Every attempt of every shard -> merged/submission.jsonl in source question order; later attempts win."""
    order = [q["id"] for q in read_jsonl(source / "questions.jsonl")]
    subs: dict[str, dict[str, Any]] = {}
    logs: dict[str, dict[str, Any]] = {}
    attempts = sorted(out.glob("shard*/result/attempt-*"), key=lambda p: (p.name, str(p)))
    for attempt in attempts:
        res = result_of(attempt)
        for row in read_jsonl(res / SUBMISSION):
            subs[row["id"]] = row
        for row in read_jsonl(res / "logs" / LOG_FILE):
            if "id" in row:
                logs[row["id"]] = row
    unknown = sorted(set(subs) - set(order))
    missing = [i for i in order if i not in subs]
    merged = out / "merged"
    (merged / "logs").mkdir(parents=True, exist_ok=True)
    n_sub = write_jsonl(merged / SUBMISSION, (subs[i] for i in order if i in subs))
    n_log = write_jsonl(merged / "logs" / LOG_FILE, (logs[i] for i in order if i in logs))
    report = {"attempts": [str(a.relative_to(out)) for a in attempts], "questions": len(order),
              "submission_rows": n_sub, "log_rows": n_log, "missing": missing, "unknown_ids": unknown,
              "types": dict(Counter(str(subs[i].get("type")) for i in order if i in subs))}
    (merged / "MERGE.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def calibrate(out: Path, calibrator_path: Path) -> dict[str, Any]:
    """merged/ -> merged_calibrated/: answers the calibrator or type gate do not keep become abstain (offline, no model).

    Uses each log's ``signals`` and ``question``, as the runtime would have."""
    from datamate.runtime import Calibrator
    from datamate.query.type_gate import check_answer_gate
    from datamate.query.answer import few_shot_top

    cal = Calibrator.load(calibrator_path)
    merged, dest = out / "merged", out / "merged_calibrated"
    logs = {r["id"]: r for r in read_jsonl(merged / "logs" / LOG_FILE) if "id" in r}
    rows, dropped, dropped_reasons = [], Counter[str](), Counter[str]()
    for row in read_jsonl(merged / SUBMISSION):
        log = logs.get(row["id"]) or {}
        signals = log.get("signals")
        if signals and "few_shot_top" not in signals:      # logs written before answer-path 38
            signals = {**signals, "few_shot_top": few_shot_top(log.get("context"))}
        question = log.get("question", "")
        mq = log.get("metric_query") or {}
        measure = mq.get("measure") if isinstance(mq, dict) else None
        output = mq.get("output") if isinstance(mq, dict) else None
        if row.get("type") != "abstain":
            cal_keep = cal.keeps(signals)[0] if signals else True
            gate = check_answer_gate(question, str(row.get("type")), row.get("answer"), measure=measure,
                                     output=output)
            if not cal_keep:
                dropped[str(row.get("type"))] += 1
                dropped_reasons[f"calibrator_{row.get('type')}"] += 1
                row = {"id": row["id"], "type": "abstain"}
            elif not gate.keep:
                dropped[str(row.get("type"))] += 1
                dropped_reasons[f"gate_{str(gate.reason).split(':')[0]}"] += 1
                row = {"id": row["id"], "type": "abstain"}
            elif gate.sanitized_value is not None and "answer" in row:
                row["answer"] = gate.sanitized_value
        rows.append(row)
    (dest / "logs").mkdir(parents=True, exist_ok=True)
    n = write_jsonl(dest / SUBMISSION, rows)
    report = {"calibrator": str(calibrator_path), "fitted_on": dict(cal.meta or {}), "rows": n,
              "dropped_by_type": dict(dropped), "dropped_reasons": dict(dropped_reasons),
              "types": dict(Counter(str(r.get("type")) for r in rows))}
    (dest / "CALIBRATE.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


# -- cli ------------------------------------------------------------------------------------------
def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # Windows console
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ = p.add_argument("--source", type=Path, default=SOURCE, help="public test folder (questions.jsonl, data/)")
    _ = p.add_argument("--out", type=Path, default=OUT, help="where shard folders and merged/ go")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("split", help="split by business into balanced shards")
    _ = sp.add_argument("--shards", type=int, default=2)
    _ = sp.add_argument("--force", action="store_true", help="split again even if results exist (they are kept)")

    rp = sub.add_parser("run", help="answer one shard through a hosted endpoint")
    _ = rp.add_argument("--shard", type=int, required=True)
    _ = rp.add_argument("--endpoint", required=True, help="base URL, e.g. https://xxxx.ngrok-free.dev/v1")
    _ = rp.add_argument("--endpoint-model", default="qwen3-8b", help="served model name")
    _ = rp.add_argument("--api-key-env", default="VLLM_API_KEY", help="variable (env or .env) holding the key")
    _ = rp.add_argument("--structured", default="guided_json")
    _ = rp.add_argument("--no-logprobs", action="store_true")
    _ = rp.add_argument("--limit", type=int, help="answer at most N questions (smoke test)")
    _ = rp.add_argument("--stall-s", type=float, default=30.0, help="warn when nothing happened for this long")
    resources = ROOT / "src" / "datamate" / "resources" / "answer_path"
    _ = rp.add_argument("--few-shot-pool", type=Path,
                        help="default: packaged pool, else newest data/derived/answer_path_labels/*/few_shot_pool.jsonl")
    _ = rp.add_argument("--calibrator", type=Path, default=resources / "calibrator.json")
    # same defaults as predict.sh
    _ = rp.add_argument("--k", type=int, default=1)
    _ = rp.add_argument("--repair-rounds", type=int, default=1)
    _ = rp.add_argument("--retry-model-output", action="store_true",
                        help="also re-ask questions an earlier attempt abstained on at stage model_output")
    _ = rp.add_argument("--concurrency", type=int, default=4)
    _ = rp.add_argument("--max-tokens", type=int, default=1024)
    _ = rp.add_argument("--token-budget", type=int, default=4000)
    _ = rp.add_argument("--reasoning-max-chars", type=int, default=600)
    _ = rp.add_argument("--few-shot-k", type=int, default=4)
    _ = rp.add_argument("--max-candidates", type=int, default=20)

    _ = sub.add_parser("merge", help="merge every shard attempt into merged/submission.jsonl")
    cp = sub.add_parser("calibrate", help="merged/ -> merged_calibrated/ with the packaged calibrator (offline)")
    _ = cp.add_argument("--calibrator", type=Path, default=resources / "calibrator.json")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.cmd == "split":
        plan = split(args.source, args.out, args.shards, force=args.force)
        for i, s in plan["shards"].items():
            print(f"shard {i}: {s['questions']} questions, shops {', '.join(f'{k}({v})' for k, v in s['shops'].items())}")
        print(f"-> {args.out / SHARDS_FILE}")
        return 0
    if args.cmd == "run":
        return run_shard(args)
    if args.cmd == "calibrate":
        report = calibrate(args.out, args.calibrator)
        print(f"dropped {report['dropped_by_type']} -> types {report['types']}")
        print(f"-> {args.out / 'merged_calibrated' / SUBMISSION}")
        return 0
    report = merge(args.out, args.source)
    print(f"{report['submission_rows']}/{report['questions']} answers from {len(report['attempts'])} attempts; "
          f"types {report['types']}")
    if report["missing"]:
        print(f"MISSING {len(report['missing'])}: {', '.join(report['missing'][:20])}"
              f"{' ...' if len(report['missing']) > 20 else ''}  -> run that shard again")
    if report["unknown_ids"]:
        print(f"ids not in source questions: {report['unknown_ids'][:20]}")
    print(f"-> {args.out / 'merged' / SUBMISSION}")
    return 1 if report["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
