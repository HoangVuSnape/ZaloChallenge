"""Unit and Integration Tests for DuckDB Storage & Query Execution Engine.

Tests:
1. Identifier sanitization (Vietnamese diacritics, SQL identifier rules, collisions).
2. DuckDB connection lifecycle and PRAGMA settings.
3. Base table and normalized view creation from Polars DataFrames.
4. Real SME test: biz_110 (Revenue invariance: exactly 5,786,000 VND on 2025-05-01, 84 bills).
5. Real SME test: biz_107 (Numeric parsing and high-volume aggregation on 43,079 rows).
6. Real SME test: biz_112 (Multi-sheet Excel workbook with 17 sheets, top product rankings).
7. Real SME test: biz_123 (Multi-table SQLite relational database with 17 tables, multi-table JOIN).
8. Error handling and session recovery on invalid SQL syntax.
"""

import os
import sys
import unittest
from pathlib import Path

# Add src to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import duckdb
import polars as pl
from datamate.core.types import CleanedTable, CleaningStats
from datamate.ingestion.census import WorkbookCensus
from datamate.storage.duckdb_manager import DuckDBManager
from datamate.semantic.vn_sql import register_vn_functions


class TestDuckDBExecution(unittest.TestCase):
    """Test suite for DuckDB table ingestion and analytical SQL querying."""

    @classmethod
    def setUpClass(cls):
        cls.data_dir = Path("data/train/train/data")

    def test_01_identifier_sanitization(self):
        """Test conversion of Vietnamese text, special characters, and numbers into safe SQL identifiers."""
        # Table names
        self.assertEqual(
            DuckDBManager.sanitize_identifier("Danh sách hoá đơn", is_table=True),
            "danh_sach_hoa_don",
        )
        self.assertEqual(
            DuckDBManager.sanitize_identifier("Số_chi_tiết_bán_hàng_1__T04_2025", is_table=True),
            "so_chi_tiet_ban_hang_1_t04_2025",
        )
        self.assertEqual(
            DuckDBManager.sanitize_identifier("123_table", is_table=True),
            "t_123_table",
        )
        # Column names
        self.assertEqual(
            DuckDBManager.sanitize_identifier("Đơn giá (VNĐ)", is_table=False),
            "don_gia_vnd",
        )
        self.assertEqual(
            DuckDBManager.sanitize_identifier("1st_quarter", is_table=False),
            "col_1st_quarter",
        )
        self.assertEqual(
            DuckDBManager.sanitize_identifier("", is_table=False),
            "col_unnamed",
        )

    def test_02_connection_lifecycle(self):
        """Test creating in-memory connection and verifying pragmas."""
        con = DuckDBManager.create_connection(threads=2, memory_limit="2GB")
        self.assertIsNotNone(con)
        
        # Test basic scalar execution
        val = DuckDBManager.query_scalar(con, "SELECT 42 AS answer")
        self.assertEqual(val, 42)
        con.close()

    def test_03_load_and_query_synthetic_data(self):
        """Test loading DataFrame with diacritics and querying both base table and normalized view."""
        df = pl.DataFrame({
            "Mã hoá đơn": ["HD01", "HD02", "HD03"],
            "Ngày lập": ["2025-05-01", "2025-05-01", "2025-05-02"],
            "Tổng tiền (VNĐ)": [100000.0, 200000.0, 300000.0],
            "Tổng tiền": [100.0, 200.0, 300.0],
            "Tổng Tiền": [10.0, 20.0, 30.0],  # Collides with "Tổng tiền" -> tong_tien_2
        })
        table = CleanedTable(
            table_name="Hóa Đơn Bán",
            original_file="test.xlsx",
            sheet_name="Sheet1",
            df=df,
            stats=CleaningStats(original_rows=3, cleaned_rows=3),
        )

        con = DuckDBManager.create_connection()
        safe_name = DuckDBManager.load_cleaned_table(con, table, create_normalized_view=True)
        self.assertEqual(safe_name, "hoa_don_ban")

        # 1. Base table query with quoted columns
        row = con.execute('SELECT SUM("Tổng tiền (VNĐ)") FROM hoa_don_ban').fetchone()
        assert row is not None
        res_base = row[0]
        self.assertEqual(res_base, 600000.0)

        # 2. Normalized view query without quotes/accents
        view_cols = [c[0] for c in DuckDBManager.get_table_schema(con, "v_hoa_don_ban")]
        self.assertIn("ma_hoa_don", view_cols)
        self.assertIn("ngay_lap", view_cols)
        self.assertIn("tong_tien_vnd", view_cols)
        self.assertIn("tong_tien", view_cols)
        # Collision column was disambiguated to tong_tien_2
        self.assertIn("tong_tien_2", view_cols)

        res_view = DuckDBManager.query_scalar(con, "SELECT SUM(tong_tien_vnd) FROM v_hoa_don_ban")
        self.assertEqual(res_view, 600000.0)
        con.close()

    def test_04_biz_110_revenue_verification(self):
        """Verify biz_110 revenue on 2025-05-01 is exactly 5,786,000 VND across 84 bills in DuckDB."""
        biz_dir = self.data_dir / "biz_110"
        if not biz_dir.exists():
            self.skipTest(f"Directory {biz_dir} does not exist")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        self.assertIn("danh_sach_hoa_don", tables)

        con = DuckDBManager.create_connection()
        register_vn_functions(con)  # silver cells are text (ADR 0003): read them through the VN parser
        name_map = DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        tbl_name = name_map["danh_sach_hoa_don"]

        # Execute revenue query on base table
        sql_base = f'''
            SELECT SUM(vn_number(TongTien, '')) AS total_rev
            FROM "{tbl_name}"
            WHERE vn_date("Ngày giao dịch", NULL) = DATE '2025-05-01'
        '''
        res_base = DuckDBManager.execute_query(con, sql_base)
        self.assertTrue(res_base.success)
        self.assertEqual(res_base.raw_value, 5786000.0)
        self.assertLess(res_base.execution_time_ms, 1000.0)  # text cells go through the Python VN parser

        # Execute bill count query
        sql_count = f'''
            SELECT COUNT(DISTINCT "Mã bill") AS bill_count
            FROM "{tbl_name}"
            WHERE vn_date("Ngày giao dịch", NULL) = DATE '2025-05-01'
        '''
        res_count = DuckDBManager.query_scalar(con, sql_count)
        self.assertEqual(res_count, 84)

        # Execute query on normalized view
        sql_view = f'''
            SELECT SUM(vn_number(tongtien, ''))
            FROM "v_{tbl_name}"
            WHERE vn_date(ngay_giao_dich, NULL) = DATE '2025-05-01'
        '''
        res_view = DuckDBManager.query_scalar(con, sql_view)
        self.assertEqual(res_view, 5786000.0)
        con.close()

    def test_05_biz_107_aggregations(self):
        """Verify biz_107 high-volume table (43,079 rows) aggregations in DuckDB."""
        biz_dir = self.data_dir / "biz_107"
        if not biz_dir.exists():
            self.skipTest(f"Directory {biz_dir} does not exist")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        con = DuckDBManager.create_connection()
        register_vn_functions(con)
        name_map = DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        t_name = list(name_map.values())[0]

        sql = f'''
            SELECT 
                COUNT(*) AS cnt,
                SUM(vn_number("Số lượng", '')) AS total_qty,
                SUM(vn_number("Tổng tiền", '')) FILTER (WHERE "Số lượng" IS NOT NULL) AS total_rev
            FROM "{t_name}"
        '''
        res = DuckDBManager.execute_query(con, sql)
        self.assertTrue(res.success)
        row = res.raw_value[0]
        cnt, total_qty, total_rev = row[0], row[1], row[2]

        self.assertEqual(cnt, 43605)  # silver keeps the 526 total rows; they have no quantity
        self.assertEqual(total_qty, 79872.0)
        self.assertEqual(total_rev, 2509946600.0)
        con.close()

    def test_06_biz_112_multisheet_aggregation(self):
        """Verify biz_112 multi-sheet workbook (17 sheets) loading and top product ranking in DuckDB."""
        biz_dir = self.data_dir / "biz_112"
        if not biz_dir.exists():
            self.skipTest(f"Directory {biz_dir} does not exist")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        self.assertEqual(len(tables), 17)

        con = DuckDBManager.create_connection()
        register_vn_functions(con)
        name_map = DuckDBManager.load_tables(con, tables, create_normalized_views=True)
        
        all_tables = DuckDBManager.list_tables(con, include_views=False)
        self.assertEqual(len(all_tables), 17)

        # Query top products in T04_2025
        t_target = [t for t in all_tables if "t04_2025" in t][0]
        sql = f'''
            SELECT ten_hang_hoa, SUM(vn_number(so_luong, '')) AS tong_sl
            FROM "v_{t_target}"
            WHERE ten_hang_hoa IS NOT NULL
            GROUP BY ten_hang_hoa
            ORDER BY tong_sl DESC
            LIMIT 3
        '''
        df_res = DuckDBManager.query_df(con, sql)
        self.assertEqual(df_res.height, 3)
        self.assertEqual(df_res["ten_hang_hoa"][0], "Cà phê đen (M)")
        self.assertEqual(df_res["tong_sl"][0], 386.0)
        con.close()

    def test_07_biz_123_sqlite_relational_join(self):
        """Verify biz_123 SQLite database (17 tables) relational JOIN in DuckDB."""
        biz_dir = self.data_dir / "biz_123"
        if not biz_dir.exists():
            self.skipTest(f"Directory {biz_dir} does not exist")

        tables = WorkbookCensus.ingest_sme(biz_dir)
        self.assertEqual(len(tables), 17)

        con = DuckDBManager.create_connection()
        DuckDBManager.load_tables(con, tables, create_normalized_views=True)

        # Execute multi-table relational JOIN between orders and employees
        sql = '''
            SELECT 
                nv.TenGoi AS employee_name,
                COUNT(dh.MaHoaDon) AS order_count
            FROM sqlite_don_hang dh
            JOIN sqlite_nhan_vien nv ON dh.MaNhanVien = nv.MaNhanVien
            GROUP BY nv.TenGoi
            ORDER BY order_count DESC
        '''
        res = DuckDBManager.execute_query(con, sql)
        self.assertTrue(res.success)
        self.assertGreater(res.row_count, 0)
        con.close()

    def test_08_error_handling_and_recovery(self):
        """Verify that SQL syntax or binder errors are captured gracefully without crashing session."""
        con = DuckDBManager.create_connection()
        res_err = DuckDBManager.execute_query(con, "SELECT * FROM non_existent_table_xyz")
        self.assertFalse(res_err.success)
        self.assertIsNotNone(res_err.error_message)
        assert res_err.error_message is not None
        self.assertIn("non_existent_table_xyz", res_err.error_message)

        # Verify session is still alive and responsive
        res_ok = DuckDBManager.execute_query(con, "SELECT 100 AS num")
        self.assertTrue(res_ok.success)
        self.assertEqual(res_ok.raw_value, 100)
        con.close()


if __name__ == "__main__":
    unittest.main()
