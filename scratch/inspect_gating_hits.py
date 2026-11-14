import json, pathlib, re

# Load public test merged logs
logs_path = pathlib.Path("data/derived/public_test_shards/merged/logs/question_logs.jsonl")
logs = [json.loads(line) for line in logs_path.read_text(encoding="utf-8").splitlines() if line.strip()]

from datamate.core.text import fold

subjective_res = [
    re.compile(r'\b(nhiet tinh|cham chi|than thien|vui ve|chu dao|de thuong|de chiu|dang yeu)\b', re.I),
    re.compile(r'\b(kho tinh nhat|khach.{0,10}kho tinh|ai.{0,10}kho tinh)\b', re.I),
    re.compile(r'\b(uy tin nhat|tiem nang nhat)\b', re.I),
    re.compile(r'\b(so thich|chieu cao|can nang|ngoai hinh|tinh cach)\b', re.I),
    re.compile(r'\b(yeu thich nhat|thich nhat)\b', re.I),
]

def is_subjective(text: str) -> bool:
    f = fold(text)
    return any(p.search(f) for p in subjective_res)
money_re = re.compile(r'\b(tien|doanh thu|dthu|doanh so|thu ve|thu nhap|tong thu|hoa hong|hue hong|gia|gia tri|chi phi|von)\b', re.I)
count_re = re.compile(r'\b(bao nhieu (don|luot|lan|phieu|khach|sp|san pham|mat hang|dh)|may (don|luot|lan|phieu|khach|sp|san pham|mat hang|dh)|dem (duoc )?(may|bao nhieu)|bn (don|luot|lan|phieu|khach|sp|san pham|mat hang|dh))\b', re.I)

subjective_hits = []
substitution_hits = []

for l in logs:
    ans = l.get("answer", {})
    if ans.get("type") in ("abstain", "unanswerable"):
        continue
    q = l.get("question", "")
    fq = fold(q)
    mq = l.get("metric_query") or {}
    m = mq.get("measure")
    val = ans.get("answer")
    
    # 1. Subjective
    if is_subjective(q):
        subjective_hits.append((l["id"], l.get("business_id"), q, ans))
        
    # 2. Measure substitution
    if money_re.search(fq) and not count_re.search(fq):
        if m in ("so_don", "so_luong", "so_khach_hang"):
            substitution_hits.append((l["id"], l.get("business_id"), q, m, val))


print(f"Subjective queries answered: {len(subjective_hits)}")
for h in subjective_hits:
    print("  Subjective:", h)

print(f"\nMeasure substitutions answered: {len(substitution_hits)}")
for h in substitution_hits:
    print("  Substitution:", h)
