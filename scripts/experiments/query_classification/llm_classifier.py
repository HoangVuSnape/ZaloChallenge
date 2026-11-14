"""LLM API client for query classification (development and evaluation pipeline).

Designed for teammates to plug in any OpenAI-compatible API endpoint
(OpenAI, OpenRouter, vLLM / Kaggle ngrok tunnel, DeepSeek, Ollama, etc.).
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.experiments.query_classification.rule_classifier import RuleClassifier
from scripts.experiments.query_classification.taxonomy import (
    AnswerType,
    ClassificationResult,
    DataDomain,
    OperationIntent,
    TemporalGrain,
    format_skeleton,
)

_log = logging.getLogger("scripts.query_classification.llm")

# Regular expression to extract JSON blocks from model responses
_JSON_BLOCK = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)

# System prompt carefully crafted with Zalo AI Challenge 2026 DataMate rules
CLASSIFIER_SYSTEM_PROMPT = """Bạn là chuyên gia phân loại câu hỏi truy vấn dữ liệu kinh doanh cho cuộc thi DataMate (Zalo AI Challenge 2026).
Nhiệm vụ của bạn là đọc câu hỏi tiếng Việt của người dùng (có thể có teencode, viết tắt, không dấu) và dự đoán:
1. expected_answer_type: Bắt buộc là một trong 8 loại:
   - "number": Giá trị số (doanh thu VND, chi phí VND, tiền nợ là số nguyên; số đếm đơn hàng, số lượng, trung bình làm tròn 2 chữ số thập phân).
   - "percent": Tỷ lệ %, làm tròn 2 chữ số thập phân, ví dụ 2.08 hoặc -12.45 (lưu ý: số âm khi giảm, KHÔNG PHẢI 0.02).
   - "string": Tên một thực thể duy nhất (tên mặt hàng, khách hàng, thợ/nhân viên, mã SP).
   - "date": Ngày định dạng "YYYY-MM-DD", hoặc "YYYY-MM" nếu câu hỏi hỏi về tháng.
   - "boolean": true hoặc false (câu hỏi xác nhận đúng/sai, có tăng liên tục không).
   - "list": Danh sách mảng JSON có thứ tự (Top K mặt hàng, danh sách doanh thu các tháng...).
   - "table": Bảng dữ liệu {"columns": [...], "rows": [[...]]} (khi câu hỏi yêu cầu bảng, hoặc mỗi đối tượng kèm số tiền...).
   - "unanswerable": Câu hỏi không thể trả lời do dữ liệu cửa hàng không ghi nhận (số điện thoại, địa chỉ nhà, sở thích cá nhân, lý do nghỉ việc...).
2. data_domain: "sales", "inventory", "debt", "purchase_cost", "customer", "employee", "pricing_discount", "cashflow", "general".
3. operation_intent: "aggregation", "ranking_argmax", "ranking_argmin", "ranking_top_k", "ranking_bottom_k", "comparison_growth", "comparison_diff", "comparison_which", "trend_verify", "breakdown", "lookup".
4. target_measure: tên chỉ số chính (vd: "revenue_vnd", "item_quantity", "order_count", "debt_balance_vnd", "cancellation_rate_percent", "commission_vnd").
5. temporal_grain: "day", "week", "month", "quarter", "year", "range", "all_time", "none".
6. is_relative_time: true nếu dùng từ chỉ thời gian tương đối như "hôm nay", "tuần này", "tháng rồi", "từ đầu tháng đến nay".
7. reasoning: Giải thích ngắn gọn lý do phân loại.

BẮT BUỘC chỉ trả về duy nhất 1 JSON object, không kèm lời dẫn markdown bên ngoài."""

FEW_SHOT_PROMPT = """Ví dụ tham khảo từ DataMate train:

Q: "Thuốc có hoạt chất Natri clorid tháng này bán được tổng cộng bao nhiêu tiền?"
{"expected_answer_type": "number", "data_domain": "sales", "operation_intent": "aggregation", "target_measure": "revenue_vnd", "temporal_grain": "month", "is_relative_time": true, "reasoning": "Hỏi tổng tiền bán thuốc (number VND) trong tháng này."}

Q: "tỉ lệ huỷ đơn tháng 6/2025 là nhiêu %"
{"expected_answer_type": "percent", "data_domain": "sales", "operation_intent": "aggregation", "target_measure": "cancellation_rate_percent", "temporal_grain": "month", "is_relative_time": false, "reasoning": "Hỏi tỷ lệ % huỷ đơn hàng tháng 6/2025."}

Q: "thang 6/2025 hang nao chay nhat"
{"expected_answer_type": "string", "data_domain": "sales", "operation_intent": "ranking_argmax", "target_measure": "item_quantity", "temporal_grain": "month", "is_relative_time": false, "reasoning": "Hỏi tên mặt hàng bán chạy nhất (string)."}

