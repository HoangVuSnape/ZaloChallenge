"""Tồn kho (answer-path 15): the stock snapshot at the data end, through gold, cube and query.

Shop: catalogue SP1 Cà phê sữa (cost 20 000 / base unit), SP2 Trà đào (cost 10 000), SP3 Nước cam (cost
15 000); stock report at the README data end 05/03/2026: SP1 12, SP2 0, SP3 -2 (oversold).
Hand-computed: tồn Cà phê sữa 12; stock value counts only products in stock: 12 x 20 000 = 240 000.
"""

import datetime as dt
import tempfile
import unittest
from pathlib import Path

from datamate.query import Catalogs, Executed, Failure, execute_metric_query
from datamate.runtime.shop import build_sme_gold

RULEBOOK = (Path(__file__).resolve().parent / "fixtures" / "rulebook_synthetic.md").read_text(encoding="utf-8")
FILES = {
    "DonHang.csv": ["Mã đơn,Ngày bán,Mã hàng,Tên hàng,Số lượng,Thành tiền", "HD1,01/03/2026,SP1,Cà phê sữa,2,50000",
                    "HD2,02/03/2026,SP2,Trà đào,1,30000"],
    "DanhSachSanPham.csv": ["Mã hàng,Tên hàng,Nhóm hàng,Giá vốn", "SP1,Cà phê sữa,Cà phê,20000",
                            "SP2,Trà đào,Trà,10000", "SP3,Nước cam,Nước ép,15000"],
    "BaoCaoTonKho.csv": ["Mã hàng,Tên hàng,ĐVT,Tồn cuối kỳ", "SP1,Cà phê sữa,ly,12", "SP2,Trà đào,ly,0",
                         "SP3,Nước cam,chai,-2"],
    "DanhSachDonViTinh.csv": ["Mã hàng,Đơn vị quy đổi,Tỉ lệ quy đổi", "SP1,thùng,5", "SP3,lốc,6"],
    "README.md": ["# Quán", "", "- Dữ liệu có đến hết 05/03/2026.", "", "## Cột trong `DanhSachDonViTinh.csv`",
                  "- **Mã hàng**: mã hàng", "- **Đơn vị quy đổi**: đơn vị lớn (thùng, hộp, tấn...)",
                  "- **Tỉ lệ quy đổi**: hệ số: số đơn vị cơ bản trong 1 đơn vị lớn", "", "## Cột trong `BaoCaoTonKho.csv`",
                  "- **Mã hàng**: mã hàng", "- **Tên hàng**: tên hàng", "- **ĐVT**: đơn vị tính",
                  "- **Tồn cuối kỳ**: tồn kho (đơn vị cơ bản)", "", "## Cột trong `DanhSachSanPham.csv`",
                  "- **Giá vốn**: giá vốn một đơn vị cơ bản"],
}
AS_OF = dt.date(2026, 3, 5)


def _gold():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, rows in FILES.items():
            _ = (folder / name).write_text("\n".join(rows) + "\n", encoding="utf-8")
        return build_sme_gold(folder, Catalogs.load())


GOLD = _gold()


def mq(measure, *, time=None, filters=()):
    return {"reasoning": "r", "output": "value", "measure": measure, "filters": list(filters), "value_filters": [],
            "time": time, "group_by": None, "k": None, "compare": None, "having": None, "trend": None}


class TestStock(unittest.TestCase):
    def run_query(self, raw):
        return execute_metric_query(raw, GOLD, AS_OF, RULEBOOK)

    def test_snapshot_is_the_stock_at_the_data_end(self):
        self.assertIn("ton_kho", GOLD.available_measures())
        result = self.run_query(mq("ton_kho", filters=[{"dimension": "mat_hang", "value": "Cà phê sữa"}]))
        self.assertIsInstance(result, Executed, result)
        assert isinstance(result, Executed)
        self.assertEqual(result.value, 12)
        today = self.run_query(mq("ton_kho", time={"kind": "until", "date": "2026-03-05"},
                                  filters=[{"dimension": "mat_hang", "value": "Cà phê sữa"}]))
        self.assertEqual(getattr(today, "value", None), 12)

    def test_stock_value_counts_only_products_in_stock(self):
        if "gia_tri_ton_kho" not in GOLD.available_measures():
            self.skipTest("catalogue cost not bound in this synthetic shop")
        result = self.run_query(mq("gia_tri_ton_kho"))
        self.assertEqual(getattr(result, "value", None), 240000, result)

    def test_stock_in_whole_big_units_and_base_units_left(self):
        # rulebook §5 "Tồn theo đơn vị lớn": 12 ly with 1 thùng = 5 ly -> [2 thùng, 2 ly]
        raw = mq("ton_kho_theo_don_vi_lon", filters=[{"dimension": "mat_hang", "value": "Cà phê sữa"},
                                                     {"dimension": "don_vi_lon", "value": "thùng"}])
        result = self.run_query(raw)
        self.assertEqual((getattr(result, "answer_type", None), getattr(result, "value", None)), ("list", [2, 2]),
                         result)

    def test_another_day_abstains(self):
        result = self.run_query(mq("ton_kho", time={"kind": "until", "date": "2026-03-01"},
                                   filters=[{"dimension": "mat_hang", "value": "Cà phê sữa"}]))
        self.assertIsInstance(result, Failure, result)


if __name__ == "__main__":
    unittest.main()
