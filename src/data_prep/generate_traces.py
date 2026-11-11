"""
generate_traces.py
==================
Stage 1: Dùng Gemini API để sinh Python code traces
từ 3,000 cặp (câu hỏi, đáp án) trong train set.

Tính năng:
- Resume từ checkpoint nếu bị ngắt
- Rate limit: 15 req/phút (free tier)
- Retry tự động khi lỗi API
- Lưu raw traces (chưa validate)

Chạy: python src/data_prep/generate_traces.py
      python src/data_prep/generate_traces.py --start 1500  # batch 2
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

# Thêm root vào path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.chdir(Path(__file__).parent.parent.parent)

import google.generativeai as genai
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from tqdm import tqdm

from src.data_prep.data_loader import BusinessDataLoader, compress_schema, SchemaCache
from src.utils.config import cfg


# ------------------------------------------------------------------ #
#  Helpers                                                             #
# ------------------------------------------------------------------ #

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


def load_done_ids(checkpoint_path: str) -> set[str]:
    """Đọc các ID đã xử lý từ checkpoint file."""
    done = set()
    if os.path.exists(checkpoint_path):
        for rec in load_jsonl(checkpoint_path):
            done.add(rec["id"])
    return done


def extract_code(text: str) -> str:
    """Trích Python code từ response Gemini (bỏ markdown fences)."""
    # Tìm ```python ... ```
    pattern = r"```(?:python)?\s*\n(.*?)```"
    matches = re.findall(pattern, text, re.DOTALL)
    if matches:
        return matches[-1].strip()
    # Fallback: trả về toàn bộ text
    return text.strip()


# ------------------------------------------------------------------ #
#  Trace Generator                                                     #
# ------------------------------------------------------------------ #

class TraceGenerator:
    """
    Sinh Python code traces từ (câu hỏi, đáp án, schema).

    Args:
        api_key: Gemini API key
    """

    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            "gemini-1.5-flash",
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,      # Thấp = ổn định, ít hallucinate
                max_output_tokens=2048,
            )
        )
        self.prompt_template = open("prompts/gemini_trace_prompt.txt",
                                    encoding="utf-8").read()
        self._request_count = 0
        self._window_start = time.time()

    def _rate_limit(self):
        """Giới hạn 15 requests/phút (free tier)."""
        self._request_count += 1
        elapsed = time.time() - self._window_start

        # Reset window mỗi phút
        if elapsed >= 60:
            self._request_count = 1
            self._window_start = time.time()
            return

        # Nếu gần đạt giới hạn, chờ hết window
        if self._request_count >= cfg.GEMINI_RPM:
            wait = 60 - elapsed + 1
            print(f"\n  [Rate limit] Cho {wait:.0f}s...")
            time.sleep(wait)
            self._request_count = 1
            self._window_start = time.time()
        else:
            # Minimum sleep giữa các request
            time.sleep(cfg.GEMINI_SLEEP_S)

    @retry(
        wait=wait_exponential(multiplier=1, min=5, max=60),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def _call_api(self, prompt: str) -> str:
        self._rate_limit()
        response = self.model.generate_content(prompt)
        return response.text

    def generate_trace(self, question: str, schema: str,
                       answer: dict, as_of_date: str) -> str | None:
        """
        Sinh Python code cho 1 câu hỏi.
        Trả về code string hoặc None nếu lỗi.
        """
        expected_str = json.dumps(answer, ensure_ascii=False)
        prompt = self.prompt_template.format(
            schema=schema,
            question=question,
            as_of_date=as_of_date,
            expected_answer=expected_str,
        )
        try:
            raw = self._call_api(prompt)
            return extract_code(raw)
        except Exception as e:
            print(f"\n  [API Error] {e}")
            return None

    def run(self, questions: list[dict], answers: dict[str, dict],
            schema_cache: SchemaCache, output_path: str,
            start: int = 0, end: int = None):
        """
        Sinh traces cho toàn bộ hoặc một batch câu hỏi.

        Args:
            questions   : list of question dicts
            answers     : dict id → answer dict
            schema_cache: SchemaCache object
            output_path : file JSONL để lưu traces
            start       : index bắt đầu (để resume / batch)
            end         : index kết thúc (None = hết)
        """
        done_ids = load_done_ids(output_path)
        batch = questions[start:end]
        pending = [q for q in batch if q["id"] not in done_ids]

        print(f"\n[TraceGen] {len(pending)}/{len(batch)} cau chua xu ly")
        print(f"[TraceGen] Output: {output_path}")
        print(f"[TraceGen] Rate limit: {cfg.GEMINI_RPM} req/phut\n")

        with open(output_path, "a", encoding="utf-8") as f:
            for q in tqdm(pending, desc="Generating"):
                bid   = q["business_id"]
                qtext = q["question"]
                aod   = q["as_of_date"]
                ans   = answers.get(q["id"], {})

                # Lấy schema (cached)
                try:
                    dfs, readme = schema_cache.get(bid)
                    schema = compress_schema(dfs, readme,
                                            max_total_chars=6000)
                except Exception as e:
                    print(f"\n  [Skip {q['id']}] Schema error: {e}")
                    continue

                # Sinh code
                code = self.generate_trace(qtext, schema, ans, aod)
                if code is None:
                    continue

                record = {
                    "id"          : q["id"],
                    "business_id" : bid,
                    "question"    : qtext,
                    "as_of_date"  : aod,
                    "expected_type"  : ans.get("type", ""),
                    "expected_answer": ans.get("answer"),
                    "code"           : code,
                    "validated"      : False,   # sẽ cập nhật ở validate step
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()

        print(f"\n[TraceGen] Xong! File: {output_path}")


# ------------------------------------------------------------------ #
#  Main                                                                #
# ------------------------------------------------------------------ #

def main():
    parser = argparse.ArgumentParser(description="Sinh synthetic code traces")
    parser.add_argument("--start", type=int, default=0,
                        help="Index bat dau (mac dinh 0)")
    parser.add_argument("--end", type=int, default=None,
                        help="Index ket thuc (mac dinh het)")
    parser.add_argument("--sample", type=int, default=None,
                        help="Chi chay N cau dau (de test)")
    parser.add_argument("--output", default=cfg.SYNTHETIC_TRACES_PATH,
                        help="File output JSONL")
    parser.add_argument("--data-root", default=cfg.TRAIN_DATA_ROOT)
    args = parser.parse_args()

    # Kiểm tra API key
    api_key = cfg.GEMINI_API_KEY
    if not api_key or api_key == "your_gemini_api_key_here":
        print("[ERROR] Chua co GEMINI_API_KEY trong .env")
        print("  1. Copy .env.example thanh .env")
        print("  2. Dien API key tu https://aistudio.google.com")
        sys.exit(1)

    # Load data
    print("[Load] questions + answers...")
    questions = load_jsonl(cfg.TRAIN_QUESTIONS)
    answers_list = load_jsonl(cfg.TRAIN_ANSWERS)
    answers = {r["id"]: r for r in answers_list}

    if args.sample:
        questions = questions[:args.sample]
        print(f"[Sample mode] Chi chay {args.sample} cau")

    # Schema cache
    schema_cache = SchemaCache(args.data_root)

    # Tạo output dir nếu chưa có
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)

    # Sinh traces
    gen = TraceGenerator(api_key)
    gen.run(
        questions=questions,
        answers=answers,
        schema_cache=schema_cache,
        output_path=args.output,
        start=args.start,
        end=args.end,
    )


if __name__ == "__main__":
    main()
