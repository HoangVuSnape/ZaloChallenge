"""Data contracts and canonical vocabulary configuration for the Semantic Cube Layer."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Set


class SemanticRole(str, Enum):
    """Business role assigned to a tabular entity."""
    SALES_HEADER = "sales_header"        # Orders/Invoices (order_id, date, customer, total)
    SALES_DETAIL = "sales_detail"        # Item lines (order_id, product, qty, price)
    SALES_FLAT = "sales_flat"            # Combined order + items in single row
    INVENTORY = "inventory"              # Warehouse, stock levels, receipts
    PURCHASES = "purchases"              # Goods imported from suppliers
    DIM_PRODUCTS = "dim_products"        # Product catalog, basic units, cost prices
    DIM_CUSTOMERS = "dim_customers"      # Customers, reward points, contact info
    DIM_CONVERSION = "dim_conversion"    # Unit conversion rates (e.g. 1 hộp = 10 viên)
    AGGREGATE_REPORT = "aggregate_report"# High-level summary views (annual/monthly/overall rollup)
    UNKNOWN = "unknown"


# Mapping from canonical field name to common Vietnamese aliases and abbreviations (ordered by priority)
CANONICAL_SYNONYMS: Dict[str, List[str]] = {
    "order_id": [
        "ma_don_hang", "ma_hoa_don", "ma_don", "ma_hoadon", "ma_bill", "ma_phieu",
        "so_ct", "so_hoa_don", "order_id", "id_don_hang", "mahoadon"
    ],
    "order_date": [
        "ngay_giao_dich", "ngay_dat", "ngay_ban", "ngay_tao", "ngay_lap",
        "ngay_hd", "ngay_ct", "ngay", "thoi_gian", "date"
    ],
    "order_time": [
        "gio_dat", "gio_ban", "gio_tao", "gio", "thoi_gian", "time"
    ],
    "product_id": [
        "ma_hang_hoa", "ma_san_pham", "ma_hang", "ma_hh", "ma_sp",
        "mahanghoa", "masanpham", "sku", "barcode", "ma_vach"
    ],
    "product_name": [
        "ten_hang_hoa", "ten_san_pham", "ten_hang", "ten_goi", "noi_dung",
        "mat_hang", "hang_hoa", "san_pham", "tensanpham", "tenhanghoa", "tengoi", "ten_sp"
    ],
    "category": [
        "nhom_hang", "danh_muc", "loai_hang", "loai_hang_hoa", "nganh_hang", "category", "nhom_sp"
    ],
    "quantity": [
        "so_luong", "soluong", "sl", "so_luong_ban", "sl_ban", "slquydoi", "so_luong_le", "quantity"
    ],
    "unit_price": [
        "don_gia", "gia_ban", "gia_don_vi", "giadonvi", "giabanle", "don_gia_ban", "price", "dongia"
    ],
    "cost_price": [
        "gia_von", "gia_von_hang", "giavonhang", "gia_von_luc_ban", "giavonlucban", "gia_nhap", "don_gia_von", "cost", "giavon"
    ],
    "discount": [
        "chiet_khau", "giam_gia", "tien_giam", "chietkhau", "ck", "discount", "giam_gia_dong"
    ],
    "total_amount": [
        "tong_tien", "tongtien", "thanh_tien", "thanhtien", "tri_gia", "trigia",
        "tong_thanh_toan", "tien_thanh_toan", "tien_hang", "tienhang", "doanh_thu"
    ],
    "status": [
        "trang_thai", "trang_thai_don", "trang_thai_xu_ly", "trang_thai_kh", "tinh_trang", "status", "trangthai"
    ],
    "unit": [
        "don_vi_tinh", "don_vi_co_so", "don_vi", "dvt", "donvitinh", "don_vi_sp", "unit"
    ],
    "customer_id": [
        "ma_khach_hang", "ma_khach", "makhachhang", "ma_kh", "id_khach_hang"
    ],
    "customer_name": [
        "ten_khach_hang", "ten_khach", "tenkhachhang", "khach_hang", "doi_tac", "customer"
    ],
    "customer_group": [
        "nhom_khach", "nhom_khach_hang", "loai_khach"
    ],
    "payment_method": [
        "phuong_thuc_thanh_toan", "hinh_thuc_tt", "pttt", "phuong_thuc_tt",
        "hinh_thuc_thanh_toan", "loai_thanh_toan"
    ],
    "employee_id": [
        "ma_nhan_vien", "manhanvien", "ma_nv", "id_nhan_vien"
    ],
    "employee_name": [
        "ten_nhan_vien", "nhan_vien", "nguoi_ban"
    ],
    "branch_id": [
        "ma_chi_nhanh", "machinhanh", "chi_nhanh", "id_chi_nhanh"
    ],
}


# Rulebook §8: every order has exactly one of four states. Raw status text is folded (NFC, lower
# case, accents stripped, đ → d) and matched against these RE2 patterns in order; the first match
# wins, anything else (xong, ok, đã lấy, đã giao, thành công, completed, NULL) is completed.
# "không giao được" counts as cancelled: on train, biz_116/biz_118 cancel rates match only that way.
ORDER_STATUS_CANCELLED = "huy"
ORDER_STATUS_RETURNED = "tra_hang"
ORDER_STATUS_IN_DELIVERY = "dang_giao"
ORDER_STATUS_COMPLETED = "hoan_thanh"

ORDER_STATUS_PATTERNS: List[tuple[str, str]] = [
    (ORDER_STATUS_CANCELLED, r"\bhuy\b|cancel|khong giao duoc"),
    (ORDER_STATUS_RETURNED, r"\btra\b|hoan hang|return"),
    (ORDER_STATUS_IN_DELIVERY, r"\bdang\b|\bcho\b|shipping|pending|processing"),
]

# Rulebook §1: revenue excludes cancelled and returned orders (whole order, even a partial return).
# Orders in delivery still count.
ORDER_STATUS_EXCLUDED_FROM_REVENUE: Set[str] = {ORDER_STATUS_CANCELLED, ORDER_STATUS_RETURNED}


@dataclass
class ColumnMapping:
    """Resolved mapping from canonical semantic fields to actual table column names."""
    order_id: Optional[str] = None
    order_date: Optional[str] = None
    order_time: Optional[str] = None
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    category: Optional[str] = None
    quantity: Optional[str] = None
    unit_price: Optional[str] = None
    cost_price: Optional[str] = None
    discount: Optional[str] = None
    total_amount: Optional[str] = None
    status: Optional[str] = None
    unit: Optional[str] = None
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    payment_method: Optional[str] = None
    employee_name: Optional[str] = None


@dataclass
class TableClassification:
    """Classification record for a cleaned table."""
    table_name: str
    role: SemanticRole
    column_mapping: ColumnMapping
    row_count: int = 0
    confidence_score: float = 1.0


@dataclass
class CubeMetadata:
    """Profile of analytical capabilities available for a specific SME."""
    business_id: str
    has_sales_cube: bool = False
    has_item_level: bool = False
    has_invoice_level: bool = False
    has_profit_metric: bool = False
    has_inventory_cube: bool = False
    has_debt_cube: bool = False
    has_unit_conversion: bool = False
    min_date: Optional[str] = None
    max_date: Optional[str] = None
    total_revenue_sample: float = 0.0
    total_orders_sample: int = 0
    available_tables: List[str] = field(default_factory=list)
    available_views: List[str] = field(default_factory=list)
