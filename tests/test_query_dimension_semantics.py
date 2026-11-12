"""Dimension semantics of rulebook §3 (answer-path ticket 16), on synthetic gold.

Customer identity ("Xác định khách"):
  shop WITH codes   order  key  name      revenue        shop WITHOUT codes  order  name          revenue
                    K1     C1   An        1000                               N1     Nguyễn An     1000
                    K2     C1   An        2000                               N2     nguyen  an    2000
                    K3     C2   An        500                                N3     NGUYỄN AN.    500
                    K4     C3   Bình      700                                N4     Nguyễn Anh    4000
                    K5     -    Khách lẻ  9000                               N5     Khách lẻ      9000
                    K6     -    Chi       8000                               N6     Bình          700
                                                                             N7     KL            9000
                                                                             N8     lẻ            9000
                                                                             N9     Nguyễn An     100
  With codes: customers C1 (2 orders, 3000), C2 (1, 500), C3 (1, 700); K5, K6 have no code -> walk-in.
  Without codes: "Nguyễn An" spelled three ways (case, accents, spacing, punctuation) is one customer
  (4 orders, 3600), named by its most used spelling "Nguyễn An"; "Nguyễn Anh" differs by a letter -> another customer (4000); Bình (700); "Khách lẻ", "KL", "lẻ"
  are walk-ins, not customers.

Service fee and product groups ("Mặt hàng", "Nhóm hàng"), shop S, every order 'Hoàn thành' in 2025-03:
  order  lines (name, amount)
  S1     Cà phê 1000, Phí phục vụ 100
  S2     Cà phê 1000, Phí phục vụ 100
  S3     Trà 500, Phí phục vụ 50
  S4     Bánh 300
  Distinct orders per item: Phí phục vụ 3, Cà phê 2, Trà 1, Bánh 1 -> items in >= 2 orders: 1 (Cà phê).
  Revenue 3050 (fee included); group "Đồ uống" (Cà phê, Trà) 2500 -> share 81.97 %.
  Sales lines carry no product code; names match the product list written with other case, accents, spacing.
"""

import datetime as dt
import unittest
from collections.abc import Sequence

from datamate.query import Executed, Failure, execute_metric_query
from tests.query_helpers import RULEBOOK, sme_gold

AS_OF = dt.date(2025, 4, 10)
MAR = {"kind": "month", "month": 3, "year": 2025}
TABLES = {"gold_order", "gold_order_line", "gold_product"}


def orders(rows: Sequence[tuple[str, str | None, str]], amounts: Sequence[int]) -> str:
    values = ",\n".join(
        f"('{oid}', DATE '2025-03-0{i + 1}', TIMESTAMP '2025-03-0{i + 1} 09:00:00', "
        f"{'NULL' if key is None else repr(key)}, '{name}', 'tien mat', 'Hoàn thành', 'hoan_thanh', {amt})"
        for i, ((oid, key, name), amt) in enumerate(zip(rows, amounts, strict=True)))
    return (f"CREATE TABLE gold_order AS SELECT * FROM (VALUES {values}) t(order_id, order_date, order_datetime, "
            "customer_key, customer_name, payment_method, status_raw, status, order_goods_amount)")


def lines(rows: Sequence[tuple[str, str | None, str, int]]) -> str:
    values = ",\n".join(
        f"('{oid}', {n}, {'NULL' if key is None else repr(key)}, '{name}', 'ly', 1.0, 1.0, {amt}, {amt}, NULL)"
        for n, (oid, key, name, amt) in enumerate(rows, start=1))
    return (f"CREATE TABLE gold_order_line AS SELECT * FROM (VALUES {values}) t(order_id, line_no, product_key, "
            "product_name, unit, quantity, base_quantity, unit_price, line_amount, cost_per_sale_unit)")


PRODUCTS = """
CREATE TABLE gold_product AS SELECT * FROM (VALUES
  ('SP1', 'Cà phê', 'Đồ uống', 'ly', 500, 1000),
  ('SP2', 'Trà',    'Đồ uống', 'ly', 200, 500),
  ('SP3', 'Bánh',   'Đồ ăn',   'cái', 100, 300)
) t(product_key, product_name, product_group, base_unit, cost_per_base_unit, current_price)
"""

WITH_CODES = [("K1", "C1", "An"), ("K2", "C1", "An"), ("K3", "C2", "An"), ("K4", "C3", "Bình"),
              ("K5", None, "Khách lẻ"), ("K6", None, "Chi")]
