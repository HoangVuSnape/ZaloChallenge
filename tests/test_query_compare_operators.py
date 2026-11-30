"""Compare (answer-path ticket 06) and share / having / trend / order-value filters (ticket 07), on synthetic gold.

Shop (M5 cancelled, ignored everywhere):
  order date        time   customer  lines                         order revenue  shift
  J1   2025-01-05   09:00  An        Cà phê 1000                    1000           sáng
  J2   2025-01-20   15:00  Bình      Trà 1000                       1000           chiều
  F1   2025-02-03   08:00  An        Cà phê 1500                    1500           sáng
  F2   2025-02-09   16:00  An        Trà 500                        500            chiều
  F3   2025-02-25   10:00  Bình      Cà phê 1000                    1000           sáng
  M1   2025-03-02   09:30  An        Cà phê 2000 + Trà 500          2500           sáng
  M2   2025-03-08   14:30  Bình      Trà 1000                       1000           chiều
  M3   2025-03-08   20:00  Chi       Cà phê 500                     500            chiều
  M4   2025-03-20   11:00  An        Cà phê 4000                    4000           sáng
  M5   2025-03-05   10:00  Bình      Cà phê 9999 (huỷ)              -              -
  A1   2025-04-01   09:00  Chi       Trà 300                        300            sáng
Hand-computed: revenue Jan 2000, Feb 3000 (Feb 1-9: 2000, Feb 20-28: 1000), Mar 8000 (Mar 1-9: 4000);
March by shift: sáng 6500, chiều 1500; March Cà phê 6500, group "Trà" 1500;
March orders per customer: An 2, Bình 1, Chi 1; March revenue per day: 03-02 2500, 03-08 1500, 03-20 4000;
March distinct orders per product: Cà phê 3, Trà 2.
"""

import datetime as dt
import unittest

from datamate.query import Executed, Failure, answer_question, execute_metric_query
from tests.query_helpers import RULEBOOK, FakeModel, sme_gold

