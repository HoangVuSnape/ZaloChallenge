# -*- coding: utf-8 -*-
"""Tests for Slice 2 semantic preprocessing: date disambiguation, trailing signs,
aggregate sheet isolation, /tmp Lakehouse path, safe teencode & EntityLinker."""
from __future__ import annotations

import pandas as pd
import pytest

from src.data_prep.cleaner import DataCleaner, VNNormalizer
from src.data_prep.entity_linker import EntityLinker
from src.data_prep.lakehouse import LakehouseStore
from src.utils.vn_normalize import safe_preprocess_question


def test_parse_vn_number_trailing_minus_and_parens():
    assert VNNormalizer.parse_vn_number("15.000-") == -15000.0
    assert VNNormalizer.parse_vn_number("50.000,00-") == -50000.0
    assert VNNormalizer.parse_vn_number("(15.000)") == -15000.0
    assert VNNormalizer.parse_vn_number("(2 hộp)") == -2.0


def test_column_level_date_disambiguation_mdy_vs_dmy_and_ambiguous_flag():
    # US MDY column where pos_2 > 12 disambiguates entire column
    df_mdy = pd.DataFrame({
        "Ngay": ["03/05/2025", "03/25/2025", "04/01/2025"],
        "ThanhTien": [100000, 200000, 150000],
    })
    cleaned_mdy = DataCleaner.clean_single_table("sales_us.csv", df_mdy, is_excel=False)
    assert cleaned_mdy["Ngay"].tolist() == ["2025-03-05", "2025-03-25", "2025-04-01"]
    assert "_is_date_ambiguous" in cleaned_mdy.columns
    assert not bool(cleaned_mdy["_is_date_ambiguous"].iloc[0])

    # Ambiguous column where every date has both parts <= 12 -> defaults DMY + flags True
    df_amb = pd.DataFrame({
        "Ngay": ["03/05/2025", "04/06/2025"],
        "ThanhTien": [100000, 200000],
    })
    cleaned_amb = DataCleaner.clean_single_table("sales_amb.csv", df_amb, is_excel=False)
    assert cleaned_amb["Ngay"].tolist() == ["2025-05-03", "2025-06-04"]
    assert bool(cleaned_amb["_is_date_ambiguous"].iloc[0])


def test_aggregate_report_sheet_isolated_from_monthly_consolidation():
    raw_dfs = {
        "BaoCao__TongHop_2025": pd.DataFrame({"Tháng": ["T1"], "Tổng cộng": [500000]}),
        "BanHang_T01": pd.DataFrame({"Mã đơn": ["D1"], "Ngày": ["01/01/2025"], "Thành tiền": [100000]}),
        "BanHang_T02": pd.DataFrame({"Mã đơn": ["D2"], "Ngày": ["01/02/2025"], "Thành tiền": [200000]}),
    }
    cleaner = DataCleaner(raw_dfs)
    cleaned = cleaner.clean_all()
    assert "_consolidated_monthly_sales" in cleaned
    sources = set(cleaned["_consolidated_monthly_sales"]["_source_table"].tolist())
    assert sources == {"BanHang_T01", "BanHang_T02"}
    assert cleaner.table_roles["BaoCao__TongHop_2025"] == "AGGREGATE_REPORT"


def test_lakehouse_respects_cache_env_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("DATAMATE_CACHE_DIR", str(tmp_path / "lh_cache"))
    lh = LakehouseStore()
    assert str(tmp_path / "lh_cache") in str(lh.lakehouse_dir)


def test_safe_preprocess_and_entity_linker_preserve_codes_and_resolve_aliases():
    info = safe_preprocess_question("dthu sp SP001 va ken lon bnhiu trong thang 3/2025?")
    assert "doanh thu" in info["normalized"]
    assert "bao nhiêu" in info["normalized"]
    assert "SP001" in info["normalized"]  # Code not mangled or lowercased away

    dfs = {
        "v_products": pd.DataFrame({
            "product_name": ["Bia Heineken lon 330ml", "Sting dâu 330ml", "Nước mắm Nam Ngư 500ml"],
            "category": ["Đồ uống", "Đồ uống", "Gia vị"],
        })
    }
    matches = EntityLinker.find_candidates("ban duoc may thung ken voi nam ngu", dfs, top_k=3)
    matched_names = [m["value"] for m in matches]
    assert "Bia Heineken lon 330ml" in matched_names
    assert "Nước mắm Nam Ngư 500ml" in matched_names

    # Underscored normalized SQLite/Lakehouse column names must also match
    underscored_dfs = {
        "san_pham_sqlite": pd.DataFrame({
            "ten_hang": ["Sữa Milo hộp 180ml"],
            "trang_thai": ["Đang bán"],
        })
    }
    u_matches = EntityLinker.find_candidates("gia ban sua milo bao nhieu", underscored_dfs, top_k=3)
    assert any(m["value"] == "Sữa Milo hộp 180ml" for m in u_matches)

    from src.context.shop_card import ShopCardBuilder
    card = ShopCardBuilder.build("test_u", underscored_dfs, has_canonical_views=False)
    assert "`trang_thai` values" in card["prompt_text"]


