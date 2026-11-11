"""File conventions applied by gold alone (gold-cleaning ticket 04, ADR 0003; synthetic CSVs only).

Silver keeps every row as text (ADR 0003), so each case shows that gold alone handles the convention
from ``vocabulary.yaml``.
"""

import dataclasses
import re
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import Any

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold import load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.metadata import Vocabulary, load_vocabulary

VOCAB = load_vocabulary()
GOLD = load_gold(VOCAB)
HEADER = "ma_don,ngay_ban,khach_hang,ten_hang,so_luong,thanh_tien,trang_thai\n"


def build(csv: str, vocab: Vocabulary = VOCAB) -> duckdb.DuckDBPyConnection:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        _ = (folder / "ban.csv").write_text(textwrap.dedent(csv), encoding="utf-8")
        tables = WorkbookCensus.ingest_sme(folder)
        doc = load_readme(folder)
    con = duckdb.connect()
    binding = bind_sme(con, tables, load_silver(con, tables), doc, vocab, GOLD)
    _ = build_gold(con, binding, GOLD, vocab)
    return con


def rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[tuple[Any, ...]]:
    return con.execute(sql).fetchall()


class TestRepeatedHeader(unittest.TestCase):
    def test_header_printed_again_inside_the_data_is_not_a_line(self):
        con = build(HEADER + "A1,2025-01-01,An,Trà,1,10000,Hoàn thành\n"
                    + HEADER
                    + "A2,2025-01-02,Bình,Bánh,2,30000,Đã huỷ\n")
        self.assertEqual(rows(con, "SELECT order_id, status FROM gold_order ORDER BY 1"),
                         [("A1", "hoan_thanh"), ("A2", "huy")])
        self.assertEqual(rows(con, "SELECT COUNT(*) FROM gold_order_line"), [(2,)])

    def test_one_cell_equal_to_its_header_is_data(self):
        # A product literally named like its column is a real line: one matching cell is not a header row.
        con = build(HEADER + "A1,2025-01-01,An,ten_hang,1,10000,Hoàn thành\n")
        self.assertEqual(rows(con, "SELECT product_name FROM gold_order_line"), [("ten_hang",)])


class TestRowGroups(unittest.TestCase):
    def test_lines_of_a_group_take_the_order_of_its_first_row(self):
        con = build(HEADER
                    + "G1,2025-01-01,An,Trà,1,10000,Hoàn thành\n"
                    + ",,,Bánh,2,30000,\n"
                    + ",,,Cộng,,40000,\n"
                    + "G2,2025-01-02,,Trà,1,10000,Đã huỷ\n"
                    + ",,,Kẹo,1,5000,\n")
        self.assertEqual(rows(con, "SELECT order_id, COUNT(*), SUM(line_amount) FROM gold_order_line GROUP BY 1 ORDER BY 1"),
                         [("G1", 2, 40000), ("G2", 2, 15000)])
        # The second order has no customer: its lines must not inherit the first order's.
        self.assertEqual(rows(con, "SELECT order_id, customer_name, status, order_date FROM gold_order ORDER BY 1"),
                         [("G1", "An", "hoan_thanh", __import__("datetime").date(2025, 1, 1)),
                          ("G2", None, "huy", __import__("datetime").date(2025, 1, 2))])

    def test_order_only_first_row_then_items(self):
        con = build(HEADER
                    + "H1,2025-01-03,An,,,,Hoàn thành\n"
                    + ",,,Trà,1,10000,\n"
                    + ",,,Bánh,1,15000,\n")
        self.assertEqual(rows(con, "SELECT order_id, COUNT(*), SUM(line_amount) FROM gold_order_line GROUP BY 1"),
                         [("H1", 2, 25000)])

    def test_time_repeated_on_every_line_does_not_break_the_group(self):
        con = build("ma_don,ngay_ban,gio_ban,ten_hang,so_luong,thanh_tien\n"
                    "R1,2025-01-01,2025-01-01 08:00,Trà,1,10000\n"
                    ",,2025-01-01 08:00,Bánh,1,15000\n"
                    "R2,2025-01-02,2025-01-02 09:00,Trà,1,10000\n")
        self.assertEqual(rows(con, "SELECT order_id, COUNT(*) FROM gold_order_line GROUP BY 1 ORDER BY 1"),
                         [("R1", 2), ("R2", 1)])

    def test_dated_row_without_id_is_its_own_order(self):
        con = build(HEADER
                    + "K1,2025-01-01,An,Trà,1,10000,Hoàn thành\n"
                    + ",2025-01-01,,Bánh,1,15000,\n")
        self.assertEqual(rows(con, "SELECT COUNT(*) FROM gold_order"), [(2,)])


