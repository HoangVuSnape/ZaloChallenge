# -*- coding: utf-8 -*-
"""
agent.py
========
Stage 3: Inference pipeline dùng model offline (vLLM / Transformers <=15B),
LakehouseStore (DuckDB Canonical Views + cleaned Parquet tables), Dynamic
RulebookParser, ShopCardBuilder, EntityLinker, và AbstainDecisionEngine.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.context.rulebook_parser import RulebookParser
from src.context.shop_card import ShopCardBuilder
from src.data_prep.entity_linker import EntityLinker
from src.data_prep.lakehouse import LakehouseStore
from src.inference.abstain import AbstainDecisionEngine, ConsensusEvaluator
from src.inference.executor import PythonSandbox
from src.inference.formatter import AnswerFormatter
from src.inference.llm_engine import TextGenerator, build_offline_engine, extract_thinking_and_code
from src.utils.config import cfg
from src.utils.vn_normalize import safe_preprocess_question


PROMPT_TEMPLATE = """### System:
Bạn là chuyên gia phân tích dữ liệu bán hàng SME Việt Nam.
Nhiệm vụ: Suy luận rõ ràng trong cặp thẻ <think>...</think>, sau đó viết MỘT đoạn Python code duy nhất trong khối ```python ... ``` sử dụng dữ liệu sạch đã nạp sẵn để trả lời câu hỏi.

## Môi trường Python Sandbox có sẵn
- `con`: DuckDB connection chứa các bảng sạch và Canonical Views (`v_sales`, `v_order_items`, `v_products`).
- `dfs`: `dict[str, pd.DataFrame]` chứa toàn bộ các bảng đã làm sạch của shop và cả `dfs['v_sales']`, `dfs['v_order_items']`, `dfs['v_products']`.
- `cal`: `LunarCalendar` (có `cal.get_tet_range(lunar_year)`, `cal.lunar_to_solar(...)`, `cal.solar_to_lunar(...)`) nếu có `calendar.csv`.
- `as_of_date` (`str` YYYY-MM-DD) và `AS_OF` (`datetime.date`).
- `output(type_, answer)`: gọi ĐÚNG 1 lần ở cuối để in JSON đáp án. Với câu thiếu dữ liệu/không trả lời được, kiểm tra kỹ bảng/cột trước rồi gọi `output("unanswerable", "lý do cụ thể")`.
- Chuẩn format `type_`: `number` (VND nguyên hoặc max 2 thập phân), `percent` (ví dụ 12.4 cho 12.4%, không chia 100), `date` ("YYYY-MM-DD" hoặc "YYYY-MM"), `boolean` (`True`/`False`), `string` (giữ nguyên tên & dấu từ dữ liệu), `list`, `table` (`{{"columns": [...], "rows": [[...]]}}`), `unanswerable`.
- Khi xếp hạng có bằng nhau ở tiêu chí đo: ưu tiên xếp tăng dần theo mã (nếu không có mã thì theo tên).

## Luật áp dụng (trích động từ rulebook.md của tập dữ liệu)
{rules}

## Thông tin Shop & Schema sạch
{shop_card}

### User:
Câu hỏi gốc: {question_raw}
Câu hỏi chuẩn hoá: {question_norm}
as_of_date: {as_of_date}
{hints_block}

