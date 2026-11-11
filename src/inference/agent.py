"""
agent.py
========
Stage 3: Inference pipeline dùng fine-tuned model.

Luồng mỗi câu hỏi:
  1. Load schema (cached) của shop
  2. Build prompt (system + rulebook + schema + câu hỏi)
  3. Model sinh Python code
  4. Chạy code trong sandbox (retry tối đa 3 lần)
  5. Format output đúng submission spec

Chạy: xem scripts/run_stage3_inference.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.data_prep.data_loader import SchemaCache, compress_schema
from src.inference.executor import PythonSandbox
from src.inference.formatter import AnswerFormatter
from src.utils.calendar import LunarCalendar
from src.utils.config import cfg

ALPACA_PROMPT = """### Instruction:
{instruction}

### Input:
{input}

### Response:
"""

SYSTEM_INSTRUCTION_INFERENCE = """\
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
- "Hom nay" = as_of_date (bien da co san)
- Tuan bat dau Thu Hai
- "Thang nay" = ngay 1 den het as_of_date
- "N ngay gan nhat" = N ngay ke ca hom nay

### §9 Format output
Dong cuoi PHAI in ra:
  print(json.dumps({{"type": "...", "answer": ...}}, ensure_ascii=False))

Type:
- number  : so nguyen VND
- percent : so phan tram, 2 chu so thap phan
- date    : "YYYY-MM-DD" hoac "YYYY-MM"
- boolean : true / false
- string  : ten nguyen van tu du lieu
- list    : mang JSON co thu tu
- table   : {{"columns": [...], "rows": [[...]]}}
- unanswerable: {{"type": "unanswerable", "reason": "..."}}

## Schema du lieu
{schema}"""


class DataMateAgent:
    """
    Inference agent dùng fine-tuned Qwen2.5-7B.

    Usage:
        agent = DataMateAgent(
            model_path="models/datamate-7b-lora",
            data_root="public_test/data",
            rulebook_path="public_test/rulebook.md",
            calendar_path="public_test/calendar.csv",
        )
        result = agent.answer({"id": "q_xxx", "business_id": "dev_001",
                               "question": "...", "as_of_date": "2026-05-24"})
    """

    def __init__(self, model_path: str, data_root: str,
                 rulebook_path: str = None, calendar_path: str = None):

        self.schema_cache = SchemaCache(data_root)
        self.sandbox = PythonSandbox(timeout=cfg.INFERENCE_TIMEOUT)
        self.formatter = AnswerFormatter()

        # Load calendar nếu có
        self.calendar = None
        if calendar_path and os.path.exists(calendar_path):
            self.calendar = LunarCalendar(calendar_path)

        # Load model
        self.model, self.tokenizer = self._load_model(model_path)

    def _load_model(self, model_path: str):
        """Load fine-tuned model với Unsloth."""
        try:
            from unsloth import FastLanguageModel
            print(f"[Load] Model: {model_path}")
            model, tokenizer = FastLanguageModel.from_pretrained(
                model_name=model_path,
                max_seq_length=cfg.MAX_SEQ_LENGTH,
                dtype=None,
                load_in_4bit=True,
            )
            FastLanguageModel.for_inference(model)  # 2x faster
            return model, tokenizer
        except ImportError:
            raise ImportError("Cai Unsloth: pip install unsloth")
        except Exception as e:
            raise RuntimeError(f"Khong load duoc model {model_path}: {e}")

    def answer(self, question_obj: dict) -> dict:
        """
        Trả lời 1 câu hỏi.

        Args:
            question_obj: {"id": ..., "business_id": ...,
                          "question": ..., "as_of_date": ...}
        Returns:
            submission record: {"id": ..., "type": ..., "answer": ...}
        """
        qid   = question_obj["id"]
        bid   = question_obj["business_id"]
        q     = question_obj["question"]
        as_of = question_obj["as_of_date"]

        # 1. Load schema
        try:
            dfs, readme = self.schema_cache.get(bid)
            schema = compress_schema(dfs, readme, max_total_chars=5000)
        except Exception as e:
            return {"id": qid, "type": "abstain", "error": str(e)}

        # 2. Build prompt
        prompt = self._build_prompt(q, as_of, schema)

        # 3. Generate code
        code = self._generate(prompt)

        # 4. Execute với retry
        result = self._execute_with_retry(code, dfs, as_of, q, schema, qid)

        # 5. Format
        return self.formatter.format(result, qid)

    def _build_prompt(self, question: str, as_of_date: str, schema: str) -> str:
        instruction = SYSTEM_INSTRUCTION_INFERENCE.format(schema=schema)
        inp = f"Cau hoi: {question}\nas_of_date: {as_of_date}"
        return ALPACA_PROMPT.format(instruction=instruction, input=inp)

    def _generate(self, prompt: str) -> str:
        """Dùng fine-tuned model sinh code."""
        import torch
        inputs = self.tokenizer(prompt, return_tensors="pt").to("cuda")

        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=cfg.MAX_NEW_TOKENS,
                temperature=0.1,
                do_sample=False,  # Greedy decoding = ổn định hơn
                pad_token_id=self.tokenizer.eos_token_id,
            )

        # Lấy phần sinh ra (bỏ prompt)
        input_len = inputs["input_ids"].shape[1]
        generated = outputs[0][input_len:]
        return self.tokenizer.decode(generated, skip_special_tokens=True)

    def _execute_with_retry(self, code: str, dfs: dict, as_of: str,
                             question: str, schema: str,
                             qid: str, max_retries: int = None) -> dict | None:
        """Chạy code, retry tối đa max_retries lần nếu lỗi."""
        if max_retries is None:
            max_retries = cfg.MAX_RETRIES

        last_error = None
        for attempt in range(max_retries):
            result, error = self.sandbox.execute(code, dfs, as_of)

            if result is not None:
                return result

            last_error = error

            if attempt < max_retries - 1:
                # Sinh lại code với thông tin lỗi
                print(f"  [Retry {attempt+1}/{max_retries}] {qid}: {error[:60]}")
                code = self._regenerate_with_error(
                    question, schema, as_of, code, error
                )

        print(f"  [Abstain] {qid} sau {max_retries} lan thu: {last_error}")
        return None  # → abstain

    def _regenerate_with_error(self, question: str, schema: str,
                                as_of: str, failed_code: str, error: str) -> str:
        """Sinh lại code có kèm thông báo lỗi để model tự sửa."""
        instruction = SYSTEM_INSTRUCTION_INFERENCE.format(schema=schema)
        error_ctx = (
            f"Code truoc bi loi: {error[:200]}\n"
            f"Viet lai code dung hon.\n"
            f"Code cu:\n```python\n{failed_code[:500]}\n```"
        )
        inp = f"Cau hoi: {question}\nas_of_date: {as_of}\n\n{error_ctx}"
        prompt = ALPACA_PROMPT.format(instruction=instruction, input=inp)
        return self._generate(prompt)
