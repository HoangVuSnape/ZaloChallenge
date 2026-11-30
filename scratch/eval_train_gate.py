import json, pathlib
from datamate.core.text import fold
from datamate.query.type_gate import check_answer_gate

# Load questions from the full train eval run
run_path = pathlib.Path("data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt")
rows = [json.loads(line) for line in (run_path / "questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
train_qs = {r["id"]: r["question"] for r in (json.loads(line) for line in pathlib.Path("data/train/train/questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}

# Check how many wrong answers in holdout (and in all train) are caught by enhanced gate
for r in rows:
    r["question"] = train_qs.get(r["id"], "")

held_wrong = [r for r in rows if r["holdout"] and r["raw_score"] == -1]
print(f"--- 17 Wrong in Holdout ---")
for r in held_wrong:
    sig = r.get("signals") or {}
    print(f"[{sig.get('answer_type')}] P={r.get('calibrated_p')} logprob={sig.get('mean_logprob')} {r['id']} ({r['business_id']}): {r['question']}")

