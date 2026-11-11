# -*- coding: utf-8 -*-
"""
lakehouse.py
============
In-Process Embedded Lakehouse cho Zalo DataMate.
Kiến trúc:
  - Storage: Apache Parquet (nén Snappy, tối ưu bộ nhớ, đọc < 10ms)
  - Engine : DuckDB (In-process OLAP, hỗ trợ SQL siêu tốc, zero RAM overhead)
  - Dynamic Canonical Views per Shop:
      * v_sales: order-level grain (doanh thu chuẩn, lọc huỷ/trả hàng)
      * v_order_items: line-item grain (mặt hàng, số lượng quy đổi, thành tiền)
      * v_products: catalog grain (danh mục, đơn vị cơ bản, giá bán, giá vốn)
  - Invariants: is_valid_revenue = TRUE tuân thủ nghiêm ngặt Rulebook §1.
"""
import os
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import duckdb
import pandas as pd

from src.data_prep.cleaner import DataCleaner


class LakehouseStore:
    """
    Quản lý lưu trữ và truy vấn Lakehouse cho toàn bộ các shop DataMate.
    Sử dụng Apache Parquet làm định dạng lưu trữ và DuckDB in-memory engine để truy vấn.
    """

    def __init__(self, lakehouse_dir: Optional[str] = None, db_file: Optional[str] = None):
        resolved_dir = lakehouse_dir or os.getenv("DATAMATE_CACHE_DIR") or "data/lakehouse"
        self.lakehouse_dir = Path(resolved_dir)
        self.lakehouse_dir.mkdir(parents=True, exist_ok=True)
        # Sử dụng :memory: để tránh xung đột file lock giữa các tiến trình trên Windows
        self.con = duckdb.connect(":memory:")

    def register_shop_tables(self, business_id: str) -> List[str]:
        """
        Đăng ký toàn bộ các bảng Parquet sạch của một shop vào DuckDB session.
        Tạo cả view có tiền tố "{business_id}__{table}" và view ngắn "{table}".
        """
        shop_dir = self.lakehouse_dir / business_id
        if not shop_dir.exists():
            return []

        registered = []
        for p in shop_dir.glob("*.parquet"):
            table_name = p.stem
            if table_name in ("v_sales", "v_order_items", "v_products"):
                continue
            posix_path = p.as_posix()
            scoped_name = f"{business_id}__{table_name}"
            self.con.execute(f"CREATE OR REPLACE VIEW \"{scoped_name}\" AS SELECT * FROM read_parquet('{posix_path}')")
            self.con.execute(f"CREATE OR REPLACE VIEW \"{table_name}\" AS SELECT * FROM read_parquet('{posix_path}')")
            registered.append(table_name)
        return registered

    def _get_table_columns(self, table_name: str) -> List[str]:
        """Lấy danh sách tên cột của một bảng trong DuckDB."""
        try:
            res = self.con.execute(f"PRAGMA table_info('{table_name}')").fetchall()
            return [r[1] for r in res]
        except Exception:
            return []

    @staticmethod
    def _find_column(available_cols: List[str], exact_keywords: List[str], substring_keywords: Optional[List[str]] = None) -> Optional[str]:
        """
        Tìm cột phù hợp nhất theo danh sách từ khóa ưu tiên.
        Tự động bỏ qua các cột nội bộ bắt đầu bằng dấu gạch dưới '_' để tránh xung đột với các flag.
        """
        searchable_cols = [c for c in available_cols if not str(c).startswith("_")]

        # 1. Khớp chính xác (case-insensitive)
        for kw in exact_keywords:
            for col in searchable_cols:
                if col.lower().strip() == kw.lower().strip():
                    return col

        # 2. Khớp cụm từ con (chỉ dùng cho compound phrases)
        if substring_keywords:
            for kw in substring_keywords:
                for col in searchable_cols:
                    if kw.lower() in col.lower():
                        return col
        return None

    def _classify_shop_tables(self, business_id: str, tables: List[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """
        Phân loại các bảng của shop thành: (items_table, sales_table, products_table).
        """
        consolidated = [t for t in tables if "_consolidated_monthly_sales" in t]

        items_table = None
        sales_table = None
        products_table = None

        def _match_tbl(tbl_name: str, candidates: List[str]) -> bool:
            clean_tbl = tbl_name.lower().replace("_", "").replace(" ", "")
            return any(c.lower().replace("_", "").replace(" ", "") in clean_tbl for c in candidates)

        # 1. Products table
        prod_candidates = [
            "danh_sach_hang_hoa", "danh_muc_hang", "danh_muc", "bang_gia",
            "ton_kho", "hang_hoa", "san_pham", "sanpham", "menu", "products", "goods"
        ]
        for t in tables:
            if t not in (consolidated if consolidated else []) and _match_tbl(t, prod_candidates):
                cols = self._get_table_columns(f"{business_id}__{t}")
                if self._find_column(cols, [
                    "tên hàng", "tên hàng hóa", "hàng hóa", "hàng bán", "tên sản phẩm", "sản phẩm",
                    "mặt hàng", "ten_hang", "ten hang", "product", "ma_sp", "san pham", "id sp", "id_sp",
                    "sku", "mã barcode", "tên món", "ten mon", "hàng", "hang"
                ], ["hàng", "sản phẩm", "san pham", "hang"]):
                    products_table = t
                    break

        # 2. Line Items table
        if consolidated:
            items_table = consolidated[0]
        else:
            item_candidates = [
                "chi_tiet_don", "chi_tiet_hoa_don", "chi_tiet", "so_chi_tiet_ban_hang",
                "don_hang_chi_tiet", "order_details", "so_ban_hang", "ban_hang"
            ]
            for cand in item_candidates:
                for t in tables:
                    if _match_tbl(t, [cand]) and not any(k in t.lower() for k in ["ghi_tắt", "ghi tat", "quy_đổi", "quy doi"]):
                        cols = self._get_table_columns(f"{business_id}__{t}")
                        has_prod = self._find_column(cols, [
                            "tên hàng", "tên hàng hóa", "hàng hóa", "hàng bán", "sản phẩm",
                            "mặt hàng", "nội dung", "ten_hang", "ten hang", "mã h.hóa", "mã sp",
                            "mã hàng", "product", "ma hang", "ma sp", "item", "hàng", "hang",
                            "id sp", "id_sp", "idsp", "sku", "item_id"
                        ], ["hàng", "hang", "sản phẩm", "san pham", "sp"])
                        has_amt = self._find_column(cols, [
                            "thành tiền", "tiền", "thanh tien", "tien", "giá", "gia", "đơn giá", "cộng",
                            "amount", "total", "tt", "dg", "trị giá", "tri gia", "tri_gia", "t.tiền",
                            "t.tien", "t_tien", "tổng bill", "tong bill", "giá đơn vị", "gia don vi",
                            "giá lẻ", "gia le"
                        ], ["tiền", "tien", "giá", "gia", "trị giá", "tri gia", "amount", "total", "bill"])
                        if has_prod and has_amt:
                            items_table = t
                            break
                if items_table:
                    break

        # 3. Sales Header table
        if consolidated:
            sales_table = None
        else:
            sale_candidates = ["don_hang", "danh_sach_hoa_don", "hoa_don", "so_ban_hang", "orders", "sales", "donhang", "hoadon"]
            exclude_keywords = [
                "_lo", "don_lo", "chi_tiet", "chitiet", "quy_doi", "quydoi",
                "nhap_hang", "nhaphang", "nhap", "tra_hang", "trahang", "lich_su",
                "the_kho", "thong_tin", "don_vi", "_t0", "_t1", "t01", "t02", "t03",
                "t04", "t05", "t06", "t07", "t08", "t09", "t10", "t11", "t12", "sheet"
            ]
            for cand in sale_candidates:
                for t in tables:
                    if (
                        _match_tbl(t, [cand])
                        and t != items_table
                        and t != products_table
                        and not any(p in t.lower() for p in exclude_keywords)
                    ):
                        cols = self._get_table_columns(f"{business_id}__{t}")
                        if self._find_column(cols, [
                            "mã", "bill", "đơn", "id", "tiền", "amount", "total", "tongtien", "tien hang",
                            "số ct", "đơn số", "mã chứng từ", "ma chung tu", "số kh", "so kh", "tổng bill",
                            "tong bill", "mahoadon", "mã hóa đơn", "tongtienhang", "tongthanhtoan"
                        ], [
                            "mã đơn", "mã bill", "mã hóa đơn", "mã chứng từ", "chứng từ", "chung tu",
                            "tổng tiền", "tien hang", "số ct", "tổng thanh toán", "tổng bill", "tong bill",
                            "thanh toán", "thanh toan", "khách trả", "khach tra", "bill", "mahoadon",
                            "tongtienhang", "tongthanhtoan", "hoadon"
                        ]):
                            sales_table = t
                            break
                if sales_table:
                    break

        # Fallback nếu chưa tìm thấy items_table
        if not items_table and not sales_table:
            for t in tables:
                cols = self._get_table_columns(f"{business_id}__{t}")
                if self._find_column(cols, ["ngày", "date", "thời gian", "tiền", "giá", "ngay", "tien"]):
                    items_table = t
                    break

        return items_table, sales_table, products_table

    def create_canonical_views(self, business_id: str) -> Dict[str, str]:
        """
        Tạo 3 Dynamic Canonical Views trong DuckDB cho shop:
          - v_sales: Order-level grain (order_id, order_date, order_time, customer_name, customer_group, payment_method, status, total_amount, is_valid_revenue)
          - v_order_items: Line-item grain (order_id, order_date, product_name, category, qty_sold, unit_price, line_total, is_valid_revenue)
          - v_products: Catalog grain (product_name, base_unit, cost_price, selling_price, stock_qty)

        Đảm bảo is_valid_revenue = TRUE chỉ khi không huỷ và không trả hàng theo Rulebook §1.
        """
        registered = self.register_shop_tables(business_id)
        if not registered:
            return {}

        items_table, sales_table, products_table = self._classify_shop_tables(business_id, registered)

        # Định nghĩa bộ từ khóa chuẩn có và không dấu
        oid_exact = [
            "mã đơn hàng", "mã đơn", "mã bill", "mã hóa đơn", "mã phiếu", "số phiếu",
            "mã phiếu thu", "số hóa đơn", "số ct", "so ct", "đơn số", "don so", "bill",
            "hđ", "hd", "no.", "stt", "order_id", "invoice_id", "bill_id", "id", "ma don",
            "ma bill", "ma hoa don", "so phieu", "ma phieu", "mã chứng từ", "ma chung tu", "số kh", "so kh",
            "mahoadon", "ma_hoa_don"
        ]
        oid_sub = [
            "mã đơn hàng", "mã đơn", "mã bill", "mã hóa đơn", "mã phiếu", "số phiếu",
            "mã phiếu thu", "số hóa đơn", "số ct", "so ct", "đơn số", "don so",
            "order_id", "invoice_id", "ma don", "ma bill", "ma hoa don", "so phieu",
            "mã chứng từ", "chứng từ", "chung tu", "mahoadon"
        ]

        date_exact = [
            "ngày đặt hàng", "ngày đặt", "ngày bán", "ngày giao dịch", "ngày lập phiếu",
            "ngày tạo", "ngày hóa đơn", "ngày", "ngay", "order_date", "date", "ngay ban",
            "ngay dat", "ngay giao dich", "ngay thang", "ngayban", "ngay_ban",
            "ngaylap", "ngay_lap", "ngày lập"
        ]
        date_sub = [
            "ngày đặt hàng", "ngày đặt", "ngày bán", "ngày giao dịch", "ngày lập phiếu",
            "ngày tạo", "ngày hóa đơn", "ngày", "ngay", "ngayban", "giao dịch", "giao dich",
            "ngaylap", "ngày lập"
        ]

        prod_exact = [
            "tên hàng hóa", "tên hàng", "mặt hàng", "hàng hóa", "hàng bán", "sản phẩm",
            "tên món", "nội dung", "product_name", "item_name", "ten_hang", "ten hang",
            "hang ban", "hang hoa", "mat hang", "san pham", "hàng", "hang", "id sp",
            "id_sp", "idsp", "mã sp", "ma sp", "mã hàng", "ma hang", "sku",
            "mahanghoa", "ma_hang_hoa", "mã hàng hóa"
        ]
        prod_sub = [
            "tên hàng hóa", "tên hàng", "mặt hàng", "hàng hóa", "hàng bán", "sản phẩm",
            "tên món", "nội dung", "ten hang", "hang ban", "mat hang", "hàng", "hang", "id sp", "sp", "mahanghoa"
        ]

        cat_exact = [
            "nhóm hàng hóa", "nhóm hàng", "nhóm sản phẩm", "nhóm", "loại hàng", "danh mục",
            "category", "nhom", "nhom hang", "loai hang"
        ]
        cat_sub = ["nhóm hàng hóa", "nhóm hàng", "nhóm sản phẩm", "loại hàng", "danh mục", "nhom hang"]

        qty_exact = [
            "số lượng quy đổi", "quy ra đv lẻ", "số lượng", "so_luong", "soluong", "sl", "slg",
            "qty", "quantity", "so luong", "sl bán", "sl ban", "số lượng lẻ", "sl quy đổi", "sl lẻ",
            "slquydoi", "sl_quy_doi"
        ]
        qty_sub = ["số lượng quy đổi", "quy ra đv lẻ", "số lượng", "so_luong", "so luong", "sl quy đổi", "slquydoi"]

        price_exact = [
            "đơn giá", "don_gia", "giá bán", "giá", "price", "unit_price", "gia_ban",
            "don gia", "gia ban", "giá 1 đv", "gia 1 dv", "đg", "dg", "đơn giá (đ)", "don gia (d)",
            "giá lẻ", "gia le", "giá đơn vị", "gia don vi", "giá mới", "gia moi",
            "giadonvi", "gia_don_vi"
        ]
        price_sub = ["đơn giá", "don_gia", "giá bán", "don gia", "gia ban", "giá đơn vị", "gia don vi", "giá lẻ", "gia le", "giadonvi"]

        total_exact = [
            "thành tiền", "thanh_tien", "tổng tiền", "tiền hàng", "line_total", "total", "amount",
            "thanh tien", "tong tien", "tien hang", "tongtien", "tong cong", "tổng cộng", "tiền",
            "tien", "cộng", "cong", "tt", "tổng thanh toán", "tong thanh toan", "thực thu", "thuc thu",
            "khách trả", "khach tra", "trị giá", "tri gia", "trị_giá", "tri_gia", "t.tiền", "t.tien",
            "t_tien", "tổng bill", "tong bill", "trigia", "tongtienhang", "tongthanhtoan"
        ]
        total_sub = [
            "thành tiền", "thanh_tien", "tổng tiền", "tiền hàng", "tổng cộng", "thanh tien",
            "tong tien", "tien hang", "tongtien", "tổng thanh toán", "tong thanh toan", "thực thu",
            "thuc thu", "khách trả", "khach tra", "trị giá", "tri gia", "t.tiền", "t.tien", "tổng bill", "tong bill",
            "trigia", "tongtienhang", "tongthanhtoan"
        ]

        status_exact = [
            "trạng thái", "tiến độ", "kết quả", "tình trạng", "status", "trang thai",
            "tien do", "trạng thái xử lý", "trang thai xu ly", "xử lý", "xu ly",
            "tinhtrang", "tinh_trang"
        ]
        status_sub = ["trạng thái", "tiến độ", "kết quả", "tình trạng", "trang thai", "xử lý", "xu ly", "tinhtrang"]

        time_exact = ["giờ bán", "giờ đặt", "giờ", "thời gian", "order_time", "time", "hour", "gio ban", "thoi gian"]
        time_sub = ["giờ bán", "giờ đặt", "thời gian", "thoi gian"]

        cust_exact = ["khách hàng", "tên khách hàng", "tên khách", "bên mua", "đối tác", "người mua", "customer_name", "customer", "khach hang", "ben mua", "doi tac", "khách hàng (tên)"]
        cust_sub = ["khách hàng", "tên khách", "bên mua", "đối tác", "khach hang"]

        grp_exact = ["nhóm khách", "nhóm khách hàng", "customer_group", "nhom khach"]
        grp_sub = ["nhóm khách", "nhom khach"]

        pay_exact = ["hình thức thanh toán", "phương thức thanh toán", "phương thức", "pttt", "thanh toán", "payment_method", "hinh thuc"]
        pay_sub = ["hình thức thanh toán", "phương thức thanh toán", "thanh toán", "hinh thuc"]

        unit_exact = ["đơn vị tính", "đơn vị (tính)", "đvt", "đơn vị", "dvt", "unit", "don vi"]
        unit_sub = ["đơn vị tính", "đơn vị", "don vi"]

        cost_exact = ["giá vốn", "gia_von", "giá nhập", "cost_price", "gia von", "gia nhap"]
        cost_sub = ["giá vốn", "giá nhập", "gia von"]

        stock_exact = ["tồn kho", "tồn cuối", "số lượng tồn", "định mức tồn tối đa", "tồn", "stock", "quantity", "ton kho", "ton cuoi"]
        stock_sub = ["tồn kho", "tồn cuối", "số lượng tồn", "ton kho"]

        # -------------------------------------------------------------
        # 1. Xây dựng v_order_items
        # -------------------------------------------------------------
        if items_table:
            t_name = f"{business_id}__{items_table}"
            cols = self._get_table_columns(t_name)

            oid_col = self._find_column(cols, oid_exact, oid_sub)
            date_col = "_date_str" if "_date_str" in cols else self._find_column(cols, date_exact, date_sub)
            prod_col = self._find_column(cols, prod_exact, prod_sub)
            cat_col = self._find_column(cols, cat_exact, cat_sub)
            qty_col = self._find_column(cols, qty_exact, qty_sub)
            price_col = self._find_column(cols, price_exact, price_sub)
            total_col = self._find_column(cols, total_exact, total_sub)
            status_col = self._find_column(cols, status_exact, status_sub)

            # Check if there is a companion sales table to join date / status if missing
            s_name = f"{business_id}__{sales_table}" if sales_table else None
            s_cols = self._get_table_columns(s_name) if s_name else []
            s_oid_col = self._find_column(s_cols, oid_exact, oid_sub) if s_cols else None
            s_date_col = ("_date_str" if "_date_str" in s_cols else self._find_column(s_cols, date_exact, date_sub)) if s_cols else None
            s_status_col = self._find_column(s_cols, status_exact, status_sub) if s_cols else None

            if oid_col:
                oid_sql = f"COALESCE(NULLIF(TRIM(CAST(i.\"{oid_col}\" AS VARCHAR)), ''), CAST(row_number() OVER () AS VARCHAR))"
            else:
                oid_sql = "CAST(row_number() OVER () AS VARCHAR)"

            prod_sql = f'CAST(i."{prod_col}" AS VARCHAR)' if prod_col else 'CAST(NULL AS VARCHAR)'
            cat_sql = f'CAST(i."{cat_col}" AS VARCHAR)' if cat_col else 'CAST(NULL AS VARCHAR)'
            qty_sql = f'COALESCE(TRY_CAST(i."{qty_col}" AS DOUBLE), 1.0)' if qty_col else 'CAST(1.0 AS DOUBLE)'
            price_sql = f'COALESCE(TRY_CAST(i."{price_col}" AS DOUBLE), 0.0)' if price_col else 'CAST(0.0 AS DOUBLE)'
            
            if total_col:
                total_sql = f'COALESCE(TRY_CAST(i."{total_col}" AS DOUBLE), 0.0)'
            elif price_col and qty_col:
                total_sql = f'CAST(({price_sql} * {qty_sql}) AS DOUBLE)'
            else:
                total_sql = 'CAST(0.0 AS DOUBLE)'

            # is_valid_revenue rule: không huỷ & không trả hàng (Rulebook §1)
            # Item-level check
            if "_is_valid_sales" in cols:
                i_rev = 'COALESCE(i."_is_valid_sales", TRUE)'
            elif "_is_cancelled" in cols and "_is_returned" in cols:
                i_rev = '(NOT COALESCE(i."_is_cancelled", FALSE)) AND (NOT COALESCE(i."_is_returned", FALSE))'
            elif status_col:
                i_rev = f"CASE WHEN LOWER(TRIM(CAST(i.\"{status_col}\" AS VARCHAR))) IN ('huỷ', 'hủy', 'trả hàng', 'đã huỷ', 'đã hủy', 'cancelled', 'returned') THEN FALSE ELSE TRUE END"
            else:
                i_rev = 'CAST(TRUE AS BOOLEAN)'

            if date_col:
                date_sql = f'CAST(i."{date_col}" AS VARCHAR)'
            else:
                date_sql = 'CAST(NULL AS VARCHAR)'

            if s_name and s_oid_col and oid_col:
                if "_is_valid_sales" in s_cols:
                    s_raw_rev = 'COALESCE("_is_valid_sales", TRUE)'
                elif "_is_cancelled" in s_cols and "_is_returned" in s_cols:
                    s_raw_rev = '(NOT COALESCE("_is_cancelled", FALSE)) AND (NOT COALESCE("_is_returned", FALSE))'
                elif s_status_col:
                    s_raw_rev = f"CASE WHEN LOWER(TRIM(CAST(\"{s_status_col}\" AS VARCHAR))) IN ('huỷ', 'hủy', 'trả hàng', 'đã huỷ', 'đã hủy', 'cancelled', 'returned') THEN FALSE ELSE TRUE END"
                else:
                    s_raw_rev = 'CAST(TRUE AS BOOLEAN)'

                rev_sql = f"({i_rev} AND COALESCE(s.s_is_valid, TRUE))"
                date_sub_expr = f'MIN(CAST("{s_date_col}" AS VARCHAR)) AS s_date,' if s_date_col else 'CAST(NULL AS VARCHAR) AS s_date,'
                from_clause = f"""
                "{t_name}" i LEFT JOIN (
                    SELECT 
                        CAST("{s_oid_col}" AS VARCHAR) AS s_oid,
                        {date_sub_expr}
                        BOOL_AND({s_raw_rev}) AS s_is_valid
                    FROM "{s_name}"
                    GROUP BY 1
                ) s ON CAST(i."{oid_col}" AS VARCHAR) = s.s_oid
                """
                if not date_col and s_date_col:
                    date_sql = 's.s_date'
            else:
                rev_sql = i_rev
                from_clause = f'"{t_name}" i'

            items_query = f"""
            SELECT 
                {oid_sql} AS order_id,
                {date_sql} AS order_date,
                {prod_sql} AS product_name,
                {cat_sql} AS category,
                {qty_sql} AS qty_sold,
                {price_sql} AS unit_price,
                {total_sql} AS line_total,
                {rev_sql} AS is_valid_revenue
            FROM {from_clause}
            """
            self.con.execute(f"CREATE OR REPLACE VIEW \"{business_id}__v_order_items\" AS {items_query}")
        elif sales_table:
            # Nếu shop chỉ có bảng sales header (như biz_110), v_order_items kế thừa từ header
            t_name = f"{business_id}__{sales_table}"
            cols = self._get_table_columns(t_name)
            oid_col = self._find_column(cols, oid_exact, oid_sub)
            date_col = "_date_str" if "_date_str" in cols else self._find_column(cols, date_exact, date_sub)
            total_col = self._find_column(cols, total_exact, total_sub)
            status_col = self._find_column(cols, status_exact, status_sub)

            if oid_col:
                oid_sql = f"COALESCE(NULLIF(TRIM(CAST(\"{oid_col}\" AS VARCHAR)), ''), CAST(row_number() OVER () AS VARCHAR))"
            else:
                oid_sql = "CAST(row_number() OVER () AS VARCHAR)"
            date_sql = f'CAST("{date_col}" AS VARCHAR)' if date_col else 'CAST(NULL AS VARCHAR)'
            total_sql = f'COALESCE(TRY_CAST("{total_col}" AS DOUBLE), 0.0)' if total_col else 'CAST(0.0 AS DOUBLE)'

            if "_is_valid_sales" in cols:
                rev_sql = 'COALESCE("_is_valid_sales", TRUE)'
            elif "_is_cancelled" in cols and "_is_returned" in cols:
                rev_sql = '(NOT COALESCE("_is_cancelled", FALSE)) AND (NOT COALESCE("_is_returned", FALSE))'
            elif status_col:
                rev_sql = f"CASE WHEN LOWER(TRIM(CAST(\"{status_col}\" AS VARCHAR))) IN ('huỷ', 'hủy', 'trả hàng', 'đã huỷ', 'đã hủy', 'cancelled', 'returned') THEN FALSE ELSE TRUE END"
            else:
                rev_sql = 'CAST(TRUE AS BOOLEAN)'

            items_query = f"""
            SELECT 
                {oid_sql} AS order_id,
                {date_sql} AS order_date,
                CAST(NULL AS VARCHAR) AS product_name,
                CAST(NULL AS VARCHAR) AS category,
                CAST(1.0 AS DOUBLE) AS qty_sold,
                {total_sql} AS unit_price,
                {total_sql} AS line_total,
                {rev_sql} AS is_valid_revenue
            FROM "{t_name}"
            """
            self.con.execute(f"CREATE OR REPLACE VIEW \"{business_id}__v_order_items\" AS {items_query}")
        else:
            items_query = """
            SELECT 
                CAST(NULL AS VARCHAR) AS order_id,
                CAST(NULL AS VARCHAR) AS order_date,
                CAST(NULL AS VARCHAR) AS product_name,
                CAST(NULL AS VARCHAR) AS category,
                CAST(0.0 AS DOUBLE) AS qty_sold,
                CAST(0.0 AS DOUBLE) AS unit_price,
                CAST(0.0 AS DOUBLE) AS line_total,
                CAST(TRUE AS BOOLEAN) AS is_valid_revenue
            WHERE 1=0
            """
            self.con.execute(f"CREATE OR REPLACE VIEW \"{business_id}__v_order_items\" AS {items_query}")

        self.con.execute(f"CREATE OR REPLACE VIEW \"v_order_items\" AS SELECT * FROM \"{business_id}__v_order_items\"")

        # -------------------------------------------------------------
        # 2. Xây dựng v_sales
        # -------------------------------------------------------------
        if sales_table and items_table:
            # Shop có cả sales header và line items (dev_001, dev_007, dev_010, biz_101)
            # Theo Rulebook §1: Doanh thu một đơn = tổng thành tiền các dòng hàng.
            t_name = f"{business_id}__{sales_table}"
            cols = self._get_table_columns(t_name)

            oid_col = self._find_column(cols, oid_exact, oid_sub)
            date_col = "_date_str" if "_date_str" in cols else self._find_column(cols, date_exact, date_sub)
            time_col = "_hour" if "_hour" in cols else self._find_column(cols, time_exact, time_sub)
            cust_col = self._find_column(cols, cust_exact, cust_sub)
            grp_col = self._find_column(cols, grp_exact, grp_sub)
            pay_col = self._find_column(cols, pay_exact, pay_sub)
            status_col = self._find_column(cols, status_exact, status_sub)

            oid_sql = f'CAST("{oid_col}" AS VARCHAR)' if oid_col else 'CAST(row_number() OVER () AS VARCHAR)'
            date_sql = f'CAST("{date_col}" AS VARCHAR)' if date_col else 'CAST(NULL AS VARCHAR)'
            time_sql = f'CAST("{time_col}" AS VARCHAR)' if time_col else 'CAST(NULL AS VARCHAR)'
            cust_sql = f'CAST("{cust_col}" AS VARCHAR)' if cust_col else 'CAST(NULL AS VARCHAR)'
            grp_sql = f'CAST("{grp_col}" AS VARCHAR)' if grp_col else 'CAST(NULL AS VARCHAR)'
            pay_sql = f'CAST("{pay_col}" AS VARCHAR)' if pay_col else 'CAST(NULL AS VARCHAR)'
            status_sql = f'CAST("{status_col}" AS VARCHAR)' if status_col else 'CAST(NULL AS VARCHAR)'

            if "_is_valid_sales" in cols:
                rev_sql = 'COALESCE("_is_valid_sales", TRUE)'
            elif "_is_cancelled" in cols and "_is_returned" in cols:
                rev_sql = '(NOT COALESCE("_is_cancelled", FALSE)) AND (NOT COALESCE("_is_returned", FALSE))'
            elif status_col:
                rev_sql = f"CASE WHEN LOWER(TRIM(CAST(\"{status_col}\" AS VARCHAR))) IN ('huỷ', 'hủy', 'trả hàng', 'đã huỷ', 'đã hủy', 'cancelled', 'returned') THEN FALSE ELSE TRUE END"
            else:
                rev_sql = 'CAST(TRUE AS BOOLEAN)'

            sales_query = f"""
            SELECT 
                i.order_id,
                COALESCE(s.order_date, i.order_date) AS order_date,
                s.order_time,
                s.customer_name,
                s.customer_group,
                s.payment_method,
                COALESCE(s.status, 'completed') AS status,
                i.total_amount,
                i.is_valid_revenue AS is_valid_revenue
            FROM (
                SELECT 
                    order_id,
                    MIN(order_date) AS order_date,
                    SUM(line_total) AS total_amount,
                    BOOL_AND(is_valid_revenue) AS is_valid_revenue
                FROM "{business_id}__v_order_items"
                GROUP BY order_id
            ) i
            LEFT JOIN (
                SELECT 
                    {oid_sql} AS order_id,
                    {date_sql} AS order_date,
                    {time_sql} AS order_time,
                    {cust_sql} AS customer_name,
                    {grp_sql} AS customer_group,
                    {pay_sql} AS payment_method,
                    {status_sql} AS status,
                    {rev_sql} AS is_valid_revenue
                FROM "{t_name}"
            ) s ON i.order_id = s.order_id
            """
        elif sales_table:
            t_name = f"{business_id}__{sales_table}"
            cols = self._get_table_columns(t_name)

            oid_col = self._find_column(cols, oid_exact, oid_sub)
            date_col = "_date_str" if "_date_str" in cols else self._find_column(cols, date_exact, date_sub)
            time_col = "_hour" if "_hour" in cols else self._find_column(cols, time_exact, time_sub)
            cust_col = self._find_column(cols, cust_exact, cust_sub)
            grp_col = self._find_column(cols, grp_exact, grp_sub)
            pay_col = self._find_column(cols, pay_exact, pay_sub)
            status_col = self._find_column(cols, status_exact, status_sub)
            amt_col = self._find_column(cols, total_exact, total_sub)

            if oid_col:
                oid_sql = f"COALESCE(NULLIF(TRIM(CAST(\"{oid_col}\" AS VARCHAR)), ''), CAST(row_number() OVER () AS VARCHAR))"
            else:
                oid_sql = "CAST(row_number() OVER () AS VARCHAR)"
            date_sql = f'CAST("{date_col}" AS VARCHAR)' if date_col else 'CAST(NULL AS VARCHAR)'
            time_sql = f'CAST("{time_col}" AS VARCHAR)' if time_col else 'CAST(NULL AS VARCHAR)'
            cust_sql = f'CAST("{cust_col}" AS VARCHAR)' if cust_col else 'CAST(NULL AS VARCHAR)'
            grp_sql = f'CAST("{grp_col}" AS VARCHAR)' if grp_col else 'CAST(NULL AS VARCHAR)'
            pay_sql = f'CAST("{pay_col}" AS VARCHAR)' if pay_col else 'CAST(NULL AS VARCHAR)'
            status_sql = f'CAST("{status_col}" AS VARCHAR)' if status_col else 'CAST(NULL AS VARCHAR)'
            amt_sql = f'COALESCE(TRY_CAST("{amt_col}" AS DOUBLE), 0.0)' if amt_col else 'CAST(0.0 AS DOUBLE)'

            if "_is_valid_sales" in cols:
                rev_sql = 'COALESCE("_is_valid_sales", TRUE)'
            elif "_is_cancelled" in cols and "_is_returned" in cols:
                rev_sql = '(NOT COALESCE("_is_cancelled", FALSE)) AND (NOT COALESCE("_is_returned", FALSE))'
            elif status_col:
                rev_sql = f"CASE WHEN LOWER(TRIM(CAST(\"{status_col}\" AS VARCHAR))) IN ('huỷ', 'hủy', 'trả hàng', 'đã huỷ', 'đã hủy', 'cancelled', 'returned') THEN FALSE ELSE TRUE END"
            else:
                rev_sql = 'CAST(TRUE AS BOOLEAN)'

            sales_query = f"""
            SELECT 
                {oid_sql} AS order_id,
                {date_sql} AS order_date,
                {time_sql} AS order_time,
                {cust_sql} AS customer_name,
                {grp_sql} AS customer_group,
                {pay_sql} AS payment_method,
                {status_sql} AS status,
                {amt_sql} AS total_amount,
                {rev_sql} AS is_valid_revenue
            FROM "{t_name}"
            """
        elif items_table:
            # Tổng hợp order-level từ v_order_items
            sales_query = f"""
            SELECT 
                order_id,
                MIN(order_date) AS order_date,
                CAST(NULL AS VARCHAR) AS order_time,
                CAST(NULL AS VARCHAR) AS customer_name,
                CAST(NULL AS VARCHAR) AS customer_group,
                CAST(NULL AS VARCHAR) AS payment_method,
                CAST(NULL AS VARCHAR) AS status,
                SUM(line_total) AS total_amount,
                BOOL_AND(is_valid_revenue) AS is_valid_revenue
            FROM "{business_id}__v_order_items"
            GROUP BY order_id
            """
        else:
            sales_query = """
            SELECT 
                CAST(NULL AS VARCHAR) AS order_id,
                CAST(NULL AS VARCHAR) AS order_date,
                CAST(NULL AS VARCHAR) AS order_time,
                CAST(NULL AS VARCHAR) AS customer_name,
                CAST(NULL AS VARCHAR) AS customer_group,
                CAST(NULL AS VARCHAR) AS payment_method,
                CAST(NULL AS VARCHAR) AS status,
                CAST(0.0 AS DOUBLE) AS total_amount,
                CAST(TRUE AS BOOLEAN) AS is_valid_revenue
            WHERE 1=0
            """

        self.con.execute(f"CREATE OR REPLACE VIEW \"{business_id}__v_sales\" AS {sales_query}")
        self.con.execute(f"CREATE OR REPLACE VIEW \"v_sales\" AS SELECT * FROM \"{business_id}__v_sales\"")

        # -------------------------------------------------------------
        # 3. Xây dựng v_products
        # -------------------------------------------------------------
        if products_table:
            t_name = f"{business_id}__{products_table}"
            cols = self._get_table_columns(t_name)

            prod_col = self._find_column(cols, prod_exact, prod_sub)
            unit_col = self._find_column(cols, unit_exact, unit_sub)
            cost_col = self._find_column(cols, cost_exact, cost_sub)
            price_col = self._find_column(cols, price_exact, price_sub)
            stock_col = self._find_column(cols, stock_exact, stock_sub)

            prod_sql = f'CAST("{prod_col}" AS VARCHAR)' if prod_col else 'CAST(NULL AS VARCHAR)'
            unit_sql = f'CAST("{unit_col}" AS VARCHAR)' if unit_col else 'CAST(NULL AS VARCHAR)'
            cost_sql = f'TRY_CAST("{cost_col}" AS DOUBLE)' if cost_col else 'CAST(NULL AS DOUBLE)'
            price_sql = f'TRY_CAST("{price_col}" AS DOUBLE)' if price_col else 'CAST(NULL AS DOUBLE)'
            stock_sql = f'TRY_CAST("{stock_col}" AS DOUBLE)' if stock_col else 'CAST(NULL AS DOUBLE)'

            products_query = f"""
            SELECT 
                {prod_sql} AS product_name,
                {unit_sql} AS base_unit,
                {cost_sql} AS cost_price,
                {price_sql} AS selling_price,
                {stock_sql} AS stock_qty
            FROM "{t_name}"
            WHERE {prod_sql} IS NOT NULL
            """
        elif items_table:
            # Suy diễn sản phẩm từ v_order_items nếu không có bảng danh mục riêng
            products_query = f"""
            SELECT 
                product_name,
                CAST(NULL AS VARCHAR) AS base_unit,
                CAST(NULL AS DOUBLE) AS cost_price,
                MAX(unit_price) AS selling_price,
                CAST(NULL AS DOUBLE) AS stock_qty
            FROM "{business_id}__v_order_items"
            WHERE product_name IS NOT NULL
            GROUP BY product_name
            """
        else:
            products_query = """
            SELECT 
                CAST(NULL AS VARCHAR) AS product_name,
                CAST(NULL AS VARCHAR) AS base_unit,
                CAST(NULL AS DOUBLE) AS cost_price,
                CAST(NULL AS DOUBLE) AS selling_price,
                CAST(NULL AS DOUBLE) AS stock_qty
            WHERE 1=0
            """

        self.con.execute(f"CREATE OR REPLACE VIEW \"{business_id}__v_products\" AS {products_query}")
        self.con.execute(f"CREATE OR REPLACE VIEW \"v_products\" AS SELECT * FROM \"{business_id}__v_products\"")

        return {
            "v_sales": f"{business_id}__v_sales",
            "v_order_items": f"{business_id}__v_order_items",
            "v_products": f"{business_id}__v_products",
        }

    def build_shop(self, business_id: str, raw_dfs: Dict[str, pd.DataFrame], overwrite: bool = False) -> Dict[str, pd.DataFrame]:
        """
        Làm sạch và nạp dữ liệu một shop vào Lakehouse dưới dạng Parquet & DuckDB view.
        Tự động tạo các Canonical Views (v_sales, v_order_items, v_products).
        """
        shop_dir = self.lakehouse_dir / business_id
        if shop_dir.exists() and not overwrite:
            return self.load_shop(business_id)

        shop_dir.mkdir(parents=True, exist_ok=True)

        # 1. Clean data với DataCleaner
        cleaner = DataCleaner(raw_dfs)
        cleaned_dfs = cleaner.clean_all()

        # 2. Lưu từng bảng sang Parquet
        for table_name, df in cleaned_dfs.items():
            safe_name = table_name.replace("/", "_").replace("\\", "_").replace(" ", "_")
            parquet_path = shop_dir / f"{safe_name}.parquet"
            df.to_parquet(parquet_path, index=False, engine="pyarrow", compression="snappy")

        # 3. Đăng ký DuckDB views và Canonical Views
        self.register_shop_tables(business_id)
        self.create_canonical_views(business_id)

        return cleaned_dfs

    def load_shop(self, business_id: str, register_views: bool = True) -> Dict[str, pd.DataFrame]:
        """Đọc toàn bộ bảng của một shop từ Parquet Lakehouse và đăng ký Canonical Views."""
        shop_dir = self.lakehouse_dir / business_id
        if not shop_dir.exists():
            return {}

        dfs = {}
        for p in shop_dir.glob("*.parquet"):
            table_name = p.stem
            if table_name in ("v_sales", "v_order_items", "v_products"):
                continue
            dfs[table_name] = pd.read_parquet(p, engine="pyarrow")

        if register_views:
            self.register_shop_tables(business_id)
            self.create_canonical_views(business_id)

        return dfs

    def get_shop_bundle(
        self,
        business_id: str,
        data_root: str,
        include_canonical_views: bool = True,
    ) -> Tuple[Dict[str, pd.DataFrame], str, Dict[str, str]]:
        """Load or build clean Parquet tables + Canonical Views + README for a shop.

        Reads raw files from `data_root` (:ro safe) and writes cache strictly to
        `self.lakehouse_dir` (e.g. /tmp/datamate_lakehouse when DATAMATE_CACHE_DIR is set).
        """
        from src.data_prep.data_loader import BusinessDataLoader

        loader = BusinessDataLoader(data_root)
        biz_path = Path(data_root) / business_id
        if not biz_path.exists():
            raise FileNotFoundError(f"Shop directory not found: {biz_path}")
        readme = loader._load_readme(biz_path)

        shop_dir = self.lakehouse_dir / business_id
        if shop_dir.exists() and list(shop_dir.glob("*.parquet")):
            dfs = self.load_shop(business_id, register_views=True)
        else:
            raw_dfs, readme = loader.load_all(business_id, force_raw=True)
            dfs = self.build_shop(business_id, raw_dfs, overwrite=True)

        table_roles = {
            name: DataCleaner.classify_table_role(name, df)
            for name, df in dfs.items()
            if name not in ("v_sales", "v_order_items", "v_products")
        }

        if include_canonical_views:
            for view_name in ("v_sales", "v_order_items", "v_products"):
                try:
                    v_df = self.con.execute(f'SELECT * FROM "{business_id}__{view_name}"').df()
                    dfs[view_name] = v_df
                except Exception:
                    pass

        return dfs, readme, table_roles

    def query(self, sql: str) -> pd.DataFrame:
        """Thực thi câu truy vấn SQL DuckDB trên toàn bộ Lakehouse."""
        return self.con.execute(sql).df()

    def get_summary(self, business_id: str) -> str:
        """Sinh tóm tắt schema chính xác (đã clean) cho shop."""
        dfs = self.load_shop(business_id, register_views=True)
        if not dfs:
            return f"Không có dữ liệu cho {business_id}"

        lines = [f"# Dữ liệu sạch cho {business_id} ({len(dfs)} bảng):"]
        for name, df in dfs.items():
            lines.append(f"\n### Bảng `{name}` ({len(df):,} dòng):")
            col_types = []
            for col, dtype in zip(df.columns, df.dtypes):
                col_types.append(f"  - `{col}`: {dtype}")
            lines.extend(col_types[:15])
            if len(col_types) > 15:
                lines.append(f"  ... +{len(col_types) - 15} cột khác")

        # Thêm thông tin về Canonical Views
        lines.append("\n### Dynamic Canonical Views có sẵn:")
        lines.append("  - `v_sales`: Order-level grain (order_id, order_date, total_amount, is_valid_revenue)")
        lines.append("  - `v_order_items`: Line-item grain (order_id, product_name, category, qty_sold, line_total)")
        lines.append("  - `v_products`: Catalog grain (product_name, base_unit, cost_price, selling_price, stock_qty)")

        return "\n".join(lines)