WITH_CODES_AMOUNTS = [1000, 2000, 500, 700, 9000, 8000]
NO_CODES = [("N1", None, "Nguyễn An"), ("N2", None, "nguyen  an"), ("N3", None, "NGUYỄN AN."),
            ("N4", None, "Nguyễn Anh"), ("N5", None, "Khách lẻ"), ("N6", None, "Bình"), ("N7", None, "KL"),
            ("N8", None, "lẻ"), ("N9", None, "Nguyễn An")]
NO_CODES_AMOUNTS = [1000, 2000, 500, 4000, 9000, 700, 9000, 9000, 100]


def customer_gold(rows, amounts):
    order_lines = [(oid, "SP1", "Cà phê", amt) for (oid, _, _), amt in zip(rows, amounts, strict=True)]
    return sme_gold([orders(rows, amounts), lines(order_lines), PRODUCTS], TABLES)


SHOP_ORDERS = [("S1", None, "x"), ("S2", None, "x"), ("S3", None, "x"), ("S4", None, "x")]
SHOP_LINES = [("S1", None, "cà phê", 1000), ("S1", None, "Phí phục vụ", 100),
              ("S2", None, "cà phê", 1000), ("S2", None, "Phí phục vụ", 100),
              ("S3", None, " Tra", 500), ("S3", None, "Phí phục vụ", 50),
              ("S4", None, "Bánh", 300)]
SHOP = sme_gold([orders(SHOP_ORDERS, [1100, 1100, 550, 300]), lines(SHOP_LINES), PRODUCTS], TABLES)


def mq(measure="doanh_thu", *, output="value", filters=(), group_by=None, k=None, having=None):
    return {"reasoning": "r", "measure": measure, "filters": [dict(f) for f in filters], "value_filters": [],
            "time": MAR, "group_by": group_by, "output": output, "k": k, "compare": None, "having": having,
            "trend": None}


def having(threshold, as_share=False):
    return {"op": ">=", "threshold": threshold, "as_share": as_share}


class Case(unittest.TestCase):
    def expect(self, gold, raw, atype, value):
        result = execute_metric_query(raw, gold, AS_OF, RULEBOOK)
        self.assertIsInstance(result, Executed, result)
        assert isinstance(result, Executed)
        self.assertEqual((result.answer_type, result.value), (atype, value))
        return result


class TestCustomerIdentity(Case):
    BY = {"dimension": "khach_hang"}

    def test_shop_with_codes_counts_codes_and_skips_orders_without_one(self):
        gold = customer_gold(WITH_CODES, WITH_CODES_AMOUNTS)
        self.expect(gold, mq("so_don", output="having_count", group_by=self.BY, having=having(1)), "number", 3)
        self.expect(gold, mq("so_don", output="having_count", group_by=self.BY, having=having(2)), "number", 1)
        self.expect(gold, mq("so_don", output="having_count", group_by=self.BY, having=having(2, True)),
                    "percent", 33.33)
        # two codes named "An" are two customers: C1 3000 beats C2 500, walk-ins (9000, 8000) are not ranked
        self.expect(gold, mq(output="argmax", group_by=self.BY), "string", "An")
        self.expect(gold, mq(output="top_k", k=3, group_by=self.BY), "list", ["An", "Bình", "An"])

    def test_shop_without_codes_merges_spellings_and_drops_walk_ins(self):
        gold = customer_gold(NO_CODES, NO_CODES_AMOUNTS)
        self.expect(gold, mq("so_don", output="having_count", group_by=self.BY, having=having(1)), "number", 3)
        self.expect(gold, mq("so_don", output="having_count", group_by=self.BY, having=having(3)), "number", 1)
        # "Nguyễn An" in three spellings: 3600 < "Nguyễn Anh" 4000; walk-ins (9000 each) are not customers
        self.expect(gold, mq(output="argmax", group_by=self.BY), "string", "Nguyễn Anh")
        result = self.expect(gold, mq(output="top_k", k=2, group_by=self.BY), "list", ["Nguyễn Anh", "Nguyễn An"])
        self.assertEqual(result.raw_output[1][1], 3600.0)

    def test_filter_on_one_spelling_reaches_the_whole_customer(self):
        gold = customer_gold(NO_CODES, NO_CODES_AMOUNTS)
        self.expect(gold, mq(filters=[{"dimension": "khach_hang", "value": "nguyen  an"}]), "number", 3600)


