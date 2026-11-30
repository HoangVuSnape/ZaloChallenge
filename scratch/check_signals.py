import json, pathlib
from datamate.query.question_shape import type_agrees

train_qs = {r["id"]: r["question"] for r in (json.loads(line) for line in pathlib.Path("data/train/train/questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}

path = pathlib.Path("data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt/questions.jsonl")
rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
answered = [r for r in rows if r["raw_score"] != 0]

old_dis = [r for r in answered if (r.get("signals") or {}).get("regex_disagrees")]
print(f"Old regex_disagrees: {len(old_dis)}, correct: {sum(r['raw_score'] == 1 for r in old_dis)}")

new_dis = []
new_agree = []
for r in answered:
    ans_type = (r.get("signals") or {}).get("answer_type")
    q = train_qs.get(r["id"], "")
    ta = type_agrees(q, ans_type)
    if ta == 0.0:
        new_dis.append(r)
    elif ta == 1.0:
        new_agree.append(r)

print(f"New regex_disagrees: {len(new_dis)}, correct: {sum(r['raw_score'] == 1 for r in new_dis)}, accuracy: {sum(r['raw_score'] == 1 for r in new_dis) / len(new_dis):.3f}")
print(f"New regex_agrees: {len(new_agree)}, correct: {sum(r['raw_score'] == 1 for r in new_agree)}, accuracy: {sum(r['raw_score'] == 1 for r in new_agree) / len(new_agree):.3f}")

