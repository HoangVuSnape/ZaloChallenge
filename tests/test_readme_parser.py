"""README parser: every structural variant seen in train/public, plus a sweep of the local READMEs."""

import datetime as dt
import textwrap
import unittest
from pathlib import Path

from datamate.ingestion.readme_parser import ReadmeColumnNote, ReadmeDoc, load_readme, parse_readme
from datamate.semantic.metadata import load_vocabulary, readme_facts

ROOT = Path(__file__).resolve().parents[1]
DATA_SUFFIXES = {".xlsx", ".xls", ".csv", ".sqlite", ".db"}

SAMPLE = textwrap.dedent("""\
    # Dữ liệu x_000

    File Excel xuất từ phần mềm bán hàng. Thông tin đơn lặp lại ở mọi dòng.

    Dữ liệu xuất theo tháng: từ `BanHang_T1_2025.xlsx` đến `BanHang_T5_2026.xlsx`.

    ## File
    - `BanHang_T<tháng>_<năm>.xlsx` (xlsx)
    - `DanhSachQuyDoi.xlsx` (xlsx)
    - `BaoCaoCa.xlsx` (xlsx): báo cáo tiền mặt theo ca, mỗi ca một dòng.

    ## Cột trong `BanHang_T<tháng>_<năm>.xlsx`, sheet `DonHang_ChiTiet`
    - **Mã đơn hàng**: mã đơn
    - **Ngày đặt hàng**: ngày bán
    - **Trạng thái đơn hàng**: trạng thái đơn
    - **Tổng tiền**: thành tiền sau giảm

    ## Cột trong `DanhSachQuyDoi.xlsx`
    - **Tên sản phẩm**: tên hàng (file chỉ có mặt hàng có đơn vị lớn)
    - **Tỉ lệ quy đổi**: hệ số: số đơn vị cơ bản trong 1 đơn vị lớn

    ## Quy ước
    - Dữ liệu có đến hết 08/07/2026.
    - **Trả hàng**: hàng trả ghi số lượng âm, cùng mã đơn với đơn đã bán: đơn có dòng số lượng âm là đơn có trả hàng.
    - **Công nợ**: mỗi lần khách trả tiền cho một đơn là một dòng, **Tiền thu** là số tiền trả lần đó; **Tổng thanh toán** là số khách phải trả cho cả đơn.
    - **Quy đổi đơn vị**: số lượng ghi theo đơn vị của dòng:
      - Coca Cola 330ml: 1 lốc = 6 lon
      - Gạo ST25: 1 bao = 2,5 kg
    """)

SQLITE_SAMPLE = textwrap.dedent("""\
    # Dữ liệu x_001

    File máy POS xuất ra.

    ## File
    - `pos.sqlite` (sqlite)

    ## Bảng
    `don_hang`, `chi_tiet_don`, `tra_hang`

    Mã đơn nối `don_hang` với `chi_tiet_don`. Ngày giờ dạng text.

    ## Quy ước
    - Dữ liệu có đến hết 28/06/2026.
    - **Dòng hàng**: `chi_tiet_don.TriGia` là thành tiền của dòng (đã trừ giảm giá dòng); `chi_tiet_don.SLQuyDoi` là số lượng đã đổi ra đơn vị cơ bản.
    """)


