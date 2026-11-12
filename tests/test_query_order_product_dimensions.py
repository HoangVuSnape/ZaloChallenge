"""Order and product dimensions of answer-path ticket 14, on synthetic gold, against hand-computed answers.

Café (every order in 2025-03; C4 is cancelled, so it counts nowhere):
  order  customer        group on order  channel    staff  lines (name, amount)
  C1     K1 An           VIP             Online     Lan    Cà phê (M) 1000, Trà (L) 800
  C2     K2 Bình         -               Tại quầy   Minh   cà phê (l) 1200, Bánh 300
  C3     - Khách lẻ      lẻ              Tại quầy   Lan    Trà (m) 700
  C4     K1 An           VIP             Online     Minh   Cà phê (M) 5000   (huỷ)
  C5     K2 Bình         -               Tại quầy   Minh   Bánh 100
  C6     K2 Bình         -               Tại quầy   Minh   Bánh 100
  Customer list: K1 VIP, K2 Thường (K2's orders carry no group, so they take it from the list).
  Revenue 4200. Group (§1): VIP 1800, Thường 1700; the walk-in C3 (700) is in no group, not even "lẻ",
  and still counts in the shop total -> VIP share 1800 / 4200 = 42.86 %.
  Channel: Tại quầy 2400, Online 1800. Staff (§3, by revenue): Lan 2500 in 2 orders, Minh 1700 in 3.
  Size (§6, name ends in (M)/(L), any case): M 1000 + 700 = 1700, L 800 + 1200 = 2000.

Pharmacy (every order in 2025-03):
  product  name               active ingredient       prescription
  T1       Paracetamol 500mg  Paracetamol             false
  T2       Amoxicillin 500mg  Amoxicillin             true
  T3       Panadol Extra      Paracetamol, Caffeine   - (not flagged)
  order P1: T1 1000, T2 3000; P2: T3 500, T1 200. Revenue 4700.
  Ingredient (§6, written exactly so; a combination is its own kind): Paracetamol 1200, Amoxicillin 3000,
  "Paracetamol, Caffeine" 500. Prescription (§6): kê đơn 3000 (63.83 %), không kê đơn 1700 (T3 included).
"""

import datetime as dt
import unittest

from datamate.query import Executed, execute_metric_query
from tests.query_helpers import RULEBOOK, sme_gold

AS_OF = dt.date(2025, 4, 10)
MAR = {"kind": "month", "month": 3, "year": 2025}
NEW_DIMENSIONS = {"nhom_khach", "kenh_ban", "nhan_vien", "size_mon", "hoat_chat", "ke_don"}


def _orders(rows) -> str:
    values = ",\n".join(
        f"('{oid}', DATE '2025-03-0{i + 1}', TIMESTAMP '2025-03-0{i + 1} 09:00:00', "
        f"{'NULL' if key is None else repr(key)}, '{name}', 'tien mat', '{status}', '{status}', 0, "
        f"{'NULL' if group is None else repr(group)}, '{channel}', '{staff}')"
        for i, (oid, key, name, group, channel, staff, status) in enumerate(rows))
    return (f"CREATE TABLE gold_order AS SELECT * FROM (VALUES {values}) t(order_id, order_date, order_datetime, "
            "customer_key, customer_name, payment_method, status_raw, status, order_goods_amount, "
            "customer_group, sales_channel, employee)")


def _lines(rows) -> str:
    values = ",\n".join(
        f"('{oid}', {n}, {'NULL' if key is None else repr(key)}, '{name}', 'cai', 1.0, 1.0, {amt}, {amt}, NULL)"
        for n, (oid, key, name, amt) in enumerate(rows, start=1))
    return (f"CREATE TABLE gold_order_line AS SELECT * FROM (VALUES {values}) t(order_id, line_no, product_key, "
            "product_name, unit, quantity, base_quantity, unit_price, line_amount, cost_per_sale_unit)")


CAFE = sme_gold([
    _orders([("C1", "K1", "An", "VIP", "Online", "Lan", "hoan_thanh"),
             ("C2", "K2", "Bình", None, "Tại quầy", "Minh", "hoan_thanh"),
             ("C3", None, "Khách lẻ", "lẻ", "Tại quầy", "Lan", "hoan_thanh"),
             ("C4", "K1", "An", "VIP", "Online", "Minh", "huy"),
             ("C5", "K2", "Bình", None, "Tại quầy", "Minh", "hoan_thanh"),
             ("C6", "K2", "Bình", None, "Tại quầy", "Minh", "hoan_thanh")]),
    _lines([("C1", None, "Cà phê (M)", 1000), ("C1", None, "Trà (L)", 800),
            ("C2", None, "cà phê (l)", 1200), ("C2", None, "Bánh", 300),
            ("C3", None, "Trà (m)", 700), ("C4", None, "Cà phê (M)", 5000),
            ("C5", None, "Bánh", 100), ("C6", None, "Bánh", 100)]),
    "CREATE TABLE gold_customer AS SELECT * FROM (VALUES ('K1', 'An', 'VIP'), ('K2', 'Bình', 'Thường')) "
    "t(customer_key, customer_name, customer_group)",
], {"gold_order", "gold_order_line", "gold_customer"})

