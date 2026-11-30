import json

with open("data/data_classification/public_test_classified.jsonl", encoding="utf-8") as f:
    classified = {r["id"]: r for r in (json.loads(line) for line in f)}

with open("data/derived/public_test_shards/merged_calibrated/submission.jsonl", encoding="utf-8") as f:
    submission = {r["id"]: r for r in (json.loads(line) for line in f)}

mismatches = []
for qid, c_row in classified.items():
    c_type = c_row.get("type")
    s_row = submission.get(qid, {})
    s_type = s_row.get("type")
    if s_type != c_type and s_type != "abstain":
        mismatches.append({
            "id": qid,
            "question": c_row.get("question"),
            "flash_type": c_type,
            "qwen_type": s_type,
            "qwen_answer": s_row.get("answer")
        })

print(f"Total Mismatches: {len(mismatches)}")
for i, m in enumerate(mismatches, 1):
    print(f"{i}. [{m['flash_type']} -> {m['qwen_type']}] ID: {m['id']}")
    print(f"   Q: {m['question']}")
    print(f"   A: {m['qwen_answer']}\n")
