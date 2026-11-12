"""``cube_sales``, ``cube_products``, ``cube_customers`` as views on gold (ADR 0003, migration step 1, ticket 08).

The cube keeps the columns ``metrics.yaml`` declares for ``cube_sales`` so existing metrics read it
unchanged, but every value now comes from ``gold_order`` / ``gold_order_line``: the binding, the
rulebook §8 handling (status, duplicates, totals) and the typing all happen in gold. The cube adds
only calendar helpers and the §1 revenue split (``is_valid_revenue``, ``doanh_thu_chuan``), read from
the ``counts_as_revenue`` predicate of ``metrics.yaml`` so the rule is written in one place.

Grain is one row per gold order line. An order with no line (header-only sources, or lines lost to
binding) still appears once, carrying the order's goods amount, so order counts and cancel rates see it.
"""

from __future__ import annotations

import duckdb

from datamate.semantic.gold import GoldAvailability
from datamate.semantic.metadata import MetricCatalog
from datamate.semantic.vn_sql import fold_sql

REVENUE_PREDICATE = "counts_as_revenue"

CUBE_SALES_COLUMNS = (
    "ma_don_hang", "ngay_dat", "thang", "nam", "ca_ban_hang", "ma_san_pham", "ten_san_pham", "don_vi",
    "so_luong", "so_luong_co_ban", "don_gia", "thanh_tien", "gia_von", "lai_gop", "ten_khach_hang",
    "ma_khach_hang", "khach_hang", "phuong_thuc_thanh_toan", "trang_thai", "trang_thai_chuan", "trang_thai_don",
    "is_valid_revenue", "doanh_thu_chuan", "ten_khach_hang_chuan",
)


def spelling_key_sql(expr: str) -> str:
    """Rulebook §3 "Xác định khách": two names that differ only in how they are written (case, accents,
    spacing, punctuation) are one customer; a different letter or digit is another. NULL for an empty name.

    Folding is what the train answers use: "Tạ Ngọc Hoàng" and "Ta Ngoc Hoang" are one customer.
    """
    return f"NULLIF({fold_sql(expr)}, '')"


def customer_sql(has_customer_key: bool) -> str:
    """Customer identity of an order (rulebook §3 "Xác định khách").

    A shop that keeps customer codes: each code is one customer, an order without a code is a walk-in
    (NULL, not a customer). A shop without codes: the spelling key of the name on the order. Walk-in
    names (``Khách lẻ``...) are dropped by the dimension's ``exclude`` predicate in ``metrics.yaml``.
    """
    by_name = spelling_key_sql("o.customer_name")
    if not has_customer_key:
        return by_name
    return (f"CASE WHEN (SELECT COUNT(customer_key) FROM gold_order) > 0 "
            f"THEN CAST(o.customer_key AS VARCHAR) ELSE {by_name} END")