ORDERS = """
CREATE TABLE gold_order AS SELECT * FROM (VALUES
  ('J1', DATE '2025-01-05', TIMESTAMP '2025-01-05 09:00:00', 'An',   'tien mat', 'Hoàn thành', 'hoan_thanh', 1000),
  ('J2', DATE '2025-01-20', TIMESTAMP '2025-01-20 15:00:00', 'Bình', 'tien mat', 'Hoàn thành', 'hoan_thanh', 1000),
  ('F1', DATE '2025-02-03', TIMESTAMP '2025-02-03 08:00:00', 'An',   'tien mat', 'Hoàn thành', 'hoan_thanh', 1500),
  ('F2', DATE '2025-02-09', TIMESTAMP '2025-02-09 16:00:00', 'An',   'tien mat', 'Hoàn thành', 'hoan_thanh', 500),
  ('F3', DATE '2025-02-25', TIMESTAMP '2025-02-25 10:00:00', 'Bình', 'tien mat', 'Hoàn thành', 'hoan_thanh', 1000),
  ('M1', DATE '2025-03-02', TIMESTAMP '2025-03-02 09:30:00', 'An',   'tien mat', 'Hoàn thành', 'hoan_thanh', 2500),
  ('M2', DATE '2025-03-08', TIMESTAMP '2025-03-08 14:30:00', 'Bình', 'tien mat', 'Hoàn thành', 'hoan_thanh', 1000),
  ('M3', DATE '2025-03-08', TIMESTAMP '2025-03-08 20:00:00', 'Chi',  'tien mat', 'Hoàn thành', 'hoan_thanh', 500),
  ('M4', DATE '2025-03-20', TIMESTAMP '2025-03-20 11:00:00', 'An',   'tien mat', 'Hoàn thành', 'hoan_thanh', 4000),
  ('M5', DATE '2025-03-05', TIMESTAMP '2025-03-05 10:00:00', 'Bình', 'tien mat', 'Huỷ',        'huy',        9999),
  ('A1', DATE '2025-04-01', TIMESTAMP '2025-04-01 09:00:00', 'Chi',  'tien mat', 'Hoàn thành', 'hoan_thanh', 300)
) t(order_id, order_date, order_datetime, customer_name, payment_method, status_raw, status, order_goods_amount)
"""
LINES = """
CREATE TABLE gold_order_line AS SELECT * FROM (VALUES
  ('J1', 1, 'SP1', 'Cà phê', 'ly', 1.0, 1.0, 1000, 1000, NULL),
  ('J2', 1, 'SP2', 'Trà',    'ly', 1.0, 1.0, 1000, 1000, NULL),
  ('F1', 1, 'SP1', 'Cà phê', 'ly', 1.0, 1.0, 1500, 1500, NULL),
  ('F2', 1, 'SP2', 'Trà',    'ly', 1.0, 1.0, 500,  500,  NULL),
  ('F3', 1, 'SP1', 'Cà phê', 'ly', 1.0, 1.0, 1000, 1000, NULL),
  ('M1', 1, 'SP1', 'Cà phê', 'ly', 2.0, 2.0, 1000, 2000, NULL),
  ('M1', 2, 'SP2', 'Trà',    'ly', 1.0, 1.0, 500,  500,  NULL),
  ('M2', 1, 'SP2', 'Trà',    'ly', 2.0, 2.0, 500,  1000, NULL),
  ('M3', 1, 'SP1', 'Cà phê', 'ly', 1.0, 1.0, 500,  500,  NULL),
  ('M4', 1, 'SP1', 'Cà phê', 'ly', 4.0, 4.0, 1000, 4000, NULL),
  ('M5', 1, 'SP1', 'Cà phê', 'ly', 9.0, 9.0, 1111, 9999, NULL),
  ('A1', 1, 'SP2', 'Trà',    'ly', 1.0, 1.0, 300,  300,  NULL)
) t(order_id, line_no, product_key, product_name, unit, quantity, base_quantity, unit_price, line_amount,
    cost_per_sale_unit)
"""
PRODUCTS = """
CREATE TABLE gold_product AS SELECT * FROM (VALUES
  ('SP1', 'Cà phê', 'Cà phê', 'ly', 500, 1000),
  ('SP2', 'Trà',    'Trà',    'ly', 200, 500)
) t(product_key, product_name, product_group, base_unit, cost_per_base_unit, current_price)
"""
GOLD = sme_gold([ORDERS, LINES, PRODUCTS], {"gold_order", "gold_order_line", "gold_product"})
AS_OF = dt.date(2025, 4, 10)
JAN, FEB, MAR = ({"kind": "month", "month": m, "year": 2025} for m in (1, 2, 3))
SANG = {"dimension": "ca_ban_hang", "value": "sang"}
CHIEU = {"dimension": "ca_ban_hang", "value": "chieu"}


def mq(measure="doanh_thu", *, output="value", time=MAR, filters=(), value_filters=(), group_by=None, k=None,
       compare=None, having=None, trend=None):
    return {"reasoning": "r", "measure": measure, "filters": [dict(f) for f in filters],
            "value_filters": [dict(v) for v in value_filters], "time": time, "group_by": group_by,
            "output": output, "k": k, "compare": compare, "having": having, "trend": trend}


def cmp(op, against, **kw):
    return mq(output="compare", compare={"op": op, "against": against}, **kw)


class Case(unittest.TestCase):
    def run_query(self, raw, as_of=AS_OF, rulebook=RULEBOOK):
        return execute_metric_query(raw, GOLD, as_of, rulebook)

    def expect(self, raw, atype, value, **kw):
        result = self.run_query(raw, **kw)
        self.assertIsInstance(result, Executed, result)
        assert isinstance(result, Executed)
        self.assertEqual((result.answer_type, result.value), (atype, value))
        self.assertIs(type(result.value), type(value))
        return result

    def expect_failure(self, raw, kind, **kw):
        result = self.run_query(raw, **kw)
        self.assertIsInstance(result, Failure, result)
        assert isinstance(result, Failure)
        self.assertEqual(result.kind, kind, result.detail)
        self.assertTrue(result.detail)
        return result


