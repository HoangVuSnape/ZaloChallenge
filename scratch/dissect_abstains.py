import json
from collections import defaultdict

sub_file = "data/derived/train_shards/shard1/result/attempt-20261114T080531Z/result/submission.jsonl"
log_file = "data/derived/train_shards/shard1/result/attempt-20261114T080531Z/result/logs/question_logs.jsonl"
ans_file = "data/derived/train_shards/shard1/answers.jsonl"

with open(sub_file, encoding="utf-8") as f:
    subs = {s["id"]: s for s in (json.loads(line) for line in f)}

with open(log_file, encoding="utf-8") as f:
    logs = {l["id"]: l for l in (json.loads(line) for line in f)}

with open(ans_file, encoding="utf-8") as f:
    answers = {a["id"]: a for a in (json.loads(line) for line in f)}

groups = defaultdict(list)
for qid, s in subs.items():
    if s.get("type") == "abstain":
        l = logs.get(qid, {})
        truth = answers.get(qid, {})
        stage = l.get("stage")
        reason = l.get("reason", "")
        
        # Categorize
        if "model output is not JSON" in reason or "Unterminated string" in reason:
            cat = "1_json_syntax"
        elif "share_of_total" in reason or "output 'value' takes no group_by" in reason or "needs k" in reason:
            cat = "2_metric_query_shape"
        elif "overlaps the compared" in reason or "so_san_pham' takes no time" in reason:
            cat = "3_time_or_measure_params"
        elif "low_confidence" in reason:
            cat = "4_calibrator_low_confidence"
        elif "filter_unreachable" in reason or "ambiguous_entity" in reason:
            cat = "5_entity_or_filter_linking"
        elif "absence_not_established" in reason:
            cat = "6_absence_check"
        elif "empty" in reason:
            cat = "7_empty_result"
        else:
            cat = f"8_other_{stage}"

        groups[cat].append({
            "id": qid,
            "biz": l.get("business_id"),
            "question": l.get("question"),
            "reason": reason,
            "truth": truth,
            "model_output": l.get("model_output"),
            "metric_query": l.get("metric_query"),
        })

print("Categories and counts:")
for cat, items in sorted(groups.items()):
    print(f"  {cat}: {len(items)} questions")

print("\n" + "="*80)
for cat, items in sorted(groups.items()):
    print(f"\n--- Category: {cat} (Total {len(items)}) ---")
    for item in items[:5]:
        print(f"ID: {item['id']} | Shop: {item['biz']}")
        print(f"  Q: {item['question']}")
        print(f"  Reason: {item['reason']}")
        print(f"  Truth: {item['truth'].get('type')} = {item['truth'].get('answer')}")
        if item['model_output']:
            mo_preview = str(item['model_output'])[:120].replace('\n', ' ')
            print(f"  Model output: {mo_preview}...")
        print()
