"""Unit and Integration Tests for Semantic Cube Layer & Settings.

Verifies:
1. Canonical synonyms and table role classification.
2. TemporalUnifier on 17-sheet Excel workbook (biz_112).
3. CubeBuilder on biz_110 (all bills 5,786,000 VND; rulebook revenue 5,741,000 VND; 84 bills).
4. CubeBuilder on biz_107 (43,079 rows high-volume aggregation).
5. CubeBuilder on biz_112 (Cross-month 1-line query on 113,325 rows).
6. CubeBuilder on biz_123 (Relational multi-table JOIN in SQLite).
7. CubeCatalog capabilities and Unanswerable detection.
"""

import os
import sys
import unittest
from pathlib import Path

# Add src to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import duckdb
import polars as pl

from datamate.ingestion.census import WorkbookCensus
from datamate.semantic.cube_catalog import CubeCatalog
from datamate.semantic.cube_builder import CubeBuilder
from datamate.semantic.cube_config import SemanticRole
from datamate.semantic.table_classifier import TableClassifier
from datamate.semantic.temporal_unifier import TemporalUnifier
from datamate.storage.duckdb_manager import DuckDBManager


class TestSemanticCube(unittest.TestCase):
    """Test suite for Semantic Cube Layer and settings."""

    @classmethod
    def setUpClass(cls):
        cls.data_dir = Path("data/train/train/data")

    def test_01_canonical_synonyms_and_classifier(self):
        """Verify TableClassifier correctly tags SME tables with their business roles."""
        # Test biz_110
        tables_110 = WorkbookCensus.ingest_sme(self.data_dir / "biz_110")
        cls_110 = TableClassifier.classify_all(tables_110)
        self.assertIn("danh_sach_hoa_don", cls_110)
        self.assertEqual(cls_110["danh_sach_hoa_don"].role, SemanticRole.SALES_HEADER)

        # Test biz_107
        tables_107 = WorkbookCensus.ingest_sme(self.data_dir / "biz_107")
        cls_107 = TableClassifier.classify_all(tables_107)
        first_107 = list(cls_107.values())[0]
        self.assertEqual(first_107.role, SemanticRole.SALES_FLAT)

        # Test biz_123
        tables_123 = WorkbookCensus.ingest_sme(self.data_dir / "biz_123")
        cls_123 = TableClassifier.classify_all(tables_123)
        self.assertEqual(cls_123["sqlite__don_hang"].role, SemanticRole.SALES_HEADER)
        self.assertEqual(cls_123["sqlite__chi_tiet_don"].role, SemanticRole.SALES_DETAIL)
        self.assertEqual(cls_123["sqlite__san_pham"].role, SemanticRole.DIM_PRODUCTS)
        self.assertEqual(cls_123["sqlite__khach_hang"].role, SemanticRole.DIM_CUSTOMERS)

    def test_02_temporal_unifier_biz_112(self):
        """Verify TemporalUnifier consolidates 17 monthly sheets into a unified master sales table."""
        raw_tables = WorkbookCensus.ingest_sme(self.data_dir / "biz_112")
        self.assertEqual(len(raw_tables), 17)

        unified_tables = TemporalUnifier.unify_tables(raw_tables, keep_individual=True)
        self.assertIn("unified_master_sales", unified_tables)

        master_df = unified_tables["unified_master_sales"].df
        self.assertEqual(master_df.height, 113325)
        self.assertIn("_source_sheet", master_df.columns)
        self.assertIn("_inferred_month", master_df.columns)

    def test_03_cube_sales_biz_110_invariants(self):
        """Verify cube_sales on biz_110 on 2025-05-01: 84 bills, 5,786,000 VND in all, 5,741,000 VND revenue."""
        raw_tables = WorkbookCensus.ingest_sme(self.data_dir / "biz_110")
        tables = TemporalUnifier.unify_tables(raw_tables, keep_individual=True)
        classifications = TableClassifier.classify_all(tables)

        con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        CubeBuilder.build_all_cubes(con, tables, classifications)

        # Assert view exists
        views = DuckDBManager.list_tables(con, include_views=True)
        self.assertIn("cube_sales", views)

        # Every bill on 2025-05-01 sums to the shop's own 'Cộng ngày' row (5,786,000 VND)
        sql_all = "SELECT SUM(thanh_tien) FROM cube_sales WHERE ngay_dat = '2025-05-01'"
        self.assertEqual(DuckDBManager.query_scalar(con, sql_all), 5786000.0)

        # Rulebook §1 revenue drops the one 'Hoàn trả' (returned) bill of 45,000 VND
        sql_rev = "SELECT SUM(doanh_thu_chuan) FROM cube_sales WHERE ngay_dat = '2025-05-01'"
        rev = DuckDBManager.query_scalar(con, sql_rev)
        self.assertEqual(rev, 5741000.0)

        # Query distinct bills
        sql_bills = "SELECT COUNT(DISTINCT ma_don_hang) FROM cube_sales WHERE ngay_dat = '2025-05-01'"
        bills = DuckDBManager.query_scalar(con, sql_bills)
        self.assertEqual(bills, 84)
        con.close()

    def test_04_cube_sales_biz_107_aggregations(self):
        """Verify cube_sales on biz_107 supports aggregations over 43,079 rows."""
        raw_tables = WorkbookCensus.ingest_sme(self.data_dir / "biz_107")
        tables = TemporalUnifier.unify_tables(raw_tables, keep_individual=True)
        classifications = TableClassifier.classify_all(tables)

        con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        CubeBuilder.build_all_cubes(con, tables, classifications)

        cnt = DuckDBManager.query_scalar(con, "SELECT COUNT(*) FROM cube_sales")
        self.assertEqual(cnt, 43079)

        qty_sum = DuckDBManager.query_scalar(con, "SELECT SUM(so_luong_co_ban) FROM cube_sales")
        self.assertEqual(qty_sum, 79872.0)
        con.close()

    def test_05_cube_sales_biz_112_temporal_query(self):
        """Verify cube_sales on biz_112 allows cross-month querying on 113,325 rows with a 1-line SQL query."""
        raw_tables = WorkbookCensus.ingest_sme(self.data_dir / "biz_112")
        tables = TemporalUnifier.unify_tables(raw_tables, keep_individual=True)
        classifications = TableClassifier.classify_all(tables)

        con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        CubeBuilder.build_all_cubes(con, tables, classifications)

        total_rows = DuckDBManager.query_scalar(con, "SELECT COUNT(*) FROM cube_sales")
        self.assertEqual(total_rows, 113325)

        # Query top product in month 2025-04 across all sheets
        sql = '''
            SELECT ten_san_pham, SUM(so_luong_co_ban) AS total_qty
            FROM cube_sales
            WHERE thang = '2025-04' AND ten_san_pham IS NOT NULL
            GROUP BY ten_san_pham
            ORDER BY total_qty DESC
            LIMIT 1
        '''
        df_top = DuckDBManager.query_df(con, sql)
        self.assertEqual(df_top["ten_san_pham"][0], "Cà phê đen (M)")
        self.assertEqual(df_top["total_qty"][0], 386.0)
        con.close()

    def test_06_cube_sales_biz_123_relational_join(self):
        """Verify cube_sales on biz_123 synthesizes orders, items, and products into a single view."""
        raw_tables = WorkbookCensus.ingest_sme(self.data_dir / "biz_123")
        tables = TemporalUnifier.unify_tables(raw_tables, keep_individual=True)
        classifications = TableClassifier.classify_all(tables)

        con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        CubeBuilder.build_all_cubes(con, tables, classifications)

        views = DuckDBManager.list_tables(con, include_views=True)
        self.assertIn("cube_sales", views)

        cnt = DuckDBManager.query_scalar(con, "SELECT COUNT(*) FROM cube_sales")
        self.assertGreater(cnt, 1000)

        # Verify product names were joined from sqlite_san_pham
        prod_count = DuckDBManager.query_scalar(con, "SELECT COUNT(DISTINCT ten_san_pham) FROM cube_sales")
        self.assertGreater(prod_count, 10)
        con.close()

    def test_07_cube_catalog_unanswerable_capabilities(self):
        """Verify CubeCatalog detects analytical boundaries and flags unanswerables."""
        raw_tables = WorkbookCensus.ingest_sme(self.data_dir / "biz_110")
        tables = TemporalUnifier.unify_tables(raw_tables, keep_individual=True)
        classifications = TableClassifier.classify_all(tables)

        con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        CubeBuilder.build_all_cubes(con, tables, classifications)

        meta = CubeCatalog.inspect_sme_cubes(con, "biz_110")
        self.assertTrue(meta.has_sales_cube)
        self.assertFalse(meta.has_profit_metric)  # biz_110 has no cost price
        self.assertFalse(meta.has_inventory_cube)  # biz_110 has no warehouse table

        # Test answerability checks
        ok, reason = CubeCatalog.is_answerable(meta, "lợi nhuận")
        self.assertFalse(ok)
        self.assertIn("does not have cost price", reason)

        ok, reason = CubeCatalog.is_answerable(meta, "tồn kho")
        self.assertFalse(ok)
        self.assertIn("does not track inventory", reason)

        ok, reason = CubeCatalog.is_answerable(meta, "doanh thu", "2025-05-01")
        self.assertTrue(ok)

        ok, reason = CubeCatalog.is_answerable(meta, "doanh thu", "2022-01-01")
        self.assertFalse(ok)
        self.assertIn("outside data range", reason)
        con.close()


if __name__ == "__main__":
    unittest.main()
