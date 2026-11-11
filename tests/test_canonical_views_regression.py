# -*- coding: utf-8 -*-
"""Regression tests for LakehouseStore table classification and DuckDB Canonical Views."""
import pandas as pd

from src.data_prep.cleaner import DataCleaner
from src.data_prep.lakehouse import LakehouseStore


def test_monthly_sheet_members_do_not_shadow_consolidated_sales(tmp_path):
    """Individual monthly sheets (biz_105/biz_117 pattern) must not shadow _consolidated_monthly_sales."""
    store = LakehouseStore(str(tmp_path))
    raw = {
        "SoBanHang__Thang 01-2025": pd.DataFrame({
            "Ngày lập": ["01/01/2025", "02/01/2025"],
            "Mã phiếu": ["HD01", "HD02"],
            "Tên SP": ["Cà phê đen", "Bánh mì"],
            "TenKH": ["Anh An", "Chị Bình"],
            "Số lượng hàng": [1, 2],
            "Tiền": [25000, 40000],
            "Ghi chú TT": ["Hoàn thành", "Đang vận chuyển"],
        }),
        "SoBanHang__Thang 02-2025": pd.DataFrame({
            "Ngày lập": ["1/2", "2/2"],
            "Mã phiếu": ["HD03", "HD04"],
            "Tên SP": ["Trà đào", "Sữa chua"],
            "TenKH": ["Anh Cường", "Chị Dung"],
            "Số lượng hàng": [1, 1],
            "Tiền": [35000, 20000],
            "Ghi chú TT": ["Hoàn thành", "Không giao được"],
        }),
        "BangGia__Sheet1": pd.DataFrame({
            "TenHang": ["Cà phê đen", "Bánh mì"],
            "Giá mới": [25000, 20000],
        }),
    }
    store.build_shop("biz_test_monthly", raw, overwrite=True)
    reg = store.register_shop_tables("biz_test_monthly")
    items_t, sales_t, prod_t = store._classify_shop_tables("biz_test_monthly", reg)
    assert items_t == "_consolidated_monthly_sales"
    assert sales_t is None
    assert prod_t == "BangGia__Sheet1"

    store.create_canonical_views("biz_test_monthly")
    rows = store.con.execute(
        'SELECT COUNT(*), SUM(CASE WHEN is_valid_revenue THEN total_amount ELSE 0 END) '
        'FROM "biz_test_monthly__v_sales"'
    ).fetchone()
    assert rows == (4, 100000.0)


def test_consolidated_headers_paired_with_chitiet_items_and_import_exclusion(tmp_path):
    """
    Reproduces biz_119/biz_128 (monthly headers with 'Tổng tiền hàng' + 'Khách hàng' paired
    with DanhSachHoaDonChiTiet__Sheet1) and biz_108 (excluding DanhSachChiTietNhapHang).
    """
    store = LakehouseStore(str(tmp_path))
    raw = {
        "DanhSachHoaDon__T01-2025": pd.DataFrame({
            "Mã hóa đơn": ["HD001", "HD002"],
            "Ngày": ["05/01/2025", "06/01/2025"],
            "Khách hàng": ["Khách A", "Khách B"],
            "Tổng tiền hàng": [100000, 50000],
            "Trạng thái": ["Hoàn thành", "Đã hoàn hàng"],
        }),
        "DanhSachHoaDon__T02-2025": pd.DataFrame({
            "Mã hóa đơn": ["HD003"],
            "Ngày": ["07/02/2025"],
            "Khách hàng": ["Khách C"],
            "Tổng tiền hàng": [80000],
            "Trạng thái": ["Đang vận chuyển"],
        }),
        "DanhSachHoaDonChiTiet__Sheet1": pd.DataFrame({
            "Mã hóa đơn": ["HD001", "HD001", "HD002", "HD003"],
            "Tên hàng": ["Thuốc A", "Thuốc B", "Thuốc A", "Thuốc C"],
            "Số lượng": [1, 1, 1, 2],
            "Thành tiền": [60000, 40000, 50000, 80000],
        }),
        "DanhSachChiTietNhapHang__Sheet1": pd.DataFrame({
            "Mã nhập": ["PN001"],
            "Tên hàng": ["Thuốc A"],
            "Thành tiền": [500000],
        }),
        "BaoCaoTonKho__Sheet1": pd.DataFrame({
            "Tên hàng": ["Thuốc A", "Thuốc B", "Thuốc C"],
            "Tồn cuối": [10, 20, 30],
        }),
    }
    store.build_shop("biz_test_hdr", raw, overwrite=True)
    reg = store.register_shop_tables("biz_test_hdr")
    items_t, sales_t, prod_t = store._classify_shop_tables("biz_test_hdr", reg)
    assert items_t == "DanhSachHoaDonChiTiet__Sheet1"
    assert sales_t == "_consolidated_monthly_sales"
    assert prod_t == "BaoCaoTonKho__Sheet1"

    store.create_canonical_views("biz_test_hdr")
    res = store.con.execute(
        'SELECT order_id, order_date, total_amount, is_valid_revenue '
        'FROM "biz_test_hdr__v_sales" ORDER BY order_id'
    ).fetchall()
    assert res == [
        ("HD001", "2025-01-05", 100000.0, True),
        ("HD002", "2025-01-06", 50000.0, False),
        ("HD003", "2025-02-07", 80000.0, True),
    ]


