"""Fast offline rule-based query classifier for Zalo AI Challenge 2026 DataMate.

Classifies question text into expected answer types, data domains, intents,
and answer skeletons using Vietnamese linguistic morphology, teencode decoding,
and competition rules.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from scripts.experiments.query_classification.taxonomy import (
    AnswerType,
    ClassificationResult,
    DataDomain,
    OperationIntent,
    TemporalGrain,
    format_skeleton,
)

# Text folding: NFC -> lowercase -> remove diacritics -> collapse whitespace
_NON_WORD = re.compile(r"[^\w\s]|_")

_VIET_DIACRITICS_MAP = {
    'à': 'a', 'á': 'a', 'ả': 'a', 'ã': 'a', 'ạ': 'a',
    'ă': 'a', 'ằ': 'a', 'ắ': 'a', 'ẳ': 'a', 'ẵ': 'a', 'ặ': 'a',
    'â': 'a', 'ầ': 'a', 'ấ': 'a', 'ẩ': 'a', 'ẫ': 'a', 'ậ': 'a',
    'đ': 'd',
    'è': 'e', 'é': 'e', 'ẻ': 'e', 'ẽ': 'e', 'ẹ': 'e',
    'ê': 'e', 'ề': 'e', 'ế': 'e', 'ể': 'e', 'ễ': 'e', 'ệ': 'e',
    'ì': 'i', 'í': 'i', 'ỉ': 'i', 'ĩ': 'i', 'ị': 'i',
    'ò': 'o', 'ó': 'o', 'ỏ': 'o', 'õ': 'o', 'ọ': 'o',
    'ô': 'o', 'ồ': 'o', 'ố': 'o', 'ổ': 'o', 'ỗ': 'o', 'ộ': 'o',
    'ơ': 'o', 'ờ': 'o', 'ớ': 'o', 'ở': 'o', 'ỡ': 'o', 'ợ': 'o',
    'ù': 'u', 'ú': 'u', 'ủ': 'u', 'ũ': 'u', 'ụ': 'u',
    'ư': 'u', 'ừ': 'u', 'ứ': 'u', 'ử': 'u', 'ữ': 'u', 'ự': 'u',
    'ỳ': 'y', 'ý': 'y', 'ỷ': 'y', 'ỹ': 'y', 'ỵ': 'y'
}


def remove_vietnamese_diacritics(text: str) -> str:
    """Normalize and strip Vietnamese accent marks for robust keyword matching."""
    text = unicodedata.normalize("NFC", text).lower()
    return "".join(_VIET_DIACRITICS_MAP.get(c, c) for c in text)


def fold_query(text: str) -> str:
    """Lowercase, strip diacritics, punctuation to spaces, collapse spaces."""
    folded = remove_vietnamese_diacritics(text)
    folded = _NON_WORD.sub(" ", folded)
    return " ".join(folded.split())


# Common Vietnamese business teencode tokens
_HOW_MUCH = r"(bao nhieu|bao nhiu|bnhiu|bn|nhiu|may|mấy)"
_ENTITY_TERMS = r"(khach hang|khach|mat hang|hang|san pham|mon|nhan vien|tho|nha cung cap|ncc|nhom hang|nhom|thuoc|kenh|ca|hoa don|don hang|don)"

# Compiled regex patterns
RE_TABLE = re.compile(
    r"\b(cho bang|kem so|moi nguoi|cua tung (nguoi|khach)|tung (khach|mat hang|mon|nhan vien)\b.*\b"
    + _HOW_MUCH + r"|so no cua tung nguoi|danh sach kem)\b"
)
RE_BOOLEAN = re.compile(
    r"\b(co|phai)\b(?!.*\b" + _HOW_MUCH + r"\b).*\b(khong|ko|hok|hong|kg)\b"
)
RE_PERCENT = re.compile(
    r"\b(phan tram|ti le|ty le|chiem|dong gop|tang truong|tang giam|so cung ky|phan cua|"
    r"(tang|doi|len) gia|thay doi " + _HOW_MUCH + r"|bang " + _HOW_MUCH + r" tong|hon hay kem.*"
    + _HOW_MUCH + r" %|hon.*ca sang may %|hon ca chieu may %)\b|%"
)
RE_DATE = re.compile(
    r"\b((ngay|thang|tuan|nam|hom|khi|thoi diem) nao|xem giup ngay nao|thang nao.*ban dc nhieu tien nhat|"
    r"ngay nao trong thang.*dthu cao nhat)\b"
)
RE_LIST = re.compile(
    r"\b(top \d+|liet ke|lan luot|nhung( \w+){1,2} nao|ke giup.*theo thu tu|(?<!tinh )moi (thang|loai|ngay|tuan)"
    r"|chan\b.*\ble)\b|(?<!thang )(?<!ngay )(?<![^\d]\d )(?<![^\d]\d\d )\b\d{1,2} "
    + _ENTITY_TERMS + r"\b"
)
RE_STRING = re.compile(
    r"\b(" + _ENTITY_TERMS + r" nao|la ai|ai la|ai (mua|ban|lam)|ai co so don|ai no nhieu nhat|tho nao)\b"
)
RE_UNANSWERABLE = re.compile(
    r"\b(so dien thoai|sdt|dia chi|nha o dau|o duong|nha o|sinh nhat|so thich|ly do nghi viec|mau sac|lai rong|loi nhuan thuan|chieu cao|can nang)\b"
)


class RuleClassifier:
    """Classifies questions using deterministic morphology and regex matching."""

    @classmethod
    def classify(
        cls,
        question_id: str,
        business_id: str,
        question: str,
        as_of_date: str,
    ) -> ClassificationResult:
        folded = fold_query(question)
        raw_lower = question.lower()

        # 1. Detect unanswerable risk first
        is_unanswerable = False
        unanswerable_reason = None
        if RE_UNANSWERABLE.search(folded):
            is_unanswerable = True
            unanswerable_reason = "Câu hỏi đòi hỏi thông tin nằm ngoài phạm vi dữ liệu cửa hàng (Rulebook §7)."

        # 2. Detect expected answer type
        expected_type, type_confidence, type_reason = cls._detect_answer_type(
            folded, raw_lower, is_unanswerable
        )

        # 3. Detect data domain
        domain = cls._detect_domain(folded)

        # 4. Detect operation intent
        intent = cls._detect_intent(folded, expected_type)

        # 5. Detect target measure
        measure = cls._detect_measure(folded, domain)

        # 6. Detect temporal scope & relativity
        temporal_grain, is_relative = cls._detect_temporal(folded, raw_lower)

        # 7. Output shape and skeleton
        format_rule, skeleton = cls._determine_output_shape(expected_type, measure)

        # 8. Risk assessment for penalized accuracy
        risk_score, risk_notes = cls._assess_risk(question, folded, expected_type, type_confidence)

        return ClassificationResult(
            id=question_id,
            business_id=business_id,
            question=question,
            as_of_date=as_of_date,
            expected_answer_type=expected_type,
            confidence=type_confidence,
            data_domain=domain,
            operation_intent=intent,
            target_measure=measure,
            temporal_grain=temporal_grain,
            is_relative_time=is_relative,
            output_format_rule=format_rule,
            predicted_answer_skeleton=skeleton,
            is_likely_unanswerable=is_unanswerable,
            unanswerable_reason=unanswerable_reason,
            risk_score=risk_score,
            risk_notes=risk_notes,
            classifier_source="rule",
            reasoning=type_reason,
        )

    @classmethod
    def _detect_answer_type(
        cls, folded: str, raw_lower: str, is_unanswerable: bool
    ) -> tuple[str, float, str]:
        if is_unanswerable:
            return (
                AnswerType.UNANSWERABLE.value,
                0.90,
                "Phát hiện thuộc tính không có trong cơ sở dữ liệu (Rulebook §7).",
            )

        # Priority 1: Table
        if RE_TABLE.search(folded):
            return (
                AnswerType.TABLE.value,
                0.92,
                "Hỏi danh sách đối tượng kèm số liệu chi tiết (table format).",
            )

        # Priority 2: Boolean
        if RE_BOOLEAN.search(folded) and not re.search(r"\b(bao nhieu|bnhiu|may)\b", folded):
            return (
                AnswerType.BOOLEAN.value,
                0.95,
                "Câu hỏi xác nhận Đúng/Sai hoặc Có/Không (boolean).",
            )

        # Priority 3: Percent
        if RE_PERCENT.search(folded) or "%" in raw_lower:
            return (
                AnswerType.PERCENT.value,
                0.95,
                "Hỏi tỷ lệ, tỷ trọng, đóng góp hoặc % thay đổi/tăng trưởng.",
            )

        # Priority 4: Date
        if RE_DATE.search(folded):
            return (
                AnswerType.DATE.value,
                0.92,
                "Hỏi ngày hoặc tháng cụ thể (ISO YYYY-MM-DD hoặc YYYY-MM).",
            )

        # Priority 5: List
        if RE_LIST.search(folded):
            return (
                AnswerType.LIST.value,
                0.90,
                "Hỏi Top K hoặc liệt kê danh sách nhiều đối tượng/giá trị theo thứ tự.",
            )

        # Priority 6: String (single name/code)
        if RE_STRING.search(folded) and not re.search(r"\b(bao nhieu|bnhiu|tong|may|so don|so tien)\b", folded):
            return (
                AnswerType.STRING.value,
                0.88,
                "Hỏi đích danh một thực thể (tên sản phẩm, khách hàng, nhân viên).",
            )

        # Priority 7: Default numeric
        if re.search(r"\b(" + _HOW_MUCH + r"|tong|tong cong|gia tri|so tien|doanh thu|dthu|don|ly|cuc|cay)\b", folded):
            return (
                AnswerType.NUMBER.value,
                0.90,
                "Hỏi số tiền, số lượng, hoặc số đếm (number).",
            )

        # Fallback numeric with lower confidence
        return (
            AnswerType.NUMBER.value,
            0.65,
            "Mặc định suy đoán là số đo lường (number) dựa trên ngữ cảnh chung.",
        )

    @classmethod
    def _detect_domain(cls, folded: str) -> str:
        if re.search(r"\b(no|cong no|tra gop|gop|chua gop|thu no)\b", folded):
            return DataDomain.DEBT.value
        if re.search(r"\b(ton kho|ton|kho|xuat kho|nhap kho|het hang)\b", folded):
            return DataDomain.INVENTORY.value
        if re.search(r"\b(nhap hang|phieu nhap|nha cung cap|ncc|gia von|mua vao)\b", folded):
            return DataDomain.PURCHASE_COST.value
        if re.search(r"\b(nhan vien|nv|tho|hue hong|hoa hong|ca sang|ca chieu|tien cong|luong)\b", folded):
            return DataDomain.EMPLOYEE.value
        if re.search(r"\b(khach hang|khach|so khach|khach quay lai)\b", folded) and not re.search(r"\b(ban|doanh thu)\b", folded):
            return DataDomain.CUSTOMER.value
        if re.search(r"\b(gia ban|doi gia|chiet khau|khuyen mai|voucher|giam gia)\b", folded):
            return DataDomain.PRICING_DISCOUNT.value
        if re.search(r"\b(thu chi|tien mat|so quy|loi nhuan)\b", folded):
            return DataDomain.CASHFLOW.value
        if re.search(r"\b(doanh thu|dthu|tien ban|ban chay|ban duoc|ban ra|don hang|don|ly|chai|lon|cay|goi)\b", folded):
            return DataDomain.SALES.value
        return DataDomain.GENERAL.value

    @classmethod
    def _detect_intent(cls, folded: str, expected_type: str) -> str:
        if expected_type == AnswerType.BOOLEAN.value:
            return OperationIntent.TREND_VERIFY.value
        if expected_type == AnswerType.TABLE.value:
            return OperationIntent.BREAKDOWN.value
        if re.search(r"\b(hon hay kem.*%|tang truong|so cung ky|thay doi.*%)\b", folded):
            return OperationIntent.COMPARISON_GROWTH.value
        if re.search(r"\b(hon hay kem|chenh lech|nhieu hon.*tien|it hon.*tien)\b", folded):
            return OperationIntent.COMPARISON_DIFF.value
        if re.search(r"\b(top \d+|\d+ (mat hang|mon|khach).*chay nhat)\b", folded):
            return OperationIntent.RANKING_TOP_K.value
        if re.search(r"\b(nhieu nhat|cao nhat|lon nhat|chay nhat|ban chay nhat|dat nhat)\b", folded):
            return OperationIntent.RANKING_ARGMAX.value
        if re.search(r"\b(it nhat|thap nhat|ban cham nhat|e nhat|re nhat)\b", folded):
            return OperationIntent.RANKING_ARGMIN.value
        if re.search(r"\b(so sanh.*xem (thang|ngay) nao)\b", folded):
            return OperationIntent.COMPARISON_WHICH.value
        if re.search(r"\b(liet ke|lan luot|moi thang)\b", folded):
            return OperationIntent.BREAKDOWN.value
        return OperationIntent.AGGREGATION.value

    @classmethod
    def _detect_measure(cls, folded: str, domain: str) -> str:
        if "phan tram" in folded or "ti le" in folded or "ty le" in folded or "%" in folded:
            return "percentage_rate"
        if domain == DataDomain.DEBT.value:
            return "debt_balance_vnd"
        if domain == DataDomain.EMPLOYEE.value:
            if "hue hong" in folded or "hoa hong" in folded or "luong" in folded or "tien" in folded:
                return "commission_salary_vnd"
            return "employee_order_count"
        if re.search(r"\b(so don|may don|bao nhieu don|don hang)\b", folded):
            return "order_count"
        if re.search(r"\b(so khach|may khach|bao nhieu khach)\b", folded):
            return "customer_count"
        if re.search(r"\b(bao nhieu ly|may cay|bao nhieu goi|bao nhieu hop|so luong|so ly)\b", folded):
            return "item_quantity"
        if re.search(r"\b(doanh thu|dthu|tien ban|tien|gia tri|chi phi|gia von)\b", folded):
            return "revenue_vnd"
        return "general_metric"

    @classmethod
    def _detect_temporal(cls, folded: str, raw_lower: str) -> tuple[str, bool]:
        # Relative keywords
        is_relative = bool(
            re.search(
                r"\b(hom nay|hnay|hom ni|bua nay|tuan nay|tuan roi|thang nay|thang roi|nam nay|nam ngoai|tu dau thang|tu dau nam)\b",
                folded,
            )
        )

        # Grain
        if re.search(r"\b(hom nay|hnay|hom ni|bua nay|ngay \d+|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})\b", folded):
            return TemporalGrain.DAY.value, is_relative
        if re.search(r"\b(tuan nay|tuan roi|tuan)\b", folded):
            return TemporalGrain.WEEK.value, is_relative
        if re.search(r"\b(thang nay|thang roi|thang \d+|th\d+|t\d+/\d{2,4}|\d{1,2}/\d{2,4})\b", folded):
            return TemporalGrain.MONTH.value, is_relative
        if re.search(r"\b(quy \d+|quy)\b", folded):
            return TemporalGrain.QUARTER.value, is_relative
        if re.search(r"\b(nam nay|nam ngoai|nam \d{4})\b", folded):
            return TemporalGrain.YEAR.value, is_relative
        if re.search(r"\b(tu.*den|tu.*toi|khoang)\b", folded):
            return TemporalGrain.RANGE.value, is_relative
        if re.search(r"\b(den het|tu truoc den nay|toan bo)\b", folded):
            return TemporalGrain.ALL_TIME.value, is_relative
        return TemporalGrain.NONE.value, is_relative

    @classmethod
    def _determine_output_shape(cls, answer_type: str, measure: str) -> tuple[str, str]:
        skeleton = format_skeleton(answer_type, measure, "")
        if answer_type == AnswerType.NUMBER.value:
            if "vnd" in measure or "revenue" in measure or "cost" in measure or "debt" in measure:
                return "integer_vnd", skeleton
            if "count" in measure:
                return "integer_count", skeleton
            return "decimal_2dp", skeleton
        if answer_type == AnswerType.PERCENT.value:
            return "percent_2dp", skeleton
        if answer_type == AnswerType.STRING.value:
            return "exact_entity_name", skeleton
        if answer_type == AnswerType.DATE.value:
            return "iso_date", skeleton
        if answer_type == AnswerType.BOOLEAN.value:
            return "json_boolean", skeleton
        if answer_type == AnswerType.LIST.value:
            return "ordered_json_array", skeleton
        if answer_type == AnswerType.TABLE.value:
            return "entity_value_table", skeleton
        if answer_type == AnswerType.UNANSWERABLE.value:
            return "unanswerable_object", skeleton
        return "abstain_object", skeleton

    @classmethod
    def _assess_risk(
        cls, raw_question: str, folded: str, answer_type: str, confidence: float
    ) -> tuple[float, list[str]]:
        notes: list[str] = []
        base_risk = 1.0 - confidence

        # Check for missing diacritics
        if raw_question.lower() == remove_vietnamese_diacritics(raw_question).lower() and len(raw_question) > 15:
            notes.append("Câu hỏi không có dấu tiếng Việt (ambiguous phrasing).")
            base_risk += 0.10

        # Check for teencode
        if re.search(r"\b(bn|bnhiu|z|mik|dthu|hok|ko|th\d+)\b", raw_question.lower()):
            notes.append("Chứa từ viết tắt teencode.")
            base_risk += 0.05

        # Rare answer types carry higher penalty risk if mistaken
        if answer_type in (AnswerType.TABLE.value, AnswerType.BOOLEAN.value):
            notes.append("Định dạng hiếm (table/boolean), cần kiểm tra kỹ.")

        risk_score = round(min(1.0, max(0.0, base_risk)), 2)
        return risk_score, notes