### Assistant:
"""


class DataMateAgent:
    """Offline DataMate agent orchestrating Lakehouse + Dynamic Rulebook + Consensus/Abstain."""

    def __init__(
        self,
        model_path: str,
        data_root: str,
        rulebook_path: Optional[str] = None,
        calendar_path: Optional[str] = None,
        engine: Optional[TextGenerator] = None,
        n_consistency: int = 1,
        lakehouse_dir: Optional[str] = None,
    ):
        self.model_path = model_path
        self.data_root = data_root
        self.rulebook_path = rulebook_path
        self.calendar_path = calendar_path if (calendar_path and os.path.exists(calendar_path)) else None
        self.n_consistency = max(1, int(n_consistency))

        self.lakehouse = LakehouseStore(lakehouse_dir=lakehouse_dir)
        self.sandbox = PythonSandbox(timeout=cfg.INFERENCE_TIMEOUT)
        self.formatter = AnswerFormatter()
        self.rulebook_parser = RulebookParser(rulebook_path) if (rulebook_path and os.path.exists(rulebook_path)) else RulebookParser(None)
        self._shop_cache: Dict[str, Tuple[Dict[str, Any], str, Dict[str, str], Dict[str, Any]]] = {}

        self.engine: TextGenerator = engine if engine is not None else build_offline_engine(model_path)

    def _get_shop_context(self, business_id: str) -> Tuple[Dict[str, Any], str, Dict[str, str], Dict[str, Any]]:
        if business_id not in self._shop_cache:
            dfs, readme, table_roles = self.lakehouse.get_shop_bundle(business_id, self.data_root, include_canonical_views=True)
            card = ShopCardBuilder.build(
                business_id=business_id,
                dfs=dfs,
                readme=readme,
                table_roles=table_roles,
                has_canonical_views=True,
                max_chars=5500,
            )
            self._shop_cache[business_id] = (dfs, readme, table_roles, card)
        return self._shop_cache[business_id]

    def _build_prompt(
        self,
        question_raw: str,
        as_of_date: str,
        dfs: Dict[str, Any],
        readme: str,
        shop_card: Dict[str, Any],
    ) -> str:
        norm_info = safe_preprocess_question(question_raw)
        rules_text = self.rulebook_parser.select_rules(
            question=f"{question_raw} {norm_info['normalized']}",
            readme=readme,
            table_hints=" ".join(shop_card.get("all_tables_norm", ())) + " " + " ".join(shop_card.get("all_columns_norm", ())),
            max_chars=5000,
        )

        entity_candidates = EntityLinker.find_candidates(question_raw, dfs, top_k=6)
        gap_warnings = ShopCardBuilder.detect_question_gaps(question_raw, as_of_date, shop_card)

        hint_lines: List[str] = []
        if norm_info["parsed_amounts"]:
            hint_lines.append("Số/tiền trong câu: " + ", ".join(f"{a['span']}={a['value']}" for a in norm_info["parsed_amounts"]))
        if norm_info["teencode_hints"]:
            hint_lines.append("Gợi ý viết tắt: " + "; ".join(norm_info["teencode_hints"]))
        if entity_candidates:
            ent_str = "; ".join(f"`{c['value']}` ({c['column']})" for c in entity_candidates)
            hint_lines.append("Thực thể khớp trong dữ liệu: " + ent_str)
        if gap_warnings:
            hint_lines.extend(gap_warnings)

        hints_block = "\n".join(hint_lines) if hint_lines else "(Không có gợi ý bổ sung)"
        return PROMPT_TEMPLATE.format(
            rules=rules_text,
            shop_card=shop_card["prompt_text"],
            question_raw=norm_info["raw"],
            question_norm=norm_info["normalized"],
            as_of_date=as_of_date,
            hints_block=hints_block,
        )

    def _run_candidate_with_retry(
        self,
        raw_response: str,
        dfs: Dict[str, Any],
        as_of_date: str,
        prompt: str,
    ) -> Tuple[Optional[dict], List[str], Optional[str], Optional[str]]:
        thinking_calls: List[str] = []
        think_0, code = extract_thinking_and_code(raw_response)
        if think_0:
            thinking_calls.append(think_0)

        last_code = code
        last_error: Optional[str] = None
        for attempt in range(cfg.MAX_RETRIES):
            result, error = self.sandbox.execute(last_code, dfs, as_of_date, calendar_path=self.calendar_path)
            if result is not None:
                return result, thinking_calls, last_code, None
            last_error = error
            if attempt < cfg.MAX_RETRIES - 1:
                repair_prompt = (
                    f"{prompt}\nCode trước bị lỗi:\n```python\n{last_code[:1200]}\n```\n"
                    f"Lỗi thực thi:\n{str(error)[:400]}\n"
                    "Hãy phân tích ngắn trong <think>...</think> và viết lại code sửa lỗi hoàn chỉnh:\n"
                )
                repair_resp = self.engine.generate(repair_prompt, temperature=0.0, n=1, seed=42 + attempt)[0]
                t_rep, c_rep = extract_thinking_and_code(repair_resp)
                if t_rep:
                    thinking_calls.append(t_rep)
                last_code = c_rep

        return None, thinking_calls, last_code, last_error

    def answer_with_log(self, question_obj: dict) -> Dict[str, Any]:
        """Execute question pipeline and return both submission record and mandatory /result/logs/ record."""
        t0 = time.perf_counter()
        qid = question_obj["id"]
        bid = question_obj["business_id"]
        q_text = question_obj["question"]
        as_of = question_obj["as_of_date"]

        try:
            dfs, readme, _, shop_card = self._get_shop_context(bid)
        except Exception as e:
            elapsed_ms = max(0, int((time.perf_counter() - t0) * 1000))
            sub = {"id": qid, "type": "abstain"}
            return {
                "submission": sub,
                "log": {
                    "id": qid,
                    "answer": {"type": "abstain"},
                    "elapsed_ms": elapsed_ms,
                    "thinking": None,
                    "code": None,
                    "output": f"Data load error: {e}",
                },
            }

        prompt = self._build_prompt(q_text, as_of, dfs, readme, shop_card)
        if self.n_consistency == 1:
            raw_responses = self.engine.generate(prompt, temperature=0.0, n=1, seed=42)
        else:
            greedy = self.engine.generate(prompt, temperature=0.0, n=1, seed=42)
            sampled = self.engine.generate(prompt, temperature=0.35, n=self.n_consistency - 1, seed=43)
            raw_responses = greedy + sampled

        raw_results: List[Optional[dict]] = []
        all_thinkings: List[str] = []
        executed_codes: List[Optional[str]] = []

        for resp in raw_responses:
            res, thinks, final_code, _ = self._run_candidate_with_retry(resp, dfs, as_of, prompt)
            raw_results.append(res)
            all_thinkings.extend(thinks)
            executed_codes.append(final_code)

        consensus = ConsensusEvaluator.decide(
            question_id=qid,
            raw_candidates=raw_results,
            is_date_ambiguous=bool(shop_card.get("is_date_ambiguous", False)),
            formatter=self.formatter,
        )
        sub_record = consensus["record"]

        # Pick matching code/output for the chosen submission answer
        chosen_code: Optional[str] = None
        chosen_output: Any = None
        for res, code in zip(raw_results, executed_codes):
            if res is not None:
                chosen_code = code
                chosen_output = res.get("answer", res.get("reason"))
                break
        if chosen_code is None and executed_codes:
            chosen_code = executed_codes[0]

        elapsed_ms = max(0, int((time.perf_counter() - t0) * 1000))
        thinking_payload: Any
        if not all_thinkings:
            thinking_payload = None
        elif len(all_thinkings) == 1:
            thinking_payload = all_thinkings[0]
        else:
            thinking_payload = all_thinkings

        ans_log: Dict[str, Any] = {"type": sub_record["type"]}
        if "answer" in sub_record:
            ans_log["answer"] = sub_record["answer"]
        if "reason" in sub_record:
            ans_log["reason"] = sub_record["reason"]

        return {
            "submission": sub_record,
            "log": {
                "id": qid,
                "answer": ans_log,
                "elapsed_ms": elapsed_ms,
                "thinking": thinking_payload,
                "code": chosen_code,
                "output": chosen_output,
            },
        }

    def answer(self, question_obj: dict) -> dict:
        """Backward-compatible single-dict submission return."""
        return self.answer_with_log(question_obj)["submission"]
