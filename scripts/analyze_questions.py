import json
import sys
from pathlib import Path
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

q_file = Path(r"E:\Competitions\ZaloChallenge\data\train\train\questions.jsonl")
if not q_file.exists():
    print(f"File not found: {q_file}")
    sys.exit(0)

questions = [json.loads(line) for line in q_file.open("r", encoding="utf-8")]
print(f"Total train questions: {len(questions)}")

biz_counts = Counter(q["business_id"] for q in questions)
print("Questions per SME:", sorted(biz_counts.items()))

types = Counter(q.get("type") for q in questions)
print("Question types:", dict(types))

# Check unanswerable questions
unanswerable = [q for q in questions if q.get("type") == "unanswerable"]
print(f"Total unanswerable questions: {len(unanswerable)}")
for u in unanswerable[:10]:
    print(f"  [{u['business_id']}] {u['question']}")
