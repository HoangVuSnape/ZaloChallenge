import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
q_file = Path(r"E:\Competitions\ZaloChallenge\data\train\train\questions.jsonl")
questions = [json.loads(line) for line in q_file.open("r", encoding="utf-8")]

abbr_list = [
    "sp", "dt", "dthu", "cn", "bh", "ko", "k", "dc", "đc", "bn", "bnhiu", "bao nhiu",
    "hnay", "hqa", "sl", "slg", "dvt", "ncc", "kh", "nv", "ch", "tr", "k"
]

found_counts = Counter()
samples = {}

for q in questions:
    text = q["question"].lower()
    for abbr in abbr_list:
        if re.search(r"\b" + re.escape(abbr) + r"\b", text):
            found_counts[abbr] += 1
            if abbr not in samples:
                samples[abbr] = []
            if len(samples[abbr]) < 2:
                samples[abbr].append(q["question"])

print("Top Abbreviations in 3,000 train questions:")
for abbr, count in found_counts.most_common():
    print(f"  {abbr:<10}: {count:>4} times")
    for s in samples.get(abbr, []):
        print(f"     -> \"{s}\"")
