"""Review normalized questions using an LLM judge via a custom model endpoint (local or cloud).

Runs in parallel with automatic retry, failure logging, heuristic pre-checks, and resume support.
Each question is audited independently (Single-request architecture).
Outputs (all unified into Pretty JSON):
  - reviews.json: all reviewed questions with verdict (PASS/FAIL) and critique
  - failed_reviews.json: filtered records of only failed questions for easy inspection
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
import re
import sys
import threading
import time
from typing import Any
import unicodedata
import urllib.error
import urllib.request
import yaml

try:
    from .models_config import (
        MODELS_YAML_FILE,
        get_global_defaults,
        list_available_models,
        load_models_config,
        resolve_model_id,
    )
except (ImportError, ValueError):
    from models_config import (  # type: ignore
        MODELS_YAML_FILE,
        get_global_defaults,
        list_available_models,
        load_models_config,
        resolve_model_id,
    )

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL = "gpt-6-luna"
DEFAULT_BASE_URL = os.environ.get("CUSTOM_ENDPOINT_URL", os.environ.get("OPENAI_BASE_URL", os.environ.get("OMNIROUTE_URL", "http://localhost:20128/v1")))
DEFAULT_CONCURRENCY = 5
DEFAULT_TIMEOUT = 120
DEFAULT_RETRIES = 5


RELATIVE_TIME_TERMS = [
    "hôm nay", "hnay", "hôm qua", "hqua", "hôm kia", "ngày mai",
    "tháng này", "tháng trước", "tháng sau",
    "tuần này", "tuần trước", "tuần sau",
    "năm nay", "năm trước", "năm ngoái", "năm sau",
    "quý này", "quý trước", "quý sau",
    "hiện tại", "bây giờ", "hết hôm nay",
]

DATE_PATTERN = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})\b")


def normalize_text_for_check(text: str) -> str:
    return unicodedata.normalize("NFC", text.lower().strip())


def heuristic_pre_check(raw_text: str, norm_text: str | None) -> dict[str, Any] | None:
    """Deterministic fast checks executed before LLM call.

    Catches fatal defects without spending tokens:
      - Null or empty normalized text
      - Relative time expressions converted to historical/cutoff dates
      - Relative time expressions completely wiped out
      - Extreme length anomalies
    """
    if norm_text is None or not norm_text.strip():
        if raw_text and raw_text.strip():
            return {
                "verdict": "FAIL",
                "category": "empty_normalized",
                "reason": "Câu chuẩn hóa bị rỗng hoặc null trong khi câu gốc có nội dung",
                "suggested_fix": raw_text.strip(),
            }
        return None

    raw_norm = normalize_text_for_check(raw_text)
    norm_norm = normalize_text_for_check(norm_text)

    # 1. Leakage of absolute date replacing relative time expression
    has_rel_in_raw = any(term in raw_norm for term in RELATIVE_TIME_TERMS)
    if has_rel_in_raw:
        raw_dates = set(DATE_PATTERN.findall(raw_text))
        norm_dates = set(DATE_PATTERN.findall(norm_text))
        new_dates = norm_dates - raw_dates
        if new_dates:
            return {
                "verdict": "FAIL",
                "category": "relative_time_corrupted",
                "reason": f"Biểu thức thời gian tương đối bị thay thế bằng ngày tuyệt đối: {', '.join(sorted(new_dates))}",
                "suggested_fix": None,
            }

    # 2. Check if all relative time terms were completely wiped out
    rel_in_raw = [term for term in RELATIVE_TIME_TERMS if term in raw_norm]
    if rel_in_raw:
        has_rel_in_norm = any(term in norm_norm for term in RELATIVE_TIME_TERMS)
        if not has_rel_in_norm:
            return {
                "verdict": "FAIL",
                "category": "meaning_altered",
                "reason": f"Biểu thức thời gian tương đối ({', '.join(rel_in_raw)}) bị loại bỏ hoàn toàn trong câu chuẩn hóa",
                "suggested_fix": None,
            }

    # 3. Extreme length anomaly
    if len(norm_norm) < 0.25 * len(raw_norm) and len(raw_norm) > 15:
        return {
            "verdict": "FAIL",
            "category": "meaning_altered",
            "reason": "Độ dài câu chuẩn hóa ngắn bất thường so với câu gốc (mất thông tin)",
            "suggested_fix": None,
        }
    if len(norm_norm) > 3.0 * len(raw_norm) and len(norm_norm) > 100:
        return {
            "verdict": "FAIL",
            "category": "hallucination",
            "reason": "Độ dài câu chuẩn hóa dài gấp hơn 3 lần câu gốc (nguy cơ hallucination)",
            "suggested_fix": None,
        }

    return None


REVIEW_SYSTEM_PROMPT_FILE = Path(__file__).with_name("review_system_prompt.txt")
REVIEW_SYSTEM_PROMPT: str = REVIEW_SYSTEM_PROMPT_FILE.read_text(encoding="utf-8").strip()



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
        for cand in ("questions.jsonl", "records.jsonl", "questions.json"):
            if (run_dir / cand).exists():
                return run_dir / cand, run_dir
        raise FileNotFoundError(f"No questions.jsonl or records.jsonl found in {run_dir}")

    p = Path(path_arg)
    if p.is_dir():
        run_dir = p
        for cand in ("questions.jsonl", "records.jsonl", "questions.json"):
            if (run_dir / cand).exists():
                return run_dir / cand, run_dir
        raise FileNotFoundError(f"No questions.jsonl or records.jsonl in directory {p}")

    if p.is_file():
        return p, p.parent

    raise FileNotFoundError(f"Cannot resolve input path: {path_arg}")


def load_questions(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        return []
    if content.startswith("["):
        raw_items = json.loads(content)
    else:
        raw_items = [json.loads(line) for line in content.splitlines() if line.strip()]

    questions = []
    for item in raw_items:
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


def parse_single_review_response(raw: bytes) -> dict[str, Any]:
    response = json.loads(raw)
    if "error" in response:
        error_val = response["error"]
        msg = error_val.get("message", "generation error") if isinstance(error_val, dict) else str(error_val)
        raise ValueError(f"Endpoint provider error: {msg}")
    choices = response.get("choices")
    if not choices or not isinstance(choices, list):
        raise ValueError(f"Invalid API choices response: {response}")
    raw_content = choices[0]["message"]["content"]
    cleaned = clean_json_text(raw_content)
    parsed = json.loads(cleaned)

    if isinstance(parsed, list):
        if len(parsed) == 1 and isinstance(parsed[0], dict):
            parsed = parsed[0]
        else:
            raise ValueError(f"Expected single review object, got array of length {len(parsed)}")

    if not isinstance(parsed, dict):
        raise ValueError(f"Model output is not a JSON object: {type(parsed)}")

    verdict = str(parsed.get("verdict") or "FAIL").upper().strip()
    if verdict not in ("PASS", "FAIL"):
        verdict = "FAIL"

    category = parsed.get("category") or ("none" if verdict == "PASS" else "unspecified")
    reason = str(parsed.get("reason") or "").strip()
    suggested = parsed.get("suggested_fix")

    return {
        "verdict": verdict,
        "category": category,
        "reason": reason,
        "suggested_fix": suggested,
    }


class ReviewManager:
    def __init__(
        self,
        output_dir: Path,
        questions: list[dict[str, Any]],
        model: str,
        base_url: str,
        api_key: str,
        concurrency: int = 5,
        timeout: int = 120,
        max_retries: int = 5,
    ) -> None:
        self.output_dir = output_dir
        self.questions = questions
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.concurrency = max(1, concurrency)
        self.timeout = timeout
        self.max_retries = max_retries

        self.reviews_file = self.output_dir / "reviews.json"
        self.failed_file = self.output_dir / "failed_reviews.json"
        self.summary_file = self.output_dir / "summary.json"
        self.lock_file = self.output_dir / ".lock"

        self.reviewed_ids: set[str] = set()
        self.all_reviews: list[dict[str, Any]] = []
        self.all_fails: list[dict[str, Any]] = []
        self.lock = threading.Lock()
        self.total_count = len(questions)
        self.processed_count = 0
        self.passed_count = 0
        self.failed_count = 0
        self.category_counts: dict[str, int] = {}
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.initial_processed = 0
        self.start_time = time.time()

    def init_storage(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if self.reviews_file.exists():
            try:
                self.all_reviews = json.loads(self.reviews_file.read_text(encoding="utf-8"))
            except Exception:
                self.all_reviews = []
        if self.failed_file.exists():
            try:
                self.all_fails = json.loads(self.failed_file.read_text(encoding="utf-8"))
            except Exception:
                self.all_fails = []

        for rec in self.all_reviews:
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

    def write_reviews(self) -> None:
        tmp_json = self.reviews_file.with_name(f"{self.reviews_file.name}.tmp")
        tmp_json.write_text(json.dumps(self.all_reviews, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp_json.replace(self.reviews_file)

    def write_fails(self) -> None:
        tmp_json = self.failed_file.with_name(f"{self.failed_file.name}.tmp")
        tmp_json.write_text(json.dumps(self.all_fails, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp_json.replace(self.failed_file)

    def call_llm_single(self, item: dict[str, Any]) -> dict[str, Any]:
        """Audit a single question: first run heuristic fast checks, then call LLM if needed."""
        # 1. Fast deterministic heuristic pre-check
        heuristic_res = heuristic_pre_check(item["question"], item.get("normalized_question"))
        if heuristic_res is not None:
            return {
                "id": item["id"],
                "business_id": item["business_id"],
                "question": item["question"],
                "normalized_question": item["normalized_question"],
                "as_of_date": item.get("as_of_date", ""),
                "verdict": heuristic_res["verdict"],
                "category": heuristic_res["category"],
                "reason": f"[HEURISTIC] {heuristic_res['reason']}",
                "suggested_fix": heuristic_res.get("suggested_fix"),
                "model": "heuristic_rule",
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
            }

        # 2. Independent LLM Audit
        user_content = (
            f"Mã doanh nghiệp: {item.get('business_id', '')}\n"
            f"Câu hỏi gốc (Original): {item['question']}\n"
            f"Câu đã chuẩn hóa (Normalized): {item['normalized_question']}\n\n"
            "Hãy thẩm định cặp câu trên và trả về DUY NHẤT một JSON object theo đúng cấu trúc yêu cầu."
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": REVIEW_SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0,
        }

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        url = f"{self.base_url}/chat/completions"
        last_error = None

        for attempt in range(1, self.max_retries + 1):
            try:
                req = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    resp_bytes = resp.read()

                rev = parse_single_review_response(resp_bytes)
                return {
                    "id": item["id"],
                    "business_id": item["business_id"],
                    "question": item["question"],
                    "normalized_question": item["normalized_question"],
                    "as_of_date": item.get("as_of_date", ""),
                    "verdict": rev["verdict"],
                    "category": rev["category"],
                    "reason": rev["reason"],
                    "suggested_fix": rev.get("suggested_fix"),
                    "model": self.model,
                    "reviewed_at": datetime.now(timezone.utc).isoformat(),
                }

            except Exception as exc:
                last_error = exc
                wait_time = min(2 ** attempt * 2, 30)
                print(
                    f"[WARN] Question {item['id']} model {self.model} (attempt {attempt}/{self.max_retries}): {exc}. "
                    f"Retrying in {wait_time}s...",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(wait_time)

        raise RuntimeError(f"Exhausted {self.max_retries} retries for question {item['id']}: {last_error}")

    def commit_review(self, record: dict[str, Any]) -> None:
        with self.lock:
            self.all_reviews.append(record)
            self.write_reviews()

            if record["verdict"] == "FAIL":
                self.all_fails.append(record)
                self.write_fails()

            self.reviewed_ids.add(record["id"])
            self.processed_count += 1
            if record["verdict"] == "PASS":
                self.passed_count += 1
            else:
                self.failed_count += 1
                cat = record.get("category", "unspecified")
                self.category_counts[cat] = self.category_counts.get(cat, 0) + 1

                # Real-time failure alert in terminal
                print("-" * 80, flush=True)
                print(f"[FAIL] ID: {record['id']} (Business: {record.get('business_id', 'N/A')})", flush=True)
                print(f"  Raw:        {record['question']}", flush=True)
                print(f"  Normalized: {record['normalized_question']}", flush=True)
                print(f"  Category:   {record['category']}", flush=True)
                print(f"  Reason:     {record['reason']}", flush=True)
                if record.get("suggested_fix"):
                    print(f"  Suggested:  {record['suggested_fix']}", flush=True)
                print("-" * 80, flush=True)

            # Update summary
            pass_rate = (self.passed_count / self.processed_count * 100) if self.processed_count > 0 else 0
            elapsed_sec = time.time() - self.start_time
            new_done = self.processed_count - self.initial_processed
            avg_sec = (elapsed_sec / new_done) if new_done > 0 else 0
            throughput = (new_done / elapsed_sec * 60) if elapsed_sec > 0 else 0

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
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            temp_sum = self.summary_file.with_name(f"{self.summary_file.name}.tmp")
            temp_sum.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temp_sum.replace(self.summary_file)

            pct = (self.processed_count / self.total_count * 100) if self.total_count > 0 else 0
            print(
                f"[INFO] Progress: {self.processed_count}/{self.total_count} ({pct:.1f}%) | "
                f"Pass: {self.passed_count} | Fail: {self.failed_count} (Pass rate: {pass_rate:.1f}%) | "
                f"Speed: {avg_sec:.2f}s/q ({throughput:.1f} q/min)",
                flush=True,
            )

    def run(self) -> None:
        self.init_storage()
        self.start_time = time.time()
        self.initial_processed = self.processed_count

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
            print(
                f"[INFO] Total questions: {len(pending)} | Model: {self.model} | "
                f"Concurrency: {self.concurrency}"
            )

        with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
            future_to_item = {
                executor.submit(self.call_llm_single, item): item
                for item in pending
            }

            for future in as_completed(future_to_item):
                item = future_to_item[future]
                try:
                    record = future.result()
                    self.commit_review(record)
                except Exception as exc:
                    print(f"[ERROR] Question {item['id']} permanently failed review: {exc}", file=sys.stderr, flush=True)

        total_elapsed = time.time() - self.start_time
        num_new = self.processed_count - self.initial_processed
        avg_time = (total_elapsed / num_new) if num_new > 0 else 0
        q_per_min = (num_new / total_elapsed * 60) if total_elapsed > 0 else 0

        print("=" * 80)
        print(f"[INFO] Review completed for {self.processed_count}/{self.total_count} questions.")
        print(f"[INFO] Passed: {self.passed_count} | Failed: {self.failed_count} (Pass rate: {(self.passed_count / self.processed_count * 100):.1f}%)")
        print(f"[INFO] Time elapsed: {total_elapsed:.1f}s | Avg speed: {avg_time:.2f}s/question ({q_per_min:.1f} questions/minute)")
        print(f"[INFO] Output reviews (Pretty JSON): {self.reviews_file}")
        print(f"[INFO] Output failed reviews (Pretty JSON): {self.failed_file}")
        print(f"[INFO] Summary statistics: {self.summary_file}")
        print("=" * 80)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", "-i", help="path to questions.jsonl, records.jsonl, or run directory (default: latest run in data/derived/reference_questions)")
    parser.add_argument("--output-dir", "-o", help="directory to store reviews and logs (default: <run_dir>/reviews_<model>)")
    parser.add_argument("--model", "-m", default=None, help=f"reviewer model alias (from models.yml) or full model ID (default: {DEFAULT_MODEL})")
    parser.add_argument("--list-models", action="store_true", help="list configured models from models.yml and exit")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"OpenAI-compatible v1 endpoint base URL (default: {DEFAULT_BASE_URL})")
    parser.add_argument("--concurrency", "-c", type=int, default=None, help="number of parallel audit requests (default from models.yml or 5)")
    parser.add_argument("--limit", "-n", type=int, help="limit number of questions to review (useful for testing)")
    parser.add_argument("--timeout", type=int, default=None, help="HTTP request timeout in seconds (default from models.yml or 120)")
    parser.add_argument("--retries", type=int, default=None, help="max retries per question (default from models.yml or 5)")

    args = parser.parse_args()

    if args.list_models:
        list_available_models()
        return

    global_defaults = get_global_defaults()
    resolved_model = resolve_model_id(args.model, "reviewer")
    concurrency = args.concurrency if args.concurrency is not None else global_defaults.get("concurrency", DEFAULT_CONCURRENCY)
    timeout = args.timeout if args.timeout is not None else global_defaults.get("timeout", DEFAULT_TIMEOUT)
    retries = args.retries if args.retries is not None else global_defaults.get("retries", DEFAULT_RETRIES)

    input_file, run_dir = resolve_input_file(args.input)
    print(f"[INFO] Input file: {input_file}")
    print(f"[INFO] Reviewer model: {resolved_model} (concurrency={concurrency})")

    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = run_dir / f"reviews_{resolved_model.replace('/', '_')}"
    print(f"[INFO] Output directory: {output_dir}")

    api_key = os.environ.get("CUSTOM_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("OMNIROUTE_API_KEY", "")

    # Test lock
    output_dir.mkdir(parents=True, exist_ok=False if not output_dir.exists() else True)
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
            model=resolved_model,
            base_url=args.base_url,
            api_key=api_key,
            concurrency=concurrency,
            timeout=timeout,
            max_retries=retries,
        )
        manager.run()
    finally:
        os.close(lock_fd)



if __name__ == "__main__":
    main()
