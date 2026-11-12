"""row_as_order (gold-cleaning ticket 07, ADR 0003 §5): dated rows with money but no order code (synthetic data)."""

import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar

import duckdb
from openpyxl import Workbook

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold import load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.metadata import load_vocabulary

VOCAB = load_vocabulary()
GOLD = load_gold(VOCAB)

README = """# Dữ liệu tiệm mẫu

Sổ sửa xe tự ghi trên Excel, mỗi tháng một sheet: mỗi dòng một lượt xe vào sửa (một phiếu), không ghi mã phiếu.

## File
- `SoSuaXe.xlsx` (xlsx)

## Cột trong `SoSuaXe.xlsx`
- **Ngày**: ngày sửa
- **Xe**: dòng xe và biển số ghi chung một ô
- **Làm gì**: các việc đã làm cho xe, nhiều việc ghi chung một ô
- **Thợ**: thợ làm phiếu, ghi tên gọi
- **Tiền**: tổng tiền cả phiếu
- **Ghi chú**: ghi chú

## Quy ước
- Dữ liệu có đến hết 31/03/2026.
"""


def build(sheets: dict[str, list[list[Any]]]) -> tuple[duckdb.DuckDBPyConnection, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        _ = (folder / "README.md").write_text(README, encoding="utf-8")
        wb = Workbook()
        assert wb.active is not None
        _ = wb.remove(wb.active)
        for name, data in sheets.items():
            ws = wb.create_sheet(name)
            ws.append(["Ngày", "Xe", "Làm gì", "Thợ", "Tiền", "Ghi chú"])
            for row in data:
                ws.append(row)
        wb.save(folder / "SoSuaXe.xlsx")
        tables = WorkbookCensus.ingest_sme(folder)
        doc = load_readme(folder)
    con = duckdb.connect()
    binding = bind_sme(con, tables, load_silver(con, tables), doc, VOCAB, GOLD)
    avail = build_gold(con, binding, GOLD, VOCAB)
    return con, (binding, avail)


class TestRowAsOrder(unittest.TestCase):
    con: ClassVar[duckdb.DuckDBPyConnection]
    binding: ClassVar[Any]
    avail: ClassVar[Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.con, (cls.binding, cls.avail) = build({
            "T1_2026": [["05/01", "Wave 59X1", "Thay nhớt", "Tâm", 120000, None],
                        ["05/01", "Vision 29A2", "Vá lốp, bơm", "Hùng", 40000, None],
                        ["07/01", "Wave 59X1", "Bảo hành", "Tâm", 0, "bảo hành"]],
            "T2_2026": [["03/02", "SH 51B3", "Thay bố thắng", "Hùng", 350000, None]],
        })

    def test_each_dated_row_is_one_order_even_with_equal_content(self) -> None:
        self.assertIn("gold_order", self.avail.tables)
        self.assertEqual(self.con.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM gold_order").fetchall(),
                         [(4, 4)])

    def test_sheet_year_dates_and_money_are_read(self) -> None:
        rows = self.con.execute(
            "SELECT order_date, order_total_payable FROM gold_order ORDER BY order_date, order_total_payable").fetchall()
        self.assertEqual([(str(d), m) for d, m in rows],
                         [("2026-01-05", 40000), ("2026-01-05", 120000), ("2026-01-07", 0), ("2026-02-03", 350000)])

    def test_synthetic_ids_are_flagged(self) -> None:
        self.assertEqual(self.con.execute("SELECT DISTINCT order_id_synthetic FROM gold_order").fetchall(), [(True,)])

    def test_no_line_table_without_quantity_or_line_amount(self) -> None:
        self.assertNotIn("gold_order_line", self.avail.tables)

    def test_real_order_codes_are_not_flagged(self) -> None:
        con = duckdb.connect()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            _ = (folder / "ban.csv").write_text(
                "ma_don,ngay_ban,ten_hang,so_luong,thanh_tien\nA1,2025-01-01,Trà,1,10000\n", encoding="utf-8")
            tables = WorkbookCensus.ingest_sme(folder)
            doc = load_readme(folder)
        binding = bind_sme(con, tables, load_silver(con, tables), doc, VOCAB, GOLD)
        _ = build_gold(con, binding, GOLD, VOCAB)
        self.assertEqual(con.execute("SELECT order_id, order_id_synthetic FROM gold_order").fetchall(), [("A1", False)])
        self.assertEqual(con.execute("SELECT order_id, order_id_synthetic FROM gold_order_line").fetchall(), [("A1", False)])


if __name__ == "__main__":
    _ = unittest.main()
