"""Công nợ measures (answer-path 15) on synthetic gold: state at the end of a day, flows in a period.

Shop (rulebook §4), payable = what the customer owes for the whole order:
  order  date        customer      method     status      payable  payments (date: amount)
  D1     2025-03-01  KH1 An        Ghi nợ     hoan_thanh  1000     03-01: 400 (same day), 03-05: 300, 03-20: 300
  D2     2025-03-03  KH2 Bình      Ghi nợ     tra_hang    500      -                (a return still owes)
  D3     2025-03-04  KH1 An        Thu hộ COD hoan_thanh  800      -                (COD: not debt)
  D4     2025-03-04  -  Khách lẻ   Ghi nợ     hoan_thanh  200      03-10: 50        (walk-in: in totals only)
  D5     2025-03-06  KH2 Bình      Tiền mặt   huy         900      -                (cancelled: not debt)
  D6     2025-03-02  KH3 Chi       Tiền mặt   hoan_thanh  300      03-02: 300       (paid at purchase)
Hand-computed at the end of 2025-03-10: D1 owes 300 (age 9), D2 500 (age 7), D4 150 (age 6): total 950,
2 named customers owe; ages 0-7: 650, 8-15: 300, over 15: 0. At 2025-03-31: D1 0, total 650.
March: later payments (trả nợ) 300 + 300 + 50 = 650; nợ thêm 600 + 500 + 200 = 1300; An: [600, 600].
"""

import datetime as dt
import unittest

from datamate.query import Executed, Failure, execute_metric_query
from datamate.semantic.gold_cubes import build_debt_cubes
from tests.query_helpers import RULEBOOK, sme_gold

ORDERS = """
CREATE TABLE gold_order AS SELECT * FROM (VALUES
  ('D1', DATE '2025-03-01', TIMESTAMP '2025-03-01 09:00:00', 'KH1', 'An',       'Ghi nợ',       'Hoàn thành', 'hoan_thanh', 1000, 1000),
  ('D2', DATE '2025-03-03', TIMESTAMP '2025-03-03 09:00:00', 'KH2', 'Bình',     'Ghi nợ',       'Trả hàng',   'tra_hang',   500,  500),
  ('D3', DATE '2025-03-04', TIMESTAMP '2025-03-04 09:00:00', 'KH1', 'An',       'Thu hộ (COD)', 'Hoàn thành', 'hoan_thanh', 800,  800),
  ('D4', DATE '2025-03-04', TIMESTAMP '2025-03-04 10:00:00', NULL,  'Khách lẻ', 'Ghi nợ',       'Hoàn thành', 'hoan_thanh', 200,  200),
  ('D5', DATE '2025-03-06', TIMESTAMP '2025-03-06 09:00:00', 'KH2', 'Bình',     'Tiền mặt',     'Huỷ',        'huy',        900,  900),
  ('D6', DATE '2025-03-02', TIMESTAMP '2025-03-02 09:00:00', 'KH3', 'Chi',      'Tiền mặt',     'Hoàn thành', 'hoan_thanh', 300,  300)
) t(order_id, order_date, order_datetime, customer_key, customer_name, payment_method, status_raw, status,
    order_goods_amount, order_total_payable)
"""
PAYMENTS = """
CREATE TABLE gold_payment AS SELECT * FROM (VALUES
  ('D1', 'P1', TIMESTAMP '2025-03-01 09:00:00', 400, 'Tiền mặt'),
  ('D1', 'P2', TIMESTAMP '2025-03-05 18:00:00', 300, 'Tiền mặt'),
  ('D1', 'P3', TIMESTAMP '2025-03-20 08:00:00', 300, 'Tiền mặt'),
  ('D4', 'P4', TIMESTAMP '2025-03-10 12:00:00', 50,  'Tiền mặt'),
  ('D6', 'P5', TIMESTAMP '2025-03-02 09:05:00', 300, 'Tiền mặt')
) t(order_id, payment_id, payment_time, payment_amount, payment_method)
"""
GOLD = sme_gold([ORDERS, PAYMENTS], {"gold_order", "gold_payment"})
BUILT = build_debt_cubes(GOLD.con, GOLD.availability)
AS_OF = dt.date(2025, 3, 31)
MARCH = {"kind": "month", "month": 3, "year": 2025}
UNTIL_10 = {"kind": "until", "date": "2025-03-10"}