def test_sheet1_header_with_order_id_and_ma_giao_dich_not_misdated(tmp_path):
    """
    Reproduces biz_124 pattern: BanHang_HoaDon__Sheet1 + BanHang_ChiTietHoaDon__Sheet1,
    ensuring 'Mã giao dịch' is never matched as order_date.
    """
    store = LakehouseStore(str(tmp_path))
    raw = {
        "BanHang_HoaDon__Sheet1": pd.DataFrame({
            "Order ID": ["ORD1", "ORD2"],
            "Mã giao dịch": ["GD901", "GD902"],
            "Ngày": ["10/03/2025", "11/03/2025"],
            "Tong tien": [120000, 80000],
            "TinhTrang": ["Hoàn thành", "Đổi trả"],
        }),
        "BanHang_ChiTietHoaDon__Sheet1": pd.DataFrame({
            "Order ID": ["ORD1", "ORD2"],
            "Mã giao dịch": ["GD901", "GD902"],
            "Tên hàng": ["Vit C", "Vit D"],
            "Số lượng": [2, 1],
            "Thành tiền": [120000, 80000],
        }),
        "BanHang_HangHoa__Sheet1": pd.DataFrame({
            "Tên hàng": ["Vit C", "Vit D"],
            "Giá bán": [60000, 80000],
        }),
    }
    store.build_shop("biz_test_124", raw, overwrite=True)
    reg = store.register_shop_tables("biz_test_124")
    items_t, sales_t, prod_t = store._classify_shop_tables("biz_test_124", reg)
    assert items_t == "BanHang_ChiTietHoaDon__Sheet1"
    assert sales_t == "BanHang_HoaDon__Sheet1"
    assert prod_t == "BanHang_HangHoa__Sheet1"

    store.create_canonical_views("biz_test_124")
    res = store.con.execute(
        'SELECT order_id, order_date, total_amount, is_valid_revenue '
        'FROM "biz_test_124__v_sales" ORDER BY order_id'
    ).fetchall()
    assert res == [
        ("ORD1", "2025-03-10", 120000.0, True),
        ("ORD2", "2025-03-11", 80000.0, False),
    ]


def test_qty_quydoi_priority_and_flat_sales_status_population(tmp_path):
    """
    Converted/base-unit columns (SLQuyDoi, SL co ban) must outrank pack columns (SL),
    and single-table flat shops must expose status/customer/time in v_sales.
    """
    store = LakehouseStore(str(tmp_path))
    raw = {
        "SoBanHang__Thang 10-2025": pd.DataFrame({
            "Ngày lập": ["01/10/2025", "02/10/2025", "03/10/2025"],
            "Mã phiếu": ["P001", "P002", "P003"],
            "TenKH": ["Khách A", "Khách B", "Khách C"],
            "Tên SP": ["Thuốc X", "Thuốc Y", "Thuốc Z"],
            "SL": [2, 1, 3],
            "SLQuyDoi": [20, 10, 30],
            "Tiền": [100000, 50000, 150000],
            "Ghi chú TT": ["Thành công", "Hủy", "Đã hoàn hàng"],
        }),
    }
    store.build_shop("biz_test_qty_status", raw, overwrite=True)
    store.register_shop_tables("biz_test_qty_status")
    store.create_canonical_views("biz_test_qty_status")

    qty_sum = store.con.execute(
        'SELECT SUM(qty_sold) FROM "biz_test_qty_status__v_order_items" WHERE is_valid_revenue'
    ).fetchone()[0]
    assert qty_sum == 20.0

    sales_rows = store.con.execute(
        'SELECT order_id, customer_name, status, total_amount, is_valid_revenue '
        'FROM "biz_test_qty_status__v_sales" ORDER BY order_id'
    ).fetchall()
    assert sales_rows == [
        ("P001", "Khách A", "Thành công", 100000.0, True),
        ("P002", "Khách B", "Hủy", 50000.0, False),
        ("P003", "Khách C", "Đã hoàn hàng", 150000.0, False),
    ]
