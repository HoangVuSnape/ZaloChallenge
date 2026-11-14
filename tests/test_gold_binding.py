"""Silver -> gold binding and the gold sales views, on synthetic SMEs (CSV files + README).

``TestLocalSmes`` additionally binds every local train / public SME when the data is present.
"""

import logging
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import Any

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.ingestion.vn_normalizer import VNNormalizer
from datamate.semantic.binding import GoldBinding, bind_sme, load_silver
from datamate.semantic.gold import GoldAvailability, load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import build_cube_sales
from datamate.semantic.metadata import load_metrics, load_vocabulary

ROOT = Path(__file__).resolve().parents[1]
VOCAB = load_vocabulary()
GOLD = load_gold(VOCAB)
METRICS = load_metrics(VOCAB)


def build(files: dict[str, str]) -> tuple[duckdb.DuckDBPyConnection, GoldBinding, GoldAvailability]:
    """Write ``files`` into a temp SME folder, ingest it and build gold."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, text in files.items():
            _ = (folder / name).write_text(textwrap.dedent(text), encoding="utf-8")
        tables = WorkbookCensus.ingest_sme(folder)
        doc = load_readme(folder)
    con = duckdb.connect()
    loaded = load_silver(con, tables)
    binding = bind_sme(con, tables, loaded, doc, VOCAB, GOLD)
    return con, binding, build_gold(con, binding, GOLD, VOCAB)


def rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[tuple[Any, ...]]:
    return con.execute(sql).fetchall()


FLAT_README = """\
    # Dữ liệu x

    ## File
    - `ban_hang.csv` (csv)

    ## Cột trong `ban_hang.csv`
    - **Số HĐ**: mã đơn
    - **Ngày**: ngày bán
    - **Hàng**: tên hàng
    - **SL**: số lượng
    - **Giá**: đơn giá
    - **Tiền**: thành tiền sau giảm
    - **TT**: trạng thái đơn
    - **Khách**: tên khách

    ## Quy ước
    - Dữ liệu có đến hết 31/03/2025.
    """


class TestFlatExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con, cls.binding, cls.avail = build({
            "README.md": FLAT_README,
            "ban_hang.csv": """\
                Số HĐ,Ngày,Hàng,SL,Giá,Tiền,TT,Khách
                D1,01/03/2025,Trà,2,10000,20000,Hoàn thành,An
                D1,01/03/2025,Bánh,1,15000,15000,Hoàn thành,An
                D1,01/03/2025,Bánh,1,15000,15000,Hoàn thành,An
                D2,02/03/2025,Trà,1,10000,10000,Đã huỷ,Bình
                D3,02/03/2025,Trà,3,10000,30000,Đang giao,
                """,
        })

    def test_both_tables_available(self):
        self.assertEqual(self.avail.tables, {"gold_order", "gold_order_line", "gold_product", "gold_customer"})
        self.assertEqual(self.binding.line_source, "ban_hang")
        self.assertIsNone(self.binding.header_source)

    def test_readme_concepts(self):
        concepts = self.binding.sources["ban_hang"].concepts
        self.assertEqual(concepts["line_amount"].column, "Tiền")
        self.assertEqual(concepts["line_amount"].via, "readme")
        self.assertEqual(concepts["order_status"].column, "TT")

    def test_identical_lines_of_one_order_count_once(self):
        self.assertEqual(rows(self.con, "SELECT COUNT(*), SUM(line_amount) FROM gold_order_line"), [(4, 75000)])

    def test_orders_status_and_derived_goods_amount(self):
        got = rows(self.con, "SELECT order_id, order_date::VARCHAR, status, order_goods_amount, customer_name "
                             "FROM gold_order ORDER BY order_id")
        self.assertEqual(got, [("D1", "2025-03-01", "hoan_thanh", 35000, "An"),
                               ("D2", "2025-03-02", "huy", 10000, "Bình"),
                               ("D3", "2025-03-02", "dang_giao", 30000, None)])

    def test_view_columns_follow_gold_yaml(self):
        for table in ("gold_order", "gold_order_line"):
            with self.subTest(table=table):
                described = rows(self.con, f"DESCRIBE {table}")
                expected = [(c.name, c.type.value) for c in GOLD.tables[table].columns.values()]
                self.assertEqual([(r[0], r[1]) for r in described], expected)


class TestHeaderAndDetail(unittest.TestCase):
    """Separate order header and line files; a payment log must not be taken as the header."""

    @classmethod
    def setUpClass(cls):
        cls.con, cls.binding, cls.avail = build({
            "don_hang.csv": """\
                ma_don,ngay_dat,trang_thai,tien_hang
                A1,2025-04-01,Hoàn thành,50000
                A2,2025-04-02,Trả hàng,20000
                A3,2025-04-03,Hoàn thành,5000
                """,
            "chi_tiet.csv": """\
                ma_don,ten_hang,so_luong,don_gia,thanh_tien
                A1,Sữa,1,30000,30000
                A1,Bánh,2,10000,20000
                A2,Sữa,1,20000,20000
                """,
            "thu_tien.csv": """\
                ma_don,ngay,so_tien_tra_lan_do
                A1,2025-04-01,50000
                A2,2025-04-02,20000
                """,
        })

    def test_header_chosen_by_coverage(self):
        self.assertEqual(self.binding.line_source, "chi_tiet")
        self.assertEqual(self.binding.header_source, "don_hang")
        self.assertEqual(self.binding.header_coverage, 1.0)

    def test_order_attributes_from_header(self):
        got = rows(self.con, "SELECT order_id, order_date::VARCHAR, status, order_goods_amount FROM gold_order ORDER BY 1")
        # A3 has no lines: still an order (from the header), its amount bound from the header.
        self.assertEqual(got, [("A1", "2025-04-01", "hoan_thanh", 50000), ("A2", "2025-04-02", "tra_hang", 20000),
                               ("A3", "2025-04-03", "hoan_thanh", 5000)])


class TestValueCheckAndEvidence(unittest.TestCase):
    def test_mostly_zero_amount_rejected_for_real_one(self):
        con, binding, _ = build({
            "so_ban.csv": """\
                ma_don,ngay,ten_hang,so_luong,tong_tien,thanh_tien
                B1,2025-01-01,Trà,1,0,10000
                B2,2025-01-01,Trà,2,0,20000
                B3,2025-01-02,Trà,1,0,10000
                """,
        })
        source = binding.sources["so_ban"]
        self.assertEqual(source.concepts["line_amount"].column, "thanh_tien")
        self.assertEqual(rows(con, "SELECT SUM(line_amount) FROM gold_order_line"), [(40000,)])

    def test_negative_quantity_marks_return_when_readme_says_so(self):
        con, _, _ = build({
            "README.md": """\
                # Dữ liệu y

                ## Cột trong `ban.csv`
                - **Mã đơn**: mã đơn
                - **Ngày**: ngày bán
                - **Tên hàng**: tên hàng
                - **SL**: số lượng
                - **Thành tiền**: thành tiền sau giảm

                ## Quy ước
                - Dữ liệu có đến hết 31/01/2025.
                - **Trả hàng**: hàng trả ghi số lượng âm, cùng mã đơn với đơn đã bán.
                """,
            "ban.csv": """\
                Mã đơn,Ngày,Tên hàng,SL,Thành tiền
                C1,2025-01-01,Trà,2,20000
                C1,2025-01-03,Trà,-1,-10000
                C2,2025-01-02,Trà,1,10000
                """,
        })
        self.assertEqual(rows(con, "SELECT order_id, status FROM gold_order ORDER BY 1"),
                         [("C1", "tra_hang"), ("C2", "hoan_thanh")])

    def test_returns_table_marks_orders_returned(self):
        con, binding, _ = build({
            "don.csv": "ma_don,ngay_ban,ten_hang,so_luong,thanh_tien\nE1,2025-02-01,Trà,1,10000\nE2,2025-02-01,Trà,1,10000\n",
            "tra_hang.csv": "ma_don,ngay,so_luong\nE2,2025-02-03,1\n",
        })
        self.assertEqual(binding.returns_sources, ["tra_hang"])
        self.assertEqual(rows(con, "SELECT order_id, status FROM gold_order ORDER BY 1"),
                         [("E1", "hoan_thanh"), ("E2", "tra_hang")])

    def test_total_rows_are_not_lines(self):
        con, _, _ = build({
            "ban.csv": """\
                ma_don,ngay_ban,ten_hang,so_luong,thanh_tien
                T1,2025-01-01,Trà,1,10000
                T2,2025-01-01,Bánh,2,30000
                ,,Cộng,,40000
                T2,,,,40000
                """,
        })
        self.assertEqual(rows(con, "SELECT COUNT(*), SUM(line_amount) FROM gold_order_line"), [(2, 40000)])
        self.assertEqual(rows(con, "SELECT SUM(order_goods_amount) FROM gold_order"), [(40000,)])

    def test_monthly_files_are_one_source(self):
        con, binding, _ = build({
            "BanHang_T1_2025.csv": "ma_don,ngay_ban,ten_hang,so_luong,thanh_tien\nM1,2025-01-05,Trà,1,10000\n",
            "BanHang_T2_2025.csv": "ma_don,ngay_ban,ten_hang,so_luong,thanh_tien\nM2,2025-02-05,Trà,2,20000\n",
        })
        self.assertEqual(len(binding.sources), 1)
        self.assertEqual(rows(con, "SELECT COUNT(*), SUM(order_goods_amount) FROM gold_order"), [(2, 30000)])

    def test_lines_without_order_id_are_one_line_orders(self):
        con, _, avail = build({
            "so.csv": "ngay_ban,ten_hang,so_luong,don_gia,thanh_tien\n2025-01-01,Trà,1,10000,10000\n2025-01-01,Trà,1,10000,10000\n",
        })
        self.assertIn("gold_order", avail.tables)
        # Not keyed by order: identical rows are two sales (§8), each its own order.
        self.assertEqual(rows(con, "SELECT COUNT(*), SUM(order_goods_amount) FROM gold_order"), [(2, 20000)])


class TestCodesStayText(unittest.TestCase):
    def test_number_parser_regressions(self):
        cases = {"D1": None, "ND5": None, "1.250.000 đ": 1250000.0, "VNĐ 500": 500.0, "500d": 500.0,
                 "3,035tr": 3035000.0, "-2,5tr": -2500000.0, "1tr440": 1440000.0, "27,333": 27333.0}
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(VNNormalizer.parse_vn_number(raw), expected)

    def test_order_codes_with_letters_are_not_numbers(self):
        con, _, _ = build({"ban.csv": "ma_don,ngay_ban,ten_hang,so_luong,thanh_tien\nD1,2025-01-01,Trà,1,10000\n"
                                      "ND1,2025-01-01,Trà,1,10000\n"})
        self.assertEqual(rows(con, "SELECT order_id FROM gold_order ORDER BY 1"), [("D1",), ("ND1",)])


class TestLocalSmes(unittest.TestCase):
    """Every local SME binds and builds gold and cube_sales without error (skipped without data)."""

    def test_all_local_smes_build(self):
        folders = sorted({p.parent for p in ROOT.glob("data/*/*/data/*/README.md")})
        if not folders:
            self.skipTest("no local SME data")
        logging.disable(logging.CRITICAL)
        failures: dict[str, str] = {}
        built = 0
        for folder in folders:
            try:
                con = duckdb.connect()
                tables = WorkbookCensus.ingest_sme(folder)
                binding = bind_sme(con, tables, load_silver(con, tables), load_readme(folder), VOCAB, GOLD)
                avail = build_gold(con, binding, GOLD, VOCAB)
                for table in avail.tables:
                    _ = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
                if build_cube_sales(con, avail, METRICS):
                    _ = con.execute("SELECT SUM(doanh_thu_chuan), COUNT(DISTINCT ma_don_hang) FROM cube_sales").fetchone()
                built += "gold_order" in avail.tables
                con.close()
            except Exception as exc:  # noqa: BLE001 - collect every failure
                failures[folder.name] = f"{type(exc).__name__}: {exc}"[:300]
        logging.disable(logging.NOTSET)
        self.assertEqual(failures, {})
        self.assertGreater(built, len(folders) // 2)


if __name__ == "__main__":
    _ = unittest.main()
