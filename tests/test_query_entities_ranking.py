"""Entity linking on gold (answer-path ticket 04) and top-k / argmax (ticket 05), on synthetic gold.

Shop, March 2025 (HD5 cancelled, ignored), plus one April order:
  product      code  group      revenue  base qty
  Sting 330ml  007   Nước ngọt   20000    2
  Sting 500ml  7     Nước ngọt   15000    1
  Cà phê       SP20  Cà phê      45000    3
  Cà phê sữa   SP10  Cà phê      60000    3     (ties Cà phê on quantity; code SP10 < SP20 ranks it first)
  Bánh mì      SP12  Đồ ăn       50000    5     (+ 10000 / 1 in April)
  by group: Cà phê 105000, Đồ ăn 50000, Nước ngọt 35000;  by customer: Anh Tuấn 105000, Chị Lan 85000
  by day: 03-01 35000, 03-02 125000, 03-05 30000;  week of Mon 02-24: 160000, of 03-03: 30000
"""

import datetime as dt
import unittest

import duckdb

from datamate.linking import EntityIndex, EntitySource, match_score
from datamate.query import Executed, Failure, answer_question, execute_metric_query
from tests.query_helpers import RULEBOOK, FakeModel, sme_gold

ORDERS = """
CREATE TABLE gold_order AS SELECT * FROM (VALUES
  ('HD1', DATE '2025-03-01', 'KH1', 'Chị Lan',  'hoan_thanh', 'Hoàn thành', 35000),
  ('HD2', DATE '2025-03-02', 'KH2', 'Anh Tuấn', 'hoan_thanh', 'Hoàn thành', 75000),
  ('HD3', DATE '2025-03-02', 'KH1', 'Chị Lan',  'hoan_thanh', 'Hoàn thành', 50000),
  ('HD4', DATE '2025-03-05', 'KH2', 'Anh Tuấn', 'hoan_thanh', 'Hoàn thành', 30000),
  ('HD5', DATE '2025-03-05', 'KH1', 'Chị Lan',  'huy',        'Huỷ',        999999),
  ('HD6', DATE '2025-04-10', 'KH2', 'Anh Tuấn', 'hoan_thanh', 'Hoàn thành', 10000)
) t(order_id, order_date, customer_key, customer_name, status, status_raw, order_goods_amount)
"""
ORDERS_VIEW = """
CREATE OR REPLACE TABLE gold_order AS SELECT order_id, order_date, CAST(NULL AS TIMESTAMP) AS order_datetime,
  customer_key, customer_name, CAST(NULL AS VARCHAR) AS payment_method, status_raw, status, order_goods_amount
FROM gold_order
"""
LINES = """
CREATE TABLE gold_order_line AS SELECT * FROM (VALUES
  ('HD1', 1, '007',  'Sting dâu 330ml', 'chai', 2.0, 2.0, 10000, 20000, NULL),
  ('HD1', 2, 'SP20', 'Cà phê',          'ly',   1.0, 1.0, 15000, 15000, NULL),
  ('HD2', 1, '7',    'Sting dâu 500ml', 'chai', 1.0, 1.0, 15000, 15000, NULL),
  ('HD2', 2, 'SP10', 'Cà phê sữa',      'ly',   3.0, 3.0, 20000, 60000, NULL),
  ('HD3', 1, 'SP12', 'Bánh mì',         'cái',  5.0, 5.0, 10000, 50000, NULL),
  ('HD4', 1, 'SP20', 'Cà phê',          'ly',   2.0, 2.0, 15000, 30000, NULL),
  ('HD5', 1, 'SP12', 'Bánh mì',         'cái', 100.0, 100.0, 9999, 999999, NULL),
  ('HD6', 1, 'SP12', 'Bánh mì',         'cái',  1.0, 1.0, 10000, 10000, NULL)
) t(order_id, line_no, product_key, product_name, unit, quantity, base_quantity, unit_price, line_amount,
    cost_per_sale_unit)
"""
PRODUCTS = """
CREATE TABLE gold_product AS SELECT * FROM (VALUES
  ('007',  'Sting dâu 330ml', 'Nước ngọt', 'chai', 8000,  10000),
  ('7',    'Sting dâu 500ml', 'Nước ngọt', 'chai', 11000, 15000),
  ('SP20', 'Cà phê',          'Cà phê',    'ly',   5000,  15000),
  ('SP10', 'Cà phê sữa',      'Cà phê',    'ly',   7000,  20000),
  ('SP12', 'Bánh mì',         'Đồ ăn',     'cái',  6000,  10000)
) t(product_key, product_name, product_group, base_unit, cost_per_base_unit, current_price)
"""
CUSTOMERS = """
CREATE TABLE gold_customer AS SELECT * FROM (VALUES ('KH1', 'Chị Lan'), ('KH2', 'Anh Tuấn'))
  t(customer_key, customer_name)
"""
GOLD = sme_gold([ORDERS, ORDERS_VIEW, LINES, PRODUCTS, CUSTOMERS],
                {"gold_order", "gold_order_line", "gold_product", "gold_customer"})
