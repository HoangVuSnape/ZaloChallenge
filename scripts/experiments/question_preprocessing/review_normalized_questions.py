"""Review normalized questions using an LLM judge via a custom model endpoint (local or cloud).

Runs in parallel batches with automatic retry, failure logging, and resume support.
Outputs:
  - reviews.jsonl: all reviewed questions with verdict (PASS/FAIL) and critique
  - failed_reviews.jsonl: filtered records of only failed questions for easy inspection
  - summary.json: aggregate statistics and failure distribution
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any
import urllib.error
import urllib.request

DEFAULT_MODEL = "cx/gpt-6-luna"
DEFAULT_BASE_URL = os.environ.get("CUSTOM_ENDPOINT_URL", os.environ.get("OPENAI_BASE_URL", os.environ.get("OMNIROUTE_URL", "http://localhost:20128/v1")))
DEFAULT_BATCH_SIZE = 5
DEFAULT_CONCURRENCY = 5
DEFAULT_TIMEOUT = 120
DEFAULT_RETRIES = 5

ROOT = Path(__file__).resolve().parents[3]

REVIEW_SYSTEM_PROMPT = """Bạn là chuyên gia thẩm định chất lượng chuẩn hóa câu hỏi tiếng Việt trong bài toán hỏi đáp dữ liệu kinh doanh (bán lẻ, F&B, dược phẩm/nhà thuốc, tạp hóa, chuỗi cửa hàng).

Nhiệm vụ: Thẩm định xem câu đã chuẩn hóa (normalized_question) có đạt yêu cầu so với câu hỏi gốc (question) hay không.

Tiêu chí đánh giá:
1. PASS:
   - Giữ nguyên vẹn 100% ngữ nghĩa, mục đích hỏi, điều kiện lọc (ngày tháng, phạm vi, ngưỡng số liệu).
   - Bảo toàn chính xác tên thực thể, mã hàng, tên sản phẩm, tên khách hàng, tên nhân viên, con số và đơn vị tính.
   - Mở rộng đúng các từ viết tắt / teencode kinh doanh thông dụng (dthu/dt -> doanh thu, sp -> sản phẩm, kh -> khách hàng, ck -> chiết khấu hoặc chuyển khoản tùy ngữ cảnh, sl -> số lượng, nv -> nhân viên, hđ/hd -> hóa đơn, đh/dh -> đơn hàng, ncc -> nhà cung cấp, hnay -> hôm nay, hqua -> hôm qua, bn/bao nhiu -> bao nhiêu, tr -> triệu, k -> nghìn/đồng, v.v.).
   - Sửa lỗi chính tả rõ ràng, thêm dấu tiếng Việt chuẩn xác, câu văn tự nhiên, đúng ngữ pháp.

2. FAIL:
   - Làm thay đổi hoặc làm mất điều kiện lọc (ví dụ: "từ 50k trở lên" bị đổi thành "trên 50k" hoặc bị bỏ mất "từ 50k").
   - Làm sai lệch số liệu, ngày tháng, năm hoặc tỷ lệ %.
   - Sửa sai hoặc làm biến dạng tên riêng, tên sản phẩm, mã hàng.
   - Diễn giải sai từ viết tắt / teencode trong ngữ cảnh.
   - Bỏ sót lỗi chính tả / teencode rõ ràng mà không chuẩn hóa (ví dụ vẫn để nguyên "thuoocs", "dthu", "bik", "ko").
   - Thêm thắt điều kiện hoặc thông tin không có trong câu gốc (hallucination).

Định dạng trả về:
Trả về DUY NHẤT một JSON array, mỗi phần tử tương ứng với một câu hỏi trong danh sách đầu vào, gồm chính xác các trường:
- id: ID của câu hỏi (giữ nguyên từ input)
- verdict: "PASS" hoặc "FAIL"
- category: phân loại nếu FAIL (chọn một trong: "meaning_altered", "entity_corrupted", "number_corrupted", "wrong_abbreviation", "missed_typo", "hallucination", "grammar_issue"), hoặc "none" nếu PASS
- reason: giải thích ngắn gọn lý do (nếu FAIL thì chỉ rõ lỗi ở từ nào/chỗ nào; nếu PASS thì để trống "")
- suggested_fix: câu chuẩn hóa đề xuất sửa lại nếu FAIL, hoặc null nếu PASS