def build_files(files: dict[str, str]) -> duckdb.DuckDBPyConnection:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, text in files.items():
            _ = (folder / name).write_text(textwrap.dedent(text), encoding="utf-8")
        tables = WorkbookCensus.ingest_sme(folder)
        doc = load_readme(folder)
    con = duckdb.connect()
    binding = bind_sme(con, tables, load_silver(con, tables), doc, VOCAB, GOLD)
    _ = build_gold(con, binding, GOLD, VOCAB)
    return con


class TestTotalRowConvention(unittest.TestCase):
    def test_daily_total_in_the_invoice_list_is_not_an_order(self):
        con = build_files({
            "chi_tiet.csv": "ma_don,ten_hang,so_luong,thanh_tien\nB1,Trà,1,10000\nB2,Bánh,2,30000\n",
            "don_hang.csv": "ma_don,ngay_ban,trang_thai\nB1,2025-05-01,Hoàn thành\nB2,2025-05-01,Đã huỷ\n"
                            "tổng 01/05,,\n",
        })
        self.assertEqual(rows(con, "SELECT order_id, order_date IS NOT NULL, status FROM gold_order ORDER BY 1"),
                         [("B1", True, "hoan_thanh"), ("B2", True, "huy")])


    CSV = HEADER + "S1,2025-01-01,An,Trà,1,10000,Hoàn thành\n,,,Subtotal,,10000,\n"

    def test_unknown_label_is_kept_new_label_only_needs_the_vocabulary(self):
        self.assertEqual(rows(build(self.CSV), "SELECT COUNT(*) FROM gold_order_line"), [(2,)])
        pattern = VOCAB.conventions["total_row"].pattern.replace("|sum)", "|sum|subtotal)")
        vocab = dataclasses.replace(VOCAB, conventions={**VOCAB.conventions, "total_row": re.compile(pattern)})
        self.assertEqual(rows(build(self.CSV, vocab), "SELECT COUNT(*), SUM(line_amount) FROM gold_order_line"),
                         [(1, 10000)])


if __name__ == "__main__":
    _ = unittest.main()


class TestSilverTextReadByGold(unittest.TestCase):
    """Silver keeps text and provenance; gold uses them (gold-cleaning ticket 06)."""

    def test_date_without_year_takes_the_year_of_its_sheet(self):
        con = build_files({"ban_t02_2025.csv": HEADER + "A1,1/2,An,Trà,1,10000,Hoàn thành\nA2,28/2,Bình,Bánh,2,30000,Hoàn thành\n"})
        self.assertEqual(rows(con, "SELECT order_id, CAST(order_date AS VARCHAR) FROM gold_order ORDER BY 1"),
                         [("A1", "2025-02-01"), ("A2", "2025-02-28")])

    def test_a_written_year_wins_over_the_sheet_year(self):
        con = build_files({"ban_t02_2025.csv": HEADER + "A1,1/2/2024,An,Trà,1,10000,Hoàn thành\n"})
        self.assertEqual(rows(con, "SELECT CAST(order_date AS VARCHAR) FROM gold_order"), [("2024-02-01",)])

    def test_no_year_anywhere_gives_no_dates_not_a_guessed_year(self):
        # The column is not accepted as dates (value check), so no order has a date.
        con = build_files({"ban.csv": HEADER + "A1,1/2,An,Trà,1,10000,Hoàn thành\n"})
        self.assertEqual(rows(con, "SELECT COUNT(*) FROM duckdb_tables() WHERE table_name = 'gold_order'"), [(0,)])
    def test_numeric_looking_order_codes_are_not_numbers(self):
        con = build_files({"ban.csv": HEADER + "1,2025-01-01,An,Trà,1,10000,Hoàn thành\n"
                           + "10,2025-01-02,An,Trà,1,10000,Hoàn thành\n100,2025-01-03,An,Trà,1,10000,Hoàn thành\n"})
        self.assertEqual(rows(con, "SELECT order_id FROM gold_order ORDER BY 1"), [("1",), ("10",), ("100",)])

    def test_identical_lines_of_one_order_count_once_whatever_their_source_rows(self):
        con = build_files({"ban.csv": HEADER + "A1,2025-01-01,An,Trà,1,10000,Hoàn thành\n"
                           + "A1,2025-01-01,An,Trà,1,10000,Hoàn thành\n"})
        self.assertEqual(rows(con, "SELECT COUNT(*), SUM(line_amount) FROM gold_order_line"), [(1, 10000)])
