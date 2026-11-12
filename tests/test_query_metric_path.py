"""Answer path tracer bullet (answer-path ticket 02): metric query -> validator -> compiler -> formatter -> log.

Synthetic gold only. Hand-computed answers, March 2025 (HD2 cancelled, HD4 returned):
  revenue = HD1 lines 200 + 100, HD3 without lines 701 = 1001; orders = HD1, HD3 = 2;
  cancel rate = 1 cancelled / 3 orders placed in March = 33.33 %; base quantity sold = 2 + 1 = 3;
  gross margin = 200 - 2 * 60 = 80 (the other lines have no cost); average order = 1001 / 2 = 500.5 -> 501.
"""

import dataclasses
import datetime as dt
import unittest
from typing import Any

from datamate.query import Catalogs, Executed, Failure, answer_question, execute_metric_query
from tests.query_helpers import CATALOGS, RULEBOOK, FakeModel, query, sme_gold

ORDERS = """
CREATE TABLE gold_order AS SELECT * FROM (VALUES
  ('HD1', DATE '2025-03-01', TIMESTAMP '2025-03-01 09:30:00', 'An',  'tien mat', 'Hoàn thành', 'hoan_thanh', 300),
  ('HD2', DATE '2025-03-02', TIMESTAMP '2025-03-02 15:00:00', 'Binh', 'chuyen khoan', 'Huỷ',     'huy',        500),
  ('HD3', DATE '2025-03-31', NULL,                            NULL,   NULL,      NULL,           'dang_giao',  701),
  ('HD4', DATE '2025-04-01', NULL,                            NULL,   NULL,      'Trả hàng',     'tra_hang',   900)
) t(order_id, order_date, order_datetime, customer_name, payment_method, status_raw, status, order_goods_amount)
"""
LINES = """
CREATE TABLE gold_order_line AS SELECT * FROM (VALUES
  ('HD1', 1, 'SP1', 'Cà phê', 'ly', 2.0, 2.0, 100, 200, 60),
  ('HD1', 2, 'SP2', 'Trà',    'ly', 1.0, 1.0, 100, 100, NULL),
  ('HD2', 1, 'SP1', 'Cà phê', 'ly', 5.0, 5.0, 100, 500, 60),
  ('HD4', 1, 'SP2', 'Trà',    'hop', 1.0, 10.0, 900, 900, NULL)
) t(order_id, line_no, product_key, product_name, unit, quantity, base_quantity, unit_price, line_amount,
    cost_per_sale_unit)
"""
MARCH = {"kind": "month", "month": 3, "year": 2025}
AS_OF = dt.date(2025, 4, 30)


def gold(catalogs: Catalogs = CATALOGS):
    return sme_gold([ORDERS, LINES], {"gold_order", "gold_order_line"}, catalogs)