class TestComparePeriods(Case):
    def test_operations_on_two_months(self):
        self.expect(cmp("pct_change", FEB, time=MAR), "percent", 166.67)
        self.expect(cmp("pct_change", JAN, time=FEB), "percent", 50.0)
        self.expect(cmp("pct_change", FEB, time=JAN), "percent", -33.33)        # decline is negative
        self.expect(cmp("difference", FEB, time=MAR), "number", 5000)
        self.expect(cmp("difference", MAR, time=FEB), "number", -5000)          # asked − compared
        self.expect(cmp("ratio", FEB, time=MAR), "number", 2.67)
        self.expect(cmp("is_higher", FEB, time=MAR), "boolean", True)
        self.expect(cmp("is_higher", MAR, time=FEB), "boolean", False)

    def test_this_month_vs_last_month_takes_the_same_days(self):
        this, last = {"kind": "this_month"}, {"kind": "last_month"}
        result = self.expect(cmp("pct_change", last, time=this), "percent", 100.0, as_of=dt.date(2025, 3, 9))
        self.assertEqual(result.raw_output["compared_range"], {"start": "2025-02-01", "end": "2025-02-09"})
        self.assertEqual((result.raw_output["asked"], result.raw_output["compared"]), (4000.0, 2000.0))
        self.expect(cmp("difference", last, time=this), "number", 2000, as_of=dt.date(2025, 3, 9))

    def test_same_days_stops_at_end_of_a_shorter_last_month(self):
        this, last = {"kind": "this_month"}, {"kind": "last_month"}
        result = self.expect(cmp("pct_change", last, time=this), "percent", 166.67, as_of=dt.date(2025, 3, 31))
        self.assertEqual(result.raw_output["compared_range"], {"start": "2025-02-01", "end": "2025-02-28"})

    def test_same_days_rule_changed_is_a_hard_abstain(self):
        changed = RULEBOOK.replace("lấy cùng số ngày", "lấy cả tháng")
        self.expect_failure(cmp("pct_change", {"kind": "last_month"}, time={"kind": "this_month"}), "rule_changed",
                            as_of=dt.date(2025, 3, 9), rulebook=changed)

    def test_preceding_takes_as_many_days_right_before(self):
        rng = {"kind": "range", "start": "2025-03-01", "end": "2025-03-09"}
        result = self.expect(cmp("pct_change", {"kind": "preceding"}, time=rng), "percent", 300.0)
        self.assertEqual(result.raw_output["compared_range"], {"start": "2025-02-20", "end": "2025-02-28"})

    def test_zero_base_percent_is_a_hard_abstain(self):
        day = {"kind": "day", "date": "2025-03-20"}
        failure = self.expect_failure(cmp("pct_change", {"kind": "day", "date": "2025-03-10"}, time=day),
                                      "zero_base")
        self.assertIn("0", failure.detail)
        self.expect(cmp("difference", {"kind": "day", "date": "2025-03-10"}, time=day), "number", 4000)

    def test_compared_period_outside_data_abstains(self):
        dec = {"kind": "month", "month": 12, "year": 2024}
        self.expect_failure(cmp("pct_change", dec, time=JAN), "out_of_data_range")

    def test_overlapping_periods_abstain_instead_of_a_number(self):
        # The model put both months in time (Feb..Mar) and compared with Feb: a wrong number, abstain.
        both = {"kind": "range", "start": "2025-02-01", "end": "2025-03-31"}
        self.expect_failure(cmp("pct_change", FEB, time=both), "invalid_query")
        self.expect_failure(cmp("pct_change", MAR, time=MAR), "invalid_query")       # same period twice

    def test_changed_sign_rule_is_a_hard_abstain(self):
        changed = RULEBOOK.replace("giảm thì ra số âm", "luôn ra số dương")
        self.expect_failure(cmp("pct_change", FEB, time=MAR), "rule_changed", rulebook=changed)
        self.expect(cmp("is_higher", FEB, time=MAR), "boolean", True, rulebook=changed)


