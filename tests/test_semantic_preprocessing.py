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