class TestExecuteMetricQuery(unittest.TestCase):
    def run_query(self, measure, time=MARCH, as_of=AS_OF, rulebook=RULEBOOK, g=None):
        return execute_metric_query(query(measure, time), g or gold(), as_of, rulebook)

    def test_every_sales_measure_matches_hand_computed_answer(self):
        expected = {
            "doanh_thu": ("number", 1001), "so_don": ("number", 2), "so_don_huy": ("number", 1),
            "ty_le_huy": ("percent", 33.33), "so_luong_ban": ("number", 3.0), "lai_gop": ("number", 80),
            "gia_tri_trung_binh_don": ("number", 501),
        }
        for measure, (atype, value) in expected.items():
            with self.subTest(measure=measure):
                result = self.run_query(measure)
                self.assertIsInstance(result, Executed, result)
                assert isinstance(result, Executed)
                self.assertEqual((result.answer_type, result.value), (atype, value))
                self.assertIs(type(result.value), type(value))

    def test_day_and_absolute_range(self):
        day = self.run_query("doanh_thu", {"kind": "day", "date": "2025-03-01"})
        rng = self.run_query("doanh_thu", {"kind": "range", "start": "2025-03-02", "end": "2025-04-01"})
        assert isinstance(day, Executed) and isinstance(rng, Executed)
        self.assertEqual((day.value, rng.value), (300, 701))

    def test_records_after_as_of_have_not_happened(self):
        result = self.run_query("doanh_thu", as_of=dt.date(2025, 3, 15))
        assert isinstance(result, Executed)
        self.assertEqual(result.value, 300)

    def test_period_with_data_but_no_sale_is_zero(self):
        result = self.run_query("doanh_thu", {"kind": "day", "date": "2025-03-20"})
        assert isinstance(result, Executed)
        self.assertEqual(result.value, 0)

    def test_revenue_rule_comes_from_catalog_predicate(self):
        metrics = CATALOGS.metrics
        stricter = dataclasses.replace(
            metrics.predicates["counts_as_revenue"],
            sql="trang_thai_don NOT IN ('huy', 'tra_hang', 'dang_giao')")
        catalogs = Catalogs(dataclasses.replace(metrics, predicates={**metrics.predicates,
                                                                      "counts_as_revenue": stricter}), CATALOGS.gold)
        result = self.run_query("doanh_thu", g=gold(catalogs))
        assert isinstance(result, Executed)
        self.assertEqual(result.value, 300)
        self.assertIn("dang_giao", result.sql)

    def test_changed_rule_is_a_hard_abstain(self):
        changed = RULEBOOK.replace("không cộng thuế VAT", "cộng thuế VAT")
        result = self.run_query("doanh_thu", rulebook=changed)
        self.assertIsInstance(result, Failure)
        assert isinstance(result, Failure)
        self.assertEqual(result.kind, "rule_changed")
        self.assertIn("measure.doanh_thu", result.detail)

    def test_changed_format_rule_is_a_hard_abstain(self):
        changed = RULEBOOK.replace("JSON number là số phần trăm", "JSON number là tỉ lệ")
        result = self.run_query("ty_le_huy", rulebook=changed)
        assert isinstance(result, Failure)
        self.assertEqual(result.kind, "rule_changed")
        self.assertIsInstance(self.run_query("doanh_thu", rulebook=changed), Executed)

    def test_validator_rejects_bad_queries_with_reason(self):
        g = gold()
        cases: dict[str, tuple[Any, str]] = {
            "unknown measure": (query("doanh_so"), "invalid_query"),
            "measure without data": (query("so_san_pham"), "measure_unavailable"),
            "month 13": (query("doanh_thu", {"kind": "month", "month": 13, "year": 2025}), "invalid_time_label"),
            "slash date": (query("doanh_thu", {"kind": "day", "date": "01/03/2025"}), "invalid_time_label"),
            "missing field": (query("doanh_thu", {"kind": "range", "start": "2025-03-01"}), "invalid_time_label"),
            "unknown kind": (query("doanh_thu", {"kind": "mua_he"}), "invalid_time_label"),
            "reversed range": (query("doanh_thu", {"kind": "range", "start": "2025-03-05", "end": "2025-03-01"}),
                               "invalid_time_label"),
            "extra field": ({**query("doanh_thu"), "sql": "SELECT 1"}, "invalid_query"),
            "bad output": ({**query("doanh_thu"), "output": "table"}, "invalid_query"),
            "not an object": ([1, 2], "invalid_query"),
        }
        for name, (raw, kind) in cases.items():
            with self.subTest(case=name):
                result = execute_metric_query(raw, g, AS_OF, RULEBOOK)
                self.assertIsInstance(result, Failure)
                assert isinstance(result, Failure)
                self.assertEqual(result.kind, kind)
                self.assertTrue(result.detail)


class TestAnswerQuestion(unittest.TestCase):
    def test_fake_model_answer_and_log_record(self):
        model = FakeModel(query("doanh_thu", MARCH, reasoning="doanh thu tháng 3/2025"))
        result = answer_question("q1", "doanh thu tháng 3/2025 bao nhiêu", AS_OF, gold(), RULEBOOK, None, model)
        self.assertEqual(result.answer.submission("q1"), {"id": "q1", "type": "number", "answer": 1001})
        log = result.log
        self.assertEqual(log["id"], "q1")
        self.assertEqual(log["answer"], {"id": "q1", "type": "number", "answer": 1001})
        self.assertIsInstance(log["elapsed_ms"], int)   # Docker guideline: integer ms
        self.assertEqual(log["thinking"], "doanh thu tháng 3/2025")
        self.assertEqual(log["metric_query"]["measure"], "doanh_thu")
        self.assertIn("FROM cube_sales", log["code"])
        self.assertEqual(log["output"], 1001.0)
        self.assertEqual(log["time_range"], {"start": "2025-03-01", "end": "2025-03-31"})

    def test_schema_enum_holds_only_available_measures(self):
        model = FakeModel(query("doanh_thu", MARCH))
        _ = answer_question("q1", "x", AS_OF, gold(), RULEBOOK, None, model)
        measures = set(model.schemas[0]["properties"]["measure"]["enum"])
        self.assertIn("doanh_thu", measures)
        self.assertNotIn("so_san_pham", measures)
        self.assertNotIn("so_khach_hang", measures)

    def test_bad_model_output_abstains_with_reason(self):
        class Broken:
            def generate(self, prompt, schema):
                raise RuntimeError("engine died")

        cases = {"not json": FakeModel("doanh thu là 1001"), "unknown measure": FakeModel(query("doanh_so")),
                 "engine error": Broken()}
        for name, model in cases.items():
            with self.subTest(case=name):
                result = answer_question("q2", "x", AS_OF, gold(), RULEBOOK, None, model)
                self.assertEqual(result.answer.submission("q2"), {"id": "q2", "type": "abstain"})
                self.assertTrue(result.log["reason"])
                self.assertIn("elapsed_ms", result.log)


if __name__ == "__main__":
    unittest.main()
