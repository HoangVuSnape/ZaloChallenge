"""Classification taxonomy conforming to Zalo AI Challenge 2026 DataMate.

Defines answer formats, data domains, intents, and answer skeletons based on
Evaluation.md, Data.md, and rulebook.md.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class AnswerType(str, Enum):
    """Evaluation.md answer types."""
    NUMBER = "number"          # Integer VND or float rounded to 2 decimal places
    PERCENT = "percent"        # Number in percent, 2 dp, e.g. -12.45 or 2.08 (NOT -0.1245)
    STRING = "string"          # Exact name/code as in database
    DATE = "date"              # "YYYY-MM-DD" or "YYYY-MM"
    BOOLEAN = "boolean"        # true / false
    LIST = "list"              # Ordered JSON array: ["A", "B"] or [100, 200]
    TABLE = "table"            # {"columns": [...], "rows": [[...]]}
    UNANSWERABLE = "unanswerable"  # Data lacks info per rulebook §7
    ABSTAIN = "abstain"        # Voluntary refusal when confidence <= 0.5


class DataDomain(str, Enum):
    """Domain of business data required to answer the question."""
    SALES = "sales"                        # Doanh thu, đơn hàng, hóa đơn, sản phẩm bán lẻ
    INVENTORY = "inventory"                # Tồn kho, số lượng tồn, xuất/nhập kho
    DEBT = "debt"                          # Công nợ khách hàng, hợp đồng trả góp, nợ còn lại
    PURCHASE_COST = "purchase_cost"        # Nhập hàng từ NCC, giá vốn, hóa đơn mua
    CUSTOMER = "customer"                  # Khách hàng, số lượng khách mua, khách quay lại
    EMPLOYEE = "employee"                  # Nhân viên, thợ, ca làm việc, hoa hồng / huê hồng
    PRICING_DISCOUNT = "pricing_discount"  # Giá bán, đổi giá, chiết khấu, voucher
    CASHFLOW = "cashflow"                  # Thu chi, sổ quỹ, dòng tiền
    GENERAL = "general"                    # Tổng quan hoạt động kinh doanh


class OperationIntent(str, Enum):
    """Operation needed to produce the answer."""
    AGGREGATION = "aggregation"            # sum, avg, count, min, max
    RANKING_ARGMAX = "ranking_argmax"      # top 1 nhiều nhất, cao nhất, bán chạy nhất
    RANKING_ARGMIN = "ranking_argmin"      # top 1 ít nhất, thấp nhất, bán chậm nhất
    RANKING_TOP_K = "ranking_top_k"        # top N (top 3, top 5...)
    RANKING_BOTTOM_K = "ranking_bottom_k"  # N mặt hàng / khách thấp nhất
    COMPARISON_GROWTH = "comparison_growth"# hơn kém mấy %, tăng trưởng so cùng kỳ (%)
    COMPARISON_DIFF = "comparison_diff"    # chênh lệch số tuyệt đối (tiền, lượng)
    COMPARISON_WHICH = "comparison_which"  # so sánh cái nào hơn -> trả về tên/thời điểm
    TREND_VERIFY = "trend_verify"          # có tăng/giảm liên tục không -> boolean
    BREAKDOWN = "breakdown"                # theo từng nhóm/đối tượng -> table hoặc list
    LOOKUP = "lookup"                      # tra cứu thuộc tính cụ thể


class TemporalGrain(str, Enum):
    """Time granularity specified or implied by the question."""
    DAY = "day"                            # Ngày cụ thể hoặc hôm nay / hôm qua
    WEEK = "week"                          # Tuần này, tuần rồi
    MONTH = "month"                        # Tháng này, tháng 6/2025
    QUARTER = "quarter"                    # Quý
    YEAR = "year"                          # Năm nay, năm 2025
    RANGE = "range"                        # Khoảng từ ngày A đến ngày B
    ALL_TIME = "all_time"                  # Toàn bộ lịch sử / lũy kế đến nay
    NONE = "none"                          # Không có mốc thời gian


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    """Complete prediction of a query's data classification and answer shape."""
    id: str
    business_id: str
    question: str
    as_of_date: str

    # Answer type prediction
    expected_answer_type: str              # One of AnswerType values
    confidence: float                      # 0.0 to 1.0

    # Business data classification
    data_domain: str                       # One of DataDomain values
    operation_intent: str                  # One of OperationIntent values
    target_measure: str                    # e.g. "revenue", "quantity", "order_count", "debt_amount"
    
    # Temporal scope
    temporal_grain: str                    # One of TemporalGrain values
    is_relative_time: bool                 # Uses words like "hôm nay", "tuần này", "tháng rồi"
    
    # Format and skeleton prediction
    output_format_rule: str                # e.g. "integer_vnd", "decimal_2dp", "exact_name", "iso_date"
    predicted_answer_skeleton: str         # Structural example of expected answer
    
    # Unanswerable / Risk signals
    is_likely_unanswerable: bool           # True if question appears outside data capabilities
    unanswerable_reason: str | None        # Explanation if likely unanswerable
    risk_score: float                      # Estimated risk of being wrong (0.0 = very safe, 1.0 = high risk)
    risk_notes: list[str] = field(default_factory=list)

    # Execution provenance
    classifier_source: str = "rule"        # "rule", "api:model_name", "hybrid"
    reasoning: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert to dict with nested structure for clean JSON serialization."""
        data = asdict(self)
        return data


def format_skeleton(answer_type: str, measure: str, intent: str) -> str:
    """Generate structural representation of expected answer for human understanding."""
    if answer_type == AnswerType.NUMBER.value:
        if "revenue" in measure or "money" in measure or "cost" in measure or "debt" in measure or "tien" in measure or "luong" in measure:
            return "<integer_vnd>"
        if "count" in measure or "so_don" in measure or "so_khach" in measure:
            return "<integer_count>"
        return "<float_2dp>"
    if answer_type == AnswerType.PERCENT.value:
        return "<float_2dp> %"
    if answer_type == AnswerType.STRING.value:
        return "\"<exact_entity_name_or_code>\""
    if answer_type == AnswerType.DATE.value:
        return "\"YYYY-MM-DD\" hoặc \"YYYY-MM\""
    if answer_type == AnswerType.BOOLEAN.value:
        return "true | false"
    if answer_type == AnswerType.LIST.value:
        if "money" in measure or "revenue" in measure:
            return "[<integer_vnd_1>, <integer_vnd_2>, ...]"
        return "[\"<entity_1>\", \"<entity_2>\", ...]"
    if answer_type == AnswerType.TABLE.value:
        return "{\"columns\": [\"<entity_col>\", \"<measure_col>\"], \"rows\": [[\"<name>\", <number>]]}"
    if answer_type == AnswerType.UNANSWERABLE.value:
        return "{\"type\": \"unanswerable\", \"reason\": \"<lý do thiếu dữ liệu>\"}"
    if answer_type == AnswerType.ABSTAIN.value:
        return "{\"type\": \"abstain\"}"
    return "<unknown>"