AS_OF = dt.date(2025, 4, 30)
MARCH = {"kind": "month", "month": 3, "year": 2025}


def mq(measure, *, filters=(), time=MARCH, group_by=None, output="value", k=None):
    return {"reasoning": "r", "measure": measure, "filters": [dict(f) for f in filters], "time": time,
            "group_by": group_by, "output": output, "k": k}


def ask(question, metric_query):
    model = FakeModel(metric_query)
    return answer_question("q", question, AS_OF, GOLD, RULEBOOK, None, model), model


class TestEntityLinking(unittest.TestCase):
    def test_name_typed_without_accents(self):
        result, model = ask("doanh thu sting dau 330ml thang 3/2025",
                            mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Sting dâu 330ml"}]))
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": 20000},
                         result.log["reason"])
        top = result.log["entity_candidates"][0]
        self.assertEqual((top["value"], top["provenance"]), ("Sting dâu 330ml", "cube_sales.ten_san_pham"))
        enum = next(i for i in model.schemas[0]["properties"]["filters"]["items"]["anyOf"]
                    if i["properties"]["dimension"]["const"] == "mat_hang")["properties"]["value"]["enum"]
        self.assertIn("Sting dâu 330ml", enum)
        self.assertNotIn("Bánh mì", enum)

    def test_two_close_values_abstain(self):
        result, _ = ask("doanh thu sting dâu tháng 3/2025",
                        mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Sting dâu 330ml"}]))
        self.assertEqual(result.answer.type, "abstain")
        self.assertTrue(result.log["reason"].startswith("ambiguous_entity"), result.log["reason"])

    def test_leading_zero_code_matches_verbatim(self):
        for question, code, revenue in (("doanh thu mã 007 tháng 3/2025", "007", 20000),
                                        ("doanh thu mã 7 tháng 3/2025", "7", 15000)):
            with self.subTest(code=code):
                result, _ = ask(question, mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": code}]))
                self.assertEqual(result.answer.value, revenue, result.log["reason"])
                linked = {c["value"] for c in result.log["entity_candidates"] if c["dimension"] == "mat_hang"}
                self.assertEqual(linked, {code})
        self.assertIsNone(match_score("hàng mã 7", "007", is_code=True))
        self.assertIsNone(match_score("hàng mã 0071", "007", is_code=True))

    def test_same_value_in_two_columns(self):
        question = "doanh thu cà phê tháng 3/2025"
        group, _ = ask(question, mq("doanh_thu", filters=[{"dimension": "nhom_hang", "value": "Cà phê"}]))
        item, _ = ask(question, mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Cà phê"}]))
        self.assertEqual((group.answer.value, item.answer.value), (105000, 45000))

    def test_value_inside_a_longer_match_is_not_a_candidate(self):
        result, _ = ask("doanh thu cà phê sữa tháng 3/2025",
                        mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Cà phê"}]))
        self.assertTrue(result.log["reason"].startswith("entity_not_linked"), result.log["reason"])
        ok, _ = ask("doanh thu cà phê sữa tháng 3/2025",
                    mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Cà phê sữa"}]))
        self.assertEqual(ok.answer.value, 60000)

    def test_one_common_word_is_no_mention_of_a_long_name(self):
        # folded "thang"/"tong"/"bao" are words of the question, not the customers "Hồ Khoa Thắng"... (ticket 29)
        for question, name in (("Cho hỏi tháng 9/2025 thu được bao nhiêu tiền từ các thuốc phải kê đơn?",
                                "Hồ Khoa Thắng"),
                               ("Thuốc có hoạt chất Ibuprofen tháng 9/2025 bán được tổng cộng bao nhiêu tiền?",
                                "Tống Chi Hoàng"),
                               ("Thuốc có hoạt chất Loratadin bán được tổng cộng bao nhiêu tiền?", "Vũ Cường Bảo")):
            with self.subTest(name=name):
                self.assertIsNone(match_score(question, name))
        # two shared words still match a longer name (a partial or misspelt mention)
        self.assertIsNotNone(match_score("doanh thu trà đào tháng 3", "Trà đào cam sả (M)"))
        self.assertIsNotNone(match_score("khách Vo Thao Khan mua bao nhiêu", "Võ Thảo Khánh"))
        # a short value keeps matching on one word
        self.assertIsNotNone(match_score("mat hang chanh da thu ve bao nhieu", "Chanh đá"))

    def test_a_stored_code_links_through_its_label(self):
        # biz_127 stores channels as codes; the question says "qua điện thoại" / "tại quầy" (ticket 29)
        con = duckdb.connect()
        _ = con.execute("CREATE TABLE c AS SELECT * FROM (VALUES ('store'), ('phone'), ('zalo_oa')) t(kenh_ban)")
        index = EntityIndex.build(con, [EntitySource("kenh_ban", "c", "kenh_ban",
                                                     labels={"store": "Tại quầy", "phone": "Điện thoại"})])
        found = index.candidates("doanh thu các đơn bán qua điện thoại tháng 2/2026")
        self.assertEqual([(c.value, c.score) for c in found], [("phone", 1.0)])
        self.assertEqual([c.value for c in index.candidates("dthu cac don ban tai quay")], ["store"])
        self.assertEqual([c.value for c in index.candidates("đơn bán qua Zalo OA")], ["zalo_oa"])
        self.assertEqual(index.values("kenh_ban"), {"store", "phone", "zalo_oa"})

    def test_value_not_in_question_is_rejected(self):
        result, _ = ask("doanh thu tháng 3/2025", mq("doanh_thu", filters=[{"dimension": "mat_hang",
                                                                           "value": "Bánh mì"}]))
        self.assertEqual(result.answer.type, "abstain")
        self.assertTrue(result.log["reason"].startswith("entity_not_linked"))


class TestTopKAndArgmax(unittest.TestCase):
    def run_query(self, raw):
        result = execute_metric_query(raw, GOLD, AS_OF, RULEBOOK)
        self.assertIsInstance(result, Executed, getattr(result, "reason", None))
        assert isinstance(result, Executed)
        return result.answer_type, result.value

    def test_top_k_keeps_order_and_breaks_ties_by_code(self):
        self.assertEqual(self.run_query(mq("so_luong_ban", group_by={"dimension": "mat_hang"}, output="top_k", k=3)),
                         ("list", ["Bánh mì", "Cà phê sữa", "Cà phê"]))

    def test_argmax_and_argmin_by_entity_are_strings(self):
        self.assertEqual(self.run_query(mq("doanh_thu", group_by={"dimension": "khach_hang"}, output="argmax")),
                         ("string", "Anh Tuấn"))
        self.assertEqual(self.run_query(mq("so_luong_ban", group_by={"dimension": "mat_hang"}, output="argmin")),
                         ("string", "Sting dâu 500ml"))

    def test_argmax_by_time_grain_is_a_date(self):
        self.assertEqual(self.run_query(mq("doanh_thu", group_by={"time_grain": "day"}, output="argmax")),
                         ("date", "2025-03-02"))
        self.assertEqual(self.run_query(mq("doanh_thu", time=None, group_by={"time_grain": "month"},
                                           output="argmax")), ("date", "2025-03"))
        self.assertEqual(self.run_query(mq("doanh_thu", group_by={"time_grain": "week_mon"}, output="argmax")),
                         ("date", "2025-02-24"))

    def test_group_and_filter_through_the_product_cube(self):
        self.assertEqual(self.run_query(mq("doanh_thu", group_by={"dimension": "nhom_hang"}, output="top_k", k=2)),
                         ("list", ["Cà phê", "Đồ ăn"]))
        self.assertEqual(self.run_query(mq("doanh_thu", filters=[{"dimension": "nhom_hang", "value": "Cà phê"}],
                                           group_by={"dimension": "mat_hang"}, output="top_k", k=1)),
                         ("list", ["Cà phê sữa"]))

    def test_validator_rejects_bad_grouped_queries(self):
        cases = {
            "top_k without k": mq("doanh_thu", group_by={"dimension": "mat_hang"}, output="top_k"),
            "value with group_by": mq("doanh_thu", group_by={"dimension": "mat_hang"}),
            "argmax without group_by": mq("doanh_thu", output="argmax"),
            "argmax with k": mq("doanh_thu", group_by={"dimension": "mat_hang"}, output="argmax", k=2),
            "unknown dimension": mq("doanh_thu", group_by={"dimension": "mau_sac"}, output="argmax"),
            "unknown grain": mq("doanh_thu", group_by={"time_grain": "hour"}, output="argmax"),
            "filter value not in gold": mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Trà"}]),
        }
        for name, raw in cases.items():
            with self.subTest(case=name):
                result = execute_metric_query(raw, GOLD, AS_OF, RULEBOOK)
                self.assertIsInstance(result, Failure)


if __name__ == "__main__":
    unittest.main()
