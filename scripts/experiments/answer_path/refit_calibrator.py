"""Refit the calibrator on a full train run, out-of-fold by shop, and pick a conservative threshold (answer-path 38).

Development tool; reads train only. Input is a merged run of ``train_shards`` (``logs/question_logs.jsonl``):
each log keeps the answer before the calibrator (``answer_raw`` when the calibrator dropped it) and its
``signals``. The type gate of the current code is applied first, as at run time, so the calibrator is fitted
on what it will actually see.

For each feature set, every answered question gets a probability from a model fitted WITHOUT its shop
(leave-one-business-out). Thresholds 0.50..0.80 are swept on those probabilities; the rule, fixed before
looking at the results, picks the threshold with the best 25th percentile of per-shop PA (all questions of
the shop count, abstains as 0) and, within 0.01 of it, the higher threshold.

    python -m scripts.experiments.answer_path.refit_calibrator
    python -m scripts.experiments.answer_path.refit_calibrator --package   # also copy to src resources

Writes ``data/derived/answer_path_calibrator/<stamp>-lobo/{calibrator.json,report.json}``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import uuid
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from scripts.experiments.answer_path.eval_train import score
from scripts.experiments.answer_path.fit_calibrator import fit_logistic, matrix
from scripts.experiments.answer_path.label_train_queries import ROOT, _jsonl

TRAIN = ROOT / "data" / "train" / "train"
RUN = ROOT / "data" / "derived" / "train_shards" / "merged"
OUT_DIR = ROOT / "data" / "derived" / "answer_path_calibrator"
PACKAGED = ROOT / "src" / "datamate" / "resources" / "answer_path" / "calibrator.json"
TYPES = ("percent", "string", "date", "boolean", "list", "table", "unanswerable")   # number is the base
BASE = ["link_score", "mean_logprob", "regex_agrees", "regex_disagrees"] + [f"type={t}" for t in TYPES]
FEATURE_SETS = {"base": BASE, "base+few_shot_top": BASE + ["few_shot_top"]}
THRESHOLDS = [round(0.5 + 0.025 * i, 3) for i in range(13)]


def load_rows(run: Path) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Answered questions (after the current type gate) with signals, label and shop; plus questions per shop."""
    from datamate.query.answer import few_shot_top
    from datamate.query.type_gate import check_answer_gate

    refs = {r["id"]: r for r in _jsonl(TRAIN / "answers.jsonl")}
    shops = {r["id"]: r["business_id"] for r in _jsonl(TRAIN / "questions.jsonl")}
    per_shop: dict[str, int] = defaultdict(int)
    rows: list[dict[str, Any]] = []
    for log in _jsonl(run / "logs" / "question_logs.jsonl"):
        qid = log["id"]
        per_shop[shops[qid]] += 1
        raw = log.get("answer_raw") or log.get("answer") or {}
        if raw.get("type") in (None, "abstain") or not log.get("signals"):
            continue
        mq = log.get("metric_query") if isinstance(log.get("metric_query"), Mapping) else {}
        gate = check_answer_gate(log.get("question", ""), str(raw["type"]), raw.get("answer"),
                                 measure=mq.get("measure"), output=mq.get("output"))
        if not gate.keep:
            continue
        signals = dict(log["signals"])
        signals["few_shot_top"] = signals.get("few_shot_top", few_shot_top(log.get("context")))
        s = score(raw, refs[qid])
        rows.append({"id": qid, "shop": shops[qid], "signals": signals, "score": s, "y": float(s == 1)})
    return rows, dict(per_shop)


def out_of_fold(rows: Sequence[Mapping[str, Any]], names: Sequence[str], l2: float) -> np.ndarray:
    x, y = matrix(rows, names), np.array([r["y"] for r in rows])
    shops = np.array([r["shop"] for r in rows])
    p = np.zeros(len(rows))
    for shop in sorted(set(shops)):
        test = shops == shop
        b, w = fit_logistic(x[~test], y[~test], l2)
        p[test] = 1.0 / (1.0 + np.exp(-np.clip(b + x[test] @ w, -60, 60)))
    return p