class TestCompareMembers(Case):
    def test_afternoon_vs_morning_uses_morning_as_base(self):
        # chiều 1500 vs sáng 6500: (1500 − 6500) / 6500 = −76.92 %, whichever side the model asks first.
        self.expect(cmp("pct_change", SANG, filters=[CHIEU]), "percent", -76.92)
        self.expect(cmp("pct_change", CHIEU, filters=[SANG]), "percent", -76.92)
        self.expect(cmp("difference", CHIEU, filters=[SANG]), "number", -5000)

    def test_which_side_and_yes_no(self):
        self.expect(cmp("which_higher", SANG, filters=[CHIEU]), "string", "Ca sáng")
        self.expect(cmp("is_higher", SANG, filters=[CHIEU]), "boolean", False)
        self.expect(cmp("is_higher", CHIEU, filters=[SANG]), "boolean", True)

    def test_shift_rule_changed_is_a_hard_abstain(self):
        changed = RULEBOOK.replace("mốc là ca sáng", "mốc là ca chiều")
        self.expect_failure(cmp("pct_change", SANG, filters=[CHIEU]), "rule_changed", rulebook=changed)

    def test_two_products(self):
        cafe, tra = ({"dimension": "mat_hang", "value": v} for v in ("Cà phê", "Trà"))
        self.expect(cmp("ratio", tra, filters=[cafe]), "number", 4.33)        # 6500 / 1500
        self.expect(cmp("which_higher", cafe, filters=[tra]), "string", "Cà phê")


class TestShareOfTotal(Case):
    def test_share_of_an_entity_and_a_group(self):
        self.expect(mq(output="share_of_total", filters=[{"dimension": "mat_hang", "value": "Cà phê"}]),
                    "percent", 81.25)
        self.expect(mq(output="share_of_total", filters=[{"dimension": "nhom_hang", "value": "Trà"}]),
                    "percent", 18.75)
        self.expect(mq(output="share_of_total", filters=[CHIEU]), "percent", 18.75)

    def test_group_filter_that_reaches_no_sale_abstains_instead_of_zero(self):
        # Sales lines with neither a product code nor a name of the product list cannot reach the master's
        # groups: not a true 0 %. (Lines without a code but with a listed name join on the name, ticket 16.)
        unlinked = "UPDATE gold_order_line SET product_key = NULL, product_name = product_name || ' (lẻ)'"
        no_codes = sme_gold([ORDERS, LINES, unlinked, PRODUCTS],
                            {"gold_order", "gold_order_line", "gold_product"})
        trà = {"dimension": "nhom_hang", "value": "Trà"}
        for raw in (mq(output="share_of_total", filters=[trà]), mq(filters=[trà])):
            with self.subTest(output=raw["output"]):
                result = execute_metric_query(raw, no_codes, AS_OF, RULEBOOK)
                assert isinstance(result, Failure), result
                self.assertEqual(result.kind, "filter_unreachable")

    def test_share_with_an_order_value_filter(self):
        big = {"measure": "doanh_thu", "op": ">=", "value": 1000}
        result = self.expect(mq(output="share_of_total", value_filters=[big]), "percent", 93.75)
        self.assertEqual(result.raw_output, {"part": 7500.0, "total": 8000.0})


class TestHavingCount(Case):
    def test_customers_days_and_products_over_a_threshold(self):
        by_customer = {"dimension": "khach_hang"}
        self.expect(mq("so_don", output="having_count", group_by=by_customer,
                       having={"op": ">=", "threshold": 2, "as_share": False}), "number", 1)
        self.expect(mq("so_don", output="having_count", group_by=by_customer,
                       having={"op": ">=", "threshold": 2, "as_share": True}), "percent", 33.33)
        by_day = {"time_grain": "day"}
        self.expect(mq(output="having_count", group_by=by_day,
                       having={"op": ">=", "threshold": 1500, "as_share": False}), "number", 3)
        self.expect(mq(output="having_count", group_by=by_day,
                       having={"op": ">", "threshold": 1500, "as_share": False}), "number", 2)
        self.expect(mq("so_don", output="having_count", group_by={"dimension": "mat_hang"},
                       having={"op": ">=", "threshold": 3, "as_share": False}), "number", 1)


class TestIsMonotonic(Case):
    def months(self, start, end, trend="increasing", **kw):
        return mq(output="is_monotonic", group_by={"time_grain": "month"}, trend=trend,
                  time={"kind": "range", "start": start, "end": end}, **kw)

    def test_strict_trend_over_whole_months(self):
        self.expect(self.months("2025-01-01", "2025-03-31"), "boolean", True)            # 2000, 3000, 8000
        self.expect(self.months("2025-01-01", "2025-03-31", "decreasing"), "boolean", False)
        self.expect(self.months("2025-02-01", "2025-03-31"), "boolean", True)

    def test_unsafe_series_abstain(self):
        self.expect_failure(self.months("2024-12-01", "2025-02-28"), "incomplete_series")   # no data in Dec
        self.expect_failure(self.months("2025-02-01", "2025-04-30"), "partial_period")     # April not over
        self.expect_failure(self.months("2025-01-15", "2025-03-31"), "invalid_query")      # cuts January
        self.expect_failure(self.months("2025-03-01", "2025-03-31"), "invalid_query")      # one point


