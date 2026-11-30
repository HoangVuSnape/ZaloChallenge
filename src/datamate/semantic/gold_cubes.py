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

import re

import duckdb

from datamate.semantic.gold import GoldAvailability
from datamate.semantic.metadata import MetricCatalog
from datamate.semantic.vn_sql import fold_sql

REVENUE_PREDICATE = "counts_as_revenue"
WALK_IN_PREDICATE = "is_walk_in"

CUBE_SALES_COLUMNS = (
    "ma_don_hang", "ngay_dat", "thang", "nam", "ca_ban_hang", "ma_san_pham", "ten_san_pham", "don_vi",
    "so_luong", "so_luong_co_ban", "don_gia", "thanh_tien", "gia_von", "lai_gop", "ten_khach_hang",
    "ma_khach_hang", "khach_hang", "phuong_thuc_thanh_toan", "trang_thai", "trang_thai_chuan", "trang_thai_don",
    "is_valid_revenue", "doanh_thu_chuan", "ten_khach_hang_chuan", "nhom_khach", "kenh_ban", "nhan_vien",
    "size_mon", "san_pham", "ten_san_pham_chuan",
)
# Order header columns read as dimensions (answer-path ticket 14); NULL when gold_order lacks them.
ORDER_DIMENSIONS = {"kenh_ban": "sales_channel", "nhan_vien": "employee"}


def spelling_key_sql(expr: str) -> str:
    """Rulebook §3 "Xác định khách": two names that differ only in how they are written (case, accents,
    spacing, punctuation) are one customer; a different letter or digit is another. NULL for an empty name.

    Folding is what the train answers use: "Tạ Ngọc Hoàng" and "Ta Ngoc Hoang" are one customer.
    """
    return f"NULLIF({fold_sql(expr)}, '')"


def product_sql(name: str = "l.product_name") -> str:
    """Product identity of a sales line: one member per product code when the shop keeps real codes (a
    code that differs from the name somewhere, or a code on a line without a name), else per spelling key
    of the name, so names that differ only in how they are written are one item ("COSTAR OMEGA 3" and
    "Costar Omega 3" with one code). ``name``: the line's product name expression."""
    by_name = f"'n:' || {spelling_key_sql(name)}"
    return (f"CASE WHEN (SELECT COUNT(*) FROM gold_order_line WHERE product_key IS NOT NULL "
            f"AND (product_name IS NULL OR CAST(product_key AS VARCHAR) <> product_name)) > 0 "
            f"THEN COALESCE(CAST(l.product_key AS VARCHAR), {by_name}) ELSE {by_name} END")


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