def cube_sales_sql(has_lines: bool, counts_as_revenue: str, has_customer_key: bool = True) -> str:
    """SELECT producing ``CUBE_SALES_COLUMNS`` from ``gold_order`` (and ``gold_order_line`` if built).

    ``counts_as_revenue`` is a SQL predicate over the cube's own columns (``trang_thai_don``...).
    ``has_customer_key``: ``gold_order`` has the ``customer_key`` column (gold always does; hand-made
    test tables may not).
    """
    if has_lines:
        source = "gold_order o LEFT JOIN gold_order_line l ON l.order_id = o.order_id"
        line = {
            "ma_san_pham": "l.product_key", "ten_san_pham": "l.product_name", "don_vi": "l.unit",
            "so_luong": "l.quantity", "so_luong_co_ban": "COALESCE(l.base_quantity, l.quantity)",
            "don_gia": "CAST(l.unit_price AS DOUBLE)",
            "thanh_tien": ("CAST(CASE WHEN l.order_id IS NULL THEN o.order_goods_amount "
                           "ELSE l.line_amount END AS DOUBLE)"),
            "gia_von": "CAST(l.cost_per_sale_unit AS DOUBLE)",
        }
    else:
        source = "gold_order o"
        line = {
            "ma_san_pham": "NULL", "ten_san_pham": "NULL", "don_vi": "NULL",
            "so_luong": "1.0", "so_luong_co_ban": "1.0",
            "don_gia": "CAST(o.order_goods_amount AS DOUBLE)",
            "thanh_tien": "CAST(o.order_goods_amount AS DOUBLE)",
            "gia_von": "NULL",
        }
    time = "CAST(o.order_datetime AS TIME)"
    base = f"""
        SELECT
            o.order_id AS ma_don_hang,
            STRFTIME(o.order_date, '%Y-%m-%d') AS ngay_dat,
            STRFTIME(o.order_date, '%Y-%m') AS thang,
            CAST(YEAR(o.order_date) AS INTEGER) AS nam,
            CASE
                WHEN {time} BETWEEN TIME '06:00:00' AND TIME '13:59:59' THEN 'sang'
                WHEN {time} BETWEEN TIME '14:00:00' AND TIME '21:59:59' THEN 'chieu'
                ELSE 'khac'
            END AS ca_ban_hang,
            {line["ma_san_pham"]} AS ma_san_pham,
            {line["ten_san_pham"]} AS ten_san_pham,
            {line["don_vi"]} AS don_vi,
            {line["so_luong"]} AS so_luong,
            {line["so_luong_co_ban"]} AS so_luong_co_ban,
            {line["don_gia"]} AS don_gia,
            {line["thanh_tien"]} AS thanh_tien,
            {line["gia_von"]} AS gia_von,
            {line["thanh_tien"]} - {line["so_luong"]} * {line["gia_von"]} AS lai_gop,
            o.customer_name AS ten_khach_hang,
            {"CAST(o.customer_key AS VARCHAR)" if has_customer_key else "NULL"} AS ma_khach_hang,
            {customer_sql(has_customer_key)} AS khach_hang,
            o.payment_method AS phuong_thuc_thanh_toan,
            o.status_raw AS trang_thai,
            o.status AS trang_thai_chuan,
            o.status AS trang_thai_don
        FROM {source}"""
    # One display name per customer: the spelling on most of its orders, ties to the smallest (deterministic).
    return f"""
        WITH b AS ({base}),
        names AS (
            SELECT khach_hang, FIRST(ten_khach_hang ORDER BY n DESC, ten_khach_hang) AS ten_khach_hang_chuan
            FROM (SELECT khach_hang, ten_khach_hang, COUNT(DISTINCT ma_don_hang) AS n FROM b
                  WHERE khach_hang IS NOT NULL AND ten_khach_hang IS NOT NULL GROUP BY ALL)
            GROUP BY khach_hang)
        SELECT b.*,
            COALESCE({counts_as_revenue}, FALSE) AS is_valid_revenue,
            CASE WHEN COALESCE({counts_as_revenue}, FALSE) THEN thanh_tien ELSE 0.0 END AS doanh_thu_chuan,
            names.ten_khach_hang_chuan
        FROM b LEFT JOIN names ON names.khach_hang = b.khach_hang"""


def build_cube_sales(con: duckdb.DuckDBPyConnection, avail: GoldAvailability, metrics: MetricCatalog) -> bool:
    """Create the ``cube_sales`` view when ``gold_order`` exists; returns whether it was created."""
    if "gold_order" not in avail.tables:
        return False
    order_columns = {r[0] for r in con.execute("DESCRIBE gold_order").fetchall()}
    sql = cube_sales_sql("gold_order_line" in avail.tables, metrics.predicates[REVENUE_PREDICATE].sql,
                         "customer_key" in order_columns)
    _ = con.execute(f"CREATE OR REPLACE VIEW cube_sales AS {sql}")
    return True


# Master cubes: metrics.yaml column -> gold column. One row per product / customer key.
CUBE_PRODUCTS_COLUMNS = {
    "ma_san_pham": "product_key", "ten_san_pham": "product_name", "nhom_hang": "product_group",
    "don_vi_co_ban": "base_unit", "gia_von": "cost_per_base_unit", "gia_ban": "current_price",
}
CUBE_CUSTOMERS_COLUMNS = {"ma_khach_hang": "customer_key", "ten_khach_hang": "customer_name"}
MASTER_CUBES = {
    "cube_products": ("gold_product", CUBE_PRODUCTS_COLUMNS),
    "cube_customers": ("gold_customer", CUBE_CUSTOMERS_COLUMNS),
}


def build_master_cubes(con: duckdb.DuckDBPyConnection, avail: GoldAvailability) -> set[str]:
    """Create ``cube_products`` / ``cube_customers`` views on the gold master tables that exist.

    A gold column the binding could not fill is already a typed NULL, so the cube shows no value
    rather than a wrong one; metrics check ``requires`` against the binding before reading it.
    """
    built: set[str] = set()
    for cube, (table, columns) in MASTER_CUBES.items():
        if table not in avail.tables:
            continue
        select = ", ".join(f"{gold} AS {name}" for name, gold in columns.items())
        _ = con.execute(f"CREATE OR REPLACE VIEW {cube} AS SELECT {select} FROM {table}")
        built.add(cube)
    return built
