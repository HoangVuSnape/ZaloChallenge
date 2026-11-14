"""``cube_sales`` built as a view on synthetic gold tables (ADR 0003, migration step 1)."""

import unittest

import duckdb

from datamate.semantic.gold import GoldAvailability
from datamate.semantic.gold_cubes import CUBE_SALES_COLUMNS, build_cube_sales
from datamate.semantic.metadata import load_metrics, load_vocabulary

METRICS = load_metrics(load_vocabulary())

ORDERS = """
CREATE TABLE gold_order AS SELECT * FROM (VALUES
  ('HD1', DATE '2025-03-01', TIMESTAMP '2025-03-01 09:30:00', 'An',  'tien mat', 'Hoàn thành', 'hoan_thanh', 300),
  ('HD2', DATE '2025-03-02', TIMESTAMP '2025-03-02 15:00:00', 'Binh', 'chuyen khoan', 'Huỷ',     'huy',        500),
  ('HD3', DATE '2025-03-31', NULL,                            NULL,   NULL,      NULL,           'dang_giao',  700),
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


def connect(with_lines: bool) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    _ = con.execute(ORDERS)
    tables = {"gold_order"}
    if with_lines:
        _ = con.execute(LINES)
        tables.add("gold_order_line")
    assert build_cube_sales(con, GoldAvailability({}, frozenset(tables)), METRICS)
    return con


def one(con: duckdb.DuckDBPyConnection, sql: str):
    row = con.execute(sql).fetchone()
    assert row is not None
    return row[0] if len(row) == 1 else row


class TestCubeSalesOnGold(unittest.TestCase):
    def test_columns_match_metrics_catalogue(self):
        declared = METRICS.cubes["cube_sales"].columns
        self.assertEqual(set(CUBE_SALES_COLUMNS), set(declared))
        con = connect(with_lines=True)
        cols = [d[0] for d in con.execute("SELECT * FROM cube_sales LIMIT 0").description]
        self.assertEqual(cols, list(CUBE_SALES_COLUMNS))

    def test_no_gold_order_no_cube(self):
        con = duckdb.connect()
        self.assertFalse(build_cube_sales(con, GoldAvailability({}, frozenset()), METRICS))

    def test_revenue_counts_and_rates_follow_order_status(self):
        con = connect(with_lines=True)
        march = "ngay_dat BETWEEN '2025-03-01' AND '2025-03-31'"
        # HD1 lines (300) + HD3 without lines (its goods amount 700); HD2 is cancelled.
        self.assertEqual(one(con, f"SELECT SUM(doanh_thu_chuan) FROM cube_sales WHERE {march}"), 1000.0)
        self.assertEqual(one(con, f"SELECT COUNT(DISTINCT ma_don_hang) FROM cube_sales WHERE {march} "
                                  "AND is_valid_revenue"), 2)
        self.assertEqual(one(con, f"SELECT COUNT(DISTINCT ma_don_hang) FROM cube_sales WHERE {march} "
                                  "AND trang_thai_don = 'huy'"), 1)
        # A returned order is out of revenue even though its line amount is positive.
        self.assertEqual(one(con, "SELECT SUM(doanh_thu_chuan) FROM cube_sales WHERE thang = '2025-04'"), 0.0)

    def test_line_attributes_shift_and_margin(self):
        con = connect(with_lines=True)
        row = one(con, "SELECT ca_ban_hang, ten_san_pham, so_luong, lai_gop, ten_khach_hang, nam, trang_thai "
                       "FROM cube_sales WHERE ma_don_hang = 'HD1' AND ma_san_pham = 'SP1'")
        self.assertEqual(row, ("sang", "Cà phê", 2.0, 80.0, "An", 2025, "Hoàn thành"))
        self.assertEqual(one(con, "SELECT ca_ban_hang FROM cube_sales WHERE ma_don_hang = 'HD2'"), "chieu")
        self.assertEqual(one(con, "SELECT ca_ban_hang FROM cube_sales WHERE ma_don_hang = 'HD3'"), "khac")
        self.assertEqual(one(con, "SELECT so_luong_co_ban FROM cube_sales WHERE ma_don_hang = 'HD4'"), 10.0)

    def test_lines_without_names_take_the_catalogue_name(self):
        # Like biz_123: sales lines carry only the product code, the name lives in the product catalogue.
        con = duckdb.connect()
        _ = con.execute(ORDERS)
        _ = con.execute(LINES.replace("'Cà phê'", "NULL").replace("'Trà'", "NULL"))
        _ = con.execute("CREATE TABLE gold_product AS SELECT * FROM (VALUES ('SP1', 'Cà phê'), ('SP2', 'Trà (L)')) "
                        "t(product_key, product_name)")
        tables = frozenset({"gold_order", "gold_order_line", "gold_product"})
        assert build_cube_sales(con, GoldAvailability({}, tables), METRICS)
        rows = con.execute("SELECT DISTINCT san_pham, ten_san_pham, ten_san_pham_chuan, size_mon FROM cube_sales "
                           "WHERE ma_san_pham IS NOT NULL ORDER BY 1").fetchall()
        self.assertEqual(rows, [("SP1", "Cà phê", "Cà phê", None), ("SP2", "Trà (L)", "Trà (L)", "size_l")])

    def test_orders_without_customer_names_take_the_list_name(self):
        # Like biz_123: orders carry only the customer code, the name lives in the customer list.
        con = duckdb.connect()
        _ = con.execute("CREATE TABLE gold_order AS SELECT * FROM (VALUES "
                        "('HD1', DATE '2025-03-01', TIMESTAMP '2025-03-01 09:00:00', 'KH1', NULL, 'Hoàn thành', "
                        "'hoan_thanh', 300, NULL, 'tien mat'), "
                        "('HD2', DATE '2025-03-02', TIMESTAMP '2025-03-02 09:00:00', NULL, 'Khách lẻ', 'Hoàn thành', "
                        "'hoan_thanh', 200, NULL, 'tien mat')) t(order_id, order_date, order_datetime, customer_key, "
                        "customer_name, status_raw, status, order_goods_amount, customer_group, payment_method)")
        _ = con.execute("CREATE TABLE gold_customer AS SELECT * FROM (VALUES ('KH1', 'Đỗ Đức An', 'thân thiết')) "
                        "t(customer_key, customer_name, customer_group)")
        tables = frozenset({"gold_order", "gold_customer"})
        assert build_cube_sales(con, GoldAvailability({}, tables), METRICS)
        rows = con.execute("SELECT ma_don_hang, ten_khach_hang, ten_khach_hang_chuan, nhom_khach FROM cube_sales "
                           "ORDER BY 1").fetchall()
        self.assertEqual(rows, [("HD1", "Đỗ Đức An", "Đỗ Đức An", "thân thiết"), ("HD2", "Khách lẻ", None, None)])

    def test_header_only_gold_gives_one_row_per_order(self):
        con = connect(with_lines=False)
        self.assertEqual(one(con, "SELECT COUNT(*) FROM cube_sales"), 4)
        self.assertEqual(one(con, "SELECT SUM(doanh_thu_chuan) FROM cube_sales"), 1000.0)


if __name__ == "__main__":
    _ = unittest.main()