PHARMACY = sme_gold([
    _orders([("P1", None, "Khách lẻ", None, "Tại quầy", "Lan", "hoan_thanh"),
             ("P2", None, "Khách lẻ", None, "Tại quầy", "Lan", "hoan_thanh")]),
    _lines([("P1", "T1", "Paracetamol 500mg", 1000), ("P1", "T2", "Amoxicillin 500mg", 3000),
            ("P2", "T3", "Panadol Extra", 500), ("P2", "T1", "Paracetamol 500mg", 200)]),
    """CREATE TABLE gold_product AS SELECT * FROM (VALUES
         ('T1', 'Paracetamol 500mg', 'Thuốc', 'viên', 10, 20, 'Paracetamol', FALSE),
         ('T2', 'Amoxicillin 500mg', 'Thuốc', 'viên', 10, 20, 'Amoxicillin', TRUE),
         ('T3', 'Panadol Extra', 'Thuốc', 'viên', 10, 20, 'Paracetamol, Caffeine', NULL)
       ) t(product_key, product_name, product_group, base_unit, cost_per_base_unit, current_price,
           active_ingredient, prescription_flag)""",
], {"gold_order", "gold_order_line", "gold_product"})


def mq(measure="doanh_thu", *, output="value", filters=(), group_by=None, k=None):
    return {"reasoning": "r", "measure": measure, "filters": [dict(f) for f in filters], "value_filters": [],
            "time": MAR, "group_by": group_by, "output": output, "k": k, "compare": None, "having": None,
            "trend": None}


def by(dimension: str, value: str) -> list[dict[str, str]]:
    return [{"dimension": dimension, "value": value}]


class Case(unittest.TestCase):
    def expect(self, gold, raw, atype, value):
        result = execute_metric_query(raw, gold, AS_OF, RULEBOOK)
        self.assertIsInstance(result, Executed, result)
        assert isinstance(result, Executed)
        self.assertEqual((result.answer_type, result.value), (atype, value))
        return result


class TestCatalogue(unittest.TestCase):
    def test_new_dimensions_are_available_and_indexed(self):
        available = set(CAFE.available_dimensions()) | set(PHARMACY.available_dimensions())
        self.assertLessEqual(NEW_DIMENSIONS, available)
        cafe, pharmacy = CAFE.dimension_values(), PHARMACY.dimension_values()
        self.assertEqual(cafe["nhom_khach"], {"VIP", "Thường"})       # "lẻ" is a walk-in, not a group
        self.assertEqual(cafe["kenh_ban"], {"Online", "Tại quầy"})
        self.assertEqual(cafe["nhan_vien"], {"Lan", "Minh"})
        self.assertEqual(cafe["size_mon"], {"size_m", "size_l"})
        self.assertEqual(pharmacy["hoat_chat"], {"Paracetamol", "Amoxicillin", "Paracetamol, Caffeine"})
        self.assertEqual(pharmacy["ke_don"], {"ke_don", "khong_ke_don"})

    def test_a_shop_without_the_gold_column_does_not_offer_the_dimension(self):
        self.assertNotIn("hoat_chat", CAFE.available_dimensions())
        self.assertNotIn("ke_don", CAFE.available_dimensions())


class TestCustomerGroup(Case):
    def test_group_from_the_order_or_else_the_customer_list(self):
        self.expect(CAFE, mq(filters=by("nhom_khach", "VIP")), "number", 1800)
        self.expect(CAFE, mq(filters=by("nhom_khach", "Thường")), "number", 1700)

    def test_walk_in_is_in_no_group_but_counts_in_the_shop_total(self):
        self.expect(CAFE, mq(output="share_of_total", filters=by("nhom_khach", "VIP")), "percent", 42.86)
        self.expect(CAFE, mq(output="top_k", k=3, group_by={"dimension": "nhom_khach"}), "list", ["VIP", "Thường"])


class TestChannelAndStaff(Case):
    def test_channel(self):
        self.expect(CAFE, mq(filters=by("kenh_ban", "Online")), "number", 1800)
        self.expect(CAFE, mq(output="argmax", group_by={"dimension": "kenh_ban"}), "string", "Tại quầy")

    def test_best_staff_by_revenue_not_by_orders(self):
        self.expect(CAFE, mq(output="argmax", group_by={"dimension": "nhan_vien"}), "string", "Lan")
        self.expect(CAFE, mq("so_don", output="argmax", group_by={"dimension": "nhan_vien"}), "string", "Minh")
        self.expect(CAFE, mq(filters=by("nhan_vien", "Minh")), "number", 1700)   # cancelled C4 excluded


class TestDrinkSize(Case):
    def test_size_from_the_name_suffix_in_any_case(self):
        self.expect(CAFE, mq(filters=by("size_mon", "size_m")), "number", 1700)
        self.expect(CAFE, mq(filters=by("size_mon", "size_l")), "number", 2000)

    def test_ranked_size_answers_with_its_label(self):
        self.expect(CAFE, mq(output="argmax", group_by={"dimension": "size_mon"}), "string", "Size L")


class TestPharmacy(Case):
    def test_ingredient_exactly_as_written_and_combinations_apart(self):
        self.expect(PHARMACY, mq(filters=by("hoat_chat", "Paracetamol")), "number", 1200)
        self.expect(PHARMACY, mq(filters=by("hoat_chat", "Paracetamol, Caffeine")), "number", 500)
        self.expect(PHARMACY, mq(output="argmax", group_by={"dimension": "hoat_chat"}), "string", "Amoxicillin")

    def test_prescription_flag_and_everything_else_is_not_prescribed(self):
        self.expect(PHARMACY, mq(filters=by("ke_don", "ke_don")), "number", 3000)
        self.expect(PHARMACY, mq(filters=by("ke_don", "khong_ke_don")), "number", 1700)
        self.expect(PHARMACY, mq(output="share_of_total", filters=by("ke_don", "ke_don")), "percent", 63.83)
        self.expect(PHARMACY, mq(output="argmax", group_by={"dimension": "ke_don"}), "string", "Thuốc kê đơn")


if __name__ == "__main__":
    unittest.main()
