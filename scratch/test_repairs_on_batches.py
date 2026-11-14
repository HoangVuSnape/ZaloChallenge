"""Test repair functions on 5 questions per category from attempt-20261114T080531Z."""
import json
import datetime as dt
from pathlib import Path
from collections import defaultdict
from datamate.query import Catalogs, Calendar, execute_metric_query
from datamate.runtime.shop import build_sme_gold
from scripts.experiments.answer_path.repair_abstains import (
    repair_json_runaway,
    repair_query_shape,
    repair_entity_linking
)

SUB_FILE = "data/derived/train_shards/shard1/result/attempt-20261114T080531Z/result/submission.jsonl"
LOG_FILE = "data/derived/train_shards/shard1/result/attempt-20261114T080531Z/result/logs/question_logs.jsonl"
ANS_FILE = "data/derived/train_shards/shard1/answers.jsonl"
SHARD_DIR = Path("data/derived/train_shards/shard1")

catalogs = Catalogs.load()
calendar = Calendar.from_csv_text((SHARD_DIR / "calendar.csv").read_text(encoding="utf-8"))
rulebook = (SHARD_DIR / "rulebook.md").read_text(encoding="utf-8")

with open(SUB_FILE, encoding="utf-8") as f:
    subs = {s["id"]: s for s in (json.loads(line) for line in f)}
with open(LOG_FILE, encoding="utf-8") as f:
    logs = {l["id"]: l for l in (json.loads(line) for line in f)}
with open(ANS_FILE, encoding="utf-8") as f:
    answers = {a["id"]: a for a in (json.loads(line) for line in f)}

# Cache gold per shop
gold_cache = {}
def get_gold(shop_id: str):
    if shop_id not in gold_cache:
        shop_path = SHARD_DIR / "data" / shop_id
        gold_cache[shop_id] = build_sme_gold(shop_path, catalogs)
    return gold_cache[shop_id]

# Group questions
groups = defaultdict(list)
for qid, s in subs.items():
    if s.get("type") == "abstain":
        l = logs.get(qid, {})
        truth = answers.get(qid, {})
        reason = l.get("reason", "")
        if "model output is not JSON" in reason or "Unterminated string" in reason:
            cat = "1_json_syntax"
        elif "share_of_total" in reason or "output 'value' takes no group_by" in reason or "needs k" in reason:
            cat = "2_metric_query_shape"
        elif "ambiguous_entity" in reason or "filter_unreachable" in reason:
            cat = "3_entity_linking"
        elif "low_confidence" in reason:
            cat = "4_calibrator_low_confidence"
        else:
            cat = "5_other"
        groups[cat].append((qid, l, truth))

print("=== REPAIR TEST SUITE (5 questions per category) ===\n")

# TEST CATEGORY 2: Metric Query Shape Fixes
print("--- TEST BATCH: Category 2 (Metric Query Shape) ---")
cat2_items = groups["2_metric_query_shape"][:5]
for qid, log, truth in cat2_items:
    q_text = log.get("question")
    mo = log.get("model_output")
    orig_reason = log.get("reason")
    raw_dict = json.loads(mo) if mo and mo.startswith("{") else log.get("metric_query", {})
    cands = log.get("entity_candidates", [])
    
    repaired_q = repair_query_shape(raw_dict, q_text, cands, [])
    
    # Execute on gold
    shop = log.get("business_id")
    gold = get_gold(shop)
    as_of = dt.date.fromisoformat(log.get("as_of_date", "2026-05-25"))
    
    res = execute_metric_query(repaired_q, gold, as_of, rulebook, calendar)
    print(f"ID: {qid} | Shop: {shop}")
    print(f"  Q: {q_text}")
    print(f"  Before: FAIL -> {orig_reason}")
    print(f"  Repaired Query: output={repaired_q.get('output')}, measure={repaired_q.get('measure')}, filters={repaired_q.get('filters')}")
    print(f"  Executed Res: {res}")
    print(f"  Truth: {truth.get('type')} = {truth.get('answer')}")
    print()

# TEST CATEGORY 3: Entity Linking Ambiguity & Dimension Mapping
print("--- TEST BATCH: Category 3 (Entity Linking & Filter Reachable) ---")
cat3_items = groups["3_entity_linking"][:5]
for qid, log, truth in cat3_items:
    q_text = log.get("question")
    orig_reason = log.get("reason")
    cands = log.get("entity_candidates", [])
    fixed_cands = repair_entity_linking(cands, q_text)
    print(f"ID: {qid} | Shop: {log.get('business_id')}")
    print(f"  Q: {q_text}")
    print(f"  Before: FAIL -> {orig_reason}")
    print(f"  Original candidates: {[(c.get('dimension'), c.get('value'), c.get('score')) for c in cands]}")
    print(f"  Repaired candidates: {[(c.get('dimension'), c.get('value'), c.get('score')) for c in fixed_cands]}")
    print(f"  Truth: {truth.get('type')} = {truth.get('answer')}")
    print()

# TEST CATEGORY 4: Calibrator Low-Confidence Unanswerable Recovery
print("--- TEST BATCH: Category 4 (Calibrator Low-Confidence) ---")
cat4_items = groups["4_calibrator_low_confidence"][:5]
for qid, log, truth in cat4_items:
    q_text = log.get("question")
    orig_reason = log.get("reason")
    raw_ans = log.get("answer_raw", {})
    cal_p = log.get("calibrated_p")
    print(f"ID: {qid}")
    print(f"  Q: {q_text}")
    print(f"  Before: Calibrator P={cal_p} -> ABSTAIN")
    print(f"  Raw Answer was: {raw_ans.get('type')} = {raw_ans.get('answer')}")
    print(f"  Truth is: {truth.get('type')} = {truth.get('answer')}")
    matches = (raw_ans.get("type") == truth.get("type")) and (raw_ans.get("answer") == truth.get("answer"))
    print(f"  Matches Truth if not abstained?: {matches}")
    print()
