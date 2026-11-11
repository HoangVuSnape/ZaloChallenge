"""
build_dataset.py
================
Stage 1c: Tạo HuggingFace-compatible training dataset
từ validated traces.

Format output: Alpaca instruction-following
{
    "instruction": "...[system + rulebook + schema]...",
    "input": "Cau hoi: ...\nas_of_date: ...",
    "output": "```python\n...code...\n```"
}

Chạy: python src/data_prep/build_dataset.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.chdir(Path(__file__).parent.parent.parent)

from src.data_prep.data_loader import SchemaCache, compress_schema
from src.utils.config import cfg


ALPACA_TEMPLATE = """\
### Instruction:
{instruction}

### Input:
{input}

### Response:
{output}"""

SYSTEM_INSTRUCTION = """\
Ban la AI phan tich du lieu kinh doanh Viet Nam.
Nhiem vu: Viet Python code (pandas) de tra loi cau hoi tieng Viet ve du lieu ban hang.

## Luat tinh toan (bat buoc tuan thu)

### §1 Don hang & Doanh thu
- Chi tinh don KHONG huy va KHONG tra hang vao doanh thu
- Don tra hang (ke ca tra 1 phan) → bo ca don
- Doanh thu 1 don = tong thanh tien tung dong (da tru giam gia dong)
- KHONG tru voucher ca don, KHONG cong VAT, KHONG gom phi ship
- Don thuoc ky theo ngay dat

### §2 Thoi gian
- "Hom nay" = as_of_date
- Tuan bat dau Thu Hai
- "Thang nay" = ngay 1 den het as_of_date
- "N ngay gan nhat" = N ngay ke ca hom nay
- "Thang M khong ghi nam" = nam nay neu chua qua, nguoc lai nam truoc

### §3 Xep hang
- Ban chay = theo so luong quy ve don vi co ban
- Hoa nhau → xep theo ma tang dan

### §4 Cong no
- No 1 don = tong don - da tra (den as_of_date)
- COD / san TMDT khong phai no

### §9 Format output
- number  : so nguyen VND
- percent : so phan tram, 2 chu so thap phan (12.4 khong phai 0.124)
- date    : "YYYY-MM-DD" hoac "YYYY-MM"
- boolean : true / false
- string  : ten nguyen van tu du lieu
- list    : mang JSON co thu tu, giam dan
- table   : {{"columns": [...], "rows": [[...]]}}
- unanswerable: {{"type": "unanswerable", "reason": "..."}}

Dong cuoi code PHAI in ra: print(json.dumps({{"type": "...", "answer": ...}}, ensure_ascii=False))

## Schema du lieu cua shop
{schema}"""


def load_jsonl(path: str) -> list[dict]:
    records = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return records


def build_dataset(
    validated_traces_path: str,
    output_path: str = cfg.TRAIN_DATASET_PATH,
    data_root: str = cfg.TRAIN_DATA_ROOT,
    min_code_lines: int = 3,
):
    """
    Tạo training dataset từ validated traces.

    Args:
        validated_traces_path : file traces đã validate
        output_path           : output JSONL
        data_root             : thư mục data train
        min_code_lines        : bỏ trace có code quá ngắn (< N dòng)
    """
    traces = load_jsonl(validated_traces_path)
    valid = [t for t in traces if t.get("validated") is True]
    print(f"\n[BuildDataset] {len(valid)}/{len(traces)} traces validated")

    schema_cache = SchemaCache(data_root)
    records = []
    skipped = 0

    for trace in valid:
        code = trace.get("code", "").strip()
        if len(code.splitlines()) < min_code_lines:
            skipped += 1
            continue

        bid = trace["business_id"]
        try:
            dfs, readme = schema_cache.get(bid)
            schema = compress_schema(dfs, readme, max_total_chars=4000)
        except Exception:
            schema = f"Shop: {bid}"

        instruction = SYSTEM_INSTRUCTION.format(schema=schema)
        inp = f"Cau hoi: {trace['question']}\nas_of_date: {trace['as_of_date']}"
        output = f"```python\n{code}\n```"

        # Format Alpaca
        records.append({
            "instruction": instruction,
            "input": inp,
            "output": output,
            # Metadata
            "id": trace["id"],
            "business_id": bid,
            "answer_type": trace.get("expected_type", ""),
        })

    # Lưu dataset
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"[BuildDataset] {len(records)} mau (bo {skipped} qua ngan)")
    print(f"[BuildDataset] Output: {output_path}")

    # Thống kê theo type
    from collections import Counter
    type_counts = Counter(r["answer_type"] for r in records)
    print("\n  Phan bo theo type:")
    for t, c in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"    {t:15s}: {c}")

    return output_path, len(records)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--traces",
                        default=cfg.SYNTHETIC_TRACES_PATH.replace(".jsonl", "_validated.jsonl"))
    parser.add_argument("--output", default=cfg.TRAIN_DATASET_PATH)
    args = parser.parse_args()
    build_dataset(args.traces, args.output)