Q: "Doanh thu ngày nào cao nhất trong tháng 7 năm 2026?"
{"expected_answer_type": "date", "data_domain": "sales", "operation_intent": "comparison_which", "target_measure": "revenue_vnd", "temporal_grain": "month", "is_relative_time": false, "reasoning": "Hỏi ngày có doanh thu cao nhất (date YYYY-MM-DD)."}

Q: "Từ tháng 4/2025 qua tháng 5/2025 rồi tháng 6/2025, doanh thu có tăng liên tục không?"
{"expected_answer_type": "boolean", "data_domain": "sales", "operation_intent": "trend_verify", "target_measure": "revenue_vnd", "temporal_grain": "month", "is_relative_time": false, "reasoning": "Hỏi xu hướng có tăng liên tục không (boolean true/false)."}

Q: "3 mặt hàng bán chạy nhất tuần này là những mặt hàng nào?"
{"expected_answer_type": "list", "data_domain": "sales", "operation_intent": "ranking_top_k", "target_measure": "item_quantity", "temporal_grain": "week", "is_relative_time": true, "reasoning": "Hỏi danh sách top 3 mặt hàng bán chạy (list tên)."}

Q: "Top 3 khách hàng có công nợ lớn nhất đến hết ngày 28/07/2026 và số nợ của từng người?"
{"expected_answer_type": "table", "data_domain": "debt", "operation_intent": "breakdown", "target_measure": "debt_balance_vnd", "temporal_grain": "day", "is_relative_time": false, "reasoning": "Hỏi bảng khách hàng kèm số tiền nợ (table)."}