def mq(measure, *, output="value", time=None, filters=(), group_by=None, k=None):
    return {"reasoning": "r", "measure": measure, "filters": [dict(f) for f in filters], "value_filters": [],
            "time": time, "group_by": group_by, "output": output, "k": k, "compare": None, "having": None,
            "trend": None}


class TestDebt(unittest.TestCase):
    def expect(self, raw, atype, value):
        result = execute_metric_query(raw, GOLD, AS_OF, RULEBOOK)
        self.assertIsInstance(result, Executed, result)
        assert isinstance(result, Executed)
        self.assertEqual((result.answer_type, result.value), (atype, value))
        return result

    def test_cubes_and_measures_are_available(self):
        self.assertEqual(BUILT, {"cube_debt", "cube_debt_payments", "cube_debt_state"})
        for m in ("con_no", "so_khach_no", "con_no_theo_tuoi", "tra_no", "no_them", "no_them_va_tra_no"):
            self.assertIn(m, GOLD.available_measures())

    def test_owed_at_the_end_of_a_day(self):
        self.expect(mq("con_no", time=UNTIL_10), "number", 950)
        self.expect(mq("con_no", time={"kind": "day", "date": "2025-03-10"}), "number", 950)
        self.expect(mq("con_no"), "number", 650)               # no time label: today (2025-03-31)

    def test_customers_owing_leave_out_walk_ins(self):
        self.expect(mq("so_khach_no", time=UNTIL_10), "number", 2)

    def test_top_debtors_answer_a_table(self):
        self.expect(mq("con_no", output="top_k", time=UNTIL_10, group_by={"dimension": "khach_hang"}, k=2),
                    "table", {"columns": ["khach_hang", "so_tien_no"], "rows": [["Bình", 500], ["An", 300]]})

    def test_debt_age(self):
        self.expect(mq("con_no_theo_tuoi", time=UNTIL_10), "list", [650, 300, 0])
        self.expect(mq("con_no_qua_7_ngay", time=UNTIL_10), "number", 300)

    def test_flows_in_a_period(self):
        self.expect(mq("tra_no", time=MARCH), "number", 650)   # same-day payments are paid at purchase
        self.expect(mq("no_them", time=MARCH), "number", 1300)
        self.expect(mq("no_them_va_tra_no", time=MARCH, filters=[{"dimension": "khach_hang", "value": "An"}]),
                    "list", [600, 600])

    def test_bundle_takes_value_only(self):
        result = execute_metric_query(mq("no_them_va_tra_no", output="top_k", time=MARCH,
                                         group_by={"dimension": "khach_hang"}, k=2), GOLD, AS_OF, RULEBOOK)
        self.assertIsInstance(result, Failure)

    def test_walk_in_name_is_not_a_linkable_customer(self):
        # "Khách lẻ" (D4) is no member of khach_hang (rulebook §3): a question about "khách" must not link it
        self.assertNotIn("Khách lẻ", GOLD.dimension_values()["khach_hang"])
        linked = [c.value for c in GOLD.entity_index().candidates("top 3 khách có công nợ lớn nhất")]
        self.assertNotIn("Khách lẻ", linked)
        self.expect(mq("con_no", output="top_k", time=UNTIL_10, group_by={"dimension": "khach_hang"}, k=2),
                    "table", {"columns": ["khach_hang", "so_tien_no"], "rows": [["Bình", 500], ["An", 300]]})

    def test_no_payment_book_no_debt(self):
        gold = sme_gold([ORDERS], {"gold_order"})
        self.assertEqual(build_debt_cubes(gold.con, gold.availability), set())
        self.assertNotIn("con_no", gold.available_measures())


if __name__ == "__main__":
    unittest.main()