def sweep(rows: Sequence[Mapping[str, Any]], p: np.ndarray, per_shop: Mapping[str, int]) -> list[dict[str, Any]]:
    total = sum(per_shop.values())
    table = []
    for t in THRESHOLDS:
        shop_pts: dict[str, int] = defaultdict(int)
        kept = wrong = 0
        for r, pi in zip(rows, p, strict=True):
            if pi > t:
                shop_pts[r["shop"]] += r["score"]
                kept += 1
                wrong += r["score"] == -1
        shop_pa = sorted(shop_pts.get(s, 0) / n for s, n in per_shop.items())
        table.append({"threshold": t, "pa": round(sum(shop_pts.values()) / total, 4),
                      "p25_shop_pa": round(float(np.percentile(shop_pa, 25)), 4),
                      "min_shop_pa": round(shop_pa[0], 4), "answered": kept, "wrong": wrong})
    return table


def choose(table: Sequence[Mapping[str, Any]]) -> Mapping[str, Any]:
    best = max(r["p25_shop_pa"] for r in table)
    return max((r for r in table if r["p25_shop_pa"] >= best - 0.01), key=lambda r: r["threshold"])


def main(argv: Sequence[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    _ = parser.add_argument("--run", type=Path, default=RUN)
    _ = parser.add_argument("--l2", type=float, default=0.5)
    _ = parser.add_argument("--package", action="store_true", help="copy the chosen calibrator to src resources")
    args = parser.parse_args(argv)

    from datamate.runtime import Calibrator, Feature

    rows, per_shop = load_rows(args.run)
    report: dict[str, Any] = {"run": str(args.run), "answered_after_gate": len(rows), "questions": sum(per_shop.values()),
                              "shops": len(per_shop), "rule": "max P25 per-shop PA, ties within 0.01 -> higher threshold"}
    # the packaged calibrator as it is (fixed weights, threshold 0.5), on the same rows
    packaged = Calibrator.load(PACKAGED)
    p_old = np.array([packaged.probability(r["signals"]) for r in rows])
    report["packaged_at_0.5"] = next(r for r in sweep(rows, p_old, per_shop) if r["threshold"] == 0.5)
    for name, feats in FEATURE_SETS.items():
        table = sweep(rows, out_of_fold(rows, feats, args.l2), per_shop)
        report[name] = {"features": feats, "chosen": choose(table), "at_0.5": table[0], "sweep": table}

    chosen_set = "base+few_shot_top"
    feats = FEATURE_SETS[chosen_set]
    b, w = fit_logistic(matrix(rows, feats), np.array([r["y"] for r in rows]), args.l2)
    threshold = float(report[chosen_set]["chosen"]["threshold"])
    # a missing log-prob must not read as the most confident answer (log-probs are <= 0): default to the mean
    defaults = {"mean_logprob": float(np.mean([r["signals"]["mean_logprob"] for r in rows
                                               if isinstance(r["signals"].get("mean_logprob"), int | float)]))}
    calibrator = Calibrator(b, tuple(Feature(n, round(float(x), 6), round(defaults.get(n, 0.0), 6))
                                     for n, x in zip(feats, w, strict=True)), threshold,
                            {"eval_run": str(args.run.relative_to(ROOT)), "fitted_at": dt.date.today().isoformat(),
                             "train_questions": len(rows), "l2": args.l2, "validation": "leave-one-business-out",
                             "threshold_rule": report["rule"], "ticket": "answer-path 38"})
    out = OUT_DIR / f"{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}-lobo"
    out.mkdir(parents=True)
    (out / "calibrator.json").write_text(json.dumps(calibrator.to_json(), ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for key in ("packaged_at_0.5",):
        print(key, report[key])
    for name in FEATURE_SETS:
        print(name, "| at 0.5:", report[name]["at_0.5"], "\n   chosen:", report[name]["chosen"])
    print("weights:", {f.name: f.weight for f in calibrator.features}, "threshold", threshold)
    if args.package:
        shutil.copyfile(out / "calibrator.json", PACKAGED)
        print(f"packaged -> {PACKAGED}")
    print(f"-> {out}")
    return out


if __name__ == "__main__":
    _ = main()
