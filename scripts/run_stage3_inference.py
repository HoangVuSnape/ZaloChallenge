"""
run_stage3_inference.py
========================
Stage 3: Chạy inference trên 1,000 câu public test.
Hỗ trợ:
- Resume từ checkpoint
- Progress bar
- Validate submission format trước khi lưu

Chạy: python scripts/run_stage3_inference.py
      python scripts/run_stage3_inference.py --sample 20  # test nhanh
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.chdir(Path(__file__).parent.parent)

from tqdm import tqdm
from src.inference.agent import DataMateAgent
from src.utils.config import cfg


def load_jsonl(path: str) -> list[dict]:
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return records


def load_checkpoint(path: str) -> dict[str, dict]:
    done = {}
    if os.path.exists(path):
        for rec in load_jsonl(path):
            done[rec["id"]] = rec
    return done


def validate_submission(records: list[dict], questions: list[dict]) -> bool:
    """Kiểm tra format submission trước khi nộp."""
    q_ids = {q["id"] for q in questions}
    errors = []

    for rec in records:
        qid = rec.get("id")
        rtype = rec.get("type", "")

        if qid not in q_ids:
            errors.append(f"ID la: {qid}")
            continue

        if rtype == "abstain":
            continue  # OK

        if rtype == "unanswerable":
            if "reason" in rec and not isinstance(rec["reason"], str):
                errors.append(f"{qid}: unanswerable 'reason' phai la str")
            continue

        if "answer" not in rec:
            errors.append(f"{qid}: thieu 'answer' (type={rtype})")
            continue

        # Kiểm tra type
        answer = rec["answer"]
        if rtype == "number" and (isinstance(answer, bool) or not isinstance(answer, (int, float))):
            errors.append(f"{qid}: number nhung answer={type(answer)}")
        elif rtype == "percent" and (isinstance(answer, bool) or not isinstance(answer, (int, float))):
            errors.append(f"{qid}: percent nhung answer={type(answer)}")
        elif rtype == "date" and (not isinstance(answer, str) or not re.match(r"^\d{4}-\d{2}(-\d{2})?$", answer)):
            errors.append(f"{qid}: date nhung answer={answer!r}")
        elif rtype == "boolean" and not isinstance(answer, bool):
            errors.append(f"{qid}: boolean nhung answer={type(answer)}")
        elif rtype == "string" and (not isinstance(answer, str) or not answer.strip()):
            errors.append(f"{qid}: string nhung answer={answer!r}")
        elif rtype == "list" and not isinstance(answer, list):
            errors.append(f"{qid}: list nhung answer={type(answer)}")
        elif rtype == "table" and (
            not isinstance(answer, dict)
            or not isinstance(answer.get("columns"), list)
            or not isinstance(answer.get("rows"), list)
        ):
            errors.append(f"{qid}: table sai cau truc columns/rows")
        elif rtype not in ("number", "percent", "date", "boolean", "string", "list", "table"):
            errors.append(f"{qid}: unknown type={rtype!r}")

    if errors:
        print(f"\n[WARN] {len(errors)} loi format:")
        for e in errors[:10]:
            print(f"  - {e}")
        if len(errors) > 10:
            print(f"  - ... va {len(errors)-10} loi khac")
        return False

    print(f"[OK] Format submission hop le ({len(records)} records)")
    return True


def run_inference(
    questions_path: str = cfg.PUBLIC_TEST_QUESTIONS,
    model_path: str = cfg.OUTPUT_MODEL_DIR,
    output_path: str = "submission.jsonl",
    checkpoint_path: str = "checkpoint.jsonl",
    sample: int = None,
):
    questions = load_jsonl(questions_path)
    if sample:
        questions = questions[:sample]
        print(f"[Sample] Chi chay {sample} cau")

    # Resume
    done = load_checkpoint(checkpoint_path)
    pending = [q for q in questions if q["id"] not in done]

    print(f"\n[Inference] {len(pending)}/{len(questions)} cau chua xu ly")
    print(f"[Model] {model_path}")

    agent = DataMateAgent(
        model_path=model_path,
        data_root=cfg.PUBLIC_TEST_ROOT,
        rulebook_path=cfg.RULEBOOK_TEST,
        calendar_path=cfg.CALENDAR_TEST,
    )

    results = list(done.values())

    with open(checkpoint_path, "a", encoding="utf-8") as f_ckpt:
        for q in tqdm(pending, desc="Inference"):
            try:
                result = agent.answer(q)
            except Exception as e:
                print(f"\n[Error] {q['id']}: {e}")
                result = {"id": q["id"], "type": "abstain"}

            results.append(result)
            f_ckpt.write(json.dumps(result, ensure_ascii=False) + "\n")
            f_ckpt.flush()

    # Validate
    validate_submission(results, questions)

    # Lưu submission chính thức
    with open(output_path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\n[Done] submission.jsonl: {len(results)} records")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", default=cfg.PUBLIC_TEST_QUESTIONS)
    parser.add_argument("--model", default=cfg.OUTPUT_MODEL_DIR)
    parser.add_argument("--output", default="submission.jsonl")
    parser.add_argument("--checkpoint", default="checkpoint.jsonl")
    parser.add_argument("--sample", type=int, default=None)
    args = parser.parse_args()

    run_inference(
        questions_path=args.questions,
        model_path=args.model,
        output_path=args.output,
        checkpoint_path=args.checkpoint,
        sample=args.sample,
    )
