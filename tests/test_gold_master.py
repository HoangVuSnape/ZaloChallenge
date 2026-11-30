"""gold_product / gold_customer and their cubes (gold-cleaning ticket 08), on synthetic SMEs."""

import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar

import duckdb

from datamate.ingestion.census import WorkbookCensus
from datamate.ingestion.readme_parser import load_readme
from datamate.semantic.binding import bind_sme, load_silver
from datamate.semantic.gold import load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import build_master_cubes
from datamate.semantic.metadata import load_vocabulary

VOCAB = load_vocabulary()
GOLD = load_gold(VOCAB)

ORDERS_HEADER = "Mã đơn,Ngày bán,Tên khách hàng,Tên hàng,Số lượng,Thành tiền"
ORDERS = [
    "HD1,01/03/2026,Nguyễn Văn An,Cà phê sữa,2,50000",
    "HD1,01/03/2026,Nguyễn Văn An,Phí phục vụ,1,5000",
    "HD2,02/03/2026,nguyễn  văn an,Trà đào,1,30000",
    "HD3,02/03/2026,Nguyen Van An,Cà phê sữa,1,25000",
    "HD4,03/03/2026,Khách lẻ,Bạc xỉu,1,28000",
]
CATALOGUE = ["Mã hàng,Tên hàng,Nhóm hàng", "SP1,Cà phê sữa,Cà phê", "SP2,Trà đào,Trà", "SP3,Bạc xỉu,Cà phê",
             "SP4,Nước cam,Nước ép"]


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
    return con, binding, avail, build_master_cubes(con, avail)