Q: "cửa hàng có mấy khách nhà ở đường Hai Bà Trưng"
{"expected_answer_type": "unanswerable", "data_domain": "customer", "operation_intent": "lookup", "target_measure": "customer_address", "temporal_grain": "none", "is_relative_time": false, "reasoning": "Dữ liệu hóa đơn/khách hàng không ghi nhận địa chỉ nhà (unanswerable per §7)."}
"""


@dataclass(frozen=True, slots=True)
class LLMSettings:
    endpoint: str                      # e.g. https://api.openai.com/v1 or https://openrouter.ai/api/v1
    model: str                         # e.g. gpt-4o-mini, anthropic/claude-3.5-haiku, qwen3-8b
    api_key: str | None = None
    timeout_s: float = 60.0
    retries: int = 3
    temperature: float = 0.0


def read_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        values[k.strip().removeprefix("export ").strip()] = v.strip().strip("\"'")
    return values


def resolve_api_key(api_key_override: str | None, env_name: str | None, repo_root: Path) -> str | None:
    if api_key_override:
        return api_key_override
    dotenv_vals = read_dotenv(repo_root / ".env")
    
    candidates = []
    if env_name:
        candidates.append(env_name)
    candidates.extend(["OPENAI_API_KEY", "OPENROUTER_API_KEY", "VLLM_API_KEY", "DEEPSEEK_API_KEY"])
    
    for var in candidates:
        val = os.environ.get(var) or dotenv_vals.get(var)
        if val:
            return val
    return None


class LLMClassifier:
    """Invokes OpenAI-compatible chat completion APIs to classify queries."""

    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings
        self._url = settings.endpoint.rstrip("/") + "/chat/completions"

    def classify(
        self,
        question_id: str,
        business_id: str,
        question: str,
        as_of_date: str,
    ) -> ClassificationResult:
        """Classify a question via API with automatic fallback to rule classifier."""
        user_prompt = (
            f"{FEW_SHOT_PROMPT}\n"
            f"Hãy phân loại câu hỏi sau:\n"
            f"id: \"{question_id}\"\n"
            f"business_id: \"{business_id}\"\n"
            f"as_of_date: \"{as_of_date}\"\n"
            f"question: \"{question}\"\n"
            f"JSON:"
        )

        messages = [
            {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        payload = {
            "model": self.settings.model,
            "messages": messages,
            "temperature": self.settings.temperature,
            "max_tokens": 400,
        }

        try:
            response_json = self._post_with_retries(payload)
            return self._parse_response(
                response_json, question_id, business_id, question, as_of_date
            )
        except Exception as exc:
            _log.warning("API call failed for %s (%s). Falling back to RuleClassifier.", question_id, exc)
            fallback = RuleClassifier.classify(question_id, business_id, question, as_of_date)
            # Update classifier source
            return ClassificationResult(
                id=fallback.id,
                business_id=fallback.business_id,
                question=fallback.question,
                as_of_date=fallback.as_of_date,
                expected_answer_type=fallback.expected_answer_type,
                confidence=fallback.confidence * 0.85,
                data_domain=fallback.data_domain,
                operation_intent=fallback.operation_intent,
                target_measure=fallback.target_measure,
                temporal_grain=fallback.temporal_grain,
                is_relative_time=fallback.is_relative_time,
                output_format_rule=fallback.output_format_rule,
                predicted_answer_skeleton=fallback.predicted_answer_skeleton,
                is_likely_unanswerable=fallback.is_likely_unanswerable,
                unanswerable_reason=fallback.unanswerable_reason,
                risk_score=min(1.0, fallback.risk_score + 0.15),
                risk_notes=[*fallback.risk_notes, f"Fallback from API error: {exc}"],
                classifier_source=f"rule_fallback({self.settings.model})",
                reasoning=fallback.reasoning,
            )

    def _post_with_retries(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "datamate-classifier-pipeline",
            "ngrok-skip-browser-warning": "1",
        }
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"

        last_err: Exception | None = None
        for attempt in range(self.settings.retries + 1):
            req = urllib.request.Request(self._url, data=data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.settings.timeout_s) as resp:
                    raw_text = resp.read().decode("utf-8")
                    return json.loads(raw_text)
            except urllib.error.HTTPError as err:
                detail = err.read().decode("utf-8", "replace")[:500]
                last_err = RuntimeError(f"HTTP {err.code}: {detail}")
                if err.code in (408, 429, 500, 502, 503, 504):
                    backoff = (2 ** attempt) * 1.5
                    _log.warning("HTTP %d on attempt %d/%d, retrying in %.1fs: %s", err.code, attempt + 1, self.settings.retries, detail[:100])
                    time.sleep(backoff)
                    continue
                raise last_err from err
            except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as err:
                last_err = err
                backoff = (2 ** attempt) * 1.5
                _log.warning("Connection error on attempt %d/%d: %s", attempt + 1, self.settings.retries, err)
                time.sleep(backoff)

        raise last_err or RuntimeError("Max retries exceeded")

    def _parse_response(
        self,
        resp_json: dict[str, Any],
        q_id: str,
        b_id: str,
        question: str,
        as_of_date: str,
    ) -> ClassificationResult:
        choices = resp_json.get("choices") or []
        if not choices:
            raise ValueError(f"No choices in API response: {resp_json}")
        
        raw_content = choices[0].get("message", {}).get("content", "")
        # Strip thinking if present
        clean_content = _THINK_BLOCK.sub("", raw_content).strip()

        # Extract JSON
        json_match = _JSON_BLOCK.search(clean_content)
        target_str = json_match.group(1) if json_match else clean_content

        # Find first { and last }
        start = target_str.find("{")
        end = target_str.rfind("}")
        if start != -1 and end != -1:
            target_str = target_str[start : end + 1]

        data = json.loads(target_str)

        # Map to validated types
        raw_type = str(data.get("expected_answer_type", "number")).lower().strip()
        valid_types = {t.value for t in AnswerType}
        answer_type = raw_type if raw_type in valid_types else AnswerType.NUMBER.value

        raw_domain = str(data.get("data_domain", "sales")).lower().strip()
        valid_domains = {d.value for d in DataDomain}
        domain = raw_domain if raw_domain in valid_domains else DataDomain.SALES.value

        raw_intent = str(data.get("operation_intent", "aggregation")).lower().strip()
        valid_intents = {i.value for i in OperationIntent}
        intent = raw_intent if raw_intent in valid_intents else OperationIntent.AGGREGATION.value

        raw_grain = str(data.get("temporal_grain", "month")).lower().strip()
        valid_grains = {g.value for g in TemporalGrain}
        temporal_grain = raw_grain if raw_grain in valid_grains else TemporalGrain.MONTH.value

        is_relative = bool(data.get("is_relative_time", False))
        measure = str(data.get("target_measure", "revenue_vnd"))
        reasoning = str(data.get("reasoning", ""))

        is_unanswerable = answer_type == AnswerType.UNANSWERABLE.value
        unanswerable_reason = reasoning if is_unanswerable else None

        skeleton = format_skeleton(answer_type, measure, intent)
        confidence = float(data.get("confidence", 0.92))

        return ClassificationResult(
            id=q_id,
            business_id=b_id,
            question=question,
            as_of_date=as_of_date,
            expected_answer_type=answer_type,
            confidence=confidence,
            data_domain=domain,
            operation_intent=intent,
            target_measure=measure,
            temporal_grain=temporal_grain,
            is_relative_time=is_relative,
            output_format_rule=answer_type,
            predicted_answer_skeleton=skeleton,
            is_likely_unanswerable=is_unanswerable,
            unanswerable_reason=unanswerable_reason,
            risk_score=round(1.0 - confidence, 2),
            risk_notes=[],
            classifier_source=f"api:{self.settings.model}",
            reasoning=reasoning,
        )
