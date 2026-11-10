"""cube_sales order status follows rulebook §1/§8 (synthetic tables only; no ``data/`` access).

- Every raw status folds to one of four states: hoan_thanh, huy, tra_hang, dang_giao.
- Cancelled and returned orders are out of revenue as a whole, even when only one line is returned.
- Orders in delivery still count.
"""

import unicodedata
import unittest
from typing import Any

import duckdb
import polars as pl

from datamate.core.types import CleanedTable, CleaningStats
from datamate.semantic.cube_builder import CubeBuilder
from datamate.semantic.table_classifier import TableClassifier
from datamate.storage.duckdb_manager import DuckDBManager


def _canonical(values: list[Any]) -> list[str]:
    con = duckdb.connect()
    _ = con.execute("CREATE TABLE s (i INTEGER, v VARCHAR)")
    _ = con.executemany("INSERT INTO s VALUES (?, ?)", [[i, v] for i, v in enumerate(values)])
    rows = con.execute(f"SELECT {CubeBuilder.canonical_status_sql('v')} FROM s ORDER BY i").fetchall()
    con.close()
    return [r[0] for r in rows]


class TestCanonicalStatus(unittest.TestCase):
    def test_observed_spellings(self):
        cases = {
            "huy": ["Đã hủy", "hủy", "Huỷ đơn", "Đã huỷ", "hủy đơn", "Đã hủy đơn", "khách hủy",
                    "cancel", "cancelled", "Không giao được", "HUỶ",
                    unicodedata.normalize("NFD", "Đã hủy")],
            "tra_hang": ["trả hàng", "Đã trả hàng", "Trả hàng", "trả lại", "Hoàn trả", "hàng trả về",
                         "Đổi trả", "Đã hoàn hàng", "returned"],
            "dang_giao": ["Đang giao hàng", "Đang giao", "Đang vận chuyển", "Đang xử lý",
                          "Đang giao dịch", "đang gửi", "Chờ giao", "shipping"],
            "hoan_thanh": ["Hoàn thành", "Đã hoàn thành", "xong", "đã xong", "ok", "đã lấy",
                           "Đã giao", "Thành công", "completed", None],
        }
        for state, values in cases.items():
            with self.subTest(state=state):
                self.assertEqual(_canonical(values), [state] * len(values))


def _scalar(con: duckdb.DuckDBPyConnection, sql: str) -> Any:
    row = con.execute(sql).fetchone()
    assert row is not None
    return row[0]


class TestOrderLevelRevenue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        df = pl.DataFrame({
            "Mã đơn hàng": ["D1", "D1", "D2", "D2", "D3", "D4", "D5", None, None],
            "Ngày": ["2025-01-01"] * 9,
            "Tên hàng hóa": ["A", "B", "A", "B", "A", "A", "A", "A", "B"],
            "Số lượng": [1.0] * 9,
            "Thành tiền": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0],
            # D2: one returned line makes the whole order returned. D3 cancelled (new spelling).
            # D4 in delivery still counts. Lines without an order ID stand alone.
            "Trạng thái": ["Hoàn thành", "Hoàn thành", "Hoàn thành", "trả lại", "Không giao được",
                           "Đang giao hàng", "Đã huỷ", "xong", "hủy"],
        })
        table = CleanedTable(
            table_name="so_ban_hang", original_file="x.xlsx", sheet_name="Sheet1", df=df,
            stats=CleaningStats(original_rows=df.height, cleaned_rows=df.height), column_names=df.columns,
        )
        tables = {"so_ban_hang": table}
        classifications = TableClassifier.classify_all(tables)
        cls.con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(cls.con, tables, create_normalized_views=False)
        _ = CubeBuilder.build_all_cubes(cls.con, tables, classifications)

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def test_row_count_unchanged(self):
        self.assertEqual(_scalar(self.con, "SELECT COUNT(*) FROM cube_sales"), 9)

    def test_order_status_is_whole_order(self):
        rows = self.con.execute(
            "SELECT ma_don_hang, ANY_VALUE(trang_thai_don) FROM cube_sales "
            "WHERE ma_don_hang IS NOT NULL GROUP BY 1 ORDER BY 1"
        ).fetchall()
        self.assertEqual(rows, [
            ("D1", "hoan_thanh"), ("D2", "tra_hang"), ("D3", "huy"), ("D4", "dang_giao"), ("D5", "huy"),
        ])

    def test_revenue_excludes_cancelled_and_returned_orders(self):
        # D1 (10 + 20) + D4 (60, in delivery) + the completed line without an order ID (80).
        self.assertEqual(_scalar(self.con, "SELECT SUM(doanh_thu_chuan) FROM cube_sales"), 170.0)
        self.assertEqual(
            _scalar(self.con, "SELECT COUNT(DISTINCT ma_don_hang) FROM cube_sales WHERE is_valid_revenue"), 2
        )
        # The returned order's untouched line is excluded too.
        self.assertEqual(
            _scalar(self.con, "SELECT doanh_thu_chuan FROM cube_sales WHERE ma_don_hang = 'D2' AND thanh_tien = 30"),
            0.0,
        )

    def test_raw_status_is_kept(self):
        self.assertEqual(
            _scalar(self.con, "SELECT trang_thai FROM cube_sales WHERE ma_don_hang = 'D3'"), "Không giao được"
        )


class TestDuplicateLines(unittest.TestCase):
    """Rulebook §8: identical rows of the same order count once; unkeyed tables keep every row."""

    def _revenue(self, data: dict[str, list[Any]]) -> float:
        df = pl.DataFrame(data)
        table = CleanedTable(
            table_name="so_ban_hang", original_file="x.xlsx", sheet_name="Sheet1", df=df,
            stats=CleaningStats(original_rows=df.height, cleaned_rows=df.height), column_names=df.columns,
        )
        tables = {"so_ban_hang": table}
        con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(con, tables, create_normalized_views=False)
        _ = CubeBuilder.build_all_cubes(con, tables, TableClassifier.classify_all(tables))
        value = _scalar(con, "SELECT SUM(doanh_thu_chuan) FROM cube_sales")
        con.close()
        return float(value)

    def test_identical_lines_of_one_order_count_once(self):
        self.assertEqual(self._revenue({
            "Mã đơn hàng": ["D1", "D1", "D1"],
            "Ngày": ["2025-01-01"] * 3,
            "Tên hàng hóa": ["A", "A", "B"],
            "Số lượng": [1.0, 1.0, 1.0],
            "Thành tiền": [10.0, 10.0, 5.0],
        }), 15.0)

    def test_identical_rows_without_order_id_are_kept(self):
        self.assertEqual(self._revenue({
            "Ngày": ["2025-01-01"] * 2,
            "Tên hàng hóa": ["A", "A"],
            "Số lượng": [1.0, 1.0],
            "Thành tiền": [10.0, 10.0],
        }), 20.0)


if __name__ == "__main__":
    _ = unittest.main()