class TestDaysFrom(Case):
    """``days_from``: "N ngày kể từ ngày D" counts D; the code adds the days (rulebook "Hiệu ứng tăng giá")."""

    def test_window_from_a_day_against_the_days_right_before(self):
        # Mar 2-8 (M1 2500, M2 1000, M3 500) = 4000 vs Feb 23 - Mar 1 (F3 1000): +300 %
        self.expect(cmp("pct_change", {"kind": "preceding"}, time={"kind": "days_from", "date": "2025-03-02", "n": 7}),
                    "percent", 300.0)
        self.expect(mq(time={"kind": "days_from", "date": "2025-03-02", "n": 7}), "number", 4000)

    def test_window_needs_its_rulebook_row(self):
        changed = RULEBOOK.replace("N ngày kể từ D (tính cả D)", "N ngày sau D")
        result = self.run_query(mq(time={"kind": "days_from", "date": "2025-03-02", "n": 7}), rulebook=changed)
        self.assertIsInstance(result, Failure)
        assert isinstance(result, Failure)
        self.assertEqual(result.kind, "rule_changed")


class TestSeries(Case):
    """``series``: the measure of each whole period, oldest first ("doanh thu từng tháng")."""

    def months(self, start, end, **kw):
        return mq(output="series", group_by={"time_grain": "month"},
                  time={"kind": "range", "start": start, "end": end}, **kw)

    def test_value_of_each_month_in_time_order(self):
        self.expect(self.months("2025-01-01", "2025-03-31"), "list", [2000, 3000, 8000])
        self.expect(self.months("2025-02-01", "2025-03-31", filters=[SANG]), "list", [2500, 6500])

    def test_unsafe_series_abstain(self):
        self.expect_failure(self.months("2024-12-01", "2025-02-28"), "incomplete_series")   # no data in Dec
        self.expect_failure(self.months("2025-02-01", "2025-04-30"), "partial_period")     # April not over
        self.expect_failure(self.months("2025-01-15", "2025-03-31"), "invalid_query")      # cuts January

    def test_series_needs_a_time_grain_and_a_period(self):
        self.expect_failure(mq(output="series", group_by={"dimension": "mat_hang"}), "invalid_query")
        self.expect_failure(mq(output="series", group_by={"time_grain": "month"}, time=None), "invalid_query")
        self.expect_failure(mq(output="series"), "invalid_query")


class TestValueFilters(Case):
    def test_order_level_threshold_before_counting_or_summing(self):
        at_least = {"measure": "doanh_thu", "op": ">=", "value": 1000}
        self.expect(mq("so_don", value_filters=[at_least]), "number", 3)                     # M1, M2, M4
        self.expect(mq("so_don", value_filters=[{**at_least, "op": ">"}]), "number", 2)      # M1, M4
        self.expect(mq(value_filters=[{**at_least, "op": "<"}]), "number", 500)             # M3
        # The threshold is on the whole order (M1 = 2500), not on the line of the filtered product.
        trà = {"dimension": "mat_hang", "value": "Trà"}
        self.expect(mq(filters=[trà], value_filters=[{**at_least, "value": 2000}]), "number", 500)


