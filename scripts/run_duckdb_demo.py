"""DuckDB Interactive Runner & Demonstration Script for DataMate.

Usage:
    python scripts/run_duckdb_demo.py --sme biz_110
    python scripts/run_duckdb_demo.py --sme biz_112
    python scripts/run_duckdb_demo.py --sme biz_123
    python scripts/run_duckdb_demo.py --all
"""

import argparse
import sys
import time
from pathlib import Path

# Add project root and src to sys.path
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir / "src"))

import polars as pl
from zalochallenge.ingestion.census import WorkbookCensus
from zalochallenge.storage.duckdb_manager import DuckDBManager


def demonstrate_sme(sme_name: str, data_dir: Path):
    """Load an SME's cleaned tables into DuckDB and execute benchmark SQL queries."""
    sme_path = data_dir / sme_name
    if not sme_path.exists():
        print(f"Error: SME directory {sme_path} not found.")
        return

    print("=" * 75)
    print(f"  DUCKDB LIVE DEMO: {sme_name.upper()}")
    print("=" * 75)

    # 1. Ingest & clean
    t0 = time.perf_counter()
    tables = WorkbookCensus.ingest_sme(sme_path)
    t_clean = (time.perf_counter() - t0) * 1000.0
    print(f"[*] Ingested & cleaned {len(tables)} tables in {t_clean:.1f}ms")

    # 2. Load into DuckDB
    con = DuckDBManager.create_connection(threads=4)
    t0 = time.perf_counter()
    name_map = DuckDBManager.load_tables(con, tables, create_normalized_views=True)
    t_load = (time.perf_counter() - t0) * 1000.0
    print(f"[*] Loaded into DuckDB (Base Tables + Normalized Views) in {t_load:.1f}ms")

    # 3. List created tables
    all_tables = DuckDBManager.list_tables(con, include_views=False)
    all_views = [f"v_{t}" for t in all_tables if DuckDBManager.table_exists(con, f"v_{t}")]
    print(f"[*] Base tables ({len(all_tables)}): {', '.join(all_tables[:5])}{'...' if len(all_tables) > 5 else ''}")
    print(f"[*] Views ({len(all_views)}): {', '.join(all_views[:5])}{'...' if len(all_views) > 5 else ''}")

    # 4. Run SME-specific queries
    print("\n--- [Executing Analytical SQL Queries] ---")

    if sme_name == "biz_110":
        tbl = name_map["danh_sach_hoa_don"]
        queries = [
            (
                "Doanh thu ngày 01/05/2025 (loại bỏ Cộng ngày):",
                f'SELECT "Ngày giao dịch", COUNT(DISTINCT "Mã bill") AS so_don, SUM(TongTien) AS doanh_thu FROM "{tbl}" WHERE "Ngày giao dịch" = \'2025-05-01\' GROUP BY "Ngày giao dịch"',
            ),
            (
                "Top 5 ngày doanh thu cao nhất (qua normalized view):",
                f'SELECT ngay_giao_dich, COUNT(DISTINCT ma_bill) AS so_don, SUM(tongtien) AS doanh_thu FROM "v_{tbl}" GROUP BY ngay_giao_dich ORDER BY doanh_thu DESC LIMIT 5',
            ),
        ]
    elif sme_name == "biz_107":
        tbl = list(name_map.values())[0]
        queries = [
            (
                "Tổng hợp 43,079 dòng bán hàng (Số lượng, Doanh thu):",
                f'SELECT COUNT(*) AS tong_so_dong, SUM("Số lượng") AS tong_sl, SUM("Tổng tiền") AS tong_doanh_thu FROM "{tbl}"',
            ),
            (
                "Top 5 mặt hàng bán chạy nhất:",
                f'SELECT "Nội dung" AS san_pham, SUM("Số lượng") AS sl_ban, SUM("Tổng tiền") AS doanh_thu FROM "{tbl}" WHERE "Nội dung" IS NOT NULL GROUP BY "Nội dung" ORDER BY doanh_thu DESC LIMIT 5',
            ),
        ]
    elif sme_name == "biz_112":
        target = [t for t in all_tables if "t04_2025" in t][0]
        queries = [
            (
                f"Top 5 sản phẩm bán chạy nhất tháng 04/2025 ({target}):",
                f'SELECT ten_hang_hoa, SUM(so_luong) AS tong_sl FROM "v_{target}" WHERE ten_hang_hoa IS NOT NULL GROUP BY ten_hang_hoa ORDER BY tong_sl DESC LIMIT 5',
            ),
            (
                f"Thống kê tổng hợp tháng 04/2025:",
                f'SELECT COUNT(*) AS so_dong, COUNT(DISTINCT ten_hang_hoa) AS so_mat_hang, SUM(so_luong) AS tong_sl FROM "v_{target}"',
            ),
        ]
    elif sme_name == "biz_123":
        queries = [
            (
                "Relational JOIN: Thống kê số đơn hàng theo Nhân viên:",
                '''
                SELECT 
                    nv.TenGoi AS nhan_vien,
                    nv.ChucVu AS chuc_vu,
                    COUNT(dh.MaHoaDon) AS so_don_xu_ly
                FROM sqlite_don_hang dh
                JOIN sqlite_nhan_vien nv ON dh.MaNhanVien = nv.MaNhanVien
                GROUP BY nv.TenGoi, nv.ChucVu
                ORDER BY so_don_xu_ly DESC
                ''',
            ),
            (
                "Đếm số lượng khách hàng theo trạng thái:",
                'SELECT trang_thai_kh, COUNT(*) AS so_luong FROM sqlite_khach_hang GROUP BY trang_thai_kh',
            ),
        ]
    else:
        tbl = all_tables[0]
        queries = [(f"Preview 5 rows from {tbl}:", f'SELECT * FROM "{tbl}" LIMIT 5')]

    for desc, sql in queries:
        print(f"\n>> {desc}")
        print(f"SQL: {sql.strip()}")
        res = DuckDBManager.execute_query(con, sql)
        if res.success:
            df = con.sql(sql).pl()
            print(f"Execution time: {res.execution_time_ms:.2f}ms | Rows: {res.row_count}")
            print(df)
        else:
            print(f"Execution FAILED: {res.error_message}")

    con.close()
    print("-" * 75)


def main():
    parser = argparse.ArgumentParser(description="DuckDB Execution Engine Demo")
    parser.add_argument("--sme", type=str, default="biz_110", help="SME ID (e.g. biz_110, biz_107, biz_112, biz_123)")
    parser.add_argument("--all", action="store_true", help="Run demo on all 4 representative benchmark SMEs")
    args = parser.parse_args()

    data_dir = root_dir / "data" / "train" / "train" / "data"

    if args.all:
        for s in ["biz_110", "biz_107", "biz_112", "biz_123"]:
            demonstrate_sme(s, data_dir)
    else:
        demonstrate_sme(args.sme, data_dir)


if __name__ == "__main__":
    main()
