"""Type-Agreement, Sanity, and Domain Gating (answer-path tickets 33 & 36).

In Zalo AI Challenge 2026, format errors and incorrect answers are penalised with -1 point,
while voluntary abstains score 0 points. When an executed answer fundamentally contradicts the
shape or format requested by the question (e.g. question asks for an ordered list or percentage,
but model produced a single scalar revenue amount in VND), submitting that answer guarantees a -1
penalty.

Similarly, questions on subjective traits (Rulebook §7), measure substitutions (asking for revenue
when shop has no revenue data, or answering 27 VND using order count), or missing domain dimensions
(e.g. employee questions when shop has no employee tracking) guarantee -1 penalties.

This gate intercepts these irreconcilable conflicts and corrupted outputs, safely converting them
to an abstain.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, cast

from datamate.core.text import fold
from datamate.query.question_shape import expected_answer_type

SUBJECTIVE_PATTERNS = (
    re.compile(r'\b(nhiet tinh|cham chi|than thien|vui ve|chu dao|de thuong|de chiu|dang yeu)\b', re.I),
    re.compile(r'\b(kho tinh nhat|khach.{0,10}kho tinh|ai.{0,10}kho tinh)\b', re.I),
    re.compile(r'\b(uy tin nhat|tiem nang nhat)\b', re.I),
    re.compile(r'\b(so thich|chieu cao|can nang|ngoai hinh|tinh cach)\b', re.I),
    re.compile(r'\b(yeu thich nhat|thich nhat)\b', re.I),
    # being liked or pleasant is not in any sales file (answer-path 42: "Ai được khách quý mến nhất?")
    re.compile(r'\b(quy men|yeu men|duoc long|de men|hop tinh|vui tinh|tot bung|dep nhat|xinh nhat)\b', re.I),
)

MONEY_PATTERN = re.compile(
    r'\b(tien|doanh thu|dthu|doanh so|tien ban|tien hang|thu ve|thu nhap|tong thu|hoa hong|hue hong)\b|'
    r'\b(bao nhieu tien|may dong|bao dong|nhieu tien nhat|it tien nhat)\b',
    re.I,
)

COUNT_PATTERN = re.compile(
    r'\b(bao nhieu|may|bn|dem|dem gium|dem dum).{0,15}(don|dong|dh|luot|lan|phieu|khach|sp|san pham|mat hang)\b',
    re.I,
)

EMPLOYEE_PATTERN = re.compile(
    r'\b(nhan vien|tho|hoa hong|hue hong|ca lam|luong|thuong|tien cong)\b',
    re.I,
)

DEBT_PATTERN = re.compile(
    r'\b(cong no|con no|no xau|tra no|ghi no|so no|no dong|chua tra|tra bot)\b',
    re.I,
)

COST_PROFIT_PATTERN = re.compile(
    r'\b(lai gop|loi nhuan|gia von|tien von|nhap binh quan|gia nhap)\b',
    re.I,
)

GENDER_PATTERN = re.compile(
    r'\b(khach nam|khach nu|nam mua|nu mua|gioi tinh|phu nu|dan ong)\b',
    re.I,
)

CANCEL_REASON_PATTERN = re.compile(
    r'\b(ly do huy|ly do tra|vi giao tre|tai sao huy)\b',
    re.I,
)

CUSTOMER_GROUP_PATTERN = re.compile(
    r'\b(nhom than thiet|khach vip|hang khach|phan hang|nhom khach)\b',
    re.I,
)

# Regex to strip disambiguation suffixes (phone numbers, IDs) from display names (Rulebook §9, ticket 43)
_PHONE_OR_CODE_SUFFIX = re.compile(
    r"\s*(\([\d\s\.\-]+\)|[-\–]\s*[\d\s\.\-]+|\b\d{9,11}\b)\s*$",
    re.IGNORECASE,
)


def strip_entity_disambiguation(val: Any) -> Any:
    """Strip phone numbers or ID suffixes appended for entity disambiguation (Rulebook §9, ticket 43)."""
    if isinstance(val, str):
        return _PHONE_OR_CODE_SUFFIX.sub("", val).strip()
    if isinstance(val, list):
        return [strip_entity_disambiguation(x) if isinstance(x, str) else x for x in val]
    if isinstance(val, dict) and "rows" in val:
        return {
            "columns": val.get("columns"),
            "rows": [
                [strip_entity_disambiguation(cell) if isinstance(cell, str) else cell for cell in row]
                for row in val["rows"]
            ],
        }
    return val


def is_subjective_question(question: str) -> bool:
    """Return True if question asks for subjective sentiment/personality (Rulebook §7)."""
    fq = fold(question)
    return any(p.search(fq) for p in SUBJECTIVE_PATTERNS)


def is_money_question(question: str) -> bool:
    """Return True if question asks for money/revenue amount."""
    return bool(MONEY_PATTERN.search(fold(question)))


def is_count_question(question: str) -> bool:
    """Return True if question explicitly asks for a count of orders, items, or entities."""
    return bool(COUNT_PATTERN.search(fold(question)))


def is_employee_question(question: str) -> bool:
    """Return True if question asks about employee / mechanic / commission."""
    return bool(EMPLOYEE_PATTERN.search(fold(question)))


def is_debt_question(question: str) -> bool:
    """Return True if question asks about debt / loan / credit."""
    return bool(DEBT_PATTERN.search(fold(question)))


def is_cost_profit_question(question: str) -> bool:
    """Return True if question asks for gross profit, cost of goods, or purchase price."""
    return bool(COST_PROFIT_PATTERN.search(fold(question)))


def is_gender_question(question: str) -> bool:
    """Return True if question asks for customer gender breakdown."""
    return bool(GENDER_PATTERN.search(fold(question)))


def is_cancel_reason_question(question: str) -> bool:
    """Return True if question asks for cancellation or return reason."""
    return bool(CANCEL_REASON_PATTERN.search(fold(question)))


def is_customer_group_question(question: str) -> bool:
    """Return True if question asks for customer loyalty group or tier."""
    return bool(CUSTOMER_GROUP_PATTERN.search(fold(question)))


# Outputs that sum or count over a filtered set: an exact 0 there almost always means the filter matched no
# row (a missed or wrong entity, a value or attribute the shop does not have), not a true zero. On the 3,000
# train questions 49 such zeros were wrong and 1 right (answer-path 41). A change (`compare`) of 0 is legitimate.
ZERO_SUSPECT_OUTPUTS = frozenset({"value", "share_of_total", "having_count"})


@dataclass(frozen=True, slots=True)
class GateDecision:
    keep: bool
    reason: str | None = None
    sanitized_value: Any = None


def check_answer_gate(
    question: str,
    answer_type: str,
    value: Any,
    *,
    available_measures: Sequence[str] | None = None,
    available_dimensions: Sequence[str] | None = None,
    measure: str | None = None,
    output: str | None = None,
) -> GateDecision:
    """Evaluate whether an answer passes the type agreement, sanity, and domain capability checks.

    Returns ``GateDecision(keep=True, ...)`` if acceptable, or ``GateDecision(keep=False, reason=...)``
    to indicate the answer should be converted to an abstain.
    """
    if answer_type in ("abstain", "unanswerable"):
        return GateDecision(keep=True, sanitized_value=value)

    # 1. Sanity check: null/NaN values
    if value is None:
        return GateDecision(keep=False, reason="null_value")

    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return GateDecision(keep=False, reason="nan_or_inf_value")

    if (output in ZERO_SUSPECT_OUTPUTS and answer_type in ("number", "percent")
            and isinstance(value, (int, float)) and not isinstance(value, bool) and value == 0):
        return GateDecision(keep=False, reason=f"zero_total: {output} is 0, the filter likely matched nothing")

    sanitized_val = value
    if answer_type == "string":
        sval = str(value).strip()
        if not sval or sval.lower() in ("null", "none"):
            return GateDecision(keep=False, reason="empty_or_null_string")
        sanitized_val = strip_entity_disambiguation(sval)

    if answer_type == "list":
        if not isinstance(value, list) or len(value) == 0:
            return GateDecision(keep=False, reason="empty_or_invalid_list")
        if all(x is None or str(x).strip().lower() in ("null", "none", "") for x in value):
            return GateDecision(keep=False, reason="all_null_list_elements")
        sanitized_val = strip_entity_disambiguation(value)

    if answer_type == "table":
        if not isinstance(value, dict) or "columns" not in value or "rows" not in value:
            return GateDecision(keep=False, reason="invalid_table_structure")
        rows = value.get("rows")
        if not isinstance(rows, list) or len(rows) == 0:
            return GateDecision(keep=False, reason="empty_table_rows")
        # Check if entity column (first column in each row) is entirely null or string 'None'
        if all(r[0] is None or str(r[0]).strip().lower() in ("none", "null", "") for r in rows):
            return GateDecision(keep=False, reason="table_entity_all_null")
        sanitized_val = strip_entity_disambiguation(value)

    # 2. Subjective Query Interception (Rulebook §7)
    if is_subjective_question(question):
        return GateDecision(keep=False, reason="subjective_query_unanswerable")

    # 3. Domain Capability & Measure Substitution Checks
    fq = fold(question)
    asking_money = is_money_question(question) and not is_count_question(question)

    if asking_money:
        # If shop has no revenue measures, it cannot compute money/revenue
        if available_measures is not None and not any(m in available_measures for m in ("doanh_thu", "revenue", "line_amount")):
            return GateDecision(keep=False, reason="shop_lacks_revenue_measure")

        # If a count measure was substituted
        if measure in ("so_don", "so_luong", "so_khach_hang"):
            if answer_type == "number" and isinstance(value, (int, float)) and abs(value) < 10000:
                return GateDecision(keep=False, reason=f"measure_substitution: asked for money but got small count {value}")
            if answer_type == "percent":
                return GateDecision(keep=False, reason=f"measure_substitution: asked for revenue % but used count measure {measure}")
            if answer_type == "string" and ("hoa hong" in fq or "nhieu tien" in fq):
                return GateDecision(keep=False, reason="measure_substitution: string returned for money/commission query")

    # Employee Dimension Check
    if is_employee_question(question):
        if available_dimensions is not None and "nhan_vien" not in available_dimensions:
            return GateDecision(keep=False, reason="shop_lacks_employee_dimension")

    # Debt Measure Check
    if is_debt_question(question):
        if available_measures is not None and not any(m in available_measures for m in ("con_no", "tra_no", "no_them", "so_khach_no")):
            return GateDecision(keep=False, reason="shop_lacks_debt_measure")

    # Cost / Profit Measure Check (Ticket 45: Safe Abstain)
    if is_cost_profit_question(question):
        if available_measures is not None and not any(m in available_measures for m in ("gia_von", "lai_gop", "loi_nhuan", "gia_nhap", "tien_von")):
            return GateDecision(keep=False, reason="shop_lacks_cost_profit_measure")

    # Gender Dimension Check (Ticket 45: Safe Abstain)
    if is_gender_question(question):
        if available_dimensions is not None and not any(d in available_dimensions for d in ("gioi_tinh", "gender")):
            return GateDecision(keep=False, reason="shop_lacks_gender_dimension")

    # Cancellation Reason Check (Ticket 45: Safe Abstain)
    if is_cancel_reason_question(question):
        if available_dimensions is not None and not any(d in available_dimensions for d in ("ly_do_huy", "ly_do", "cancel_reason")):
            return GateDecision(keep=False, reason="shop_lacks_cancel_reason_dimension")

    # Customer Group Check (Ticket 45: Safe Abstain)
    if is_customer_group_question(question):
        if available_dimensions is not None and not any(d in available_dimensions for d in ("nhom_khach_hang", "nhom_khach", "customer_group")):
            return GateDecision(keep=False, reason="shop_lacks_customer_group_dimension")

    # 4. Type-Agreement Check against question wording
    expected = expected_answer_type(question)
    if expected is None:
        # No strong syntactic opinion from wording
        return GateDecision(keep=True, sanitized_value=sanitized_val)

    # Expected LIST but produced scalar number or string
    if expected == "list" and answer_type in ("number", "string"):
        return GateDecision(keep=False, reason=f"type_mismatch: expected list but got {answer_type}")

    # Expected PERCENT but produced a large currency / count number
    if expected == "percent" and answer_type == "number":
        try:
            num = float(cast(Any, value))
            if abs(num) > 500:
                # Almost certainly a raw revenue amount in VND, not a percentage
                return GateDecision(keep=False, reason=f"type_mismatch: expected percent but got large number {value}")
        except (ValueError, TypeError):
            pass

    # Expected STRING (e.g. asking for customer/product name) but produced number
    if expected == "string" and answer_type == "number":
        return GateDecision(keep=False, reason="type_mismatch: expected string entity but got number")

    # Expected BOOLEAN but produced number, string or list
    if expected == "boolean" and answer_type != "boolean":
        return GateDecision(keep=False, reason=f"type_mismatch: expected boolean but got {answer_type}")

    # Expected TABLE but produced non-table
    if expected == "table" and answer_type != "table":
        return GateDecision(keep=False, reason=f"type_mismatch: expected table but got {answer_type}")

    return GateDecision(keep=True, sanitized_value=sanitized_val)
