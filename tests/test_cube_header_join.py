"""cube_sales Case A: a flat line table without dates takes them from the matching sales header.

Line-item exports such as ``DanhSachHoaDonChiTiet`` carry order IDs, products, quantities and
amounts but no date; the date sits in the invoice list ``DanhSachHoaDon``. Before the join, every
``ngay_dat`` in cube_sales was NULL for these SMEs. Synthetic tables only; no ``data/`` access.
"""

import unittest
from typing import Any

import duckdb
import polars as pl

from datamate.core.types import CleanedTable, CleaningStats
from datamate.semantic.cube_builder import CubeBuilder
from datamate.semantic.cube_config import SemanticRole
from datamate.semantic.table_classifier import TableClassifier
from datamate.storage.duckdb_manager import DuckDBManager


def _scalar(con: duckdb.DuckDBPyConnection, sql: str) -> Any:
    row = con.execute(sql).fetchone()
    assert row is not None
    return row[0]


def _table(name: str, data: dict[str, list[Any]]) -> CleanedTable:
    df = pl.DataFrame(data)
    return CleanedTable(
        table_name=name,
        original_file=f"{name}.xlsx",
        sheet_name="Sheet1",
        df=df,
        stats=CleaningStats(original_rows=df.height, cleaned_rows=df.height),
        column_names=df.columns,
    )


FLAT_LINES = {
    "Mã hóa đơn": ["HD1", "HD1", "HD2", "HD2", "HD3"],
    "Mã hàng": ["SP1", "SP2", "SP1", "SP3", "SP2"],
    "Tên hàng": ["Bia", "Nước", "Bia", "Bánh", "Nước"],
    "Số lượng": [1.0, 2.0, 3.0, 1.0, 4.0],
    "Đơn giá": [10.0, 5.0, 10.0, 7.0, 5.0],
    "Thành tiền": [10.0, 10.0, 30.0, 7.0, 20.0],
}


def _build(tables: dict[str, CleanedTable]):
    classifications = TableClassifier.classify_all(tables)
    con = DuckDBManager.create_connection()
    DuckDBManager.load_tables(con, tables, create_normalized_views=False)
    CubeBuilder.build_all_cubes(con, tables, classifications)
    return con, classifications


class TestCubeHeaderJoin(unittest.TestCase):
    def test_flat_without_date_takes_dates_from_invoice_header(self):
        tables = {
            "danhsachhoadonchitiet__sheet1": _table("danhsachhoadonchitiet__sheet1", FLAT_LINES),
            # Invoice list; HD1 appears twice (re-export) and must not duplicate line items.
            "danhsachhoadon__sheet1": _table("danhsachhoadon__sheet1", {
                "Mã hóa đơn": ["HD1", "HD2", "HD3", "HD1"],
                "Thời gian": ["2025-01-05", "2025-02-10", "2025-03-15", "2025-01-20"],
                "Khách hàng": ["An", "Bình", "Chi", "An"],
                "Trạng thái": ["Hoàn thành", "Hoàn thành", "Hoàn thành", "Hoàn thành"],
                "Tổng tiền hàng": [20.0, 37.0, 20.0, 20.0],
            }),
            # Cash book also keyed by invoice ID but with fewer invoice attributes: must lose.
            "soquy__sheet1": _table("soquy__sheet1", {
                "Mã phiếu": ["PT1", "PT2", "PT3"],
                "Thời gian": ["2030-01-01", "2030-01-02", "2030-01-03"],
                "Mã hóa đơn": ["HD1", "HD2", "HD3"],
            }),
        }
        con, cls = _build(tables)
        self.assertEqual(cls["danhsachhoadonchitiet__sheet1"].role, SemanticRole.SALES_FLAT)
        self.assertEqual(cls["danhsachhoadon__sheet1"].role, SemanticRole.SALES_HEADER)
        self.assertEqual(cls["soquy__sheet1"].role, SemanticRole.SALES_HEADER)

        self.assertEqual(_scalar(con, "SELECT COUNT(*) FROM cube_sales"), 5)
        self.assertEqual(_scalar(con, "SELECT COUNT(*) FROM cube_sales WHERE ngay_dat IS NULL"), 0)
        rows = con.execute(
            "SELECT ma_don_hang, ngay_dat, thang, ten_khach_hang, SUM(thanh_tien) "
            "FROM cube_sales GROUP BY ALL ORDER BY ma_don_hang"
        ).fetchall()
        self.assertEqual(rows, [
            ("HD1", "2025-01-05", "2025-01", "An", 20.0),
            ("HD2", "2025-02-10", "2025-02", "Bình", 37.0),
            ("HD3", "2025-03-15", "2025-03", "Chi", 20.0),
        ])
        con.close()

    def test_header_covering_few_orders_is_not_joined(self):
        tables = {
            "danhsachhoadonchitiet__sheet1": _table("danhsachhoadonchitiet__sheet1", FLAT_LINES),
            "danhsachhoadon__sheet1": _table("danhsachhoadon__sheet1", {
                "Mã hóa đơn": ["HD1", "HD9"],
                "Thời gian": ["2025-01-05", "2025-04-01"],
                "Khách hàng": ["An", "Zed"],
                "Tổng tiền hàng": [20.0, 1.0],
            }),
        }
        con, _ = _build(tables)
        self.assertEqual(_scalar(con, "SELECT COUNT(*) FROM cube_sales"), 5)
        self.assertEqual(_scalar(con, "SELECT COUNT(*) FROM cube_sales WHERE ngay_dat IS NULL"), 5)
        con.close()

    def test_flat_with_own_date_keeps_it(self):
        lines = dict(FLAT_LINES)
        lines["Ngày"] = ["2024-12-01"] * 5
        tables = {
            "danhsachhoadonchitiet__sheet1": _table("danhsachhoadonchitiet__sheet1", lines),
            "danhsachhoadon__sheet1": _table("danhsachhoadon__sheet1", {
                "Mã hóa đơn": ["HD1", "HD2", "HD3"],
                "Thời gian": ["2025-01-05", "2025-02-10", "2025-03-15"],
                "Tổng tiền hàng": [20.0, 37.0, 20.0],
            }),
        }
        con, _ = _build(tables)
        self.assertEqual(
            con.execute("SELECT DISTINCT ngay_dat FROM cube_sales").fetchall(), [("2024-12-01",)]
        )
        con.close()


if __name__ == "__main__":
    unittest.main()
