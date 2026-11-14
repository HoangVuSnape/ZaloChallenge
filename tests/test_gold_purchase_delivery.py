"""gold_purchase_line and gold_delivery (answer-path 15) from synthetic shop files, and the cubes on them."""

import tempfile
import unittest
from pathlib import Path
from typing import Any

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold import load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import build_fact_cubes
from datamate.semantic.metadata import load_vocabulary

VOCAB = load_vocabulary()
GOLD = load_gold(VOCAB)
ORDERS = ["Mã đơn,Ngày bán,Tên hàng,Số lượng,Thành tiền", "HD1,01/03/2026,Gạch men,2,500000",
          "HD2,02/03/2026,Xi măng,10,900000"]


def build(files: dict[str, list[str]]) -> tuple[duckdb.DuckDBPyConnection, Any, Any, set[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, rows in files.items():
            _ = (folder / name).write_text("\n".join(rows) + "\n", encoding="utf-8")
        tables = WorkbookCensus.ingest_sme(folder)
        doc = load_readme(folder)
    con = duckdb.connect()
    binding = bind_sme(con, tables, load_silver(con, tables), doc, VOCAB, GOLD)
    avail = build_gold(con, binding, GOLD, VOCAB)
    return con, binding, avail, build_fact_cubes(con, avail)


class TestReceiptsWithHeader(unittest.TestCase):
    """Receipt lines name the generic "Số lượng" / "Đơn giá"; the receipt list dates them by receipt id."""

    def test_lines_take_the_receipt_date_status_and_supplier(self):
        lines = ["Mã nhập hàng,STT,Mã hàng,ĐVT,Số lượng,Đơn giá", "PN1,1,SP1,thùng,2,100000",
                 "PN1,2,SP2,bao,5,80000", "PN2,1,SP1,thùng,1,110000", "PN3,1,SP2,bao,4,90000"]
        receipts = ["Mã nhập hàng,Thời gian,Mã NCC,Cần trả NCC,Trạng thái", "PN1,05/03/2026,NCC1,600000,Hoàn thành",
                    "PN2,20/03/2026,NCC2,110000,Hoàn thành", "PN3,21/03/2026,NCC1,360000,Đã huỷ"]
        readme = ["# Cửa hàng", "", "## Cột trong `DanhSachNhapHang.csv`", "- **Mã nhập hàng**: mã phiếu nhập",
                  "- **Thời gian**: ngày nhập", "- **Mã NCC**: mã nhà cung cấp",
                  "- **Cần trả NCC**: tổng tiền phiếu nhập", "- **Trạng thái**: trạng thái phiếu nhập", "",
                  "## Cột trong `DanhSachChiTietNhapHang.csv`", "- **Mã nhập hàng**: mã phiếu nhập",
                  "- **STT**: số thứ tự dòng trong phiếu nhập", "- **Mã hàng**: mã hàng", "- **ĐVT**: đơn vị tính",
                  "- **Số lượng**: số lượng", "- **Đơn giá**: giá nhập một đơn vị (theo đơn vị nhập của dòng)"]
        con, binding, avail, cubes = build({"DonHang.csv": ORDERS, "DanhSachChiTietNhapHang.csv": lines,
                                            "DanhSachNhapHang.csv": receipts, "README.md": readme})
        self.assertIsNotNone(binding.purchase_line_source, binding.notes)
        self.assertIsNotNone(binding.purchase_header_source, binding.notes)
        self.assertIn("cube_purchases", cubes)
        rows = con.execute("SELECT purchase_id, CAST(purchase_date AS VARCHAR), product_key, purchase_quantity, "
                           "purchase_unit_price, purchase_line_amount, supplier FROM gold_purchase_line "
                           "ORDER BY purchase_id, purchase_line_no").fetchall()
        self.assertEqual(rows, [("PN1", "2026-03-05", "SP1", 2.0, 100000, 200000, "NCC1"),
                                ("PN1", "2026-03-05", "SP2", 5.0, 80000, 400000, "NCC1"),
                                ("PN2", "2026-03-20", "SP1", 1.0, 110000, 110000, "NCC2"),
                                ("PN3", "2026-03-21", "SP2", 4.0, 90000, 360000, "NCC1")])
        # cancelled receipt PN3 is out of purchase money (rulebook §5 "bỏ phiếu huỷ")
        self.assertEqual(con.execute("SELECT SUM(thanh_tien_nhap) FROM cube_purchases WHERE NOT phieu_huy").fetchone(),
                         (710000.0,))


class TestReceiptsWithoutReadme(unittest.TestCase):
    """Headers only: "Mã nhập hàng" names the receipt, the receipt list's bare "Thời gian" dates it."""

    def test_receipt_date_from_the_only_date_column(self):
        lines = ["Mã nhập hàng,STT,Mã hàng,ĐVT,Số lượng,Đơn giá", "PN1,1,SP1,thùng,2,100000",
                 "PN2,1,SP2,bao,5,80000"]
        receipts = ["Mã nhập hàng,Thời gian,Mã NCC,Ghi chú", "PN1,05/03/2026,NCC1,", "PN2,20/03/2026,NCC2,gấp"]
        con, binding, _, _ = build({"DonHang.csv": ORDERS, "DanhSachChiTietNhapHang.csv": lines,
                                    "DanhSachNhapHang.csv": receipts})
        rows = con.execute("SELECT purchase_id, CAST(purchase_date AS VARCHAR), supplier, purchase_line_amount "
                           "FROM gold_purchase_line ORDER BY 1").fetchall()
        self.assertEqual(rows, [("PN1", "2026-03-05", "NCC1", 200000), ("PN2", "2026-03-20", "NCC2", 400000)],
                         binding.notes)

    def test_purchase_book_numbered_like_a_sales_slip(self):
        # "Số phiếu" is a sales header; in a table of purchase facts only, it is the receipt number
        book = ["Số phiếu,Ngày nhập,Product,SL nhập,ĐVT nhập,Giá nhập,Thành tiền,Nhà cung cấp",
                "PN1,05/03/2026,Gạch men,10,hộp,50000,500000,Cty A", "PN1,05/03/2026,Keo dán,2,bao,30000,60000,Cty A",
                "PN2,07/03/2026,Gạch men,4,hộp,52000,208000,Cty B"]
        con, binding, _, _ = build({"DonHang.csv": ORDERS, "SoTay_NhapHang.csv": book})
        self.assertIsNotNone(binding.purchase_line_source, binding.notes)
        rows = con.execute("SELECT purchase_id, product_key, purchase_quantity, purchase_line_amount, supplier "
                           "FROM gold_purchase_line ORDER BY purchase_line_no").fetchall()
        self.assertEqual(rows, [("PN1", "Gạch men", 10.0, 500000, "Cty A"), ("PN1", "Keo dán", 2.0, 60000, "Cty A"),
                                ("PN2", "Gạch men", 4.0, 208000, "Cty B")])


class TestStockFromLots(unittest.TestCase):
    """No stock report: stock at the data end = lots received - taken by sales + returned into them."""

    def test_stock_per_product_from_lots(self):
        orders = ["Mã đơn hàng,Ngày đặt hàng,Tên sản phẩm,Số lượng sản phẩm,Tổng tiền",
                  "HD1,02/03/2026,Panadol,30,300000", "HD2,03/03/2026,Panadol,5,50000"]
        receipts = ["Mã đơn nhập,Ngày nhập,Mã nhà cung cấp", "PN1,01/03/2026,NCC1", "PN2,02/03/2026,NCC1"]
        lines = ["Mã đơn nhập,Mã SKU,Mã lô,Số lượng nhập", "PN1,SP1,L1,40", "PN2,SP1,L2,20"]
        sold = ["Mã đơn hàng,Mã lô,Số lượng,Số lượng trả", "HD1,L1,30,2", "HD2,L1,5,0"]
        readme = ["# Nhà thuốc", "", "## Cột trong `DonNhapHang.csv`", "- **Mã đơn nhập**: mã phiếu nhập",
                  "- **Ngày nhập**: ngày nhập", "", "## Cột trong `DonNhapHang_ChiTiet.csv`",
                  "- **Mã đơn nhập**: mã phiếu nhập", "- **Mã SKU**: mã hàng", "- **Mã lô**: số lô",
                  "- **Số lượng nhập**: số lượng nhập (đơn vị cơ bản)", "", "## Cột trong `DonHang_Lo.csv`",
                  "- **Mã đơn hàng**: mã đơn", "- **Mã lô**: số lô",
                  "- **Số lượng**: số lượng bán lấy từ lô (đơn vị cơ bản)",
                  "- **Số lượng trả**: số lượng khách trả lại (đơn vị cơ bản)", "", "## Quy ước",
                  "- Dữ liệu có đến hết 05/03/2026."]
        con, binding, avail, _ = build({"DonHang.csv": orders, "DonNhapHang.csv": receipts,
                                        "DonNhapHang_ChiTiet.csv": lines, "DonHang_Lo.csv": sold,
                                        "README.md": readme})
        self.assertIsNone(binding.stock_source)
        self.assertIsNotNone(binding.sale_lot_source, binding.notes)
        self.assertIn("gold_stock_balance.stock_on_hand", avail.columns)
        # 40 + 20 received, 35 sold, 2 returned
        rows = con.execute("SELECT product_key, CAST(stock_date AS DATE)::VARCHAR, stock_on_hand "
                           "FROM gold_stock_balance").fetchall()
        self.assertEqual(rows, [("SP1", "2026-03-05", 27.0)])


class TestDeliveryList(unittest.TestCase):
    """A delivery list names each product of a batch on its own row: one gold row per (order, batch)."""

    def test_rows_of_one_batch_are_one_delivery(self):
        deliveries = ["Mã đơn hàng,Lần giao,Ngày giao hàng,Tên hàng hóa,Số lượng giao",
                      "HD1,1,01/03/2026,Gạch men,1", "HD1,1,01/03/2026,Keo dán,2", "HD1,2,03/03/2026,Gạch men,1",
                      # "Cống" folds like the total label "Cộng"; its quantity keeps it a goods row
                      "HD3,1,04/03/2026,Cống bê tông D300,3",
                      "HD2,1,02/03/2026,Xi măng,10"]
        readme = ["# Cửa hàng", "", "## Cột trong `BangKePhieuGiaoHang.csv`", "- **Mã đơn hàng**: mã đơn",
                  "- **Lần giao**: đợt giao (1, 2, 3)", "- **Ngày giao hàng**: ngày giao", "- **Tên hàng hóa**: tên hàng",
                  "- **Số lượng giao**: số lượng đã đổi ra đơn vị cơ bản"]
        con, binding, avail, cubes = build({"DonHang.csv": ORDERS, "BangKePhieuGiaoHang.csv": deliveries,
                                            "README.md": readme})
        self.assertIsNotNone(binding.delivery_source, binding.notes)
        self.assertIn("cube_deliveries", cubes)
        rows = con.execute("SELECT order_id, delivery_batch, CAST(delivery_date AS VARCHAR) FROM gold_delivery "
                           "ORDER BY 1, 2").fetchall()
        self.assertEqual(rows, [("HD1", 1, "2026-03-01"), ("HD1", 2, "2026-03-03"), ("HD2", 1, "2026-03-02"),
                                ("HD3", 1, "2026-03-04")])


if __name__ == "__main__":
    unittest.main()
