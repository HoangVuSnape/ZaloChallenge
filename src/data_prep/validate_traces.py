"""
validate_traces.py
==================
Stage 1b: Chạy từng code trace, so kết quả với ground truth.
Chỉ giữ trace khi code cho ra đúng đáp án → dataset chất lượng cao.

Chạy: python src/data_prep/validate_traces.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.chdir(Path(__file__).parent.parent.parent)

from tqdm import tqdm
from src.data_prep.data_loader import SchemaCache
from src.inference.executor import PythonSandbox
from src.inference.formatter import compare_answers
from src.utils.config import cfg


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


def validate_traces(
    traces_path: str = cfg.SYNTHETIC_TRACES_PATH,
    output_path: str = None,
    data_root: str = cfg.TRAIN_DATA_ROOT,
):
    """
    Validate từng trace:
    1. Load data của shop
    2. Chạy code trong sandbox
    3. So với expected_answer
    4. Ghi lại validated=True/False
    """
    if output_path is None:
        # Lưu validated traces vào file mới
        p = Path(traces_path)
        output_path = str(p.parent / f"{p.stem}_validated{p.suffix}")

    traces = load_jsonl(traces_path)
    print(f"\n[Validate] {len(traces)} traces")
    print(f"[Validate] Output: {output_path}")

    schema_cache = SchemaCache(data_root)
    sandbox = PythonSandbox(timeout=30)

    stats = {"total": 0, "pass": 0, "fail_exec": 0, "fail_ans": 0}
    done_ids = set()

    # Load đã validate nếu resume
    if os.path.exists(output_path):
        for rec in load_jsonl(output_path):
            done_ids.add(rec["id"])
        print(f"[Resume] Da co {len(done_ids)} traces")

    with open(output_path, "a", encoding="utf-8") as f_out:
        for trace in tqdm(traces, desc="Validating"):
            if trace["id"] in done_ids:
                continue

            stats["total"] += 1
            bid = trace["business_id"]
            code = trace["code"]
            as_of = trace["as_of_date"]

            # Load data
            try:
                dfs, _ = schema_cache.get(bid)
            except Exception as e:
                trace["validated"] = False
                trace["error"] = f"Load error: {e}"
                f_out.write(json.dumps(trace, ensure_ascii=False) + "\n")
                stats["fail_exec"] += 1
                continue

            # Chạy code
            result, error = sandbox.execute(code, dfs, as_of)

            if result is None:
                trace["validated"] = False
                trace["error"] = error or "No output"
                f_out.write(json.dumps(trace, ensure_ascii=False) + "\n")
                stats["fail_exec"] += 1
                continue

            # So sánh kết quả
            expected = {
                "type": trace["expected_type"],
                "answer": trace["expected_answer"],
            }
            is_correct = compare_answers(result, expected)

            trace["validated"] = is_correct
            trace["actual_result"] = result
            if not is_correct:
                trace["error"] = f"Wrong: got {result}, expected {expected}"
                stats["fail_ans"] += 1
            else:
                stats["pass"] += 1

            f_out.write(json.dumps(trace, ensure_ascii=False) + "\n")
            f_out.flush()

    # Báo cáo
    print(f"\n{'='*50}")
    print(f"VALIDATION REPORT")
    print(f"{'='*50}")
    print(f"  Tong traces : {stats['total']}")
    print(f"  PASS        : {stats['pass']} ({stats['pass']/max(stats['total'],1)*100:.1f}%)")
    print(f"  Fail exec   : {stats['fail_exec']}")
    print(f"  Fail answer : {stats['fail_ans']}")
    print(f"  Output      : {output_path}")

    return output_path, stats


if __name__ == "__main__":
    validate_traces()