class TestParseReadme(unittest.TestCase):
    doc: ReadmeDoc = parse_readme(SAMPLE)

    def test_title_intro_files(self):
        self.assertEqual(self.doc.title, "Dữ liệu x_000")
        self.assertIn("Thông tin đơn lặp lại", self.doc.intro)
        self.assertEqual([f.pattern for f in self.doc.files],
                         ["BanHang_T<tháng>_<năm>.xlsx", "DanhSachQuyDoi.xlsx", "BaoCaoCa.xlsx"])
        self.assertEqual(self.doc.files[2].description, "báo cáo tiền mặt theo ca, mỗi ca một dòng.")

    def test_file_patterns_with_placeholders(self):
        pattern = self.doc.files[0]
        self.assertTrue(pattern.matches("BanHang_T1_2025.xlsx"))
        self.assertTrue(pattern.matches("banhang_t12_2026.XLSX"))
        self.assertFalse(pattern.matches("DanhSachQuyDoi.xlsx"))

    def test_sections_and_columns_for(self):
        self.assertEqual(self.doc.column_count, 6)
        cols = self.doc.columns_for("BanHang_T3_2025.xlsx", "DonHang_ChiTiet")
        self.assertEqual(cols["Tổng tiền"], "thành tiền sau giảm")
        self.assertEqual(self.doc.columns_for("BanHang_T3_2025.xlsx", "Sheet khác"), {})
        self.assertEqual(self.doc.columns_for("BanHang_T3_2025.xlsx"), cols)   # sheet unknown: section applies
        self.assertIn("Tỉ lệ quy đổi", self.doc.columns_for("DanhSachQuyDoi.xlsx"))

    def test_conventions_and_unit_conversions(self):
        titles = [c.title for c in self.doc.conventions]
        self.assertEqual(titles, [None, "Trả hàng", "Công nợ", "Quy đổi đơn vị"])
        units = self.doc.unit_conversions
        self.assertEqual([(u.product, u.big_unit, u.factor, u.unit) for u in units],
                         [("Coca Cola 330ml", "lốc", 6.0, "lon"), ("Gạo ST25", "bao", 2.5, "kg")])

    def test_bold_notes_in_conventions(self):
        self.assertIn(ReadmeColumnNote(None, "Tiền thu", "số tiền trả lần đó"), self.doc.column_notes)

    def test_sqlite_tables_and_qualified_notes(self):
        doc = parse_readme(SQLITE_SAMPLE)
        self.assertEqual(doc.tables, ("don_hang", "chi_tiet_don", "tra_hang"))
        self.assertIn("Mã đơn nối", doc.tables_note)
        self.assertEqual(doc.notes_for_table("CHI_TIET_DON")["TriGia"], "thành tiền của dòng (đã trừ giảm giá dòng)")
        self.assertEqual(doc.column_count, 0)

    def test_unknown_sections_and_empty_text_do_not_raise(self):
        doc = parse_readme("## Ghi chú lạ\n- **x**: y\n")
        self.assertEqual(doc.sections, ())
        self.assertEqual(parse_readme("").files, ())


class TestReadmeFacts(unittest.TestCase):
    def test_facts(self):
        facts = readme_facts(parse_readme(SAMPLE), load_vocabulary())
        self.assertEqual(facts.data_end_date, dt.date(2026, 7, 8))
        self.assertEqual(set(facts.status_evidence), {"column", "negative_quantity"})
        self.assertEqual([c.column for c in facts.concept_columns("line_amount")], ["Tổng tiền"])
        self.assertEqual([c.column for c in facts.concept_columns("payment_amount")], ["Tiền thu"])
        self.assertEqual([c.column for c in facts.concept_columns("order_total_payable")], ["Tổng thanh toán"])


class TestLocalReadmes(unittest.TestCase):
    """Sweep every local SME README (train + public test); skipped without local data."""

    @classmethod
    def setUpClass(cls):
        cls.folders = sorted({p.parent for p in ROOT.glob("data/*/*/data/*/README.md")}
                             | {p.parent for p in ROOT.glob("data/raw/*/data/*/README.md")})
        if not cls.folders:
            raise unittest.SkipTest("no local SME data")
        cls.vocab = load_vocabulary()

    def test_every_readme_parses_with_end_date_and_files(self):
        for folder in self.folders:
            with self.subTest(sme=folder.name):
                doc = load_readme(folder)
                assert doc is not None
                facts = readme_facts(doc, self.vocab)
                self.assertIsNotNone(facts.data_end_date)
                self.assertTrue(doc.files)
                data_files = [p.name for p in folder.iterdir() if p.suffix.lower() in DATA_SUFFIXES]
                unlisted = [n for n in data_files if not any(f.matches(n) for f in doc.files)]
                self.assertEqual(unlisted, [])

    def test_vocabulary_covers_readme_columns(self):
        total = matched = 0
        for folder in self.folders:
            doc = load_readme(folder)
            assert doc is not None
            facts = readme_facts(doc, self.vocab)
            total += len(facts.columns)
            matched += sum(c.concept is not None for c in facts.columns)
        self.assertGreater(total, 0)
        self.assertGreaterEqual(matched / total, 0.95, f"{matched}/{total}")


if __name__ == "__main__":
    _ = unittest.main()