Lưu ý: Chỉ trả về JSON array, không thêm lời mở đầu hay kết luận."""


def clean_json_text(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:].strip()
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:].strip()
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3].strip()
    return cleaned


def find_latest_run_dir() -> Path:
    base = ROOT / "data/derived/reference_questions"
    if not base.exists():
        raise FileNotFoundError(f"Directory not found: {base}")
    runs = [p for p in base.iterdir() if p.is_dir() and not p.name.startswith(".")]
    if not runs:
        raise FileNotFoundError(f"No run directories found in {base}")
    runs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return runs[0]


def resolve_input_file(path_arg: str | None) -> tuple[Path, Path]:
    """Returns (input_file_path, base_run_dir)."""
    if not path_arg:
        run_dir = find_latest_run_dir()
        input_file = run_dir / "questions.jsonl"
        if not input_file.exists():
            input_file = run_dir / "records.jsonl"
        if not input_file.exists():
            raise FileNotFoundError(f"Neither questions.jsonl nor records.jsonl found in {run_dir}")
        return input_file, run_dir

    p = Path(path_arg)
    if p.is_dir():
        run_dir = p
        input_file = run_dir / "questions.jsonl"
        if not input_file.exists():
            input_file = run_dir / "records.jsonl"
        if not input_file.exists():
            raise FileNotFoundError(f"No questions.jsonl or records.jsonl in directory {p}")
        return input_file, run_dir

    if p.is_file():
        return p, p.parent

    raise FileNotFoundError(f"Cannot resolve input path: {path_arg}")


def load_questions(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    questions = []
    with path.open("r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            # Handle both questions.jsonl and records.jsonl schema
            q_id = item.get("id")
            biz_id = item.get("business_id", "")
            raw = item.get("question") or item.get("raw_text") or ""
            norm = item.get("normalized_question") or item.get("proposed_text") or ""
            as_of = item.get("as_of_date", "")
            questions.append({
                "id": q_id,
                "business_id": biz_id,
                "question": raw,
                "normalized_question": norm,
                "as_of_date": as_of,
            })
            if limit and len(questions) >= limit:
                break
    return questions


class ReviewManager:
    def __init__(
        self,
        output_dir: Path,
        questions: list[dict[str, Any]],
        model: str,
        base_url: str,
        api_key: str,
        concurrency: int,
        batch_size: int,
        timeout: int,
        max_retries: int,
    ) -> None:
        self.output_dir = output_dir
        self.questions = questions
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.concurrency = concurrency
        self.batch_size = batch_size
        self.timeout = timeout
        self.max_retries = max_retries

        self.reviews_file = self.output_dir / "reviews.jsonl"
        self.failed_file = self.output_dir / "failed_reviews.jsonl"
        self.summary_file = self.output_dir / "summary.json"
        self.lock_file = self.output_dir / ".lock"

        self.reviewed_ids: set[str] = set()
        self.lock = threading.Lock()
        self.total_count = len(questions)
        self.processed_count = 0
        self.passed_count = 0
        self.failed_count = 0
        self.category_counts: dict[str, int] = {}
        self.started_at = datetime.now(timezone.utc).isoformat()

    def init_storage(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if self.reviews_file.exists():
            with self.reviews_file.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                        q_id = rec.get("id")
                        if q_id:
                            self.reviewed_ids.add(q_id)
                            self.processed_count += 1
                            if rec.get("verdict") == "PASS":
                                self.passed_count += 1
                            else:
                                self.failed_count += 1
                                cat = rec.get("category", "unspecified")
                                self.category_counts[cat] = self.category_counts.get(cat, 0) + 1
                    except json.JSONDecodeError:
                        continue

    def call_llm(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        prompt_input = [
            {
                "id": it["id"],
                "business_id": it["business_id"],
                "question": it["question"],
                "normalized_question": it["normalized_question"],
                "as_of_date": it.get("as_of_date", "")
            }
            for it in items
        ]

        user_content = (
            "Dưới đây là danh sách các câu hỏi cần thẩm định (dưới dạng JSON):\n"
            + json.dumps(prompt_input, ensure_ascii=False, indent=2)
            + "\n\nHãy thẩm định từng câu và trả về một JSON array gồm các đối tượng kết quả theo đúng cấu trúc yêu cầu."
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": REVIEW_SYSTEM_PROMPT},
                {"role": "user", "content": user_content}
            ],
            "temperature": 0
        }

        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        url = f"{self.base_url}/chat/completions"

        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                req = urllib.request.Request(url, data=body, headers=headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    resp_bytes = resp.read()
                data = json.loads(resp_bytes)
                choices = data.get("choices")
                if not choices or not isinstance(choices, list):
                    raise ValueError(f"Invalid API choices response: {data}")
                raw_content = choices[0]["message"]["content"]
                parsed = json.loads(clean_json_text(raw_content))
                if not isinstance(parsed, list):
                    raise ValueError("Model output is not a JSON array")

                # Map by ID
                parsed_by_id = {item.get("id"): item for item in parsed if isinstance(item, dict)}
                results = []
                for it in items:
                    q_id = it["id"]
                    rev = parsed_by_id.get(q_id, {})
                    verdict = (rev.get("verdict") or "FAIL").upper()
                    if verdict not in ("PASS", "FAIL"):
                        verdict = "FAIL"
                    category = rev.get("category") or ("none" if verdict == "PASS" else "unspecified")
                    reason = rev.get("reason") or ""
                    suggested = rev.get("suggested_fix")
                    results.append({
                        "id": q_id,
                        "business_id": it["business_id"],
                        "question": it["question"],
                        "normalized_question": it["normalized_question"],
                        "as_of_date": it.get("as_of_date", ""),
                        "verdict": verdict,
                        "category": category,
                        "reason": reason,
                        "suggested_fix": suggested,
                        "model": self.model,
                        "reviewed_at": datetime.now(timezone.utc).isoformat()
                    })
                return results

            except Exception as exc:
                last_error = exc
                wait_time = min(2 ** attempt * 2, 30)
                batch_ids = [it["id"] for it in items]
                print(f"[WARN] Batch {batch_ids} (attempt {attempt}/{self.max_retries}): {exc}. Retrying in {wait_time}s...")
                time.sleep(wait_time)

        # Fallback if batch > 1: split into single questions to isolate problematic question
        if len(items) > 1:
            print(f"[INFO] Splitting batch of {len(items)} questions into single-item calls...")
            sub_results = []
            for item in items:
                sub_results.extend(self.call_llm([item]))
            return sub_results

        raise RuntimeError(f"Exhausted {self.max_retries} retries for item {items[0]['id']}: {last_error}")

    def commit_results(self, results: list[dict[str, Any]]) -> None:
        with self.lock:
            with self.reviews_file.open("a", encoding="utf-8") as f_rev:
                for r in results:
                    f_rev.write(json.dumps(r, ensure_ascii=False) + "\n")
                f_rev.flush()
                os.fsync(f_rev.fileno())

            fails = [r for r in results if r["verdict"] == "FAIL"]
            if fails:
                with self.failed_file.open("a", encoding="utf-8") as f_fail:
                    for r in fails:
                        f_fail.write(json.dumps(r, ensure_ascii=False) + "\n")
                    f_fail.flush()
                    os.fsync(f_fail.fileno())

            for r in results:
                self.reviewed_ids.add(r["id"])
                self.processed_count += 1
                if r["verdict"] == "PASS":
                    self.passed_count += 1
                else:
                    self.failed_count += 1
                    cat = r.get("category", "unspecified")
                    self.category_counts[cat] = self.category_counts.get(cat, 0) + 1

                    # Real-time failure alert in terminal
                    print("-" * 80)
                    print(f"[FAIL] ID: {r['id']} (Business: {r.get('business_id', 'N/A')})")
                    print(f"  Raw:        {r['question']}")
                    print(f"  Normalized: {r['normalized_question']}")
                    print(f"  Category:   {r['category']}")
                    print(f"  Reason:     {r['reason']}")
                    if r.get("suggested_fix"):
                        print(f"  Suggested:  {r['suggested_fix']}")
                    print("-" * 80)

            # Update summary
            pass_rate = (self.passed_count / self.processed_count * 100) if self.processed_count > 0 else 0
            elapsed_sec = time.time() - self.start_time
            avg_sec = (elapsed_sec / (self.processed_count - self.initial_processed)) if (self.processed_count > self.initial_processed) else 0
            throughput = ((self.processed_count - self.initial_processed) / elapsed_sec * 60) if elapsed_sec > 0 else 0
            summary = {
                "total_questions": self.total_count,
                "reviewed": self.processed_count,
                "passed": self.passed_count,
                "failed": self.failed_count,
                "pass_rate_percent": round(pass_rate, 2),
                "failures_by_category": self.category_counts,
                "model": self.model,
                "status": "complete" if self.processed_count == self.total_count else "in_progress",
                "elapsed_seconds": round(elapsed_sec, 2),
                "avg_seconds_per_question": round(avg_sec, 3),
                "throughput_per_minute": round(throughput, 1),
                "started_at": self.started_at,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
            temp_sum = self.summary_file.with_name(f"{self.summary_file.name}.tmp")
            temp_sum.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temp_sum.replace(self.summary_file)

            pct = (self.processed_count / self.total_count * 100) if self.total_count > 0 else 0
            print(f"[INFO] Progress: {self.processed_count}/{self.total_count} ({pct:.1f}%) | "
                  f"Pass: {self.passed_count} | Fail: {self.failed_count} (Pass rate: {pass_rate:.1f}%) | "
                  f"Speed: {avg_sec:.2f}s/q ({throughput:.1f} q/min)")

    def run(self) -> None:
        self.init_storage()
        self.start_time = time.time()
        self.initial_processed = self.processed_count

        # Filter pending
        pending = [q for q in self.questions if q["id"] not in self.reviewed_ids]
        if not pending:
            print(f"[INFO] All {self.total_count} questions already reviewed in {self.output_dir}.")
            print(f"[INFO] Passed: {self.passed_count} | Failed: {self.failed_count}")
            return

        if self.reviewed_ids:
            print(f"[RESUME] Resuming from existing review state in {self.output_dir}.")
            print(f"[RESUME] Already reviewed: {len(self.reviewed_ids)}/{self.total_count} questions.")
            print(f"[RESUME] Remaining: {len(pending)} questions.")
        else:
            print(f"[INFO] Starting new review run in {self.output_dir}.")
            print(f"[INFO] Total questions: {len(pending)} | Model: {self.model} | Concurrency: {self.concurrency} | Batch size: {self.batch_size}")

        # Slice into batches
        batches = [pending[i:i + self.batch_size] for i in range(0, len(pending), self.batch_size)]

        with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
            future_to_batch = {
                executor.submit(self.call_llm, batch): batch
                for batch in batches
            }

            for future in as_completed(future_to_batch):
                batch_items = future_to_batch[future]
                try:
                    results = future.result()
                    self.commit_results(results)
                except Exception as exc:
                    batch_ids = [it["id"] for it in batch_items]
                    print(f"[ERROR] Batch {batch_ids} permanently failed: {exc}")

        total_elapsed = time.time() - self.start_time
        num_new = self.processed_count - self.initial_processed
        avg_time = (total_elapsed / num_new) if num_new > 0 else 0
        q_per_min = (num_new / total_elapsed * 60) if total_elapsed > 0 else 0

        print("=" * 80)
        print(f"[INFO] Review completed for {self.processed_count}/{self.total_count} questions.")
        print(f"[INFO] Passed: {self.passed_count} | Failed: {self.failed_count} (Pass rate: {(self.passed_count / self.processed_count * 100):.1f}%)")
        print(f"[INFO] Time elapsed: {total_elapsed:.1f}s | Avg speed: {avg_time:.2f}s/question ({q_per_min:.1f} questions/minute)")
        print(f"[INFO] Detailed logs: {self.reviews_file}")
        print(f"[INFO] Failed items log: {self.failed_file}")
        print(f"[INFO] Summary statistics: {self.summary_file}")
        print("=" * 80)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", "-i", help="path to questions.jsonl, records.jsonl, or run directory (default: latest run in data/derived/reference_questions)")
    parser.add_argument("--output-dir", "-o", help="directory to store reviews and logs (default: <run_dir>/reviews_gpt6_luna)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"reviewer model ID via custom endpoint (default: {DEFAULT_MODEL})")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"OpenAI-compatible v1 endpoint base URL (default: {DEFAULT_BASE_URL})")
    parser.add_argument("--concurrency", "-c", type=int, default=DEFAULT_CONCURRENCY, help=f"number of concurrent worker threads (default: {DEFAULT_CONCURRENCY})")
    parser.add_argument("--batch-size", "-b", type=int, default=DEFAULT_BATCH_SIZE, help=f"number of questions per review prompt (default: {DEFAULT_BATCH_SIZE})")
    parser.add_argument("--limit", "-n", type=int, help="limit number of questions to review (useful for testing)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help=f"HTTP request timeout in seconds (default: {DEFAULT_TIMEOUT})")
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES, help=f"max retries per batch (default: {DEFAULT_RETRIES})")

    args = parser.parse_args()

    input_file, run_dir = resolve_input_file(args.input)
    print(f"[INFO] Input file: {input_file}")

    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = run_dir / "reviews_gpt6_luna"
    print(f"[INFO] Output directory: {output_dir}")

    api_key = os.environ.get("CUSTOM_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("OMNIROUTE_API_KEY", "")

    # Test lock
    output_dir.mkdir(parents=True, exist_ok=True)
    lock_file = output_dir / ".lock"
    lock_fd = os.open(lock_file, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f"[ERROR] Another review process is currently running on {output_dir}")
        sys.exit(1)

    try:
        questions = load_questions(input_file, limit=args.limit)
        manager = ReviewManager(
            output_dir=output_dir,
            questions=questions,
            model=args.model,
            base_url=args.base_url,
            api_key=api_key,
            concurrency=args.concurrency,
            batch_size=args.batch_size,
            timeout=args.timeout,
            max_retries=args.retries,
        )
        manager.run()
    finally:
        os.close(lock_fd)


if __name__ == "__main__":
    main()
