"""Build the SFT dataset for the metric-query model from a train run (answer-path 40). Train only, no model call.

For every train question the run answered RIGHT, the stored metric query is executed again with the current
code and kept only if it still gives the gold answer. The prompt is rebuilt with the current runtime code
(entity linking, ``build_context`` with default ``ContextParams``, packaged few-shot pool without the asked
shop), so it is exactly what the model sees at submission time. Absence claims ("unanswerable") that scored
right are kept as they were written.

One JSONL line per sample, chat format (TRL / LLaMA-Factory / Unsloth read it as is):

    {"messages": [{"role": "user", "content": <prompt>}, {"role": "assistant", "content": <metric query JSON>}],
     "id", "business_id", "split", "source", "score", "mean_logprob", "output"}

The target lists every key of ``QUERY_KEYS`` in order, ``unmapped`` = [] and ``reasoning`` cut to the prompt's
limit; no ``<think>`` block (inference runs with ``enable_thinking=False``). Splits are by shop, from the
locked ``splits/seed<N>.json``. Never reads public or private test.

    uv run python -m scripts.experiments.answer_path.build_sft_data
    uv run python -m scripts.experiments.answer_path.build_sft_data --business biz_101 --out data/derived/sft/smoke

Writes ``<out>/{train,valid,test}.jsonl``, ``dropped.jsonl`` (why each right answer was not kept) and
``manifest.json`` (counts, source files, sha256).
"""

from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime as dt
import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.eval_train import score

ROOT = Path(__file__).resolve().parents[3]
TRAIN = ROOT / "data" / "train" / "train"
RUN = ROOT / "data" / "derived" / "train_shards" / "merged"
SPLITS = Path(__file__).resolve().parent / "splits"
POOL = ROOT / "src" / "datamate" / "resources" / "answer_path" / "few_shot_pool.jsonl"
OUT = ROOT / "data" / "derived" / "sft"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def shop_split(seed: int) -> dict[str, str]:
    raw = json.loads((SPLITS / f"seed{seed}.json").read_text(encoding="utf-8"))
    return {shop: part for part, shops in raw["parts"].items() for shop in shops}


def target_json(query: Mapping[str, Any], reasoning_max_chars: int) -> str:
    """The assistant turn: keys in decoding order, ``unmapped`` present, reasoning within the schema's limit."""
    from datamate.query.metric_query import QUERY_KEYS, UNANSWERABLE

    if query.get("output") == UNANSWERABLE:
        q = {k: query[k] for k in ("reasoning", "output", "needs") if k in query}
    else:
        q = {k: query.get(k) for k in QUERY_KEYS}
        q["unmapped"] = list(query.get("unmapped") or [])
        q["filters"] = q["filters"] or []
        q["value_filters"] = q["value_filters"] or []
    q["reasoning"] = str(q.get("reasoning") or "")[:reasoning_max_chars]
    return json.dumps(q, ensure_ascii=False, separators=(",", ":"))


