import json
import sys
import re
from pathlib import Path
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

q_file = Path(r"E:\Competitions\ZaloChallenge\data\train\train\questions.jsonl")
questions = [json.loads(line) for line in q_file.open("r", encoding="utf-8")]

print(f"Total questions: {len(questions)}")

# Categorize questions by intent / pattern
intent_patterns = {
    "doanh_thu_thoi_gian": re.compile(r"(doanh thu|bán được bao nhiêu tiền|tiền bán|thu về).*?(tháng|tuần|ngày|quý|hôm|năm)", re.IGNORECASE),
    "sp_ban_chay_top": re.compile(r"(bán chạy nhất|nhiều nhất|chạy nhất|hot nhất|bán được nhiều|top).*?(món|hàng|sản phẩm|sp)", re.IGNORECASE),
    "so_don_hang": re.compile(r"(bao nhiêu đơn|số đơn|mấy đơn)", re.IGNORECASE),
    "so_luong_sp": re.compile(r"(bao nhiêu (ly|chai|gói|hộp|lon|cái|kg|bao)|bán được bao nhiêu)", re.IGNORECASE),
    "cong_no": re.compile(r"(nợ|công nợ|chưa trả)", re.IGNORECASE),
    "ton_kho": re.compile(r"(tồn|còn bao nhiêu|hết hàng|kho)", re.IGNORECASE),
    "gia_von_lai": re.compile(r"(lãi|lời|giá vốn|lợi nhuận)", re.IGNORECASE),
    "khach_hang": re.compile(r"(khách nào|ai mua|khách hàng)", re.IGNORECASE),
    "nhap_hang": re.compile(r"(nhập hàng|nhà cung cấp|tiền nhập)", re.IGNORECASE),
    "hinh_thuc_thanh_toan": re.compile(r"(tiền mặt|chuyển khoản|cod)", re.IGNORECASE)
}

pattern_hits = Counter()
for q in questions:
    text = q["question"]
    matched = False
    for intent, pat in intent_patterns.items():
        if pat.search(text):
            pattern_hits[intent] += 1
            matched = True
    if not matched:
        pattern_hits["other"] += 1

print("\nIntent Distribution across 3000 questions:")
for k, v in pattern_hits.most_common():
    print(f"  {k:<25}: {v:>5} ({v/len(questions)*100:.1f}%)")

print("\nSample questions matching intents:")
for intent in list(intent_patterns.keys())[:5]:
    matched_q = [q["question"] for q in questions if intent_patterns[intent].search(q["question"])][:2]
    print(f"\n[{intent}]:")
    for mq in matched_q:
        print(f"  - {mq}")
