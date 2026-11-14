"""Regex answer-type signal for the calibrator (answer-path ticket 13). Questions written for the test."""

import unittest

from datamate.query.question_shape import expected_answer_type, type_agrees


class TestExpectedAnswerType(unittest.TestCase):
    CASES = {
        "Doanh thu tháng 3/2025 là bao nhiêu?": "number",
        "thang nay ban dc bn ly": "number",
        "Tháng 4 tỉ lệ đơn huỷ là bao nhiêu phần trăm?": "percent",
        "Nhóm đồ uống chiếm bao nhiêu doanh thu tháng 2?": "percent",
        "Ngày nào trong tháng 5 doanh thu cao nhất?": "date",
        "Mặt hàng nào bán chạy nhất tuần trước?": "string",
        "tháng 1 ai mua nhiều tiền nhất": "string",
        "Top 3 khách chi tiêu nhiều nhất tháng 6 là ai?": "list",
        "tháng 3 2026 5 khách nào mua nhiều nhất": "list",
        "liệt kê 3 mặt hàng bán chạy nhất": "list",
        "Doanh thu 3 tháng 4, 5, 6 có tăng liên tục không?": "boolean",
        "dthu thang sau co luon cao hon thang truoc ko": "boolean",
        "Cho bảng 3 khách còn nợ nhiều nhất kèm số tiền còn nợ": "table",
    }

    def test_wording_to_type(self):
        for question, expected in self.CASES.items():
            with self.subTest(question=question):
                self.assertEqual(expected_answer_type(question), expected)

    def test_a_date_or_year_is_not_a_count(self):
        self.assertEqual(expected_answer_type("tháng 3 2026 hàng nước ép thu về bao nhiêu tiền"), "number")
        self.assertEqual(expected_answer_type("ngày 09 08 2025 bán bao nhiêu ly"), "number")

    def test_no_opinion_without_a_pattern(self):
        self.assertIsNone(expected_answer_type("xin chào cửa hàng"))


class TestTypeAgrees(unittest.TestCase):
    def test_agree_disagree_and_no_opinion(self):
        self.assertEqual(type_agrees("Doanh thu tháng 3 là bao nhiêu?", "number"), 1.0)
        self.assertEqual(type_agrees("Doanh thu tháng 3 là bao nhiêu?", "list"), 0.0)
        self.assertIsNone(type_agrees("xin chào", "number"))
        self.assertIsNone(type_agrees("Doanh thu tháng 3 là bao nhiêu?", "unanswerable"))
        self.assertIsNone(type_agrees("Doanh thu tháng 3 là bao nhiêu?", "abstain"))


if __name__ == "__main__":
    unittest.main()
