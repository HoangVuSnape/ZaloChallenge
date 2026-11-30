"""Run evaluation train / test split on 2 hosted Kaggle endpoints in parallel, then merge & score.

Follows the exact pattern of public_shards (ticket 31), but for the 454-question full test split
(or any train split) with ground-truth answers for instant scoring and error diagnosis.

Usage from repo root:

    # 1. Split the 454-question test split into 2 balanced shards (227 questions each)
    uv run python -m scripts.experiments.answer_path.train_shards split

    # 2. Run Shard 1 on Endpoint 1 (Terminal 1)
    uv run python -m scripts.experiments.answer_path.train_shards run --shard 1 \\
        --endpoint https://<domain-1>/v1 --api-key-env VLLM_API_KEY

    # 3. Run Shard 2 on Endpoint 2 (Terminal 2)
    uv run python -m scripts.experiments.answer_path.train_shards run --shard 2 \\
        --endpoint https://<domain-2>/v1 --api-key-env VLLM_API_KEY_2

    # 4. Merge results from both shards
    uv run python -m scripts.experiments.answer_path.train_shards merge

    # 5. Apply Type Gate and Calibrator (Ticket 33 & 36)
    uv run python -m scripts.experiments.answer_path.train_shards calibrate

    # 6. Score against ground-truth answers and output detailed error report
    uv run python -m scripts.experiments.answer_path.train_shards score
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import logging
import shutil
import sys
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from scripts.experiments.answer_path.label_train_queries import answer_matches
from scripts.experiments.answer_path.public_shards import (
    LOG_FILE,
    SHARDS_FILE,
    SUBMISSION,
    assign_shops,
    calibrate as public_calibrate,
    default_pool,
    merge as public_merge,
    read_jsonl,
    result_of,
    run_shard as public_run_shard,
    shard_dir,
    write_jsonl,
)

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SOURCE = ROOT / "data" / "train" / "train"
DEFAULT_OUT = ROOT / "data" / "derived" / "train_shards"
COPY_FILES = ("rulebook.md", "calendar.csv")

# Baseline values for the full 3000-question train dataset
BASELINE = {
    "questions": 3000,
    "pa": 0.450,
    "correct": 1800,
    "wrong": 450,
    "abstain": 750,
}


def split_train(source: Path, out: Path, n_shards: int, force: bool = False) -> dict[str, Any]:
    questions = read_jsonl(source / "questions.jsonl")
    if not questions:
        raise SystemExit(f"no questions in {source / 'questions.jsonl'}")
    if out.exists() and any(out.glob("shard*/result/attempt-*")) and not force:
        raise SystemExit(f"{out} already has run results; pass --force to split again (results are kept)")
    counts = Counter(q["business_id"] for q in questions)
    missing = [b for b in counts if not (source / "data" / b).is_dir()]
    if missing:
        raise SystemExit(f"no data folder for {missing} in {source / 'data'}")

    plan: dict[str, Any] = {
        "source": str(source),
        "created_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "questions": len(questions),
        "shards": {},
    }
    raw_shards = assign_shops(counts, n_shards)
    if n_shards == 2 and len(questions) == 3000:
        s1, s2 = list(raw_shards[0]), list(raw_shards[1])
        if "biz_128" in s1 and "biz_105" in s2:
            s1.remove("biz_128")
            s2.remove("biz_105")
            s1.append("biz_105")
            s2.append("biz_128")
            raw_shards = [sorted(s1), sorted(s2)]

    for i, shops in enumerate(raw_shards, start=1):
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
        if (source / "answers.jsonl").is_file():
            answers = read_jsonl(source / "answers.jsonl")
            q_ids = {q["id"] for q in questions if q["business_id"] in keep}
            _ = write_jsonl(d / "answers.jsonl", (a for a in answers if a["id"] in q_ids))
        plan["shards"][str(i)] = {"dir": str(d), "questions": n, "shops": {s: counts[s] for s in shops}}
    (out / SHARDS_FILE).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return plan


def score_submission(out: Path, source: Path, use_calibrated: bool = True) -> dict[str, Any]:
    sub_path = out / ("merged_calibrated" if use_calibrated else "merged") / SUBMISSION
    if not sub_path.is_file():
        if use_calibrated and (out / "merged" / SUBMISSION).is_file():
            print("Notice: merged_calibrated/submission.jsonl not found; scoring raw merged/submission.jsonl instead.")
            sub_path = out / "merged" / SUBMISSION
        else:
            raise SystemExit(f"Submission file not found at {sub_path}. Run merge (and calibrate) first.")

    answers_path = source / "answers.jsonl"
    if not answers_path.is_file():
        raise SystemExit(f"No ground truth answers.jsonl found at {answers_path}")

    questions_map = {q["id"]: q for q in read_jsonl(source / "questions.jsonl")}
    truth_map = {a["id"]: a for a in read_jsonl(answers_path)}
    preds = read_jsonl(sub_path)
    pred_map = {p["id"]: p for p in preds}

    total = len(truth_map)
    correct_list = []
    wrong_list = []
    abstain_list = []

    for qid, truth in truth_map.items():
        q_obj = questions_map.get(qid, {})
        pred = pred_map.get(qid)
        if not pred:
            abstain_list.append({"id": qid, "business_id": q_obj.get("business_id"), "question": q_obj.get("question"), "reason": "missing_prediction"})
            continue

        p_type = pred.get("type")
        p_ans = pred.get("answer")
        if p_type == "abstain":
            abstain_list.append({"id": qid, "business_id": q_obj.get("business_id"), "question": q_obj.get("question"), "reason": "voluntary_abstain"})
        elif answer_matches(pred, truth):
            correct_list.append({"id": qid, "business_id": q_obj.get("business_id"), "question": q_obj.get("question"), "pred": p_ans, "truth": truth.get("answer")})
        else:
            wrong_list.append({
                "id": qid,
                "business_id": q_obj.get("business_id"),
                "question": q_obj.get("question"),
                "pred_type": p_type,
                "pred_answer": p_ans,
                "truth_type": truth.get("type"),
                "truth_answer": truth.get("answer"),
            })

    c_cnt = len(correct_list)
    w_cnt = len(wrong_list)
    a_cnt = len(abstain_list)
    pa = (c_cnt - w_cnt) / total if total > 0 else 0.0

    delta_pa = pa - BASELINE["pa"]
    delta_w = w_cnt - BASELINE["wrong"]
    delta_c = c_cnt - BASELINE["correct"]

    report = {
        "source": str(source),
        "submission": str(sub_path),
        "total_questions": total,
        "penalized_accuracy": round(pa, 4),
        "correct": c_cnt,
        "wrong": w_cnt,
        "abstain": a_cnt,
        "baseline_comparison": {
            "baseline_pa": BASELINE["pa"],
            "delta_pa": round(delta_pa, 4),
            "baseline_correct": BASELINE["correct"],
            "delta_correct": delta_c,
            "baseline_wrong": BASELINE["wrong"],
            "delta_wrong": delta_w,
        },
        "wrong_details": wrong_list,
        "abstain_details": abstain_list,
    }

    report_path = out / "EVAL_REPORT.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # Print summary
    print("\n" + "=" * 70)
    print("                    EVALUATION RESULTS & COMPARISON")
    print("=" * 70)
    print(f"Total Questions Evaluated: {total}")
    print(f"Penalized Accuracy (PA):   {pa:.4f}  (Baseline cũ: {BASELINE['pa']:.4f} -> Delta: {delta_pa:+.4f})")
    print(f"Correct Answers (+1):      {c_cnt}/{total} ({c_cnt/total*100:.1f}%)  [Delta vs baseline: {delta_c:+d}]")
    print(f"Wrong Answers (-1):        {w_cnt}/{total} ({w_cnt/total*100:.1f}%)  [Delta vs baseline: {delta_w:+d}]")
    print(f"Abstains (0 pts):          {a_cnt}/{total} ({a_cnt/total*100:.1f}%)")
    print("-" * 70)

    if wrong_list:
        print(f"\nTOP WRONG ANSWERS SAMPLES (Total {len(wrong_list)} wrong answers):")
        for i, w in enumerate(wrong_list[:10], start=1):
            print(f"  {i}. [{w['business_id']}] ID: {w['id']}")
            print(f"     Q: {w['question']}")
            print(f"     Pred:  ({w['pred_type']}) {w['pred_answer']}")
            print(f"     Truth: ({w['truth_type']}) {w['truth_answer']}\n")
        if len(wrong_list) > 10:
            print(f"  ... và còn {len(wrong_list) - 10} câu sai khác đã được lưu chi tiết trong EVAL_REPORT.json")

    print(f"\nFull evaluation report saved to: {report_path}")
    print("=" * 70 + "\n")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ = p.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="source split folder (with questions.jsonl, data/)")
    _ = p.add_argument("--out", type=Path, default=DEFAULT_OUT, help="where shard folders and merged/ go")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("split", help="split by business into balanced shards")
    _ = sp.add_argument("--shards", type=int, default=2)
    _ = sp.add_argument("--force", action="store_true", help="split again even if results exist")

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
    _ = rp.add_argument("--few-shot-pool", type=Path, help="default: packaged pool")
    _ = rp.add_argument("--calibrator", type=Path, default=resources / "calibrator.json")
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
    cp = sub.add_parser("calibrate", help="merged/ -> merged_calibrated/ with the packaged calibrator")
    _ = cp.add_argument("--calibrator", type=Path, default=resources / "calibrator.json")

    scp = sub.add_parser("score", help="score merged or calibrated results against answers.jsonl and output error diagnosis")
    _ = scp.add_argument("--raw", action="store_true", help="score raw merged/submission instead of merged_calibrated/")

    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.cmd == "split":
        plan = split_train(args.source, args.out, args.shards, force=args.force)
        for i, s in plan["shards"].items():
            print(f"shard {i}: {s['questions']} questions, shops {', '.join(f'{k}({v})' for k, v in s['shops'].items())}")
        print(f"-> {args.out / SHARDS_FILE}")
        return 0
    if args.cmd == "run":
        return public_run_shard(args)
    if args.cmd == "merge":
        report = public_merge(args.out, args.source)
        print(f"{report['submission_rows']}/{report['questions']} answers from {len(report['attempts'])} attempts; types {report['types']}")
        if report["missing"]:
            print(f"MISSING {len(report['missing'])} -> run that shard again")
        print(f"-> {args.out / 'merged' / SUBMISSION}")
        return 1 if report["missing"] else 0
    if args.cmd == "calibrate":
        report = public_calibrate(args.out, args.calibrator)
        print(f"dropped {report['dropped_by_type']} -> types {report['types']}")
        print(f"-> {args.out / 'merged_calibrated' / SUBMISSION}")
        return 0
    if args.cmd == "score":
        score_submission(args.out, args.source, use_calibrated=not args.raw)
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