def main(argv: list[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    _ = parser.add_argument("--run", type=Path, default=RUN, help="merged train run (logs/question_logs.jsonl)")
    _ = parser.add_argument("--seed", type=int, default=42, help="locked shop split splits/seed<N>.json")
    _ = parser.add_argument("--business", nargs="*", help="only these shops (smoke test)")
    _ = parser.add_argument("--out", type=Path, help=f"default {OUT}/<stamp>")
    args = parser.parse_args(argv)

    from datamate.query import Calendar, Catalogs, Executed
    from datamate.query.context import ContextParams, FewShotPool, build_context
    from datamate.query.execute import execute_metric_query
    from datamate.query.metric_query import UNANSWERABLE
    from datamate.linking import LinkParams
    from datamate.runtime.shop import build_sme_gold

    refs = {r["id"]: r for r in _jsonl(TRAIN / "answers.jsonl")}
    questions = {q["id"]: q for q in _jsonl(TRAIN / "questions.jsonl")}
    logs_path = args.run / "logs" / "question_logs.jsonl"
    logs = {r["id"]: r for r in _jsonl(logs_path)}
    parts = shop_split(args.seed)
    rulebook = (TRAIN / "rulebook.md").read_text(encoding="utf-8")
    calendar = Calendar.from_csv_text((TRAIN / "calendar.csv").read_text(encoding="utf-8"))
    pool, catalogs = FewShotPool.load(POOL), Catalogs.load()
    params, link = ContextParams(), LinkParams()

    by_shop: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for qid, log in logs.items():
        if args.business and log.get("business_id") not in args.business:
            continue
        by_shop[str(log.get("business_id"))].append(log)

    out = args.out or OUT / f"{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}-seed{args.seed}"
    out.mkdir(parents=True, exist_ok=True)
    files = {p: (out / f"{p}.jsonl").open("w", encoding="utf-8") for p in ("train", "valid", "test")}
    dropped = (out / "dropped.jsonl").open("w", encoding="utf-8")
    counts: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    why: collections.Counter[str] = collections.Counter()

    def drop(qid: str, reason: str) -> None:
        why[reason] += 1
        dropped.write(json.dumps({"id": qid, "reason": reason}, ensure_ascii=False) + "\n")

    for shop, shop_logs in sorted(by_shop.items()):
        part = parts.get(shop)
        if part is None:
            for log in shop_logs:
                drop(log["id"], "shop_not_in_split")
            continue
        gold = build_sme_gold(TRAIN / "data" / shop, catalogs)
        print(f"{shop} ({part}): {len(shop_logs)} questions", flush=True)
        for log in shop_logs:
            qid = log["id"]
            raw_answer = log.get("answer_raw") or log.get("answer") or {}
            if raw_answer.get("type") in (None, "abstain") or score(raw_answer, refs[qid]) != 1:
                drop(qid, "not_right_in_run")
                continue
            query = log.get("metric_query")
            if not isinstance(query, Mapping):
                drop(qid, "no_metric_query")
                continue
            q = questions[qid]
            as_of = dt.date.fromisoformat(q["as_of_date"])
            if query.get("output") != UNANSWERABLE:
                again = execute_metric_query({k: v for k, v in query.items() if k != "unmapped"}, gold, as_of,
                                             rulebook, calendar)
                if not isinstance(again, Executed) or score(
                        {"type": again.answer_type, "answer": again.value}, refs[qid]) != 1:
                    drop(qid, "not_right_with_current_code")
                    continue
            candidates = gold.entity_index().candidates(q["question"], link)
            ctx = build_context(q["question"], as_of, gold, rulebook, candidates, pool=pool, business_id=shop,
                                params=params)
            sample = {
                "messages": [{"role": "user", "content": ctx.prompt},
                             {"role": "assistant", "content": target_json(query, params.reasoning_max_chars)}],
                "id": qid, "business_id": shop, "split": part, "source": "self_verified", "score": 1,
                "mean_logprob": (log.get("signals") or {}).get("mean_logprob"),
                "output": query.get("output"), "prompt_tokens": ctx.tokens,
            }
            files[part].write(json.dumps(sample, ensure_ascii=False) + "\n")
            counts[part][str(query.get("output"))] += 1

    for fh in (*files.values(), dropped):
        fh.close()
    manifest = {
        "created_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "ticket": "answer-path 40",
        "run_logs": {"path": str(logs_path.relative_to(ROOT)), "sha256": _sha(logs_path)},
        "few_shot_pool": {"path": str(POOL.relative_to(ROOT)), "sha256": _sha(POOL)},
        "split": f"scripts/experiments/answer_path/splits/seed{args.seed}.json",
        "context_params": {k: v for k, v in dataclasses.asdict(params).items() if not callable(v)},
        "samples": {p: sum(c.values()) for p, c in counts.items()},
        "by_output": {p: dict(c) for p, c in counts.items()}, "dropped": dict(why),
        "format": "chat messages, assistant = metric query JSON, no <think>, enable_thinking=False",
        "files": {p: {"path": f"{p}.jsonl", "sha256": _sha(out / f"{p}.jsonl")} for p in files},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("samples", "dropped")}, ensure_ascii=False))
    print(f"-> {out}")
    return out


if __name__ == "__main__":
    _ = main()