def cube_sales_sql(has_lines: bool, counts_as_revenue: str, has_customer_key: bool = True,
                   order_columns: frozenset[str] | None = None, is_walk_in: str | None = None,
                   has_customer_table: bool = False, has_product_names: bool = False) -> str:
    """SELECT producing ``CUBE_SALES_COLUMNS`` from ``gold_order`` (and ``gold_order_line`` if built).

    ``counts_as_revenue`` is a SQL predicate over the cube's own columns (``trang_thai_don``...).
    ``has_customer_key``: ``gold_order`` has the ``customer_key`` column (gold always does; hand-made
    test tables may not). ``order_columns``: the columns ``gold_order`` has (``None``: every gold column).
    ``is_walk_in``: the walk-in predicate over the cube's columns; a walk-in order belongs to no customer
    group (rulebook §1 "Doanh thu theo nhóm khách"). ``has_customer_table``: ``gold_customer`` is built, so
    an order without its own group (or name) takes its customer's from there. ``has_product_names``:
    ``gold_product`` has names, so a sales line with a product code and no name takes the catalogue's name.
    """
    def order_col(name: str) -> str:
        return f"o.{name}" if order_columns is None or name in order_columns else "NULL"

    group = order_col("customer_group")
    customer_name = "o.customer_name"
    if has_customer_table and has_customer_key:
        group = (f"COALESCE({group}, (SELECT MIN(c.customer_group) FROM gold_customer c "
                 f"WHERE c.customer_key = o.customer_key))")
        # an order with a customer code and no name (sales export without names) takes the list's name
        customer_name = ("COALESCE(o.customer_name, (SELECT MIN(c.customer_name) FROM gold_customer c "
                         "WHERE c.customer_key = o.customer_key))")
    if has_lines:
        source = "gold_order o LEFT JOIN gold_order_line l ON l.order_id = o.order_id"
        name = "l.product_name"
        if has_product_names:
            source += (" LEFT JOIN (SELECT CAST(product_key AS VARCHAR) AS product_key, MIN(product_name) AS "
                       "product_name FROM gold_product WHERE product_key IS NOT NULL GROUP BY 1) gp "
                       "ON gp.product_key = CAST(l.product_key AS VARCHAR)")
            name = "COALESCE(l.product_name, gp.product_name)"
        line = {
            "ma_san_pham": "l.product_key", "ten_san_pham": name, "don_vi": "l.unit",
            "so_luong": "l.quantity", "so_luong_co_ban": "COALESCE(l.base_quantity, l.quantity)",
            "don_gia": "CAST(l.unit_price AS DOUBLE)",
            "thanh_tien": ("CAST(CASE WHEN l.order_id IS NULL THEN o.order_goods_amount "
                           "ELSE l.line_amount END AS DOUBLE)"),
            "gia_von": "CAST(l.cost_per_sale_unit AS DOUBLE)",
            # rulebook §6 cà phê: a drink whose name ends in (M) / (L), any case
            "san_pham": product_sql(name),
            "size_mon": (f"CASE WHEN REGEXP_MATCHES(UPPER(TRIM({name})), '\\(M\\)$') THEN 'size_m' "
                         f"WHEN REGEXP_MATCHES(UPPER(TRIM({name})), '\\(L\\)$') THEN 'size_l' END"),
        }
    else:
        source = "gold_order o"
        line = {
            "ma_san_pham": "NULL", "ten_san_pham": "NULL", "don_vi": "NULL",
            "so_luong": "1.0", "so_luong_co_ban": "1.0",
            "don_gia": "CAST(o.order_goods_amount AS DOUBLE)",
            "thanh_tien": "CAST(o.order_goods_amount AS DOUBLE)",
            "gia_von": "NULL",
            "san_pham": "NULL",
            "size_mon": "NULL",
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
            {customer_name} AS ten_khach_hang,
            {"CAST(o.customer_key AS VARCHAR)" if has_customer_key else "NULL"} AS ma_khach_hang,
            {customer_sql(has_customer_key)} AS khach_hang,
            o.payment_method AS phuong_thuc_thanh_toan,
            o.status_raw AS trang_thai,
            o.status AS trang_thai_chuan,
            o.status AS trang_thai_don,
            {group} AS nhom_khach_ghi,
            {order_col("sales_channel")} AS kenh_ban,
            {order_col("employee")} AS nhan_vien,
            {line["size_mon"]} AS size_mon,
            {line["san_pham"]} AS san_pham
        FROM {source}"""
    walk_in = f" OR COALESCE({is_walk_in}, FALSE)" if is_walk_in else ""
    # One display name per customer: the spelling on most of its orders, ties to the smallest (deterministic).
    return f"""
        WITH b AS ({base}),
        names AS (
            SELECT khach_hang, FIRST(ten_khach_hang ORDER BY n DESC, ten_khach_hang) AS ten_khach_hang_chuan
            FROM (SELECT khach_hang, ten_khach_hang, COUNT(DISTINCT ma_don_hang) AS n FROM b
                  WHERE khach_hang IS NOT NULL AND ten_khach_hang IS NOT NULL GROUP BY ALL)
            GROUP BY khach_hang),
        product_names AS (
            SELECT san_pham, FIRST(ten_san_pham ORDER BY n DESC, ten_san_pham) AS ten_san_pham_chuan
            FROM (SELECT san_pham, ten_san_pham, COUNT(*) AS n FROM b
                  WHERE san_pham IS NOT NULL AND ten_san_pham IS NOT NULL GROUP BY ALL)
            GROUP BY san_pham)
        SELECT b.* EXCLUDE (nhom_khach_ghi, kenh_ban, nhan_vien, size_mon, san_pham),
            COALESCE({counts_as_revenue}, FALSE) AS is_valid_revenue,
            CASE WHEN COALESCE({counts_as_revenue}, FALSE) THEN thanh_tien ELSE 0.0 END AS doanh_thu_chuan,
            names.ten_khach_hang_chuan,
            CASE WHEN b.khach_hang IS NULL{walk_in} THEN NULL ELSE b.nhom_khach_ghi END AS nhom_khach,
            b.kenh_ban, b.nhan_vien, b.size_mon, b.san_pham, product_names.ten_san_pham_chuan
        FROM b LEFT JOIN names ON names.khach_hang = b.khach_hang
        LEFT JOIN product_names ON product_names.san_pham = b.san_pham"""


def _has_column(con: duckdb.DuckDBPyConnection, avail: GoldAvailability, table: str, column: str) -> bool:
    if table not in avail.tables:
        return False
    return column in {r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()}


def build_cube_sales(con: duckdb.DuckDBPyConnection, avail: GoldAvailability, metrics: MetricCatalog) -> bool:
    """Create the ``cube_sales`` view when ``gold_order`` exists; returns whether it was created."""
    if "gold_order" not in avail.tables:
        return False
    order_columns = {r[0] for r in con.execute("DESCRIBE gold_order").fetchall()}
    walk_in = metrics.predicates.get(WALK_IN_PREDICATE)
    sql = cube_sales_sql("gold_order_line" in avail.tables, metrics.predicates[REVENUE_PREDICATE].sql,
                         "customer_key" in order_columns, frozenset(order_columns),
                         walk_in.sql if walk_in else None, _has_column(con, avail, "gold_customer", "customer_group"),
                         _has_column(con, avail, "gold_product", "product_name"))
    _ = con.execute(f"CREATE OR REPLACE VIEW cube_sales AS {sql}")
    return True


# Master cubes: metrics.yaml column -> gold column. One row per product / customer key.
CUBE_PRODUCTS_COLUMNS = {
    "ma_san_pham": "product_key", "ten_san_pham": "product_name", "nhom_hang": "product_group",
    "don_vi_co_ban": "base_unit", "gia_von": "cost_per_base_unit", "gia_ban": "current_price",
    "hoat_chat": "active_ingredient",
    # rulebook §6 nhà thuốc: flagged in the catalogue = kê đơn, every other product = không kê đơn
    "ke_don": "CASE WHEN COALESCE(prescription_flag, FALSE) THEN 'ke_don' ELSE 'khong_ke_don' END",
}
CUBE_CUSTOMERS_COLUMNS = {"ma_khach_hang": "customer_key", "ten_khach_hang": "customer_name"}
MASTER_CUBES = {
    "cube_products": ("gold_product", CUBE_PRODUCTS_COLUMNS),
    "cube_customers": ("gold_customer", CUBE_CUSTOMERS_COLUMNS),
}


def _uses_only(expr: str, present: set[str]) -> bool:
    """Every lower-case identifier of ``expr`` (outside string literals) is a column the table has."""
    return set(re.findall(r"[a-z_][a-z0-9_]*", re.sub(r"'[^']*'", "''", expr))) <= present


def build_master_cubes(con: duckdb.DuckDBPyConnection, avail: GoldAvailability) -> set[str]:
    """Create ``cube_products`` / ``cube_customers`` views on the gold master tables that exist.

    A gold column the binding could not fill is already a typed NULL, so the cube shows no value
    rather than a wrong one; metrics check ``requires`` against the binding before reading it.
    """
    built: set[str] = set()
    for cube, (table, columns) in MASTER_CUBES.items():
        if table not in avail.tables:
            continue
        present = {r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()}
        select = ", ".join(f"{gold if _uses_only(gold, present) else 'NULL'} AS {name}" for name, gold in columns.items())
        _ = con.execute(f"CREATE OR REPLACE VIEW {cube} AS SELECT {select} FROM {table}")
        built.add(cube)
    return built


# ---- fact cubes beyond sales (answer-path ticket 15) -----------------------------------------------
def cube_purchases_sql(has_products: bool) -> str:
    """One row per goods-receipt line; the product name comes from the product list when there is one.

    ``phieu_huy``: the receipt's status says cancelled (rulebook §5 "bỏ phiếu huỷ"); a receipt without a
    status is not cancelled.
    """
    name = ("COALESCE((SELECT MIN(g.product_name) FROM gold_product g WHERE g.product_key = p.product_key), "
            "p.product_key)") if has_products else "p.product_key"
    return f"""
        SELECT
            p.purchase_id AS ma_phieu_nhap,
            STRFTIME(p.purchase_date, '%Y-%m-%d') AS ngay_nhap,
            p.product_key AS ma_san_pham,
            {name} AS ten_san_pham,
            p.supplier AS nha_cung_cap,
            CAST(p.purchase_quantity AS DOUBLE) AS so_luong_nhap,
            CAST(COALESCE(p.purchase_base_quantity, p.purchase_quantity) AS DOUBLE) AS so_luong_nhap_co_ban,
            CAST(p.purchase_unit_price AS DOUBLE) AS don_gia_nhap,
            CAST(COALESCE(p.purchase_line_amount, p.purchase_quantity * p.purchase_unit_price) AS DOUBLE)
                AS thanh_tien_nhap,
            p.purchase_status AS trang_thai_phieu,
            COALESCE(REGEXP_MATCHES({fold_sql("p.purchase_status")}, '(^| )huy( |$)'), FALSE) AS phieu_huy
        FROM gold_purchase_line p"""


CUBE_DELIVERIES_SQL = """
        SELECT d.order_id AS ma_don_hang, d.delivery_batch AS dot_giao,
               STRFTIME(d.delivery_date, '%Y-%m-%d') AS ngay_giao
        FROM gold_delivery d"""


def build_fact_cubes(con: duckdb.DuckDBPyConnection, avail: GoldAvailability) -> set[str]:
    """Create ``cube_purchases`` / ``cube_deliveries`` on the gold tables that exist."""
    built: set[str] = set()
    if "gold_purchase_line" in avail.tables:
        sql = cube_purchases_sql("gold_product" in avail.tables)
        _ = con.execute(f"CREATE OR REPLACE VIEW cube_purchases AS {sql}")
        built.add("cube_purchases")
    if "gold_delivery" in avail.tables:
        _ = con.execute(f"CREATE OR REPLACE VIEW cube_deliveries AS {CUBE_DELIVERIES_SQL}")
        built.add("cube_deliveries")
    return built


# ---- công nợ (answer-path 15) ----------------------------------------------------------------
# Customer and order columns every debt cube carries, read from cube_sales so a customer is the same
# member there (rulebook §3) and the sales dimensions filter / group debt rows without a join.
_DEBT_ORDER_COLUMNS = ("khach_hang", "ten_khach_hang", "ma_khach_hang", "ten_khach_hang_chuan",
                       "phuong_thuc_thanh_toan", "kenh_ban", "trang_thai_don")
DEBT_STATE_MACRO = "cube_debt_state_at"


def _debt_orders_sql() -> str:
    """One row per order: what the customer owes for the whole order (``phai_tra``), what was paid on the
    day of purchase (rulebook §4: "tiền trả cùng ngày mua là trả lúc mua") and the rest (``no_them``)."""
    cols = ", ".join(f"ANY_VALUE(s.{c}) AS {c}" for c in _DEBT_ORDER_COLUMNS)
    return f"""
        WITH orders AS (SELECT ma_don_hang, {cols} FROM cube_sales s GROUP BY ma_don_hang),
        same_day AS (
            SELECT p.order_id, SUM(p.payment_amount) AS paid
            FROM gold_payment p JOIN gold_order o ON o.order_id = p.order_id
            WHERE CAST(p.payment_time AS DATE) <= o.order_date GROUP BY p.order_id)
        SELECT o.order_id AS ma_don_hang, STRFTIME(o.order_date, '%Y-%m-%d') AS ngay_dat,
               {", ".join(f"s.{c}" for c in _DEBT_ORDER_COLUMNS)},
               CAST(o.order_total_payable AS DOUBLE) AS phai_tra,
               CAST(COALESCE(d.paid, 0) AS DOUBLE) AS tra_trong_ngay,
               GREATEST(CAST(o.order_total_payable AS DOUBLE) - COALESCE(d.paid, 0), 0) AS no_them
        FROM gold_order o JOIN orders s ON s.ma_don_hang = o.order_id
        LEFT JOIN same_day d ON d.order_id = o.order_id
        WHERE o.order_date IS NOT NULL AND o.order_total_payable IS NOT NULL"""


def _debt_payments_sql() -> str:
    """One row per payment made after the day of purchase (trả nợ / thu nợ, rulebook §4)."""
    return f"""
        SELECT p.order_id AS ma_don_hang, STRFTIME(CAST(p.payment_time AS DATE), '%Y-%m-%d') AS ngay_tra,
               d.ngay_dat, {", ".join(f"d.{c}" for c in _DEBT_ORDER_COLUMNS)},
               CAST(p.payment_amount AS DOUBLE) AS so_tien
        FROM gold_payment p JOIN cube_debt d ON d.ma_don_hang = p.order_id
        WHERE CAST(p.payment_time AS DATE) > CAST(d.ngay_dat AS DATE) AND p.payment_amount IS NOT NULL"""


def _debt_state_macro_sql() -> str:
    """``cube_debt_state_at(day_end)``: each order placed by the end of ``day_end`` with what is still unpaid then
    (``con_no``, never below 0) and its age in days from the order date (``tuoi_no``, rulebook §4)."""
    return f"""
        CREATE OR REPLACE MACRO {DEBT_STATE_MACRO}(day_end) AS TABLE
        SELECT d.*, GREATEST(d.phai_tra - COALESCE(p.paid, 0), 0) AS con_no,
               DATE_DIFF('day', CAST(d.ngay_dat AS DATE), CAST(day_end AS DATE)) AS tuoi_no
        FROM cube_debt d
        LEFT JOIN (SELECT order_id, SUM(payment_amount) AS paid FROM gold_payment
                   WHERE CAST(payment_time AS DATE) <= CAST(day_end AS DATE) GROUP BY order_id) p
               ON p.order_id = d.ma_don_hang
        WHERE CAST(d.ngay_dat AS DATE) <= CAST(day_end AS DATE)"""


def build_debt_cubes(con: duckdb.DuckDBPyConnection, avail: GoldAvailability) -> set[str]:
    """``cube_debt`` (orders), ``cube_debt_payments`` (later payments) and the state cube
    ``cube_debt_state`` (view at the last data day; queries call ``cube_debt_state_at(at)``).

    Needs the payment book, the amount owed per order and ``cube_sales``; which orders count as debt
    (not cancelled, not COD or marketplace) is decided by the predicates in ``metrics.yaml``.
    """
    if "gold_payment" not in avail.tables or not _has_column(con, avail, "gold_order", "order_total_payable"):
        return set()
    if "gold_order.order_total_payable" not in avail.columns:
        return set()
    if not (con.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'cube_sales'").fetchone() or (0,))[0]:
        return set()
    _ = con.execute(f"CREATE OR REPLACE TABLE cube_debt AS {_debt_orders_sql()}")
    _ = con.execute(f"CREATE OR REPLACE TABLE cube_debt_payments AS {_debt_payments_sql()}")
    _ = con.execute(_debt_state_macro_sql())
    last = "(SELECT MAX(d) FROM (SELECT CAST(MAX(payment_time) AS DATE) AS d FROM gold_payment "
    last += "UNION ALL SELECT MAX(order_date) FROM gold_order))"
    _ = con.execute(f"CREATE OR REPLACE VIEW cube_debt_state AS SELECT * FROM {DEBT_STATE_MACRO}({last})")
    return {"cube_debt", "cube_debt_payments", "cube_debt_state"}


# ---- tồn kho (answer-path 15) -----------------------------------------------------------------
STOCK_STATE_MACRO = "cube_stock_at"


def _stock_rows_sql(has_sales: bool, has_products: bool, has_cost: bool) -> str:
    """One row per product of the stock snapshot, as the sales cube names it (``san_pham``) so ``mat_hang``
    filters it: by product code, else by the spelling of the name, else a name-only member."""
    name = ("COALESCE((SELECT MIN(g.product_name) FROM gold_product g WHERE g.product_key = b.product_key), "
            "b.stock_product_name, b.product_key)") if has_products else "COALESCE(b.stock_product_name, b.product_key)"
    # outer columns qualified (r.): unqualified, they would bind to cube_sales inside the subqueries
    member = f"'n:' || {spelling_key_sql('r.ten_san_pham')}"
    if has_sales:
        member = (f"COALESCE((SELECT MIN(s.san_pham) FROM cube_sales s WHERE CAST(s.ma_san_pham AS VARCHAR) = "
                  f"r.ma_san_pham), (SELECT MIN(s.san_pham) FROM cube_sales s WHERE "
                  f"{spelling_key_sql('s.ten_san_pham')} = {spelling_key_sql('r.ten_san_pham')}), {member})")
    cost = ("(SELECT MIN(g.cost_per_base_unit) FROM gold_product g WHERE g.product_key = b.product_key)"
            if has_products and has_cost else "NULL")
    display = ("COALESCE((SELECT MIN(s.ten_san_pham_chuan) FROM cube_sales s WHERE s.san_pham = n.san_pham), "
               "n.ten_san_pham)") if has_sales else "n.ten_san_pham"
    return f"""
        WITH r AS (
            SELECT b.product_key AS ma_san_pham, {name} AS ten_san_pham,
                   STRFTIME(b.stock_date, '%Y-%m-%d') AS ngay_ton, b.stock_on_hand AS ton_kho,
                   CAST({cost} AS DOUBLE) AS gia_von_co_ban
            FROM gold_stock_balance b),
        n AS (SELECT *, {member} AS san_pham FROM r)
        SELECT n.ma_san_pham, n.ten_san_pham, n.san_pham, {display} AS ten_san_pham_chuan, n.ngay_ton,
               n.ton_kho, n.gia_von_co_ban,
               CASE WHEN n.ton_kho > 0 THEN n.ton_kho * n.gia_von_co_ban END AS gia_tri_ton
        FROM n"""


def build_stock_cubes(con: duckdb.DuckDBPyConnection, avail: GoldAvailability) -> set[str]:
    """``cube_stock``: the stock snapshot by product. It is a state at one day, the snapshot's: queries
    call ``cube_stock_at(day)``, which has rows only for that day, so another day abstains (the
    movements that would move the snapshot to another day are not modelled)."""
    if "gold_stock_balance" not in avail.tables:
        return set()
    has_sales = bool((con.execute("SELECT COUNT(*) FROM information_schema.tables "
                                  "WHERE table_name = 'cube_sales'").fetchone() or (0,))[0])
    has_products = "gold_product" in avail.tables
    has_cost = "gold_product.cost_per_base_unit" in avail.columns
    _ = con.execute(f"CREATE OR REPLACE TABLE cube_stock_rows AS {_stock_rows_sql(has_sales, has_products, has_cost)}")
    _ = con.execute(f"CREATE OR REPLACE MACRO {STOCK_STATE_MACRO}(day_end) AS TABLE "
                    f"SELECT * FROM cube_stock_rows WHERE CAST(ngay_ton AS DATE) = CAST(day_end AS DATE)")
    _ = con.execute("CREATE OR REPLACE VIEW cube_stock AS SELECT * FROM cube_stock_rows")
    if "gold_unit_conversion" not in avail.tables:
        return {"cube_stock"}
    # rulebook §5 "Tồn theo đơn vị lớn": whole big units, and the rest in base units (never a middle unit)
    _ = con.execute("""
        CREATE OR REPLACE TABLE cube_stock_units_rows AS
        SELECT s.*, u.big_unit AS don_vi_lon, u.factor_to_base AS he_so,
               FLOOR(s.ton_kho / u.factor_to_base) AS ton_chan,
               s.ton_kho - FLOOR(s.ton_kho / u.factor_to_base) * u.factor_to_base AS ton_le
        FROM cube_stock_rows s JOIN gold_unit_conversion u ON u.product_key = s.ma_san_pham""")
    _ = con.execute("CREATE OR REPLACE MACRO cube_stock_units_at(day_end) AS TABLE SELECT * FROM "
                    "cube_stock_units_rows WHERE CAST(ngay_ton AS DATE) = CAST(day_end AS DATE)")
    _ = con.execute("CREATE OR REPLACE VIEW cube_stock_units AS SELECT * FROM cube_stock_units_rows")
    return {"cube_stock", "cube_stock_units"}
