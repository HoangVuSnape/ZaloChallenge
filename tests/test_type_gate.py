"""Unit tests for Type-Agreement and Sanity Gate (answer-path ticket 33)."""

import unittest

from datamate.query.type_gate import check_answer_gate


class TestTypeGate(unittest.TestCase):
    def test_keeps_valid_number(self):
        dec = check_answer_gate("Doanh thu tháng 3/2026 là bao nhiêu?", "number", 15000000)
        self.assertTrue(dec.keep)
        self.assertEqual(dec.sanitized_value, 15000000)

    def test_blocks_number_when_list_expected(self):
        # "lần lượt là bao nhiêu" -> expects list
        dec = check_answer_gate("Dthu 3 tháng 7, 8, 9/2025 lần lượt là bnhiu?", "number", 5000000)
        self.assertFalse(dec.keep)
        self.assertIn("type_mismatch", dec.reason)

    def test_blocks_large_number_when_percent_expected(self):
        # "chiếm bao nhiêu %" -> expects percent, but got 28,000,000 VND
        dec = check_answer_gate("Tháng này thuốc kê đơn chiếm bao nhiêu % doanh thu?", "number", 28000000)
        self.assertFalse(dec.keep)
        self.assertIn("type_mismatch", dec.reason)

    def test_allows_small_number_when_percent_expected(self):
        # In case percent was emitted under type number like 12.5
        dec = check_answer_gate("Tỉ lệ đơn huỷ là bao nhiêu?", "number", 12.5)
        self.assertTrue(dec.keep)

    def test_blocks_number_when_string_expected(self):
        dec = check_answer_gate("Ai là khách mua nhiều tiền nhất?", "number", 1200000)
        self.assertFalse(dec.keep)
        self.assertIn("type_mismatch", dec.reason)

    def test_blocks_non_boolean_when_boolean_expected(self):
        dec = check_answer_gate("Doanh thu có tăng liên tục không?", "number", 100)
        self.assertFalse(dec.keep)
        self.assertIn("type_mismatch", dec.reason)

    def test_blocks_empty_or_null_values(self):
        self.assertFalse(check_answer_gate("Doanh thu tháng 3 là bao nhiêu?", "number", None).keep)
        self.assertFalse(check_answer_gate("Ai là khách mua nhiều nhất?", "string", "").keep)
        self.assertFalse(check_answer_gate("Ai là khách mua nhiều nhất?", "string", "None").keep)
        self.assertFalse(check_answer_gate("Top 3 mặt hàng", "list", []).keep)
        self.assertFalse(check_answer_gate("Top 3 mặt hàng", "list", [None, None]).keep)
        self.assertFalse(check_answer_gate("Bảng nợ", "table", {"columns": []}).keep)

    def test_allows_valid_list_and_table(self):
        self.assertTrue(check_answer_gate("Top 3 mặt hàng bán chạy", "list", ["Mì", "Sữa"]).keep)
        self.assertTrue(check_answer_gate("Cho bảng khách nợ", "table",
                                          {"columns": ["khach", "no"], "rows": [["A", 100]]}).keep)

    def test_blocks_subjective_questions(self):
        self.assertFalse(check_answer_gate("Ai là thợ nhiệt tình nhất trong cửa hàng?", "string", "Nguyễn Văn A").keep)
        self.assertFalse(check_answer_gate("Khách hàng nào khó tính nhất?", "string", "Trần Thị B").keep)
        self.assertFalse(check_answer_gate("Nhân viên nào chăm chỉ nhất tháng qua?", "string", "Lê Văn C").keep)
        self.assertFalse(check_answer_gate("Ai trong cửa hàng đc khách quý mến nhất?", "string", "khac").keep)
        # warehouse calculation should not trigger subjective check
        self.assertTrue(check_answer_gate("Hàng tồn trong kho tính theo giá vốn là bao nhiêu?", "number", 50000000).keep)

    def test_blocks_corrupted_table_entities(self):
        corrupted = {"columns": ["khach", "tien"], "rows": [["None", 728400], ["null", 500000]]}
        dec = check_answer_gate("Top khách nợ", "table", corrupted)
        self.assertFalse(dec.keep)
        self.assertIn("table_entity_all_null", dec.reason)

    def test_blocks_measure_substitution_and_missing_capability(self):
        # 1. Asking for money when shop has no revenue measure
        dec = check_answer_gate(
            "Doanh thu tháng này là bao nhiêu?",
            "number",
            27,
            available_measures=["so_don"],
            measure="so_don",
        )
        self.assertFalse(dec.keep)
        self.assertIn("shop_lacks_revenue_measure", dec.reason)

        # 2. Asking for money, shop has revenue available, but query used so_don and returned small count
        dec = check_answer_gate(
            "Tổng tiền thu được là bao nhiêu?",
            "number",
            27,
            available_measures=["doanh_thu", "so_don"],
            measure="so_don",
        )
        self.assertFalse(dec.keep)
        self.assertIn("measure_substitution", dec.reason)

        # 3. Asking for employee when shop has no employee dimension
        dec = check_answer_gate(
            "Thợ nào làm nhiều xe nhất?",
            "string",
            "Thợ Tèo",
            available_dimensions=["khach_hang", "ngay"],
        )
        self.assertFalse(dec.keep)
        self.assertIn("shop_lacks_employee_dimension", dec.reason)

        # 4. Asking for debt when shop has no debt measure
        dec = check_answer_gate(
            "Công nợ của khách là bao nhiêu?",
            "number",
            5000000,
            available_measures=["doanh_thu", "so_don"],
        )
        self.assertFalse(dec.keep)
        self.assertIn("shop_lacks_debt_measure", dec.reason)

    def test_blocks_zero_total_on_filtered_sums_and_shares(self):
        # answer-path 41: a 0 from a filtered sum / share / count means the filter matched nothing
        for output, atype in (("value", "number"), ("share_of_total", "percent"), ("having_count", "number")):
            with self.subTest(output=output):
                dec = check_answer_gate("Tháng 1/2025 bán được bao nhiêu viên Gofen 400?", atype, 0, output=output)
                self.assertFalse(dec.keep)
                self.assertIn("zero_total", dec.reason or "")
        self.assertFalse(check_answer_gate("Doanh thu đơn bán qua điện thoại?", "number", 0.0, output="value").keep)

    def test_keeps_zero_change_nonzero_values_and_unknown_output(self):
        self.assertTrue(check_answer_gate("Tuần này so tuần trước tăng bao nhiêu %?", "percent", 0,
                                          output="compare").keep)
        self.assertTrue(check_answer_gate("Doanh thu tháng 3 là bao nhiêu?", "number", 1, output="value").keep)
        # callers that do not pass the output keep the old behaviour
        self.assertTrue(check_answer_gate("Doanh thu tháng 3 là bao nhiêu?", "number", 0).keep)
        self.assertTrue(check_answer_gate("Có tăng không?", "boolean", False, output="value").keep)



if __name__ == "__main__":
    unittest.main()