def test_sqlite_clean_headers_not_overwritten_by_data_row_keywords():
    # Reproduces dev_006 pos__san_pham bug where row 0 contains None + 'dev_006' + 'Hàng hóa'
    df_sql = pd.DataFrame({
        "mo_ta": [None, None],
        "ghi_chu_hh": [None, None],
        "IDCuaHang": ["dev_006", "dev_006"],
        "MaHangHoa": ["SP001", "SP002"],
        "TenHangHoa": ["Ốp lưng", "Sạc dự phòng"],
        "loai_hang_hoa": ["Hàng hóa", "Hàng hóa"],
        "GiaBan": ["150000", "450000"],
    })
    df_sql.attrs["source_format"] = "sqlite"

    cleaned_direct = DataCleaner.clean_single_table("pos__san_pham", df_sql.copy(), is_excel=True)
    assert len(cleaned_direct) == 2
    assert "MaHangHoa" in cleaned_direct.columns
    assert "None" not in cleaned_direct.columns

    cleaned_all = DataCleaner({"pos__san_pham": df_sql.copy()}).clean_all()["pos__san_pham"]
    assert len(cleaned_all) == 2
    assert list(cleaned_all["MaHangHoa"]) == ["SP001", "SP002"]


def test_sparse_sqlite_dates_excel_errors_and_workbook_role_classification():
    # 1. Sparse SQLite birthdates with literal 'None' + '#VALUE!' formula error
    raw_kh = pd.DataFrame({
        "MaKhachHang": [f"KH{i}" for i in range(10)],
        "ngay_sinh": ["None"] * 8 + ["27/06/1972", "12/02/1991"],
        "ghi_chu": ["#VALUE!"] + ["None"] * 9,
    })
    raw_kh.attrs["source_format"] = "sqlite"
    cleaned_kh = DataCleaner.clean_single_table("pos__khach_hang", raw_kh, is_excel=False)
    assert cleaned_kh["ngay_sinh"].dropna().tolist() == ["1972-06-27", "1991-02-12"]
    assert cleaned_kh["ghi_chu"].isna().all()

    # Title-case brand 'Nan' (e.g. Sữa Nan) must NOT be treated as missing 'NaN'
    raw_brand = pd.DataFrame({"Tên hàng": ["Sữa Nan Optipro", "N/A"], "Hãng": ["Nan", "nan"]})
    cleaned_brand = DataCleaner.clean_single_table("QuanLy__DanhMuc", raw_brand, is_excel=True)
    assert cleaned_brand["Hãng"].iloc[0] == "Nan"
    assert pd.isna(cleaned_brand["Hãng"].iloc[1])

    # 2. Workbook filename containing Bao_cao/TongHop with genuine granular sheets stays TRANSACTION_DATA
    df_sales = pd.DataFrame({"Ngày": ["01/01/2025"], "Mã đơn hàng": ["DH001"], "Thành tiền": [100000]})
    assert DataCleaner.classify_table_role("Bao_cao_ban_hang__So_chi_tiet_ban_hang", df_sales) == "TRANSACTION_DATA"
    df_agg = pd.DataFrame({"Tháng": ["T1"], "Tổng cộng": [500000]})
    assert DataCleaner.classify_table_role("BaoCao__TongHop_2025", df_agg) == "AGGREGATE_REPORT"


def test_status_boundary_and_extended_labels_not_misclassified():
    # 'chuyển' contains substring 'huy', and 'Hoàn thành' contains 'hoàn' — neither should be marked cancel/return
    df = pd.DataFrame({
        "Ngày": ["01/03/2025"] * 7,
        "Mã đơn": ["D1", "D2", "D3", "D4", "D5", "D6", "D7"],
        "Thành tiền": [100000] * 7,
        "Ghi chú TT": [
            "Đang vận chuyển",
            "Hoàn thành",
            "Không giao được",
            "Đã hoàn hàng",
            "Đổi trả",
            "Huỷ đơn",
            "Hàng trả về",
        ],
    })
    cleaned = DataCleaner.clean_single_table("SoBanHang__T03-2025", df, is_excel=True)
    assert cleaned["_is_valid_sales"].tolist() == [True, True, False, False, False, False, False]
    assert cleaned["_is_cancelled"].tolist() == [False, False, True, False, False, True, False]
    assert cleaned["_is_returned"].tolist() == [False, False, False, True, True, False, True]

    # Numeric 'TT' or 'TT dòng' or 'TinhTrangHDDT' must not hijack order status
    df_tt = pd.DataFrame({
        "Ngày": ["02/03/2025", "02/03/2025"],
        "Mã đơn": ["A1", "A2"],
        "TT dòng": [1, 2],
        "TT": [50000, 75000],
        "TinhTrangHDDT": ["Đã phát hành", "Chưa phát hành"],
    })
    cleaned_tt = DataCleaner.clean_single_table("BanHang__Sheet1", df_tt, is_excel=True)
    assert cleaned_tt["_is_valid_sales"].tolist() == [True, True]


