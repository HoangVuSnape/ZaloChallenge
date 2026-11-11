# -*- coding: utf-8 -*-
"""
scripts/inspect_shop.py
=======================
Công cụ trực quan hóa & truy vấn dữ liệu Lakehouse cho người dùng.
Cho phép:
  1. Xem danh sách bảng, schema, và dữ liệu mẫu của một shop bất kỳ.
  2. Truy vấn trực tiếp bằng câu lệnh SQL chuẩn DuckDB.
  3. Xuất bảng dữ liệu sạch ra file Excel (.xlsx) để mở xem bằng Microsoft Excel.

Cách dùng:
  python scripts/inspect_shop.py dev_001                       # Xem tổng quan & 5 dòng mẫu
  python scripts/inspect_shop.py dev_001 --table v_sales       # Xem 10 dòng của view v_sales
  python scripts/inspect_shop.py dev_001 --sql "SELECT * FROM dev_001__v_sales LIMIT 5"
  python scripts/inspect_shop.py dev_001 --export-excel        # Xuất ra file Excel để mở xem
"""
import argparse
import sys
from pathlib import Path
import pandas as pd

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.data_prep.lakehouse import LakehouseStore


def inspect_shop(shop_id: str, table_name: str = None, sql: str = None, export_excel: bool = False, limit: int = 5):
    store = LakehouseStore()
    shop_dir = ROOT_DIR / "data" / "lakehouse" / shop_id

    if not shop_dir.exists():
        print(f"[LỖI] Không tìm thấy shop '{shop_id}' tại: {shop_dir}")
        print("Gợi ý các shop có sẵn: dev_001 đến dev_014, biz_101 đến biz_130")
        return

    # 1. Load và đăng ký views
    dfs = store.load_shop(shop_id, register_views=True)
    if not dfs:
        print(f"[LỖI] Không có file parquet nào trong {shop_dir}")
        return

    print("=" * 80)
    print(f"THÔNG TIN CHI TIẾT LAKEHOUSE: {shop_id.upper()}")
    print("=" * 80)

    # Nếu người dùng truyền câu lệnh SQL tùy ý
    if sql:
        print(f"Đang thực thi SQL: {sql}\n")
        try:
            res_df = store.query(sql)
            pd.set_option("display.max_columns", None)
            pd.set_option("display.width", 1000)
            print(res_df)
            print(f"\n[OK] Truy vấn thành công: {len(res_df)} dòng kết quả.")
        except Exception as e:
            print(f"[LỖI TRUY VẤN SQL]: {e}")
        return

    # Nếu yêu cầu xuất file Excel
    if export_excel:
        excel_path = ROOT_DIR / f"{shop_id}_cleaned.xlsx"
        print(f"Đang xuất dữ liệu ra file Excel: {excel_path} ...")
        with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
            for t_name, df in dfs.items():
                clean_sheet_name = t_name[:31]  # Excel giới hạn 31 ký tự sheet name
                df.head(5000).to_excel(writer, sheet_name=clean_sheet_name, index=False)
        print(f"[THÀNH CÔNG] Đã lưu 5,000 dòng mẫu mỗi bảng vào: {excel_path}")
        print("👉 Bạn có thể click mở file này trực tiếp bằng Microsoft Excel để kiểm tra!")
        return

    # Liệt kê các bảng vật lý trong Lakehouse
    print(f"1. CÁC BẢNG DỮ LIỆU SẠCH (PARQUET) CỦA {shop_id}:")
    print("-" * 80)
    for t_name, df in dfs.items():
        print(f"  * Bảng: {t_name:<35} | Số dòng: {len(df):>8,} | Số cột: {len(df.columns):>2}")
    print()

    # Liệt kê 3 Canonical Views chuẩn
    print("2. BA CANONICAL VIEWS CHUẨN CỦA SHOP (Dùng để truy vấn SQL):")
    print("-" * 80)
    views = [f"{shop_id}__v_sales", f"{shop_id}__v_order_items", f"{shop_id}__v_products"]
    for v in views:
        try:
            cnt = store.query(f'SELECT COUNT(*) FROM "{v}"').iloc[0, 0]
            print(f"  * View: {v:<35} | Tổng số dòng: {cnt:>8,}")
        except Exception:
            pass
    print()

    # Hiển thị dữ liệu mẫu
    target = table_name if table_name else f"{shop_id}__v_sales"
    if not target.startswith(f"{shop_id}__") and target in ("v_sales", "v_order_items", "v_products"):
        target = f"{shop_id}__{target}"

    print(f"3. DỮ LIỆU MẪU CỦA BẢNG '{target}' ({limit} DÒNG ĐẦU TIÊN):")
    print("-" * 80)
    try:
        sample_df = store.query(f'SELECT * FROM "{target}" LIMIT {limit}')
        pd.set_option("display.max_columns", None)
        pd.set_option("display.width", 1000)
        print(sample_df)
        print()
        print("KIỂU DỮ LIỆU CÁC CỘT (SCHEMA):")
        print("-" * 80)
        for col, dtype in sample_df.dtypes.items():
            print(f"  - {col:<25} : {str(dtype)}")
    except Exception as e:
        print(f"Không thể đọc bảng {target}: {e}")

    print("\n" + "=" * 80)
    print("MẸO TRUY VẤN TIẾP:")
    print(f"  - Xem bảng chi tiết món: python scripts/inspect_shop.py {shop_id} --table v_order_items")
    print(f"  - Chạy SQL tùy biến    : python scripts/inspect_shop.py {shop_id} --sql \"SELECT * FROM {shop_id}__v_sales LIMIT 5\"")
    print(f"  - Xuất ra file Excel   : python scripts/inspect_shop.py {shop_id} --export-excel")
    print("=" * 80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspect and query shop Lakehouse tables.")
    parser.add_argument("shop", nargs="?", default="dev_001", help="Shop ID (e.g. dev_001, biz_105)")
    parser.add_argument("--table", "-t", type=str, default=None, help="Table or view name to inspect")
    parser.add_argument("--sql", "-s", type=str, default=None, help="Custom SQL query")
    parser.add_argument("--export-excel", "-e", action="store_true", help="Export sample tables to Excel .xlsx")
    parser.add_argument("--limit", "-l", type=int, default=5, help="Number of sample rows (default: 5)")

    args = parser.parse_args()
    inspect_shop(args.shop, args.table, args.sql, args.export_excel, args.limit)
