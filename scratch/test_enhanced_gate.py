import json, pathlib, re
from datamate.core.text import fold
from datamate.query.type_gate import check_answer_gate

logs_path = pathlib.Path("data/derived/public_test_shards/merged/logs/question_logs.jsonl")
logs = [json.loads(line) for line in logs_path.read_text(encoding="utf-8").splitlines() if line.strip()]

manifest = json.loads(pathlib.Path("data/duckdb/test/_manifest.json").read_text(encoding="utf-8"))
shop_meta = {r["sme"]: r for r in manifest}

# Test how many answers would be caught by enhanced gate
subjective_res = [
    re.compile(r'\b(nhiet tinh|cham chi|than thien|vui ve|chu dao|de thuong|de chiu|dang yeu)\b', re.I),
    re.compile(r'\b(kho tinh nhat|khach.{0,10}kho tinh|ai.{0,10}kho tinh)\b', re.I),
    re.compile(r'\b(uy tin nhat|tiem nang nhat)\b', re.I),
    re.compile(r'\b(so thich|chieu cao|can nang|ngoai hinh|tinh cach)\b', re.I),
    re.compile(r'\b(yeu thich nhat|thich nhat)\b', re.I),
]

money_re = re.compile(r'\b(tien|doanh thu|dthu|doanh so|thu ve|thu nhap|tong thu|hoa hong|hue hong|gia|gia tri|chi phi|von)\b', re.I)
count_re = re.compile(r'\b(bao nhieu (don|luot|lan|phieu|khach|sp|san pham|mat hang|dh)|may (don|luot|lan|phieu|khach|sp|san pham|mat hang|dh)|dem (duoc )?(may|bao nhieu)|bn (don|luot|lan|phieu|khach|sp|san pham|mat hang|dh))\b', re.I)

dropped = []

for l in logs:
    ans = l.get("answer", {})
    atype = str(ans.get("type"))
    val = ans.get("answer")
    if atype in ("abstain", "unanswerable"):
        continue
    q = l.get("question", "")
    fq = fold(q)
    biz = l.get("business_id", "")
    mq = l.get("metric_query") or {}
    m = mq.get("measure")
    
    # 1. Existing base type gate
    base_gate = check_answer_gate(q, atype, val)
    if not base_gate.keep:
        dropped.append((l["id"], biz, q, atype, val, f"base_gate: {base_gate.reason}"))
        continue
        
    # 2. Subjective
    if any(p.search(fq) for p in subjective_res):
        dropped.append((l["id"], biz, q, atype, val, "subjective_query"))
        continue
        
    # 3. Table with all None entities
    if atype == "table" and isinstance(val, dict):
        rows = val.get("rows", [])
        if rows and all(r[0] is None or str(r[0]).strip().lower() in ("none", "null", "") for r in rows):
            dropped.append((l["id"], biz, q, atype, val, "table_entity_all_none"))
            continue
            
    # 4. Measure substitution
    # If shop is dev_012 (only gold_order, no revenue measures) and asks for revenue/commission
    if biz == "dev_012" and money_re.search(fq) and not count_re.search(fq):
        dropped.append((l["id"], biz, q, atype, val, "shop_lacks_revenue_dev012"))
        continue
        
    # If question asks for money/revenue but measure is count and value is small
    if money_re.search(fq) and not count_re.search(fq) and m in ("so_don", "so_luong", "so_khach_hang"):
        if atype == "number" and isinstance(val, (int, float)) and abs(val) < 10000:
            dropped.append((l["id"], biz, q, atype, val, "measure_substitution_small_count"))
            continue
        if atype == "string" and "hoa hong" in fq:
            dropped.append((l["id"], biz, q, atype, val, "measure_substitution_string_commission"))
            continue

print(f"Total answers dropped by enhanced gate: {len(dropped)}")
for d in dropped:
    print(f"[{d[5]}] {d[0]} ({d[1]}): Q: '{d[2]}' -> {d[3]}: {d[4]}")
