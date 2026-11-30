import json, pathlib, re
from datamate.core.text import fold

logs_path = pathlib.Path("data/derived/public_test_shards/merged/logs/question_logs.jsonl")
logs = [json.loads(line) for line in logs_path.read_text(encoding="utf-8").splitlines() if line.strip()]

manifest = json.loads(pathlib.Path("data/duckdb/test/_manifest.json").read_text(encoding="utf-8"))
shop_meta = {r["sme"]: r for r in manifest}

debt_re = re.compile(r'\b(cong no|con no|no xau|tra no|ghi no|so no|no dong|chua tra|tra bot)\b', re.I)
inv_re = re.compile(r'\b(ton kho|hang ton|so luong ton|nhap kho|xuat kho|nhap hang|tien nhap)\b', re.I)

debt_hits = []
inv_hits = []

for l in logs:
    ans = l.get("answer", {})
    if ans.get("type") in ("abstain", "unanswerable"):
        continue
    q = l.get("question", "")
    fq = fold(q)
    biz = l.get("business_id", "")
    meta = shop_meta.get(biz, {})
    gold_tables = meta.get("gold_tables", [])
    
    # Check debt
    if debt_re.search(fq):
        # Does the shop have debt tables?
        # debt in gold_order or separate debt table?
        debt_hits.append((l["id"], biz, q, ans.get("type"), ans.get("answer")))
        
    # Check inventory
    if inv_re.search(fq):
        inv_hits.append((l["id"], biz, q, ans.get("type"), ans.get("answer")))

print(f"Debt questions answered: {len(debt_hits)}")
for h in debt_hits:
    print("  Debt:", h)

print(f"\nInventory questions answered: {len(inv_hits)}")
for h in inv_hits:
    print("  Inventory:", h)
