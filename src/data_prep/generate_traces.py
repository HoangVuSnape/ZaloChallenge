# -*- coding: utf-8 -*-
"""
generate_traces.py
==================
Stage 1: Dùng Teacher LLM API (Gemini REST hoặc OpenRouter/OpenAI-compatible)
để sinh synthetic reasoning (<think>...) + Python/DuckDB code traces từ tập train.

Chạy:
    python src/data_prep/generate_traces.py --sample 10
    python src/data_prep/generate_traces.py --start 0 --end 1500
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from tqdm import tqdm

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env", override=True)

from src.context.rulebook_parser import RulebookParser
from src.context.shop_card import ShopCardBuilder
from src.data_prep.entity_linker import EntityLinker
from src.data_prep.lakehouse import LakehouseStore
from src.inference.llm_engine import extract_thinking_and_code
from src.utils.config import cfg
from src.utils.vn_normalize import safe_preprocess_question


_PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "your_openrouter_api_key_here", "your_openai_api_key_here"}


def _clean_key(val: Optional[str]) -> str:
    s = (val or "").strip()
    return "" if s in _PLACEHOLDER_KEYS else s


def resolve_teacher_config() -> Tuple[str, str, str, str]:
    """Resolve (provider, api_key, model_name, base_url) from environment variables."""
    provider = os.getenv("TEACHER_PROVIDER", getattr(cfg, "TEACHER_PROVIDER", "auto")).strip().lower()
    gem_key = _clean_key(os.getenv("GEMINI_API_KEY", ""))
    or_key = _clean_key(os.getenv("OPENROUTER_API_KEY", ""))
    oa_key = _clean_key(os.getenv("OPENAI_API_KEY", ""))
    oa_url = os.getenv("OPENAI_BASE_URL", getattr(cfg, "OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
    model_override = os.getenv("TEACHER_MODEL", getattr(cfg, "TEACHER_MODEL", "")).strip()

    if provider == "auto":
        if gem_key:
            provider = "gemini"
        elif or_key:
            provider = "openrouter"
        elif oa_key:
            provider = "openai"
        else:
            raise RuntimeError(
                "Chưa cấu hình API key trong .env (cần GEMINI_API_KEY, OPENROUTER_API_KEY, hoặc OPENAI_API_KEY)."
            )

    if provider == "gemini":
        if not gem_key:
            raise RuntimeError("TEACHER_PROVIDER=gemini nhưng GEMINI_API_KEY chưa được cấu hình.")
        return "gemini", gem_key, model_override or "gemini-2.5-flash", "https://generativelanguage.googleapis.com/v1beta"
    if provider == "openrouter":
        if not or_key:
            raise RuntimeError("TEACHER_PROVIDER=openrouter nhưng OPENROUTER_API_KEY chưa được cấu hình.")
        return "openrouter", or_key, model_override or "qwen/qwen3-235b-a22b", "https://openrouter.ai/api/v1"
    if provider == "openai":
        if not oa_key:
            raise RuntimeError("TEACHER_PROVIDER=openai nhưng OPENAI_API_KEY chưa được cấu hình.")
        return "openai", oa_key, model_override or "gpt-4.1-mini", oa_url
    raise ValueError(f"Unsupported TEACHER_PROVIDER: {provider!r}")


def load_jsonl(path: str) -> List[dict]:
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


def load_done_ids(checkpoint_path: str) -> set:
    done = set()
    if os.path.exists(checkpoint_path):
        for rec in load_jsonl(checkpoint_path):
            done.add(rec["id"])
    return done


class TraceGenerator:
    """Teacher trace generator writing reasoning (<think>) + verified Python/DuckDB scripts."""

    def __init__(self, provider: Optional[str] = None, api_key: Optional[str] = None, model: Optional[str] = None, base_url: Optional[str] = None):
        if api_key is None or provider is None:
            provider, api_key, default_model, default_url = resolve_teacher_config()
            model = model or default_model
            base_url = base_url or default_url
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "").rstrip("/")
        self.prompt_template = Path("prompts/gemini_trace_prompt.txt").read_text(encoding="utf-8")
        self._request_count = 0
        self._window_start = time.time()

    def _rate_limit(self) -> None:
        self._request_count += 1
        elapsed = time.time() - self._window_start
        if elapsed >= 60:
            self._request_count = 1
            self._window_start = time.time()
            return
        if self._request_count >= cfg.GEMINI_RPM:
            wait = 60 - elapsed + 1
            print(f"\n  [Rate limit] Cho {wait:.0f}s...")
            time.sleep(wait)
            self._request_count = 1
            self._window_start = time.time()
        elif self.provider == "gemini":
            time.sleep(cfg.GEMINI_SLEEP_S)

    @retry(
        wait=wait_exponential(multiplier=1, min=4, max=60),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def _call_api(self, prompt: str) -> str:
        self._rate_limit()
        if self.provider == "gemini":
            url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 4096},
            }
            resp = requests.post(url, json=payload, timeout=90)
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError(f"Gemini returned no candidates: {data}")
            parts = candidates[0].get("content", {}).get("parts", [])
            return "".join(p.get("text", "") for p in parts)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 4096,
        }
        resp = requests.post(f"{self.base_url}/chat/completions", headers=headers, json=payload, timeout=90)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def build_prompt(
        self,
        question: str,
        as_of_date: str,
        expected_answer: dict,
        dfs: Dict[str, object],
        readme: str,
        shop_card: Dict[str, object],
        rulebook_parser: RulebookParser,
    ) -> str:
        norm_info = safe_preprocess_question(question)
        rules_text = rulebook_parser.select_rules(
            question=f"{question} {norm_info['normalized']}",
            readme=readme,
            table_hints=" ".join(shop_card.get("all_tables_norm", ())) + " " + " ".join(shop_card.get("all_columns_norm", ())),
            max_chars=5000,
        )
        entity_candidates = EntityLinker.find_candidates(question, dfs, top_k=6)
        gap_warnings = ShopCardBuilder.detect_question_gaps(question, as_of_date, shop_card)
        hint_lines: List[str] = []
        if norm_info["parsed_amounts"]:
            hint_lines.append("Số/tiền trong câu: " + ", ".join(f"{a['span']}={a['value']}" for a in norm_info["parsed_amounts"]))
        if norm_info["teencode_hints"]:
            hint_lines.append("Gợi ý viết tắt: " + "; ".join(norm_info["teencode_hints"]))
        if entity_candidates:
            hint_lines.append("Thực thể khớp trong dữ liệu: " + "; ".join(f"`{c['value']}` ({c['column']})" for c in entity_candidates))
        if gap_warnings:
            hint_lines.extend(gap_warnings)

        return self.prompt_template.format(
            rules=rules_text,
            shop_card=shop_card["prompt_text"],
            question_raw=norm_info["raw"],
            question_norm=norm_info["normalized"],
            as_of_date=as_of_date,
            hints_block="\n".join(hint_lines) if hint_lines else "(Không có gợi ý bổ sung)",
            expected_answer=json.dumps(expected_answer, ensure_ascii=False),
        )

    def run(
        self,
        questions: List[dict],
        answers: Dict[str, dict],
        data_root: str,
        rulebook_path: str,
        output_path: str,
        start: int = 0,
        end: Optional[int] = None,
    ) -> None:
        done_ids = load_done_ids(output_path)
        batch = questions[start:end]
        pending = [q for q in batch if q["id"] not in done_ids]

        print(f"\n[TraceGen] Provider={self.provider} Model={self.model}")
        print(f"[TraceGen] {len(pending)}/{len(batch)} cau chua xu ly -> {output_path}")

        lakehouse = LakehouseStore()
        rb_parser = RulebookParser(rulebook_path)
        shop_cache: Dict[str, Tuple[dict, str, dict]] = {}

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        with open(output_path, "a", encoding="utf-8") as f:
            for q in tqdm(pending, desc="Generating"):
                bid = q["business_id"]
                if bid not in shop_cache:
                    dfs, readme, table_roles = lakehouse.get_shop_bundle(bid, data_root, include_canonical_views=True)
                    card = ShopCardBuilder.build(bid, dfs, readme, table_roles=table_roles, max_chars=5500)
                    shop_cache[bid] = (dfs, readme, card)
                dfs, readme, card = shop_cache[bid]

                ans = answers.get(q["id"], {})
                prompt = self.build_prompt(q["question"], q["as_of_date"], ans, dfs, readme, card, rb_parser)
                try:
                    raw = self._call_api(prompt)
                except Exception as e:
                    print(f"\n  [API Error {q['id']}] {e}")
                    continue

                thinking, code = extract_thinking_and_code(raw)
                record = {
                    "id": q["id"],
                    "business_id": bid,
                    "question": q["question"],
                    "as_of_date": q["as_of_date"],
                    "expected_type": ans.get("type", ""),
                    "expected_answer": ans.get("answer"),
                    "expected_alias": ans.get("alias", []),
                    "thinking": thinking or "",
                    "code": code,
                    "raw_response": raw,
                    "teacher_provider": self.provider,
                    "teacher_model": self.model,
                    "validated": False,
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description="Sinh synthetic reasoning + code traces qua Teacher API")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=None)
    parser.add_argument("--sample", type=int, default=None)
    parser.add_argument("--output", default=cfg.SYNTHETIC_TRACES_PATH)
    parser.add_argument("--data-root", default=cfg.TRAIN_DATA_ROOT)
    parser.add_argument("--rulebook", default=cfg.RULEBOOK_TRAIN)
    args = parser.parse_args()

    questions = load_jsonl(cfg.TRAIN_QUESTIONS)
    answers = {r["id"]: r for r in load_jsonl(cfg.TRAIN_ANSWERS)}
    if args.sample:
        questions = questions[:args.sample]

    gen = TraceGenerator()
    gen.run(
        questions=questions,
        answers=answers,
        data_root=args.data_root,
        rulebook_path=args.rulebook,
        output_path=args.output,
        start=args.start,
        end=args.end,
    )


if __name__ == "__main__":
    main()