def test_yearless_day_month_dates_and_footnote_pruning():
    # Yearless d/m dates in Excel sheets + sparse footnote rows
    df = pd.DataFrame({
        "Ngày": ["1/5", "15/05/2025", "31/5", None],
        "Ma don": ["ORD1", "ORD2", "ORD3", None],
        "Khách hàng": ["Lan", "Minh", "Hoa", "Ghi chú: số liệu ghi tay"],
        "Thành tiền": [100000, 200000, 300000, None],
        "Ghi chú": ["Giao sáng", None, "Khách quen", None],
        "Tỷ lệ": ["1-2", "2-3", "3-4", None],
    })
    cleaned = DataCleaner.clean_single_table("BanHang__T05-2025", df, is_excel=True)
    assert len(cleaned) == 3  # footnote row dropped, real rows with note column kept
    assert cleaned["_date_str"].tolist() == ["2025-05-01", "2025-05-15", "2025-05-31"]
    assert cleaned["Ngày"].tolist() == ["2025-05-01", "2025-05-15", "2025-05-31"]
    # Non-date range column 'Tỷ lệ' must not be falsely coerced to 2025 dates
    assert cleaned["Tỷ lệ"].tolist() == ["1-2", "2-3", "3-4"]


def test_keyed_deduplication_preserves_unkeyed_cash_and_debt_col():
    # Keyed table drops exact copy-paste duplicates (when key ID/STT/No. is populated)
    df_keyed = pd.DataFrame({
        "Ngày": ["01/04/2025", "01/04/2025", "01/04/2025"],
        "Mã đơn": ["ORD001", "ORD001", "ORD002"],
        "Tên hàng": ["Sữa tươi", "Sữa tươi", "Sữa tươi"],
        "Số lượng": [1, 1, 1],
        "Thành tiền": [30000, 30000, 30000],
    })
    cleaned_keyed = DataCleaner.clean_single_table("HoaDon__Sheet1", df_keyed, is_excel=True)
    assert len(cleaned_keyed) == 2

    # Unkeyed cash table (even with Vietnamese debt column "Nợ") must NOT dedup identical cash transactions
    df_cash = pd.DataFrame({
        "Ngày": ["01/04/2025", "01/04/2025"],
        "Hàng": ["Cà phê sữa", "Cà phê sữa"],
        "SL": [1, 1],
        "Tiền": [25000, 25000],
        "Nợ": [0, 0],
    })
    cleaned_cash = DataCleaner.clean_single_table("SoBanHang__Sheet1", df_cash, is_excel=True)
    assert len(cleaned_cash) == 2

    # Mixed optional STT table (like dev_011): repeats with STT=NaN are preserved
    df_mixed = pd.DataFrame({
        "Ngày": ["01/04/2025", "01/04/2025", "01/04/2025"],
        "STT": [1, None, None],
        "Hàng": ["Áo thun", "Áo thun", "Áo thun"],
        "Tiền": [150000, 150000, 150000],
    })
    cleaned_mixed = DataCleaner.clean_single_table("SoBanHang__Sổ_bán_hàng", df_mixed, is_excel=True)
    assert len(cleaned_mixed) == 3


def test_secondary_time_column_populates_hour_and_shift():
    # Primary date column is date-only, while secondary column ('Thời gian tạo' / 'Giờ') carries HH:MM:SS
    df_createts = pd.DataFrame({
        "Mã hóa đơn": ["HD1", "HD2", "HD3"],
        "Thời gian": ["09/06/2025", "09/06/2025", "09/06/2025"],
        "Thời gian tạo": ["2025-06-09 08:15:00", "2025-06-09 14:27:11", "2025-06-09 23:05:00"],
        "Tổng tiền": [100000, 200000, 50000],
    })
    c1 = DataCleaner.clean_single_table("DanhSachHoaDon__06.2025", df_createts, is_excel=True)
    assert c1["_date_str"].tolist() == ["2025-06-09", "2025-06-09", "2025-06-09"]
    assert c1["_hour"].tolist() == [8, 14, 23]
    assert c1["_shift"].tolist() == ["morning", "afternoon", "other"]

    df_gio = pd.DataFrame({
        "Giờ": ["2025-10-01 06:30:00", "2025-10-01 16:45:00"],
        "Ngày lập": ["01/10/2025", "1/10"],
        "Mã phiếu": ["P1", "P2"],
        "Tiền": [50000, 75000],
    })
    c2 = DataCleaner.clean_single_table("SoBanHang__Tháng 10-2025", df_gio, is_excel=True)
    assert c2["_date_str"].tolist() == ["2025-10-01", "2025-10-01"]
    assert c2["_hour"].tolist() == [6, 16]
    assert c2["_shift"].tolist() == ["morning", "afternoon"]
