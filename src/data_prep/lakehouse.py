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
    def _fallback_rev_sql(col_expr: str) -> str:
        """Fallback DuckDB revenue-validity SQL expression when _is_valid_sales flags are absent."""
        return (
            f"CASE WHEN LOWER(TRIM(CAST({col_expr} AS VARCHAR))) IN ("
            "'huỷ', 'hủy', 'hủy đơn', 'huỷ đơn', 'khách hủy', 'đã huỷ', 'đã hủy', 'đã hủy đơn', "
            "'không giao được', 'cancel', 'cancelled', 'trả hàng', 'đã trả hàng', 'trả lại', "
            "'hoàn trả', 'hàng trả về', 'khách trả', 'đã hoàn hàng', 'đổi trả', 'returned'"
            ") THEN FALSE ELSE TRUE END"
        )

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

        def _tbl_ascii(tbl_name: str) -> str:
            import unicodedata
            s = unicodedata.normalize("NFKD", tbl_name).replace("đ", "d").replace("Đ", "D")
            return "".join(c for c in s if not unicodedata.combining(c)).lower()

        def _tbl_key(tbl_name: str) -> str:
            import re
            return re.sub(r"[^a-z0-9]+", "", _tbl_ascii(tbl_name))

        cons_member_keys = set()
        if consolidated:
            cons_view = f"{business_id}__{consolidated[0]}"
            cons_meta_cols = self._get_table_columns(cons_view)
            if "_source_table" in cons_meta_cols:
                try:
                    src_rows = self.con.execute(
                        f'SELECT DISTINCT "_source_table" FROM "{cons_view}" WHERE "_source_table" IS NOT NULL'
                    ).fetchall()
                    for r in src_rows:
                        cons_member_keys.add(_tbl_key(str(r[0])))
                except Exception:
                    pass

        prod_col_exact = [
            "tên hàng", "tên hàng hóa", "hàng hóa", "hàng bán", "tên sản phẩm", "sản phẩm",
            "tên sp", "ten sp", "tensp", "tenhang", "tengoi", "chi tiết hàng", "chi tiet hang",
            "mặt hàng", "nội dung", "ten_hang", "ten hang", "product", "item", "món", "mon",
            "ma_sp", "san pham", "id sp", "id_sp", "idsp", "sku", "mã barcode", "tên món",
            "ten mon", "hàng", "hang", "mã h.hóa", "mã sp", "mã hàng", "ma hang", "ma sp",
            "item_id", "làm gì", "lam gi", "tên dịch vụ", "ten dich vu"
        ]
        prod_col_sub = [
            "hàng", "sản phẩm", "san pham", "hang", "làm gì", "lam gi",
            "tên sp", "ten sp", "chi tiết hàng", "chi tiet hang"
        ]

        # 1. Products table
        prod_candidates = [
            "danh_sach_hang_hoa", "danh_muc_hang", "danh_muc", "bang_gia",
            "ton_kho", "hang_hoa", "san_pham", "sanpham", "menu", "products", "goods"
        ]
        for t in tables:
            t_asc = _tbl_ascii(t)
            if (
                t not in (consolidated if consolidated else [])
                and _tbl_key(t) not in cons_member_keys
                and _match_tbl(t, prod_candidates)
                and not any(k in t_asc for k in ["nhap_hang", "nhaphang", "chi_tiet_nhap", "chitietnhap"])
            ):
                cols = self._get_table_columns(f"{business_id}__{t}")
                if self._find_column(cols, prod_col_exact, prod_col_sub):
                    products_table = t
                    break

        # 2. Non-consolidated Line Items table
        item_candidates = [
            "hoa_don_chi_tiet", "chi_tiet_hoa_don", "banhang_chitiethoadon",
            "chi_tiet_don", "don_hang_chi_tiet", "order_details",
            "chi_tiet", "so_chi_tiet_ban_hang", "so_ban_hang", "ban_hang"
        ]
        item_excludes = [
            "ghi_tat", "quy_doi", "nhap_hang", "nhaphang", "chi_tiet_nhap", "chitietnhap",
            "nhap_kho", "nhapkho", "_lo", "don_lo", "tra_hang", "trahang",
            "the_kho", "lich_su", "ton_kho", "thang_0", "thang_1", "thang0", "thang1"
        ]
        non_cons_items = None
        for cand in item_candidates:
            for t in tables:
                if t in consolidated or _tbl_key(t) in cons_member_keys:
                    continue
                t_asc = _tbl_ascii(t)
                if _match_tbl(t, [cand]) and not any(k in t_asc for k in item_excludes):
                    cols = self._get_table_columns(f"{business_id}__{t}")
                    has_prod = self._find_column(cols, prod_col_exact, prod_col_sub + ["sp"])
                    has_amt = self._find_column(cols, [
                        "thành tiền", "tiền", "thanh tien", "tien", "giá", "gia", "đơn giá", "cộng",
                        "amount", "total", "tt", "dg", "trị giá", "tri gia", "tri_gia", "t.tiền",
                        "t.tien", "t_tien", "tổng bill", "tong bill", "giá đơn vị", "gia don vi",
                        "giá lẻ", "gia le", "tiền hàng trước giảm", "tien hang truoc giam"
                    ], ["tiền", "tien", "giá", "gia", "trị giá", "tri gia", "amount", "total", "bill"])
                    if has_prod and has_amt:
                        non_cons_items = t
                        break
            if non_cons_items:
                break

        # 3. Non-consolidated Sales Header table (allow __Sheet* while still excluding monthly chunks and auxiliary sheets)
        sale_candidates = [
            "banhang_hoadon", "danh_sach_hoa_don", "don_hang", "hoa_don",
            "so_ban_hang", "orders", "sales", "donhang", "hoadon"
        ]
        exclude_keywords = [
            "_lo", "don_lo", "chi_tiet", "chitiet", "quy_doi", "quydoi",
            "nhap_hang", "nhaphang", "nhap", "tra_hang", "trahang", "lich_su",
            "the_kho", "thong_tin", "don_vi", "thang_0", "thang_1", "thang0", "thang1",
            "_t0", "_t1", "t01", "t02", "t03", "t04", "t05", "t06", "t07", "t08",
            "t09", "t10", "t11", "t12"
        ]
        non_cons_sales = None
        for cand in sale_candidates:
            for t in tables:
                if t in consolidated or _tbl_key(t) in cons_member_keys:
                    continue
                t_asc = _tbl_ascii(t)
                if (
                    _match_tbl(t, [cand])
                    and t != non_cons_items
                    and t != products_table
                    and not any(p in t_asc for p in exclude_keywords)
                ):
                    cols = self._get_table_columns(f"{business_id}__{t}")
                    if self._find_column(cols, [
                        "mã", "bill", "đơn", "id", "order id", "order_id", "tiền", "amount", "total",
                        "tongtien", "tong tien", "tien hang", "số ct", "đơn số", "mã chứng từ",
                        "ma chung tu", "số kh", "so kh", "tổng bill", "tong bill", "mahoadon",
                        "mã hóa đơn", "tongtienhang", "tongthanhtoan", "tiền hàng trước giảm", "tien hang truoc giam"
                    ], [
                        "mã đơn", "mã bill", "mã hóa đơn", "order id", "order_id", "mã chứng từ",
                        "chứng từ", "chung tu", "tổng tiền", "tong tien", "tien hang",
                        "tiền hàng trước giảm", "tien hang truoc giam", "số ct", "tổng thanh toán",
                        "tổng bill", "tong bill", "thanh toán", "thanh toan", "khách trả",
                        "khach tra", "bill", "mahoadon", "tongtienhang", "tongthanhtoan", "hoadon"
                    ]):
                        non_cons_sales = t
                        break
            if non_cons_sales:
                break

        # Combine consolidated monthly tables vs separate item/header sheets:
        # Case A (biz_119, biz_128): consolidated contains monthly headers & a separate ChiTiet items table exists.
        # Case B (biz_106, dev_008, flat monthly shops): consolidated contains items (strict product col, never "Khách hàng"/"Tiền hàng").
        if consolidated:
            cons_tbl = consolidated[0]
            cons_cols = self._get_table_columns(f"{business_id}__{cons_tbl}")
            cons_prod_sub = [
                "tên hàng", "tên hàng hóa", "hàng hóa", "hàng bán", "tên sản phẩm",
                "tên sp", "ten sp", "chi tiết hàng", "chi tiet hang",
                "mặt hàng", "tên món", "nội dung", "làm gì", "tên dịch vụ", "ten hang",
                "hang hoa", "hang ban", "mat hang", "lam gi"
            ]
            cons_has_prod = self._find_column(cons_cols, prod_col_exact, cons_prod_sub) is not None
            if non_cons_items and not cons_has_prod:
                items_table = non_cons_items
                sales_table = cons_tbl
            else:
                items_table = cons_tbl
                sales_table = non_cons_sales
        else:
            items_table = non_cons_items
            sales_table = non_cons_sales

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
            "hđ", "hd", "no.", "order id", "order_id", "invoice id", "invoice_id", "bill id", "bill_id",
            "mã giao dịch", "ma giao dich", "mã gd", "ma gd", "stt", "id", "ma don",
            "ma bill", "ma hoa don", "so phieu", "ma phieu", "mã chứng từ", "ma chung tu", "số kh", "so kh",
            "mahoadon", "ma_hoa_don"
        ]
        oid_sub = [
            "mã đơn hàng", "mã đơn", "mã bill", "mã hóa đơn", "mã phiếu", "số phiếu",
            "mã phiếu thu", "số hóa đơn", "số ct", "so ct", "đơn số", "don so",
            "order id", "order_id", "invoice id", "invoice_id", "bill id", "bill_id",
            "mã giao dịch", "ma giao dich", "mã gd", "ma gd", "ma don", "ma bill", "ma hoa don", "so phieu",
            "mã chứng từ", "chứng từ", "chung tu", "mahoadon"
        ]

        date_exact = [
            "ngày đặt hàng", "ngày đặt", "ngày bán", "ngày giao dịch", "ngày lập phiếu",
            "ngày tạo", "ngày hóa đơn", "ngày hđ", "ngay hd", "ngày mua", "ngay mua",
            "ngày giao hàng", "ngày xuất", "thoigianlap", "taoluc", "thời gian tạo",
            "ngày", "ngay", "order_date", "date", "ngay ban",
            "ngay dat", "ngay giao dich", "ngay thang", "ngayban", "ngay_ban",
            "ngaylap", "ngay_lap", "ngày lập"
        ]
        date_sub = [
            "ngày đặt hàng", "ngày đặt", "ngày bán", "ngày giao dịch", "ngay giao dich",
            "ngày lập phiếu", "ngày tạo", "ngày hóa đơn", "ngày mua", "ngày hđ",
            "ngày", "ngay", "ngayban", "ngaylap", "ngày lập"
        ]

        prod_exact = [
            "tên hàng hóa", "tên hàng", "tên sp", "ten sp", "tensp", "tenhang", "tengoi",
            "chi tiết hàng", "chi tiet hang", "mặt hàng", "hàng hóa", "hàng bán", "sản phẩm",
            "tên món", "món", "mon", "nội dung", "làm gì", "lam gi", "tên dịch vụ", "ten dich vu", "dịch vụ", "dich vu",
            "product_name", "item_name", "product", "item", "ten_hang", "ten hang",
            "hang ban", "hang hoa", "mat hang", "san pham", "hàng", "hang", "id sp",
            "id_sp", "idsp", "mã sp", "ma sp", "mã hàng", "ma hang", "sku",
            "mahanghoa", "ma_hang_hoa", "mã hàng hóa"
        ]
        prod_sub = [
            "tên hàng hóa", "tên hàng", "tên sp", "ten sp", "chi tiết hàng", "chi tiet hang",
            "mặt hàng", "hàng hóa", "hàng bán", "sản phẩm",
            "tên món", "nội dung", "làm gì", "lam gi", "tên dịch vụ", "ten dich vu",
            "ten hang", "hang ban", "mat hang", "hàng", "hang", "id sp", "sp", "mahanghoa"
        ]

        cat_exact = [
            "nhóm hàng hóa", "nhóm hàng", "nhóm sản phẩm", "nhóm", "loại hàng", "danh mục",
            "category", "nhom", "nhom hang", "loai hang"
        ]
        cat_sub = ["nhóm hàng hóa", "nhóm hàng", "nhóm sản phẩm", "loại hàng", "danh mục", "nhom hang"]

        qty_exact = [
            "số lượng quy đổi", "quy ra đv lẻ", "slquydoi", "sl_quy_doi", "sl quy đổi",
            "số lượng (đvt cơ bản)", "sl (đv cơ bản)", "sl cơ bản", "sl co ban", "sl quy ra lẻ",
            "số lượng", "số lượng bán", "số lượng sản phẩm",
            "so_luong", "soluong", "sluong", "s.l", "sl", "slg",
            "qty", "quantity", "so luong", "sl bán", "sl ban",
            "số lượng lẻ", "sl lẻ"
        ]
        qty_sub = [
            "số lượng quy đổi", "quy ra đv lẻ", "slquydoi", "sl_quy_doi", "sl quy đổi",
            "sl cơ bản", "sl quy ra lẻ", "số lượng", "so_luong", "so luong"
        ]

        price_exact = [
            "đơn giá", "đơn giá bán", "don_gia", "giá bán", "giá bán lẻ", "giá", "price", "unit_price", "gia_ban",
            "don gia", "gia ban", "giá 1 đv", "gia 1 dv", "đg", "dg", "đơn giá (đ)", "don gia (d)",
            "giá lẻ", "gia le", "giá đơn vị", "gia don vi", "giá mới", "gia moi",
            "giá hiện tại", "giá niêm yết", "giá sản phẩm", "giadonvi", "gia_don_vi", "giabanle"
        ]
        price_sub = [
            "đơn giá", "don_gia", "giá bán", "don gia", "gia ban",
            "giá đơn vị", "gia don vi", "giá lẻ", "gia le", "giadonvi", "giá sản phẩm"
        ]

        total_exact = [
            "thành tiền", "thành tiền (đ)", "thanh_tien", "tổng tiền", "tổng tiền hàng", "tiền hàng",
            "tiền hàng trước giảm", "tien hang truoc giam", "tổng sau giảm giá",
            "line_total", "total", "amount",
            "thanh tien", "tong tien", "tien hang", "tongtien", "tong cong", "tổng cộng", "tiền",
            "tien", "tiền bán", "tổng", "cộng", "cong", "tt", "tổng thanh toán", "tong thanh toan",
            "tổng đơn", "tổng phiếu", "thực thu", "thuc thu",
            "khách trả", "khach tra", "trị giá", "tri gia", "trị_giá", "tri_gia", "giá trị hàng", "giá trị",
            "t.tiền", "t.tien", "t_tien", "tổng bill", "tong bill", "trigia", "tongtienhang", "tongthanhtoan"
        ]
        total_sub = [
            "thành tiền", "thanh_tien", "tổng tiền", "tổng tiền hàng", "tiền hàng", "tổng cộng", "thanh tien",
            "tong tien", "tien hang", "tiền hàng trước giảm", "tien hang truoc giam", "tổng sau giảm giá",
            "tongtien", "tổng thanh toán", "tong thanh toan", "tổng đơn", "tổng phiếu", "thực thu",
            "thuc thu", "khách trả", "khach tra", "trị giá", "tri gia", "giá trị hàng",
            "t.tiền", "t.tien", "tổng bill", "tong bill", "trigia", "tongtienhang", "tongthanhtoan"
        ]

        status_exact = [
            "trạng thái", "tiến độ", "kết quả", "tình trạng", "status", "trang thai",
            "tien do", "trạng thái xử lý", "trang thai xu ly", "xử lý", "xu ly",
            "tinhtrang", "tinh_trang", "trạng_thái", "trang_thai",
            "ghi chú tt", "ghi chu tt", "tt đơn", "tt don"
        ]
        status_sub = [
            "trạng thái", "tiến độ", "kết quả", "tình trạng", "trang thai",
            "xử lý", "xu ly", "tinhtrang", "tinh_trang", "trạng_thái", "trang_thai",
            "ghi chú tt", "ghi chu tt", "tt đơn", "tt don"
        ]

        time_exact = ["giờ bán", "giờ đặt", "giờ", "thời gian", "order_time", "time", "hour", "gio ban", "thoi gian"]
        time_sub = ["giờ bán", "giờ đặt", "thời gian", "thoi gian"]

        cust_exact = [
            "khách hàng", "tên khách hàng", "tên khách", "họ tên khách", "khách hàng mua",
            "tenkh", "ten_kh", "tên kh", "ten kh", "khách", "bên mua", "đối tác", "người mua",
            "customer_name", "customer", "khach hang", "ben mua", "doi tac", "khách hàng (tên)"
        ]
        cust_sub = ["khách hàng", "tên khách", "họ tên khách", "bên mua", "đối tác", "khach hang"]

        grp_exact = ["nhóm khách", "nhóm khách hàng", "customer_group", "nhom khach"]
        grp_sub = ["nhóm khách", "nhom khach"]

        pay_exact = ["hình thức thanh toán", "phương thức thanh toán", "phương thức", "pttt", "thanh toán", "payment_method", "hinh thuc"]
        pay_sub = ["hình thức thanh toán", "phương thức thanh toán", "thanh toán", "hinh thuc"]

        unit_exact = [
            "đơn vị tính", "đơn vị (tính)", "đơn vị cơ bản", "đvt", "đơn vị", "đv tính", "đ.vị", "đv",
            "dvt", "donvi", "donvitinh", "unit", "don vi"
        ]
        unit_sub = ["đơn vị tính", "đơn vị", "don vi"]

        cost_exact = [
            "giá vốn", "giá vốn lúc bán", "giá vốn hiện tại", "gia_von", "giavonlucban", "giavonhang",
            "giá nhập", "dongianhap", "cost_price", "gia von", "gia nhap"
        ]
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
                i_rev = self._fallback_rev_sql(f'i."{status_col}"')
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
                    s_raw_rev = self._fallback_rev_sql(f'"{s_status_col}"')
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
                if s_date_col:
                    date_sql = f'COALESCE({date_sql}, s.s_date)' if date_col else 's.s_date'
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
                rev_sql = self._fallback_rev_sql(f'"{status_col}"')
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
                rev_sql = self._fallback_rev_sql(f'"{status_col}"')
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
                    order_id,
                    MIN(order_date) AS order_date,
                    MIN(order_time) AS order_time,
                    MIN(customer_name) AS customer_name,
                    MIN(customer_group) AS customer_group,
                    MIN(payment_method) AS payment_method,
                    MIN(status) AS status,
                    BOOL_AND(is_valid_revenue) AS is_valid_revenue
                FROM (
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
                ) raw_s
                GROUP BY order_id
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
                rev_sql = self._fallback_rev_sql(f'"{status_col}"')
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
            # Tổng hợp order-level từ items_table, giữ cả status/customer/time khi có
            t_name = f"{business_id}__{items_table}"
            cols = self._get_table_columns(t_name)

            oid_col = self._find_column(cols, oid_exact, oid_sub)
            date_col = "_date_str" if "_date_str" in cols else self._find_column(cols, date_exact, date_sub)
            time_col = "_hour" if "_hour" in cols else self._find_column(cols, time_exact, time_sub)
            cust_col = self._find_column(cols, cust_exact, cust_sub)
            grp_col = self._find_column(cols, grp_exact, grp_sub)
            pay_col = self._find_column(cols, pay_exact, pay_sub)
            status_col = self._find_column(cols, status_exact, status_sub)
            qty_col = self._find_column(cols, qty_exact, qty_sub)
            price_col = self._find_column(cols, price_exact, price_sub)
            total_col = self._find_column(cols, total_exact, total_sub)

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

            if total_col:
                total_sql = f'COALESCE(TRY_CAST("{total_col}" AS DOUBLE), 0.0)'
            elif price_col and qty_col:
                total_sql = (
                    f'CAST((COALESCE(TRY_CAST("{price_col}" AS DOUBLE), 0.0) '
                    f'* COALESCE(TRY_CAST("{qty_col}" AS DOUBLE), 1.0)) AS DOUBLE)'
                )
            else:
                total_sql = 'CAST(0.0 AS DOUBLE)'

            if "_is_valid_sales" in cols:
                rev_sql = 'COALESCE("_is_valid_sales", TRUE)'
            elif "_is_cancelled" in cols and "_is_returned" in cols:
                rev_sql = '(NOT COALESCE("_is_cancelled", FALSE)) AND (NOT COALESCE("_is_returned", FALSE))'
            elif status_col:
                rev_sql = self._fallback_rev_sql(f'"{status_col}"')
            else:
                rev_sql = 'CAST(TRUE AS BOOLEAN)'

            sales_query = f"""
            SELECT 
                order_id,
                MIN(order_date) AS order_date,
                MIN(order_time) AS order_time,
                MIN(customer_name) AS customer_name,
                MIN(customer_group) AS customer_group,
                MIN(payment_method) AS payment_method,
                MIN(status) AS status,
                SUM(line_total) AS total_amount,
                BOOL_AND(is_valid_revenue) AS is_valid_revenue
            FROM (
                SELECT 
                    {oid_sql} AS order_id,
                    {date_sql} AS order_date,
                    {time_sql} AS order_time,
                    {cust_sql} AS customer_name,
                    {grp_sql} AS customer_group,
                    {pay_sql} AS payment_method,
                    {status_sql} AS status,
                    {total_sql} AS line_total,
                    {rev_sql} AS is_valid_revenue
                FROM "{t_name}"
            ) raw_i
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
