"""Cube Builder: compiles cleaned relational tables into standardized Semantic Views in DuckDB."""

import logging
from typing import Dict, List, Optional, Tuple
import duckdb

from datamate.core.types import CleanedTable
from datamate.semantic.cube_config import (
    ORDER_STATUS_COMPLETED,
    ORDER_STATUS_EXCLUDED_FROM_REVENUE,
    ORDER_STATUS_PATTERNS,
    ColumnMapping,
    SemanticRole,
    TableClassification,
)
from datamate.storage.duckdb_manager import DuckDBManager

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

    @staticmethod
    def canonical_status_sql(raw_expr: str) -> str:
        """SQL mapping a raw status cell to one of the rulebook's four order states.

        The raw text is NFC-normalised, lower-cased and stripped of accents (``đ`` → ``d``) so that
        ``hủy`` / ``huỷ`` / ``HUỶ`` compare equal, then matched against ``ORDER_STATUS_PATTERNS``
        in priority order. Anything unmatched, including NULL, is ``hoan_thanh``.
        """
        folded = (
            f"lower(strip_accents(replace(replace(nfc_normalize(CAST({raw_expr} AS VARCHAR)), "
            f"'đ', 'd'), 'Đ', 'd')))"
        )
        whens = " ".join(
            f"WHEN regexp_matches({folded}, '{pattern}') THEN '{state}'"
            for state, pattern in ORDER_STATUS_PATTERNS
        )
        return f"CASE {whens} ELSE '{ORDER_STATUS_COMPLETED}' END"

    @staticmethod
    def _line_source(safe_name: str, keyed_by_order: bool) -> str:
        """FROM source for a sales table, applying rulebook §8 duplicate handling.

        Two rows of the same order identical in every cell are an export error and count once, so
        a table keyed by order ID is read through ``SELECT DISTINCT *``. A table not keyed by order
        records one event per row: identical rows are separate sales and are kept.
        """
        if keyed_by_order:
            return f'(SELECT DISTINCT * FROM "{safe_name}")'
        return f'"{safe_name}"'

    @classmethod
    def _order_status_view_sql(cls, base_sql: str) -> str:
        """Wrap a line-level cube_sales SELECT with rulebook order-status semantics.

        Rulebook §1/§8: an order is cancelled or returned as a whole. If any line of an order is
        cancelled (or returned, even partially), the whole order is out of revenue. Lines without an
        order ID are judged on their own. Adds ``trang_thai_chuan`` (line), ``trang_thai_don``
        (order), ``is_valid_revenue`` and ``doanh_thu_chuan``.
        """
        rank_cases = " ".join(
            f"WHEN '{state}' THEN {len(ORDER_STATUS_PATTERNS) - i}"
            for i, (state, _) in enumerate(ORDER_STATUS_PATTERNS)
        )
        unrank_cases = " ".join(
            f"WHEN {len(ORDER_STATUS_PATTERNS) - i} THEN '{state}'"
            for i, (state, _) in enumerate(ORDER_STATUS_PATTERNS)
        )
        excluded = ", ".join(f"'{s}'" for s in sorted(ORDER_STATUS_EXCLUDED_FROM_REVENUE))
        return f'''
            CREATE OR REPLACE VIEW cube_sales AS
            WITH base AS ({base_sql}),
            lines AS (
                SELECT *,
                    {cls.canonical_status_sql("trang_thai")} AS trang_thai_chuan
                FROM base
            ),
            ranked AS (
                SELECT *,
                    CASE
                        WHEN ma_don_hang IS NULL THEN CASE trang_thai_chuan {rank_cases} ELSE 0 END
                        ELSE MAX(CASE trang_thai_chuan {rank_cases} ELSE 0 END)
                             OVER (PARTITION BY ma_don_hang)
                    END AS _order_rank
                FROM lines
            )
            SELECT * EXCLUDE (_order_rank),
                CASE _order_rank {unrank_cases} ELSE '{ORDER_STATUS_COMPLETED}' END AS trang_thai_don,
                CASE _order_rank {unrank_cases} ELSE '{ORDER_STATUS_COMPLETED}' END
                    NOT IN ({excluded}) AS is_valid_revenue,
                CASE
                    WHEN CASE _order_rank {unrank_cases} ELSE '{ORDER_STATUS_COMPLETED}' END IN ({excluded})
                    THEN 0.0
                    ELSE thanh_tien
                END AS doanh_thu_chuan
            FROM ranked
        '''

    # A header must cover at least this share of the flat table's distinct order IDs to be joined.
    MIN_HEADER_KEY_COVERAGE = 0.5

    @classmethod
    def _find_header_for_flat(
        cls,
        con: duckdb.DuckDBPyConnection,
        flat_safe_name: str,
        flat_order_col: str,
        classifications: Dict[str, TableClassification],
    ) -> Optional[Tuple[str, TableClassification]]:
        """Pick the SALES_HEADER table that supplies dates for a flat line table without its own date.

        Line-item exports (e.g. DanhSachHoaDonChiTiet) carry order IDs but no date; the date lives in
        the invoice list. Candidates are ranked by how many of the flat table's distinct order IDs they
        cover, then by how many invoice attributes they carry, then by row count and name, so the result
        does not depend on dict order.
        """
        flat_key = f'TRIM(CAST("{flat_order_col}" AS VARCHAR))'
        flat_keys = con.execute(
            f'SELECT COUNT(DISTINCT {flat_key}) FROM "{flat_safe_name}" WHERE "{flat_order_col}" IS NOT NULL'
        ).fetchone()
        n_flat_keys = int(flat_keys[0]) if flat_keys else 0
        if n_flat_keys == 0:
            return None

        ranked: List[Tuple[Tuple[float, int, int, str], str, TableClassification]] = []
        for name, c in classifications.items():
            hm = c.column_mapping
            if c.role != SemanticRole.SALES_HEADER or not hm.order_id or not hm.order_date:
                continue
            safe_h = DuckDBManager.sanitize_identifier(name, is_table=True)
            if not DuckDBManager.table_exists(con, safe_h):
                continue
            h_key = f'TRIM(CAST("{hm.order_id}" AS VARCHAR))'
            row = con.execute(
                f'SELECT COUNT(*) FROM (SELECT DISTINCT {flat_key} AS k FROM "{flat_safe_name}") f '
                f'JOIN (SELECT DISTINCT {h_key} AS k FROM "{safe_h}") h ON f.k = h.k'
            ).fetchone()
            coverage = (int(row[0]) if row else 0) / n_flat_keys
            if coverage < cls.MIN_HEADER_KEY_COVERAGE:
                continue
            attrs = sum(1 for v in (hm.customer_name, hm.status, hm.total_amount, hm.order_time) if v)
            ranked.append(((coverage, attrs, c.row_count, name), name, c))

        if not ranked:
            return None
        ranked.sort(key=lambda item: item[0], reverse=True)
        _, best_name, best_cls = ranked[0]
        logger.info(
            "Joining header %s onto flat table %s for order dates (coverage %.2f)",
            best_name, flat_safe_name, ranked[0][0][0],
        )
        return best_name, best_cls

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

            # A flat line table without its own date takes date and invoice attributes from the
            # sales header sharing its order IDs (line-item exports split from their invoice list).
            join_clauses = []
            hm = None
            if not m.order_date and m.order_id:
                header_entry_for_flat = cls._find_header_for_flat(con, safe_t, m.order_id, classifications)
                if header_entry_for_flat:
                    h_name, h_cls = header_entry_for_flat
                    hm = h_cls.column_mapping
                    safe_h = DuckDBManager.sanitize_identifier(h_name, is_table=True)
                    h_key = f'TRIM(CAST("{hm.order_id}" AS VARCHAR))'
                    # One header row per order ID so the join never multiplies line items.
                    join_clauses.append(
                        f'LEFT JOIN (SELECT * FROM "{safe_h}" QUALIFY ROW_NUMBER() OVER ('
                        f'PARTITION BY {h_key} ORDER BY CAST("{hm.order_date}" AS VARCHAR) NULLS LAST) = 1) h '
                        f'ON TRIM(CAST(d."{m.order_id}" AS VARCHAR)) = TRIM(CAST(h."{hm.order_id}" AS VARCHAR))'
                    )

            def col(flat_col: Optional[str], header_col: Optional[str]) -> Optional[str]:
                """Prefer the flat table's own column, else the joined header's."""
                if flat_col:
                    return f'd."{flat_col}"'
                if hm is not None and header_col:
                    return f'h."{header_col}"'
                return None

            date_src = col(m.order_date, hm.order_date if hm else None)
            time_src = col(m.order_time, hm.order_time if hm else None)
            status_src = col(m.status, hm.status if hm else None)
            cust_src = col(m.customer_name, hm.customer_name if hm else None)
            pmt_src = col(m.payment_method, hm.payment_method if hm else None)

            id_expr = f'd."{m.order_id}"' if m.order_id else "CAST(row_number() OVER () AS VARCHAR)"
            date_expr = f'CAST({date_src} AS VARCHAR)' if date_src else "NULL"
            time_expr = f'CAST({time_src} AS VARCHAR)' if time_src else "NULL"
            prod_expr = f'd."{m.product_name}"' if m.product_name else "NULL"
            prod_id_expr = f'd."{m.product_id}"' if m.product_id else "NULL"
            qty_expr = f'COALESCE(CAST(d."{m.quantity}" AS DOUBLE), 0.0)' if m.quantity else "1.0"
            price_expr = f'COALESCE(CAST(d."{m.unit_price}" AS DOUBLE), 0.0)' if m.unit_price else "0.0"
            amt_expr = f'COALESCE(CAST(d."{m.total_amount}" AS DOUBLE), 0.0)' if m.total_amount else "0.0"
            status_expr = f'CAST({status_src} AS VARCHAR)' if status_src else "'hoàn thành'"
            unit_expr = f'd."{m.unit}"' if m.unit else "NULL"
            cust_expr = cust_src or "NULL"
            pmt_expr = pmt_src or "NULL"

            # Check if product dimension is available to join
            final_prod_name = prod_expr
            final_cost_price = "NULL"

            if prod_entry:
                p_name, p_cls = prod_entry
                safe_p = DuckDBManager.sanitize_identifier(p_name, is_table=True)
                pm = p_cls.column_mapping
                # Join condition on ID or name
                prod_join = None
                if m.product_id and pm.product_id:
                    prod_join = f'LEFT JOIN "{safe_p}" p ON d."{m.product_id}" = p."{pm.product_id}"'
                elif m.product_name and pm.product_name:
                    prod_join = f'LEFT JOIN "{safe_p}" p ON LOWER(TRIM(CAST(d."{m.product_name}" AS VARCHAR))) = LOWER(TRIM(CAST(p."{pm.product_name}" AS VARCHAR)))'

                if prod_join:
                    join_clauses.append(prod_join)
                    if pm.product_name:
                        final_prod_name = f'COALESCE(p."{pm.product_name}", {prod_expr})'
                    if pm.cost_price:
                        final_cost_price = f'COALESCE(CAST(p."{pm.cost_price}" AS DOUBLE), NULL)'

            joins_str = " ".join(join_clauses)

            view_sql = f'''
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
                {status_expr} AS trang_thai
            FROM {cls._line_source(safe_t, keyed_by_order=bool(m.order_id))} d
            {joins_str}
            '''

        # Case B: Relational Header + Detail Join (separate order and order-line tables, Excel or SQLite)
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
                {status_expr} AS trang_thai
            FROM {cls._line_source(safe_d, keyed_by_order=bool(dm.order_id))} d
            LEFT JOIN {cls._line_source(safe_h, keyed_by_order=bool(hm.order_id))} h ON d."{id_join_col}" = h."{h_id_col}"
            {join_p_clause}
            '''

        # Case C: Sales Header Only (one row per bill, no line items)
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
                {status_expr} AS trang_thai
            FROM {cls._line_source(safe_t, keyed_by_order=bool(m.order_id))} d
            '''

        if view_sql:
            con.execute(cls._order_status_view_sql(view_sql))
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
