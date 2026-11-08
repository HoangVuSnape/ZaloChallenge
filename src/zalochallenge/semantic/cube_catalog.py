"""Cube Catalog: inspects analytical capabilities and guards against unanswerable questions."""

import logging
from typing import Dict, List, Optional, Tuple
import duckdb

from zalochallenge.semantic.cube_config import CubeMetadata
from zalochallenge.storage.duckdb_manager import DuckDBManager

logger = logging.getLogger(__name__)


class CubeCatalog:
    """Extracts metadata from constructed DuckDB Cubes to detect SME analytical boundaries."""

    @classmethod
    def inspect_sme_cubes(
        cls,
        con: duckdb.DuckDBPyConnection,
        business_id: str,
    ) -> CubeMetadata:
        """Inspect active DuckDB session and build CubeMetadata for the business."""
        all_views = DuckDBManager.list_tables(con, include_views=True)
        has_sales = "cube_sales" in all_views
        has_products = "cube_products" in all_views
        has_customers = "cube_customers" in all_views
        has_inventory = "cube_inventory" in all_views
        has_debt = "cube_debt" in all_views

        meta = CubeMetadata(
            business_id=business_id,
            has_sales_cube=has_sales,
            has_inventory_cube=has_inventory,
            has_debt_cube=has_debt,
            available_views=[v for v in all_views if v.startswith("cube_")],
        )

        if has_sales:
            # Check date boundaries
            try:
                date_stats = con.execute('''
                    SELECT 
                        MIN(ngay_dat) AS min_d,
                        MAX(ngay_dat) AS max_d,
                        COUNT(DISTINCT ma_don_hang) AS total_orders,
                        SUM(doanh_thu_chuan) AS total_rev,
                        COUNT(ten_san_pham) AS prod_count,
                        COUNT(gia_von) AS cost_count
                    FROM cube_sales
                ''').fetchall()

                if date_stats and date_stats[0]:
                    r = date_stats[0]
                    meta.min_date = str(r[0]) if r[0] else None
                    meta.max_date = str(r[1]) if r[1] else None
                    meta.total_orders_sample = int(r[2]) if r[2] else 0
                    meta.total_revenue_sample = float(r[3]) if r[3] else 0.0
                    meta.has_item_level = (int(r[4]) > 0) if r[4] else False
                    meta.has_profit_metric = (int(r[5]) > 0) if r[5] else False
                    meta.has_invoice_level = True
            except Exception as e:
                logger.warning("Failed inspecting cube_sales stats for %s: %s", business_id, e)

        return meta

    @classmethod
    def is_answerable(
        cls,
        meta: CubeMetadata,
        target_metric: str,
        target_date: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Check if a requested metric and date can be answered by the SME's data."""
        m_lower = target_metric.lower().strip()

        # Check profit / gross margin
        if any(w in m_lower for w in ["lai", "lợi nhuận", "lãi gộp", "profit"]):
            if not meta.has_profit_metric:
                return False, f"SME {meta.business_id} does not have cost price / profit data"

        # Check inventory / stock
        if any(w in m_lower for w in ["ton_kho", "tồn kho", "số lượng còn", "inventory", "stock"]):
            if not meta.has_inventory_cube:
                return False, f"SME {meta.business_id} does not track inventory / warehouse"

        # Check item-level breakdown
        if any(w in m_lower for w in ["san_pham", "món", "mặt hàng", "item", "product"]):
            if not meta.has_item_level:
                return False, f"SME {meta.business_id} only has invoice-level summaries, no item lines"

        # Check temporal boundary
        if target_date and meta.min_date and meta.max_date:
            if target_date < meta.min_date or target_date > meta.max_date:
                # If target is outside known dates by a significant margin (e.g. asking 2024 when data is 2025)
                target_year = target_date[:4]
                min_year = meta.min_date[:4]
                max_year = meta.max_date[:4]
                if target_year < min_year or target_year > max_year:
                    return False, f"Date {target_date} is outside data range [{meta.min_date}, {meta.max_date}]"

        return True, "Metric is answerable"
