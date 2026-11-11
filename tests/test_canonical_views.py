# -*- coding: utf-8 -*-
"""
test_canonical_views.py
=======================
Unit & Integration test suite for Milestone 3: DuckDB Dynamic Canonical Views.
Verifies v_sales, v_order_items, and v_products schemas, revenue invariants,
and SQL aggregations across diverse competition shops:
  - dev_001: Retail ledger (So_chi_tiet_ban_hang, single large sheet)
  - dev_002: Beverage shop (17 partitioned monthly files)
  - dev_007: Cafe / F&B (chi_tiet_hoa_don, chi_tiet_nhap_hang, danh_muc_hang)
  - biz_101: Grocery (ban_hang with conversion rates)
  - biz_110: Wholesale (danh_sach_hoa_don with pruned summary traps)
  - biz_125: Restaurant (ban_hang with line-level records)
"""
import pytest
import time
import pandas as pd
from pathlib import Path
from src.data_prep.lakehouse import LakehouseStore

SHOPS_UNDER_TEST = ["dev_001", "dev_002", "dev_007", "biz_101", "biz_110", "biz_125"]

EXPECTED_SALES_COLS = [
    "order_id", "order_date", "order_time", "customer_name", "customer_group",
    "payment_method", "status", "total_amount", "is_valid_revenue"
]

EXPECTED_ITEMS_COLS = [
    "order_id", "order_date", "product_name", "category",
    "qty_sold", "unit_price", "line_total", "is_valid_revenue"
]

EXPECTED_PROD_COLS = [
    "product_name", "base_unit", "cost_price", "selling_price", "stock_qty"
]


@pytest.fixture(scope="module")
def lakehouse_store():
    store = LakehouseStore()
    return store


class TestCanonicalViewSchemas:
    """Verifies that canonical views strictly adhere to the defined schema contract."""

    @pytest.mark.parametrize("shop_id", SHOPS_UNDER_TEST)
    def test_canonical_views_registered_and_schema_conforms(self, lakehouse_store, shop_id):
        lake_path = Path("data/lakehouse") / shop_id
        if not lake_path.exists():
            pytest.skip(f"Shop {shop_id} not yet built in Lakehouse")

        lakehouse_store.load_shop(shop_id, register_views=True)

        # 1. Check v_sales schema
        cols_sales = lakehouse_store._get_table_columns(f"{shop_id}__v_sales")
        assert cols_sales == EXPECTED_SALES_COLS, f"v_sales schema mismatch for {shop_id}: {cols_sales}"

        # 2. Check v_order_items schema
        cols_items = lakehouse_store._get_table_columns(f"{shop_id}__v_order_items")
        assert cols_items == EXPECTED_ITEMS_COLS, f"v_order_items schema mismatch for {shop_id}: {cols_items}"

        # 3. Check v_products schema
        cols_prods = lakehouse_store._get_table_columns(f"{shop_id}__v_products")
        assert cols_prods == EXPECTED_PROD_COLS, f"v_products schema mismatch for {shop_id}: {cols_prods}"


