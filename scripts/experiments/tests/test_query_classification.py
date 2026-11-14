"""Unit tests for the query classification pipeline (ticket / dev tool).

Tests the rule classifier across all 8 competition types, format skeletons,
domain detection, and pipeline resume behavior.
"""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.experiments.query_classification.llm_classifier import (
    CLASSIFIER_SYSTEM_PROMPT,
    LLMClassifier,
    LLMSettings,
)
from scripts.experiments.query_classification.pipeline import run_pipeline
from scripts.experiments.query_classification.rule_classifier import RuleClassifier
from scripts.experiments.query_classification.taxonomy import (
    AnswerType,
    DataDomain,
    OperationIntent,
    format_skeleton,
)


class TestQueryClassification(unittest.TestCase):
    def test_expected_answer_types(self) -> None:
        # Table
        res_tbl = RuleClassifier.classify(
            "q_1", "biz_1", "cho bảng 5 khách nợ nhiều nhất kèm số tiền còn nợ", "2026-01-01"
        )
        self.assertEqual(res_tbl.expected_answer_type, AnswerType.TABLE.value)
        self.assertEqual(res_tbl.data_domain, DataDomain.DEBT.value)
        self.assertIn("columns", res_tbl.predicted_answer_skeleton)

        # Boolean
        res_bool = RuleClassifier.classify(
            "q_2", "biz_1", "Doanh thu có tăng liên tục qua 3 tháng 12/2025, 1/2026, 2/2026 không?", "2026-03-01"
        )
        self.assertEqual(res_bool.expected_answer_type, AnswerType.BOOLEAN.value)
        self.assertEqual(res_bool.operation_intent, OperationIntent.TREND_VERIFY.value)
        self.assertEqual(res_bool.predicted_answer_skeleton, "true | false")

        # Percent
        res_pct = RuleClassifier.classify(
            "q_3", "biz_1", "tỉ lệ huỷ đơn tháng 6/2025 là nhiêu %", "2026-07-01"
        )
        self.assertEqual(res_pct.expected_answer_type, AnswerType.PERCENT.value)
        self.assertEqual(res_pct.output_format_rule, "percent_2dp")
        self.assertIn("%", res_pct.predicted_answer_skeleton)

        # Date
        res_date = RuleClassifier.classify(
            "q_4", "biz_1", "Doanh thu ngày nào cao nhất trong tháng 7 năm 2026?", "2026-08-01"
        )
        self.assertEqual(res_date.expected_answer_type, AnswerType.DATE.value)
        self.assertIn("YYYY-MM-DD", res_date.predicted_answer_skeleton)

        # List
        res_list = RuleClassifier.classify(
            "q_5", "biz_1", "3 mặt hàng bán chạy nhất tuần này là những mặt hàng nào?", "2026-08-01"
        )
        self.assertEqual(res_list.expected_answer_type, AnswerType.LIST.value)
        self.assertEqual(res_list.operation_intent, OperationIntent.RANKING_TOP_K.value)

        # String
        res_str = RuleClassifier.classify(
            "q_6", "biz_1", "thang 6/2025 hang nao chay nhat", "2026-07-01"
        )
        self.assertEqual(res_str.expected_answer_type, AnswerType.STRING.value)
        self.assertEqual(res_str.predicted_answer_skeleton, "\"<exact_entity_name_or_code>\"")

        # Number VND
        res_num = RuleClassifier.classify(
            "q_7", "biz_1", "Rieng ngay hom nay doanh thu quan la bao nhieu?", "2026-05-01"
        )
        self.assertEqual(res_num.expected_answer_type, AnswerType.NUMBER.value)
        self.assertEqual(res_num.output_format_rule, "integer_vnd")
        self.assertEqual(res_num.predicted_answer_skeleton, "<integer_vnd>")

        # Unanswerable
        res_unans = RuleClassifier.classify(
            "q_8", "biz_1", "cửa hàng có mấy khách nhà ở đường Hai Bà Trưng", "2026-05-01"
        )
        self.assertEqual(res_unans.expected_answer_type, AnswerType.UNANSWERABLE.value)
        self.assertTrue(res_unans.is_likely_unanswerable)
        self.assertIn("unanswerable", res_unans.predicted_answer_skeleton)

    def test_domain_detection(self) -> None:
        q_debt = RuleClassifier.classify("q_d", "b", "Đến nay các hợp đồng trả góp còn nợ bao nhiêu?", "2026-01-01")
        self.assertEqual(q_debt.data_domain, DataDomain.DEBT.value)

        q_emp = RuleClassifier.classify("q_e", "b", "Tháng 8 thợ Tuấn nhận được bao nhiêu tiền huê hồng?", "2026-09-01")
        self.assertEqual(q_emp.data_domain, DataDomain.EMPLOYEE.value)

        q_inv = RuleClassifier.classify("q_i", "b", "Mặt hàng nào hiện đang tồn kho nhiều nhất?", "2026-01-01")
        self.assertEqual(q_inv.data_domain, DataDomain.INVENTORY.value)

        q_pur = RuleClassifier.classify("q_p", "b", "Tổng tiền nhập hàng từ nhà cung cấp tháng này?", "2026-01-01")
        self.assertEqual(q_pur.data_domain, DataDomain.PURCHASE_COST.value)

    def test_format_skeleton(self) -> None:
        self.assertEqual(format_skeleton(AnswerType.NUMBER.value, "revenue_vnd", ""), "<integer_vnd>")
        self.assertEqual(format_skeleton(AnswerType.NUMBER.value, "order_count", ""), "<integer_count>")
        self.assertEqual(format_skeleton(AnswerType.PERCENT.value, "rate", ""), "<float_2dp> %")
        self.assertEqual(format_skeleton(AnswerType.BOOLEAN.value, "", ""), "true | false")
        self.assertEqual(format_skeleton(AnswerType.ABSTAIN.value, "", ""), "{\"type\": \"abstain\"}")

    def test_pipeline_execution_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            input_file = tmp_path / "questions.jsonl"
            sample_rows = [
                {"id": "q_1", "business_id": "b1", "question": "doanh thu thang 5 la bao nhieu", "as_of_date": "2026-06-01"},
                {"id": "q_2", "business_id": "b1", "question": "ti le huy don may %", "as_of_date": "2026-06-01"},
                {"id": "q_3", "business_id": "b1", "question": "3 mon chay nhat tuan nay", "as_of_date": "2026-06-01"},
            ]
            with input_file.open("w", encoding="utf-8") as f:
                for r in sample_rows:
                    f.write(json.dumps(r) + "\n")

            out_dir = tmp_path / "output"

            # 1. First run with limit 2
            run_pipeline(input_path=input_file, output_dir=out_dir, mode="rule", limit=2)
            out_jsonl = out_dir / "classified_questions.jsonl"
            self.assertTrue(out_jsonl.is_file())

            with out_jsonl.open(encoding="utf-8") as f:
                lines = [json.loads(line) for line in f if line.strip()]
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0]["id"], "q_1")
            self.assertEqual(lines[1]["id"], "q_2")

            # 2. Second run without limit to resume
            run_pipeline(input_path=input_file, output_dir=out_dir, mode="rule", resume=True)
            with out_jsonl.open(encoding="utf-8") as f:
                lines_resumed = [json.loads(line) for line in f if line.strip()]
            self.assertEqual(len(lines_resumed), 3)
            self.assertEqual(lines_resumed[2]["id"], "q_3")

            # Check summary report was written
            summary_file = out_dir / "summary.json"
            self.assertTrue(summary_file.is_file())
            summary = json.loads(summary_file.read_text(encoding="utf-8"))
            self.assertEqual(summary["total_questions"], 3)
            self.assertIn("number", summary["answer_type_distribution"])
            self.assertIn("percent", summary["answer_type_distribution"])
            self.assertIn("list", summary["answer_type_distribution"])


if __name__ == "__main__":
    unittest.main()
