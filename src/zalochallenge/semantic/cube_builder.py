"""Cube Builder: compiles cleaned relational tables into standardized Semantic Views in DuckDB."""

import logging
from typing import Dict, List, Optional, Tuple
import duckdb

from zalochallenge.core.types import CleanedTable
from zalochallenge.semantic.cube_config import ColumnMapping, SemanticRole, TableClassification
from zalochallenge.storage.duckdb_manager import DuckDBManager

logger = logging.getLogger(__name__)


class CubeBuilder:
    """Constructs dynamic analytical Views (cube_sales, cube_inventory, cube_debt) in DuckDB."""

    @classmethod
    def _find_table_by_role(
        cls,
        classifications: Dict[str, TableClassification],
        role: SemanticRole,
        prefer_unified: bool = True,
    ) -> Optional[Tuple[str, TableClassification]]:
        """Find the best table matching the desired role."""
        candidates = [
            (name, c) for name, c in classifications.items() if c.role == role
        ]
        if not candidates:
            return None

        if prefer_unified:
            # Check for unified_master_sales first, then unified_*
            for name, c in candidates:
                if name == "unified_master_sales":
                    return name, c
            for name, c in candidates:
                if name.startswith("unified_"):
                    return name, c

        # Scoring function to select the most representative table for the role
        def score_candidate(item: Tuple[str, TableClassification]) -> float:
            name, c = item
            name_lower = name.lower()
            score = float(c.row_count)
            if role == SemanticRole.SALES_DETAIL:
                # Penalize batch/lot, purchase imports, and returns
                if any(w in name_lower for w in ["nhap", "import"]):
                    score -= 1e9
                if any(w in name_lower for w in ["lo", "lot", "batch", "tra_hang"]):
                    score -= 1e8
                if c.column_mapping.product_id or c.column_mapping.product_name:
                    score += 1e7
            elif role == SemanticRole.DIM_PRODUCTS:
                if c.column_mapping.product_name:
                    score += 1e7
            return score

        candidates.sort(key=score_candidate, reverse=True)
        return candidates[0]

    @classmethod
    def build_sales_cube(
        cls,
        con: duckdb.DuckDBPyConnection,
        tables: Dict[str, CleanedTable],
        classifications: Dict[str, TableClassification],
    ) -> Optional[str]:
        """Construct the core cube_sales View in DuckDB session."""
        # 1. Identify primary sales table(s)
        flat_entry = cls._find_table_by_role(classifications, SemanticRole.SALES_FLAT, prefer_unified=True)
        header_entry = cls._find_table_by_role(classifications, SemanticRole.SALES_HEADER, prefer_unified=True)
        detail_entry = cls._find_table_by_role(classifications, SemanticRole.SALES_DETAIL, prefer_unified=True)
        prod_entry = cls._find_table_by_role(classifications, SemanticRole.DIM_PRODUCTS, prefer_unified=True)
        conv_entry = cls._find_table_by_role(classifications, SemanticRole.DIM_CONVERSION, prefer_unified=True)

        view_sql = None

        # Case A: Combined Flat Sales (most common in CSV, single Excel, and unified temporal sheets)
        if flat_entry:
            tbl_name, cls_info = flat_entry
            m = cls_info.column_mapping
            safe_t = DuckDBManager.sanitize_identifier(tbl_name, is_table=True)

            id_expr = f'd."{m.order_id}"' if m.order_id else "CAST(row_number() OVER () AS VARCHAR)"
            date_expr = f'CAST(d."{m.order_date}" AS VARCHAR)' if m.order_date else "NULL"
            time_expr = f'CAST(d."{m.order_time}" AS VARCHAR)' if m.order_time else "NULL"
            prod_expr = f'd."{m.product_name}"' if m.product_name else "NULL"
            prod_id_expr = f'd."{m.product_id}"' if m.product_id else "NULL"
            qty_expr = f'COALESCE(CAST(d."{m.quantity}" AS DOUBLE), 0.0)' if m.quantity else "1.0"
            price_expr = f'COALESCE(CAST(d."{m.unit_price}" AS DOUBLE), 0.0)' if m.unit_price else "0.0"
            amt_expr = f'COALESCE(CAST(d."{m.total_amount}" AS DOUBLE), 0.0)' if m.total_amount else "0.0"
            status_expr = f'CAST(d."{m.status}" AS VARCHAR)' if m.status else "'hoàn thành'"
            unit_expr = f'd."{m.unit}"' if m.unit else "NULL"
            cust_expr = f'd."{m.customer_name}"' if m.customer_name else "NULL"
            pmt_expr = f'd."{m.payment_method}"' if m.payment_method else "NULL"

            # Check if product dimension is available to join
            join_clauses = []
            final_prod_name = prod_expr
            final_cost_price = "NULL"

            if prod_entry:
                p_name, p_cls = prod_entry
                safe_p = DuckDBManager.sanitize_identifier(p_name, is_table=True)
                pm = p_cls.column_mapping
                # Join condition on ID or name
                if m.product_id and pm.product_id:
                    join_clauses.append(f'LEFT JOIN "{safe_p}" p ON d."{m.product_id}" = p."{pm.product_id}"')
                elif m.product_name and pm.product_name:
                    join_clauses.append(f'LEFT JOIN "{safe_p}" p ON LOWER(TRIM(CAST(d."{m.product_name}" AS VARCHAR))) = LOWER(TRIM(CAST(p."{pm.product_name}" AS VARCHAR)))')

                if join_clauses:
                    if pm.product_name:
                        final_prod_name = f'COALESCE(p."{pm.product_name}", {prod_expr})'
                    if pm.cost_price:
                        final_cost_price = f'COALESCE(CAST(p."{pm.cost_price}" AS DOUBLE), NULL)'

            joins_str = " ".join(join_clauses)

            view_sql = f'''
            CREATE OR REPLACE VIEW cube_sales AS
            SELECT
                {id_expr} AS ma_don_hang,
                {date_expr} AS ngay_dat,
                SUBSTR({date_expr}, 1, 7) AS thang,
                TRY_CAST(SUBSTR({date_expr}, 1, 4) AS INT) AS nam,
                CASE
                    WHEN TRY_CAST({time_expr} AS TIME) BETWEEN TIME '06:00:00' AND TIME '13:59:59' THEN 'sang'
                    WHEN TRY_CAST({time_expr} AS TIME) BETWEEN TIME '14:00:00' AND TIME '21:59:59' THEN 'chieu'
                    ELSE 'khac'
                END AS ca_ban_hang,
                {prod_id_expr} AS ma_san_pham,
                {final_prod_name} AS ten_san_pham,
                {unit_expr} AS don_vi,
                {qty_expr} AS so_luong,
                {qty_expr} AS so_luong_co_ban,
                {price_expr} AS don_gia,
                {amt_expr} AS thanh_tien,
                {final_cost_price} AS gia_von,
                CASE
                    WHEN {final_cost_price} IS NOT NULL THEN ({amt_expr} - ({qty_expr} * {final_cost_price}))
                    ELSE NULL
                END AS lai_gop,
                {cust_expr} AS ten_khach_hang,
                {pmt_expr} AS phuong_thuc_thanh_toan,
                {status_expr} AS trang_thai,
                CASE
                    WHEN LOWER(COALESCE({status_expr}, '')) IN ('huỷ', 'huy', 'cancelled', 'tra hang', 'trả hàng') THEN FALSE
                    ELSE TRUE
                END AS is_valid_revenue,
                CASE
                    WHEN LOWER(COALESCE({status_expr}, '')) IN ('huỷ', 'huy', 'cancelled', 'tra hang', 'trả hàng') THEN 0.0
                    ELSE {amt_expr}
                END AS doanh_thu_chuan
            FROM "{safe_t}" d
            {joins_str}
            '''

        # Case B: Relational Header + Detail Join (e.g. biz_123 SQLite, or biz_102, biz_103)
        elif header_entry and detail_entry:
            h_name, h_cls = header_entry
            d_name, d_cls = detail_entry
            safe_h = DuckDBManager.sanitize_identifier(h_name, is_table=True)
            safe_d = DuckDBManager.sanitize_identifier(d_name, is_table=True)
            hm = h_cls.column_mapping
            dm = d_cls.column_mapping

            id_join_col = dm.order_id if dm.order_id else "MaHoaDon"
            h_id_col = hm.order_id if hm.order_id else "MaHoaDon"

            date_expr = f'CAST(h."{hm.order_date}" AS VARCHAR)' if hm.order_date else "NULL"
            time_expr = f'CAST(h."{hm.order_time}" AS VARCHAR)' if hm.order_time else "NULL"
            cust_expr = f'h."{hm.customer_name}"' if hm.customer_name else "NULL"
            status_expr = f'CAST(h."{hm.status}" AS VARCHAR)' if hm.status else "'hoàn thành'"

            prod_id_expr = f'd."{dm.product_id}"' if dm.product_id else "NULL"
            prod_name_expr = f'd."{dm.product_name}"' if dm.product_name else "NULL"
            qty_expr = f'COALESCE(CAST(d."{dm.quantity}" AS DOUBLE), 0.0)' if dm.quantity else "1.0"
            price_expr = f'COALESCE(CAST(d."{dm.unit_price}" AS DOUBLE), 0.0)' if dm.unit_price else "0.0"
            amt_expr = f'COALESCE(CAST(d."{dm.total_amount}" AS DOUBLE), 0.0)' if dm.total_amount else "0.0"

            # Check product table join
            join_p_clause = ""
            final_p_name = prod_name_expr
            final_cost = "NULL"

            if prod_entry:
                p_name, p_cls = prod_entry
                safe_p = DuckDBManager.sanitize_identifier(p_name, is_table=True)
                pm = p_cls.column_mapping
                if dm.product_id and pm.product_id:
                    join_p_clause = f'LEFT JOIN "{safe_p}" p ON d."{dm.product_id}" = p."{pm.product_id}"'
                elif dm.product_name and pm.product_name:
                    join_p_clause = f'LEFT JOIN "{safe_p}" p ON LOWER(TRIM(CAST(d."{dm.product_name}" AS VARCHAR))) = LOWER(TRIM(CAST(p."{pm.product_name}" AS VARCHAR)))'
                if join_p_clause:
                    if pm.product_name:
                        final_p_name = f'COALESCE(p."{pm.product_name}", {prod_name_expr})'
                    if pm.cost_price:
                        final_cost = f'COALESCE(CAST(p."{pm.cost_price}" AS DOUBLE), NULL)'

            view_sql = f'''
            CREATE OR REPLACE VIEW cube_sales AS
            SELECT
                d."{id_join_col}" AS ma_don_hang,
                {date_expr} AS ngay_dat,
                SUBSTR({date_expr}, 1, 7) AS thang,
                TRY_CAST(SUBSTR({date_expr}, 1, 4) AS INT) AS nam,
                CASE
                    WHEN TRY_CAST({time_expr} AS TIME) BETWEEN TIME '06:00:00' AND TIME '13:59:59' THEN 'sang'
                    WHEN TRY_CAST({time_expr} AS TIME) BETWEEN TIME '14:00:00' AND TIME '21:59:59' THEN 'chieu'
                    ELSE 'khac'
                END AS ca_ban_hang,
                {prod_id_expr} AS ma_san_pham,
                {final_p_name} AS ten_san_pham,
                NULL AS don_vi,
                {qty_expr} AS so_luong,
                {qty_expr} AS so_luong_co_ban,
                {price_expr} AS don_gia,
                {amt_expr} AS thanh_tien,
                {final_cost} AS gia_von,
                CASE
                    WHEN {final_cost} IS NOT NULL THEN ({amt_expr} - ({qty_expr} * {final_cost}))
                    ELSE NULL
                END AS lai_gop,
                {cust_expr} AS ten_khach_hang,
                NULL AS phuong_thuc_thanh_toan,
                {status_expr} AS trang_thai,
                CASE
                    WHEN LOWER(COALESCE({status_expr}, '')) IN ('huỷ', 'huy', 'cancelled', 'tra hang', 'trả hàng') THEN FALSE
                    ELSE TRUE
                END AS is_valid_revenue,
                CASE
                    WHEN LOWER(COALESCE({status_expr}, '')) IN ('huỷ', 'huy', 'cancelled', 'tra hang', 'trả hàng') THEN 0.0
                    ELSE {amt_expr}
                END AS doanh_thu_chuan
            FROM "{safe_d}" d
            LEFT JOIN "{safe_h}" h ON d."{id_join_col}" = h."{h_id_col}"
            {join_p_clause}
            '''

        # Case C: Sales Header Only (biz_110)
        elif header_entry:
            tbl_name, cls_info = header_entry
            m = cls_info.column_mapping
            safe_t = DuckDBManager.sanitize_identifier(tbl_name, is_table=True)

            id_expr = f'd."{m.order_id}"' if m.order_id else "CAST(row_number() OVER () AS VARCHAR)"
            date_expr = f'CAST(d."{m.order_date}" AS VARCHAR)' if m.order_date else "NULL"
            time_expr = f'CAST(d."{m.order_time}" AS VARCHAR)' if m.order_time else "NULL"
            amt_expr = f'COALESCE(CAST(d."{m.total_amount}" AS DOUBLE), 0.0)' if m.total_amount else "0.0"
            status_expr = f'CAST(d."{m.status}" AS VARCHAR)' if m.status else "'hoàn thành'"
            cust_expr = f'd."{m.customer_name}"' if m.customer_name else "NULL"
            pmt_expr = f'd."{m.payment_method}"' if m.payment_method else "NULL"

            view_sql = f'''
            CREATE OR REPLACE VIEW cube_sales AS
            SELECT
                {id_expr} AS ma_don_hang,
                {date_expr} AS ngay_dat,
                SUBSTR({date_expr}, 1, 7) AS thang,
                TRY_CAST(SUBSTR({date_expr}, 1, 4) AS INT) AS nam,
                CASE
                    WHEN TRY_CAST({time_expr} AS TIME) BETWEEN TIME '06:00:00' AND TIME '13:59:59' THEN 'sang'
                    WHEN TRY_CAST({time_expr} AS TIME) BETWEEN TIME '14:00:00' AND TIME '21:59:59' THEN 'chieu'
                    ELSE 'khac'
                END AS ca_ban_hang,
                NULL AS ma_san_pham,
                NULL AS ten_san_pham,
                NULL AS don_vi,
                1.0 AS so_luong,
                1.0 AS so_luong_co_ban,
                {amt_expr} AS don_gia,
                {amt_expr} AS thanh_tien,
                NULL AS gia_von,
                NULL AS lai_gop,
                {cust_expr} AS ten_khach_hang,
                {pmt_expr} AS phuong_thuc_thanh_toan,
                {status_expr} AS trang_thai,
                CASE
                    WHEN LOWER(COALESCE({status_expr}, '')) IN ('huỷ', 'huy', 'cancelled', 'tra hang', 'trả hàng') THEN FALSE
                    ELSE TRUE
                END AS is_valid_revenue,
                CASE
                    WHEN LOWER(COALESCE({status_expr}, '')) IN ('huỷ', 'huy', 'cancelled', 'tra hang', 'trả hàng') THEN 0.0
                    ELSE {amt_expr}
                END AS doanh_thu_chuan
            FROM "{safe_t}" d
            '''

        if view_sql:
            con.execute(view_sql)
            logger.info("Successfully created cube_sales view")
            return "cube_sales"

        return None

    @classmethod
    def build_all_cubes(
        cls,
        con: duckdb.DuckDBPyConnection,
        tables: Dict[str, CleanedTable],
        classifications: Dict[str, TableClassification],
    ) -> Dict[str, str]:
        """Build all relevant Semantic Views in the current DuckDB session."""
        created_views: Dict[str, str] = {}

        # 1. Sales Cube
        v_sales = cls.build_sales_cube(con, tables, classifications)
        if v_sales:
            created_views["cube_sales"] = v_sales

        # 2. Product Dimension View (if present)
        prod_entry = cls._find_table_by_role(classifications, SemanticRole.DIM_PRODUCTS)
        if prod_entry:
            p_name, p_cls = prod_entry
            safe_p = DuckDBManager.sanitize_identifier(p_name, is_table=True)
            pm = p_cls.column_mapping
            p_id = f'"{pm.product_id}"' if pm.product_id else "NULL"
            p_name_col = f'"{pm.product_name}"' if pm.product_name else "NULL"
            p_cat = f'"{pm.category}"' if pm.category else "NULL"
            p_cost = f'CAST("{pm.cost_price}" AS DOUBLE)' if pm.cost_price else "NULL"
            p_price = f'CAST("{pm.unit_price}" AS DOUBLE)' if pm.unit_price else "NULL"
            p_unit = f'"{pm.unit}"' if pm.unit else "NULL"

            con.execute(f'''
            CREATE OR REPLACE VIEW cube_products AS
            SELECT
                {p_id} AS ma_san_pham,
                {p_name_col} AS ten_san_pham,
                {p_cat} AS nhom_hang,
                {p_unit} AS don_vi_co_ban,
                {p_cost} AS gia_von,
                {p_price} AS gia_ban
            FROM "{safe_p}"
            ''')
            created_views["cube_products"] = "cube_products"

        # 3. Customer Dimension View (if present)
        cust_entry = cls._find_table_by_role(classifications, SemanticRole.DIM_CUSTOMERS)
        if cust_entry:
            c_name, c_cls = cust_entry
            safe_c = DuckDBManager.sanitize_identifier(c_name, is_table=True)
            cm = c_cls.column_mapping
            c_id = f'"{cm.customer_id}"' if cm.customer_id else "NULL"
            c_name_col = f'"{cm.customer_name}"' if cm.customer_name else "NULL"

            con.execute(f'''
            CREATE OR REPLACE VIEW cube_customers AS
            SELECT
                {c_id} AS ma_khach_hang,
                {c_name_col} AS ten_khach_hang
            FROM "{safe_c}"
            ''')
            created_views["cube_customers"] = "cube_customers"

        return created_views