class TestDerivedFromSales(unittest.TestCase):
    """No catalogue, no customer list: products sold and customers named on orders."""

    con: ClassVar[duckdb.DuckDBPyConnection]
    binding: ClassVar[Any]
    avail: ClassVar[Any]
    cubes: ClassVar[set[str]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.con, cls.binding, cls.avail, cls.cubes = build({"DonHang.csv": [ORDERS_HEADER, *ORDERS]})

    def test_tables_and_cubes_exist(self) -> None:
        self.assertIsNone(self.binding.product_source)
        self.assertIsNone(self.binding.customer_source)
        self.assertLessEqual({"gold_product", "gold_customer"}, set(self.avail.tables))
        self.assertEqual(self.cubes, {"cube_products", "cube_customers"})

    def test_products_sold_without_non_item_lines(self) -> None:
        names = [r[0] for r in self.con.execute("SELECT ten_san_pham FROM cube_products ORDER BY 1").fetchall()]
        self.assertEqual(names, ["Bạc xỉu", "Cà phê sữa", "Trà đào"])

    def test_customer_names_match_up_to_case_and_spacing_only(self) -> None:
        # "nguyễn  văn an" is the same customer written differently; "Nguyen Van An" differs in letters
        # (§3), and "Khách lẻ" is not a customer.
        rows = self.con.execute("SELECT ten_khach_hang FROM cube_customers ORDER BY 1").fetchall()
        self.assertEqual([r[0] for r in rows], ["Nguyen Van An", "Nguyễn Văn An"])


class TestCatalogueAndCustomerCodes(unittest.TestCase):
    """The shop's own catalogue wins over the lines; customer codes are identities."""

    con: ClassVar[duckdb.DuckDBPyConnection]
    binding: ClassVar[Any]
    avail: ClassVar[Any]
    cubes: ClassVar[set[str]]

    @classmethod
    def setUpClass(cls) -> None:
        orders = ["Mã đơn,Ngày bán,Mã KH,Tên khách hàng,Tên hàng,Số lượng,Thành tiền",
                  "HD1,01/03/2026,KH1,An,Cà phê sữa,2,50000",
                  "HD2,02/03/2026,KH2,An,Trà đào,1,30000",
                  "HD3,02/03/2026,,Khách lẻ,Bạc xỉu,1,28000",
                  "HD4,03/03/2026,KH1,An,Bạc xỉu,1,28000"]
        cls.con, cls.binding, cls.avail, cls.cubes = build({"DonHang.csv": orders, "DanhMucHang.csv": CATALOGUE})

    def test_catalogue_is_the_product_source(self) -> None:
        self.assertIsNotNone(self.binding.product_source)
        rows = self.con.execute("SELECT ma_san_pham, ten_san_pham, nhom_hang FROM cube_products ORDER BY 1").fetchall()
        self.assertEqual(rows, [("SP1", "Cà phê sữa", "Cà phê"), ("SP2", "Trà đào", "Trà"),
                                ("SP3", "Bạc xỉu", "Cà phê"), ("SP4", "Nước cam", "Nước ép")])

    def test_two_codes_with_one_name_are_two_customers_and_no_code_is_none(self) -> None:
        rows = self.con.execute("SELECT ma_khach_hang, ten_khach_hang FROM cube_customers ORDER BY 1").fetchall()
        self.assertEqual(rows, [("KH1", "An"), ("KH2", "An")])


class TestCatalogueNamedByBareName(unittest.TestCase):
    """Lines carry only product codes; the catalogue's bare "tên" column (entity_name) names them."""

    def test_entity_name_catalogue_is_used(self):
        orders = ["Mã đơn,Ngày bán,Mã hàng,Số lượng,Thành tiền",
                  "HD1,01/03/2026,SP1,2,50000", "HD2,02/03/2026,SP2,1,30000"]
        catalogue = ["Mã hàng,Tên gọi,Nhóm hàng", "SP1,Cà phê sữa,Cà phê", "SP2,Trà đào,Trà"]
        con, binding, avail, cubes = build({"DonHang.csv": orders, "SanPham.csv": catalogue})
        self.assertIsNotNone(binding.product_source)
        rows = con.execute("SELECT ma_san_pham, ten_san_pham FROM cube_products ORDER BY 1").fetchall()
        self.assertEqual(rows, [("SP1", "Cà phê sữa"), ("SP2", "Trà đào")])


class TestCatalogueAttributesFromASecondList(unittest.TestCase):
    """A pharmacy keeps hoạt chất / kê đơn in a drug list beside the catalogue (biz_120, answer-path 28)."""

    def test_drug_list_attributes_join_the_catalogue_by_code(self):
        orders = ["Mã đơn,Ngày bán,Mã hàng,Tên hàng,Số lượng,Thành tiền",
                  "HD1,01/03/2026,SP1,Panadol,2,50000", "HD2,02/03/2026,SP2,Cetirizin 10mg,1,30000"]
        catalogue = ["Mã hàng,Tên hàng,Nhóm hàng", "SP1,Panadol,Giảm đau", "SP2,Cetirizin 10mg,Dị ứng",
                     "SP3,Khẩu trang,Vật tư"]
        drugs = ["Mã hàng,Hoạt chất,Thuốc kê đơn", "SP1,Paracetamol,False", "SP2,Cetirizin,True"]
        readme = ["# Nhà thuốc", "", "## Cột trong `DanhSachThuoc.csv`", "",
                  "- **Hoạt chất**: hoạt chất", "- **Thuốc kê đơn**: thuốc kê đơn"]
        con, binding, avail, _ = build({"DonHang.csv": orders, "DanhMucHang.csv": catalogue,
                                        "DanhSachThuoc.csv": drugs, "README.md": readme})
        self.assertEqual(len(binding.product_attribute_sources), 1, binding.notes)
        self.assertIn("gold_product.active_ingredient", avail.columns)
        rows = con.execute("SELECT product_key, product_name, product_group, active_ingredient, prescription_flag "
                           "FROM gold_product ORDER BY 1").fetchall()
        self.assertEqual(rows, [("SP1", "Panadol", "Giảm đau", "Paracetamol", False),
                                ("SP2", "Cetirizin 10mg", "Dị ứng", "Cetirizin", True),
                                ("SP3", "Khẩu trang", "Vật tư", None, None)])


class TestCustomerNamedLikeATotal(unittest.TestCase):
    """"Tống Nhung Phong" folds to "tong ..." like a "Tổng cộng" row; its customer code keeps it (biz_128)."""

    def test_surname_tong_is_a_customer_and_a_total_row_is_not(self):
        orders = ["Mã đơn,Ngày bán,Mã KH,Tên khách hàng,Tên hàng,Số lượng,Thành tiền",
                  "HD1,01/03/2026,KH1,Tống Nhung Phong,Cà phê sữa,2,50000",
                  "HD2,02/03/2026,KH2,An,Trà đào,1,30000"]
        customers = ["Mã khách hàng,Tên khách hàng,Nhóm khách hàng", "KH1,Tống Nhung Phong,thân thiết",
                     "KH2,An,lẻ", ",Tổng cộng,"]
        con, _, _, _ = build({"DonHang.csv": orders, "DanhSachKhachHang.csv": customers})
        rows = con.execute("SELECT customer_key, customer_name, customer_group FROM gold_customer ORDER BY 1").fetchall()
        self.assertEqual(rows, [("KH1", "Tống Nhung Phong", "thân thiết"), ("KH2", "An", "lẻ")])


class TestNoSalesNoMaster(unittest.TestCase):
    def test_catalogue_alone_still_gives_products(self) -> None:
        con, binding, avail, cubes = build({"DanhMucHang.csv": CATALOGUE})
        self.assertIn("gold_product", avail.tables)
        self.assertNotIn("gold_customer", avail.tables)
        self.assertEqual(cubes, {"cube_products"})
        self.assertEqual(con.execute("SELECT COUNT(*) FROM cube_products").fetchone(), (4,))


if __name__ == "__main__":
    unittest.main()