class TestServiceFeeIsNotAnItem(Case):
    def test_fee_is_not_counted_or_ranked_but_stays_in_revenue(self):
        by_item = {"dimension": "mat_hang"}
        self.expect(SHOP, mq("so_don", output="having_count", group_by=by_item, having=having(2)), "number", 1)
        self.expect(SHOP, mq("so_don", output="argmax", group_by=by_item), "string", "cà phê")
        self.expect(SHOP, mq(), "number", 3050)


class TestOneItemManySpellings(Case):
    """One product written two ways (case only) is one item: in filters, rankings and linking.

    With codes: order C1 'COSTAR OMEGA 3' SP9 x3, C2 two lines 'Costar Omega 3' SP9 x2 + x3, C3 'Trà' SP2
    x6 -> Costar 8 units, so it beats Trà on quantity only once merged; its label is the spelling on most
    lines ('Costar Omega 3').
    Without codes: 'Bánh mì' x2 (200) and 'BANH MI' x2 (200) are one item, 4 units.
    """

    ROWS = [("C1", None, "x"), ("C2", None, "x"), ("C3", None, "x")]

    @staticmethod
    def lines_with_quantity(rows):
        values = ",\n".join(
            f"('{oid}', {n}, {'NULL' if key is None else repr(key)}, '{name}', 'lo', {qty}, {qty}, 100, "
            f"{qty * 100}, NULL)" for n, (oid, key, name, qty) in enumerate(rows, start=1))
        return (f"CREATE TABLE gold_order_line AS SELECT * FROM (VALUES {values}) t(order_id, line_no, "
                "product_key, product_name, unit, quantity, base_quantity, unit_price, line_amount, "
                "cost_per_sale_unit)")

    def coded(self):
        return sme_gold([orders(self.ROWS, [300, 500, 600]),
                         self.lines_with_quantity([("C1", "SP9", "COSTAR OMEGA 3", 3),
                                                   ("C2", "SP9", "Costar Omega 3", 2),
                                                   ("C2", "SP9", "Costar Omega 3", 3),
                                                   ("C3", "SP2", "Trà", 6)]), PRODUCTS], TABLES)

    def test_filter_on_one_spelling_counts_every_spelling(self):
        gold = self.coded()
        item = [{"dimension": "mat_hang", "value": "COSTAR OMEGA 3"}]
        self.expect(gold, mq("so_luong_ban", filters=item), "number", 8.0)

    def test_ranking_merges_spellings_and_names_the_most_used_one(self):
        result = self.expect(self.coded(), mq("so_luong_ban", output="argmax", group_by={"dimension": "mat_hang"}),
                             "string", "Costar Omega 3")
        self.assertEqual(result.raw_output[0][1], 8.0)

    def test_linking_offers_one_candidate_per_item(self):
        from datamate.linking import LinkParams, ambiguity
        cands = self.coded().entity_index().candidates("Costar Omega 3 bán được bao nhiêu lọ", LinkParams())
        items = [c for c in cands if c.dimension == "mat_hang"]
        self.assertEqual(len(items), 1)
        self.assertIsNone(ambiguity(items[0], cands))

    def test_without_codes_spellings_merge_by_name(self):
        gold = sme_gold([orders(self.ROWS[:2], [200, 200]),
                         self.lines_with_quantity([("C1", None, "Bánh mì", 2), ("C2", None, "BANH MI", 2)]),
                         PRODUCTS], TABLES)
        self.expect(gold, mq("so_luong_ban", filters=[{"dimension": "mat_hang", "value": "BANH MI"}]), "number", 4.0)


class TestGroupByNameWithoutCode(Case):
    GROUP = {"dimension": "nhom_hang", "value": "Đồ uống"}

    def test_group_filter_joins_on_the_name_when_the_line_has_no_code(self):
        self.expect(SHOP, mq(filters=[self.GROUP]), "number", 2500)
        self.expect(SHOP, mq(output="share_of_total", filters=[self.GROUP]), "percent", 81.97)

    def test_group_by_product_group_uses_the_name(self):
        self.expect(SHOP, mq(output="argmax", group_by={"dimension": "nhom_hang"}), "string", "Đồ uống")

    def test_unknown_names_still_abstain(self):
        gold = sme_gold([orders(SHOP_ORDERS[:1], [100]), lines([("S1", None, "Món lạ", 100)]), PRODUCTS], TABLES)
        result = execute_metric_query(mq(filters=[self.GROUP]), gold, AS_OF, RULEBOOK)
        assert isinstance(result, Failure), result
        self.assertEqual(result.kind, "filter_unreachable")


if __name__ == "__main__":
    unittest.main()