class TestCanonicalViewRevenueInvariants:
    """Verifies that v_sales and v_order_items maintain exact revenue conservation."""

    @pytest.mark.parametrize("shop_id", SHOPS_UNDER_TEST)
    def test_revenue_conservation_between_sales_and_items(self, lakehouse_store, shop_id):
        lake_path = Path("data/lakehouse") / shop_id
        if not lake_path.exists():
            pytest.skip(f"Shop {shop_id} not yet built in Lakehouse")

        lakehouse_store.load_shop(shop_id, register_views=True)

        sales_res = lakehouse_store.query(f"""
            SELECT 
                COUNT(*) AS order_cnt,
                SUM(total_amount) AS sales_rev
            FROM "{shop_id}__v_sales"
            WHERE is_valid_revenue = TRUE
        """).iloc[0]

        items_res = lakehouse_store.query(f"""
            SELECT 
                COUNT(*) AS item_cnt,
                SUM(line_total) AS items_rev
            FROM "{shop_id}__v_order_items"
            WHERE is_valid_revenue = TRUE
        """).iloc[0]

        sales_rev = float(sales_res["sales_rev"]) if pd.notna(sales_res["sales_rev"]) else 0.0
        items_rev = float(items_res["items_rev"]) if pd.notna(items_res["items_rev"]) else 0.0

        # Exact revenue conservation: difference must be < 1.0 đồng
        diff = abs(sales_rev - items_rev)
        assert diff < 1.0, f"Shop {shop_id} revenue mismatch: sales={sales_rev:,.2f}, items={items_rev:,.2f}, diff={diff}"
        assert sales_rev > 0.0, f"Shop {shop_id} has zero valid revenue"

    @pytest.mark.parametrize("shop_id", SHOPS_UNDER_TEST)
    def test_is_valid_revenue_strictly_boolean(self, lakehouse_store, shop_id):
        lake_path = Path("data/lakehouse") / shop_id
        if not lake_path.exists():
            pytest.skip(f"Shop {shop_id} not yet built in Lakehouse")

        lakehouse_store.load_shop(shop_id, register_views=True)

        # Check for nulls in is_valid_revenue
        null_check = lakehouse_store.query(f"""
            SELECT 
                COUNT(*) FILTER (WHERE is_valid_revenue IS NULL) AS null_sales
            FROM "{shop_id}__v_sales"
        """).iloc[0]["null_sales"]
        assert null_check == 0, f"Shop {shop_id} v_sales contains NULL is_valid_revenue"

        null_check_items = lakehouse_store.query(f"""
            SELECT 
                COUNT(*) FILTER (WHERE is_valid_revenue IS NULL) AS null_items
            FROM "{shop_id}__v_order_items"
        """).iloc[0]["null_items"]
        assert null_check_items == 0, f"Shop {shop_id} v_order_items contains NULL is_valid_revenue"


class TestCanonicalViewSQLAggregations:
    """Tests high-speed analytical OLAP queries on Canonical Views."""

    @pytest.mark.parametrize("shop_id", SHOPS_UNDER_TEST)
    def test_monthly_revenue_aggregation_speed_and_structure(self, lakehouse_store, shop_id):
        lake_path = Path("data/lakehouse") / shop_id
        if not lake_path.exists():
            pytest.skip(f"Shop {shop_id} not yet built in Lakehouse")

        lakehouse_store.load_shop(shop_id, register_views=True)

        t0 = time.time()
        res = lakehouse_store.query(f"""
            SELECT 
                strftime(TRY_CAST(order_date AS DATE), '%Y-%m') AS thang,
                COUNT(*) AS total_orders,
                SUM(total_amount) AS revenue
            FROM "{shop_id}__v_sales"
            WHERE is_valid_revenue = TRUE
            GROUP BY thang
            ORDER BY thang
        """)
        latency = time.time() - t0

        assert latency < 0.50, f"Query took {latency:.3f}s, expected < 0.50s"
        assert len(res) > 0, f"No monthly revenue produced for {shop_id}"
        assert "thang" in res.columns
        assert "revenue" in res.columns

    @pytest.mark.parametrize("shop_id", ["dev_001", "dev_002", "dev_007", "biz_101", "biz_125"])
    def test_top_selling_products_aggregation(self, lakehouse_store, shop_id):
        lake_path = Path("data/lakehouse") / shop_id
        if not lake_path.exists():
            pytest.skip(f"Shop {shop_id} not yet built in Lakehouse")

        lakehouse_store.load_shop(shop_id, register_views=True)

        t0 = time.time()
        res = lakehouse_store.query(f"""
            SELECT 
                product_name,
                SUM(qty_sold) AS total_qty,
                SUM(line_total) AS total_sales
            FROM "{shop_id}__v_order_items"
            WHERE is_valid_revenue = TRUE AND product_name IS NOT NULL
            GROUP BY product_name
            ORDER BY total_qty DESC
            LIMIT 5
        """)
        latency = time.time() - t0

        assert latency < 0.50, f"Top items query took {latency:.3f}s, expected < 0.50s"
        assert len(res) > 0, f"No top selling products for {shop_id}"
        # Quantities must be positive
        assert (res["total_qty"] > 0).all()