class TestValidator(Case):
    def test_invalid_combinations_are_rejected_with_reason(self):
        having = {"op": ">=", "threshold": 2, "as_share": False}
        cases = {
            "compare without compare": mq(output="compare"),
            "value with compare": {**cmp("pct_change", FEB), "output": "value"},
            "compare with group_by": cmp("pct_change", FEB, group_by={"time_grain": "month"}),
            "unknown compare op": cmp("growth", FEB),
            "which_higher on periods": cmp("which_higher", FEB),
            "periods without asked time": cmp("pct_change", FEB, time=None),
            "member without asked filter": cmp("pct_change", SANG),
            "member equal to asked": cmp("pct_change", SANG, filters=[SANG]),
            "preceding after a month": cmp("pct_change", {"kind": "preceding"}, time=MAR),
            "share without filter": mq(output="share_of_total"),
            "share of a ratio": mq("ty_le_huy", output="share_of_total", filters=[SANG]),
            "having without group_by": mq(output="having_count", having=having),
            "having below": mq(output="having_count", group_by={"time_grain": "day"}, having={**having, "op": "<"}),
            "having zero": mq(output="having_count", group_by={"time_grain": "day"}, having={**having, "threshold": 0}),
            "having on top_k": mq(output="top_k", k=2, group_by={"time_grain": "day"}, having=having),
            "trend by dimension": mq(output="is_monotonic", trend="increasing", group_by={"dimension": "mat_hang"}),
            "trend without time": mq(output="is_monotonic", trend="increasing", time=None,
                                     group_by={"time_grain": "month"}),
            "unknown trend": mq(output="is_monotonic", trend="up", group_by={"time_grain": "month"}),
            "trend on value": mq(trend="increasing"),
            "value filter on ratio": mq(value_filters=[{"measure": "ty_le_huy", "op": ">=", "value": 1}]),
            "value filter bad op": mq(value_filters=[{"measure": "doanh_thu", "op": "!=", "value": 1}]),
            "value filter text": mq(value_filters=[{"measure": "doanh_thu", "op": ">=", "value": "55k"}]),
        }
        for name, raw in cases.items():
            with self.subTest(case=name):
                result = self.run_query(raw)
                self.assertIsInstance(result, Failure, result)
                assert isinstance(result, Failure)
                self.assertIn(result.kind, {"invalid_query", "invalid_time_label"}, result.detail)
                self.assertTrue(result.detail)


class TestAnswerQuestion(unittest.TestCase):
    def ask(self, question, metric_query, as_of=AS_OF):
        model = FakeModel(metric_query)
        return answer_question("q", question, as_of, GOLD, RULEBOOK, None, model), model

    def test_relative_months_comparison(self):
        result, _ = self.ask("doanh thu tháng này hơn hay kém cùng kỳ tháng trước bao nhiêu %",
                             cmp("pct_change", {"kind": "last_month"}, time={"kind": "this_month"}),
                             as_of=dt.date(2025, 3, 9))
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "percent", "answer": 100.0})
        self.assertEqual(result.log["metric_query"]["compare"],
                         {"op": "pct_change", "against": {"kind": "last_month"}})
        self.assertEqual(result.log["output"]["compared_range"], {"start": "2025-02-01", "end": "2025-02-09"})
        self.assertIn(";\n", result.log["code"])

    def test_shift_comparison_links_both_members(self):
        result, model = self.ask("tháng 3/2025 doanh thu ca chiều chênh ca sáng bao nhiêu %",
                                 cmp("pct_change", SANG, filters=[CHIEU]))
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "percent", "answer": -76.92},
                         result.log["reason"])
        against = model.schemas[0]["properties"]["compare"]["anyOf"][1]["properties"]["against"]["anyOf"]
        self.assertIn({"const": "ca_ban_hang"}, [v["properties"].get("dimension") for v in against])

    def test_order_value_count_and_boolean_trend(self):
        result, _ = self.ask("tháng 3/2025 bao nhiêu đơn có tiền hàng từ 1.000 đồng trở lên",
                             mq("so_don", value_filters=[{"measure": "doanh_thu", "op": ">=", "value": 1000}]))
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": 3})
        result, _ = self.ask("doanh thu tháng 1, 2, 3/2025 có tăng liên tục không",
                             mq(output="is_monotonic", group_by={"time_grain": "month"}, trend="increasing",
                                time={"kind": "range", "start": "2025-01-01", "end": "2025-03-31"}))
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "boolean", "answer": True})

    def test_member_not_among_candidates_abstains(self):
        result, _ = self.ask("tháng 3/2025 doanh thu ca chiều bao nhiêu", cmp("pct_change", SANG, filters=[CHIEU]))
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "abstain"})
        self.assertIn("entity_not_linked", result.log["reason"])


if __name__ == "__main__":
    unittest.main()
