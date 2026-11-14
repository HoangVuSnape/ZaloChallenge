"""Fit the soft-abstain calibrator on a train evaluation run (answer-path ticket 13).

Development tool. Reads ``questions.jsonl`` of an ``eval_train`` run (made without a calibrator, any k),
keeps the questions the pipeline answered (number, list... or unanswerable), and fits a logistic
regression P(correct | signals) on the NON-holdout businesses only. The holdout businesses give the
reliability table and the PA before / after the P > 0.5 threshold. Never reads public or private test.

    python -m scripts.experiments.answer_path.fit_calibrator data/derived/answer_path_eval/<run>

Writes ``data/derived/answer_path_calibrator/<run>/calibrator.json`` and ``report.json``. Packaging is a
reviewed copy to ``src/datamate/resources/answer_path/calibrator.json``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from scripts.experiments.answer_path.label_train_queries import ROOT, _jsonl

OUT_DIR = ROOT / "data" / "derived" / "answer_path_calibrator"
NUMERIC = ("agreement", "link_score", "mean_logprob", "variants", "has_logprob", "regex_agrees",
           "regex_disagrees")
TYPES = ("number", "percent", "string", "date", "boolean", "list", "table", "unanswerable")


def features(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Numeric signals that vary in the data, plus one indicator per answer type seen (first one is the base)."""
    from datamate.runtime import feature_value

    names: list[str] = []
    for name in NUMERIC:
        values = {feature_value(name, r["signals"] or {}) for r in rows}
        if len(values) > 1:
            names.append(name)
    seen = [t for t in TYPES if any((r["signals"] or {}).get("answer_type") == t for r in rows)]
    names += [f"type={t}" for t in seen[1:]]
    return names


def matrix(rows: Sequence[Mapping[str, Any]], names: Sequence[str]) -> np.ndarray:
    from datamate.runtime import feature_value

    return np.array([[feature_value(n, r["signals"] or {}) for n in names] for r in rows], dtype=float)


def fit_logistic(x: np.ndarray, y: np.ndarray, l2: float = 1.0, iters: int = 50) -> tuple[float, np.ndarray]:
    """Newton / IRLS with an L2 penalty on the weights (not the intercept); deterministic."""
    xb = np.hstack([np.ones((x.shape[0], 1)), x])
    w = np.zeros(xb.shape[1])
    penalty = np.eye(xb.shape[1]) * l2
    penalty[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(xb @ w, -60, 60)))
        grad = xb.T @ (p - y) + penalty @ w
        hess = xb.T @ (xb * (p * (1 - p))[:, None]) + penalty
        step = np.linalg.solve(hess + 1e-9 * np.eye(len(w)), grad)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return float(w[0]), w[1:]


def reliability(p: np.ndarray, y: np.ndarray, bins: int = 10) -> list[dict[str, Any]]:
    table: list[dict[str, Any]] = []
    for b in range(bins):
        low, high = b / bins, (b + 1) / bins
        mask = (p >= low) & ((p < high) if b < bins - 1 else (p <= high))
        if mask.any():
            table.append({"bin": f"{low:.1f}-{high:.1f}", "n": int(mask.sum()),
                          "mean_p": round(float(p[mask].mean()), 4), "accuracy": round(float(y[mask].mean()), 4)})
    return table


def main(argv: Sequence[str] | None = None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    _ = parser.add_argument("eval_run", type=Path, help="eval_train run folder (questions.jsonl)")
    _ = parser.add_argument("--l2", type=float, default=0.5)
    _ = parser.add_argument("--threshold", type=float, default=0.5)
    _ = parser.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args(argv)

    from datamate.runtime import Calibrator, Feature
    from datamate.query.question_shape import type_agrees

    train_qs = {r["id"]: r["question"] for r in _jsonl(ROOT / "data" / "train" / "train" / "questions.jsonl")}

    rows = _jsonl(args.eval_run / "questions.jsonl")
    for r in rows:
        q = r.get("question") or train_qs.get(r["id"], "")
        sig = r.get("signals")
        if sig and q:
            ta = type_agrees(q, sig.get("answer_type"))
            sig["regex_agrees"] = (ta == 1.0)
            sig["regex_disagrees"] = (ta == 0.0)

    answered = [r for r in rows if r["raw_score"] != 0 and r.get("signals")]
    train = [r for r in answered if not r["holdout"]]
    held = [r for r in answered if r["holdout"]]
    if len({r["raw_score"] for r in train}) < 2:
        raise SystemExit("need both right and wrong answers on non-holdout businesses to fit")
    names = features(train)
    y_train = np.array([r["raw_score"] == 1 for r in train], dtype=float)
    intercept, weights = fit_logistic(matrix(train, names), y_train, args.l2)
    calibrator = Calibrator(intercept, tuple(Feature(n, round(float(w), 6)) for n, w in zip(names, weights, strict=True)),
                            args.threshold, {"eval_run": str(args.eval_run), "fitted_at": dt.date.today().isoformat(),
                                  "train_questions": len(train), "l2": args.l2, "holdout_excluded": True})

    report: dict[str, Any] = {"features": names, "train_answered": len(train), "holdout_answered": len(held)}
    for label, part in (("train", train), ("holdout", held)):
        if not part:
            continue
        p = np.array([calibrator.probability(r["signals"]) for r in part])
        y = np.array([r["raw_score"] == 1 for r in part], dtype=float)
        all_part = [r for r in rows if r["holdout"] == (label == "holdout")]
        before = sum(r["raw_score"] for r in all_part)
        kept = {r["id"] for r, pi in zip(part, p, strict=True) if pi > args.threshold}
        after = sum(r["raw_score"] for r in all_part if r["id"] in kept)
        report[label] = {"reliability": reliability(p, y), "pa_before": round(before / len(all_part), 4),
                         "pa_after": round(after / len(all_part), 4), "kept": len(kept), "answered": len(part)}

    out = args.out / f"{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    out.mkdir(parents=True)
    (out / "calibrator.json").write_text(json.dumps(calibrator.to_json(), ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k in ("features", "holdout")}, ensure_ascii=False, indent=2))
    print(f"-> {out}")
    return out


if __name__ == "__main__":
    _ = main()
