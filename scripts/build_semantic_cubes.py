"""Runner & Benchmark for Semantic Cube Layer in DuckDB.

Constructs Cubes, executes analytical queries, measures execution time,
and logs structured execution logs to log/semantic_cube_execution.log.

Usage:
    python scripts/build_semantic_cubes.py --sme biz_110
    python scripts/build_semantic_cubes.py --sme biz_112
    python scripts/build_semantic_cubes.py --all
"""

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional

# UTF-8 stdout configuration
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir / "src"))

import polars as pl
from zalochallenge.ingestion.census import WorkbookCensus
from zalochallenge.semantic.cube_builder import CubeBuilder
from zalochallenge.semantic.cube_catalog import CubeCatalog
from zalochallenge.semantic.table_classifier import TableClassifier
from zalochallenge.semantic.temporal_unifier import TemporalUnifier
from zalochallenge.storage.duckdb_manager import DuckDBManager


def setup_logger(log_file_path: Path) -> logging.Logger:
    """Configure structured logger to write to both console and file."""
    log_file_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("SemanticCubeRunner")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    # Formatter
    fmt = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    # Console Handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File Handler
    fh = logging.FileHandler(str(log_file_path), mode="w", encoding="utf-8")
    fh.setLevel(logging.INFO)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    return logger


def build_and_benchmark_sme(sme_id: str, data_dir: Path, logger: logging.Logger, persist_dir: Optional[Path] = None):
    """Execute end-to-end cube generation and benchmark queries for an SME."""
    sme_path = data_dir / sme_id
    if not sme_path.exists():
        logger.error(f"SME folder {sme_path} does not exist!")
        return

    logger.info("=" * 80)
    logger.info(f"STARTING SEMANTIC CUBE PIPELINE: {sme_id.upper()}")
    logger.info("=" * 80)

    total_start = time.perf_counter()

    # Step 1: Ingest & Clean
    t0 = time.perf_counter()
    raw_tables = WorkbookCensus.ingest_sme(sme_path)
    t_clean = (time.perf_counter() - t0) * 1000.0
    logger.info(f"[1. Clean] Ingested & cleaned {len(raw_tables)} raw tables in {t_clean:.1f}ms")

    # Step 2: Temporal Unifier
    t0 = time.perf_counter()
    tables = TemporalUnifier.unify_tables(raw_tables, keep_individual=True)
    t_unify = (time.perf_counter() - t0) * 1000.0
    unified_names = [k for k in tables.keys() if k.startswith("unified_")]
    logger.info(f"[2. Unify] Identified {len(unified_names)} unified tables in {t_unify:.1f}ms: {unified_names}")

    # Step 3: Table Classifier
    t0 = time.perf_counter()
    classifications = TableClassifier.classify_all(tables)
    t_classify = (time.perf_counter() - t0) * 1000.0
    logger.info(f"[3. Classify] Classified {len(classifications)} tables in {t_classify:.1f}ms:")
    for t_name, c in classifications.items():
        if t_name.startswith("unified_") or t_name in ["danh_sach_hoa_don", "sobanhang__sheet1", "sqlite__don_hang", "sqlite__chi_tiet_don", "sqlite__san_pham"]:
            logger.info(f"   -> {t_name:35s} | Role: {c.role.value:15s} | Rows: {c.row_count:,}")

    # Step 4: DuckDB Loading (In-Memory or Persistent Disk File)
    t0 = time.perf_counter()
    db_file = None
    if persist_dir:
        persist_dir.mkdir(parents=True, exist_ok=True)
        db_file = persist_dir / f"{sme_id}.duckdb"
        logger.info(f"[4. DuckDB Load] Persisting database file to: {db_file}")

    con = DuckDBManager.create_connection(db_path=db_file, threads=4)
    name_map = DuckDBManager.load_tables(con, tables, create_normalized_views=True)
    t_load = (time.perf_counter() - t0) * 1000.0
    logger.info(f"[4. DuckDB Load] Loaded {len(tables)} tables & views into DuckDB in {t_load:.1f}ms")

    # Step 5: Cube Builder
    t0 = time.perf_counter()
    cubes = CubeBuilder.build_all_cubes(con, tables, classifications)
    t_cube = (time.perf_counter() - t0) * 1000.0
    logger.info(f"[5. Cube Build] Built {len(cubes)} Semantic Views in {t_cube:.1f}ms: {list(cubes.keys())}")

    # Step 6: Catalog Inspection
    t0 = time.perf_counter()
    meta = CubeCatalog.inspect_sme_cubes(con, sme_id)
    t_cat = (time.perf_counter() - t0) * 1000.0
    logger.info(f"[6. Catalog] Inspected capabilities in {t_cat:.1f}ms:")
    logger.info(f"   -> Date Window: [{meta.min_date} -> {meta.max_date}]")
    logger.info(f"   -> Item-level: {meta.has_item_level} | Profit Metric: {meta.has_profit_metric} | Orders: {meta.total_orders_sample:,} | Revenue: {meta.total_revenue_sample:,.0f} VND")

    # Step 7: Benchmark Analytical Queries on cube_sales
    logger.info("[7. Benchmark Queries on cube_sales]:")

    queries = []
    if sme_id == "biz_110":
        queries = [
            ("Doanh thu ngày 2025-05-01 (bỏ Cộng ngày)", "SELECT ngay_dat, COUNT(DISTINCT ma_don_hang) AS so_don, SUM(doanh_thu_chuan) AS doanh_thu FROM cube_sales WHERE ngay_dat = '2025-05-01' GROUP BY ngay_dat"),
            ("Doanh thu theo tháng (Top 3)", "SELECT thang, COUNT(DISTINCT ma_don_hang) AS so_don, SUM(doanh_thu_chuan) AS doanh_thu FROM cube_sales GROUP BY thang ORDER BY doanh_thu DESC LIMIT 3"),
        ]
    elif sme_id == "biz_107":
        queries = [
            ("Tổng quan toàn bộ 43,079 giao dịch", "SELECT COUNT(*) AS so_dong, SUM(so_luong_co_ban) AS tong_sl, SUM(doanh_thu_chuan) AS tong_doanh_thu FROM cube_sales"),
            ("Top 3 mặt hàng bán chạy nhất", "SELECT ten_san_pham, SUM(so_luong_co_ban) AS sl, SUM(doanh_thu_chuan) AS doanh_thu FROM cube_sales WHERE ten_san_pham IS NOT NULL GROUP BY ten_san_pham ORDER BY doanh_thu DESC LIMIT 3"),
        ]
    elif sme_id == "biz_112":
        queries = [
            ("Top 3 sản phẩm bán chạy tháng 04/2025 (1-line SQL trên 113,325 dòng)", "SELECT ten_san_pham, SUM(so_luong_co_ban) AS sl FROM cube_sales WHERE thang = '2025-04' GROUP BY ten_san_pham ORDER BY sl DESC LIMIT 3"),
            ("Tổng hợp theo từng tháng (Top 3 tháng doanh thu cao nhất)", "SELECT thang, COUNT(DISTINCT ma_don_hang) AS so_don, SUM(doanh_thu_chuan) AS doanh_thu FROM cube_sales GROUP BY thang ORDER BY doanh_thu DESC LIMIT 3"),
        ]
    elif sme_id == "biz_123":
        queries = [
            ("Tổng quan bán hàng từ SQLite (17 bảng gom về 1 view)", "SELECT COUNT(*) AS so_dong, COUNT(DISTINCT ma_don_hang) AS so_don, COUNT(DISTINCT ten_san_pham) AS so_sp, SUM(doanh_thu_chuan) AS doanh_thu FROM cube_sales"),
            ("Top 3 sản phẩm có doanh thu cao nhất (kèm Giá vốn & Lãi gộp)", "SELECT ten_san_pham, SUM(so_luong_co_ban) AS sl, SUM(doanh_thu_chuan) AS dthu, SUM(lai_gop) AS lai FROM cube_sales WHERE ten_san_pham IS NOT NULL GROUP BY ten_san_pham ORDER BY dthu DESC LIMIT 3"),
        ]
    else:
        if "cube_sales" in cubes:
            queries = [
                ("Tổng quan bán hàng (Doanh thu & Số đơn)", "SELECT COUNT(DISTINCT ma_don_hang) AS so_don, COUNT(*) AS so_dong, SUM(doanh_thu_chuan) AS tong_dthu FROM cube_sales"),
                ("Top 3 mặt hàng doanh thu cao nhất", "SELECT ten_san_pham, SUM(so_luong_co_ban) AS sl, SUM(doanh_thu_chuan) AS dthu FROM cube_sales WHERE ten_san_pham IS NOT NULL GROUP BY ten_san_pham ORDER BY dthu DESC LIMIT 3"),
            ]
        else:
            queries = []

    for q_desc, sql in queries:
        res = DuckDBManager.execute_query(con, sql)
        if res.success:
            df = DuckDBManager.query_df(con, sql)
            logger.info(f"   [SQL Benchmark] {q_desc}")
            logger.info(f"   Query: {sql.strip()}")
            logger.info(f"   Latency: {res.execution_time_ms:.2f}ms | Rows: {res.row_count}")
            # Format dataframe as tabular string
            for line in str(df).split("\n"):
                logger.info(f"     {line}")
        else:
            logger.error(f"   Query FAILED: {res.error_message}")

    con.close()
    total_time = (time.perf_counter() - total_start) * 1000.0
    logger.info(f"[DONE] Completed {sme_id.upper()} in {total_time:.1f}ms\n")


def main():
    parser = argparse.ArgumentParser(description="Build and Benchmark Semantic Cubes in DuckDB")
    parser.add_argument("--sme", type=str, default="biz_110", help="SME ID (e.g. biz_110, biz_107, biz_112, biz_123)")
    parser.add_argument("--all", action="store_true", help="Run benchmark across ALL 30 SMEs in train set")
    parser.add_argument("--archetypes", action="store_true", help="Run benchmark across 4 archetype SMEs (biz_107, biz_110, biz_112, biz_123)")
    parser.add_argument("--test-set", action="store_true", help="Run benchmark across all 14 SMEs in public_test set")
    parser.add_argument("--persist", action="store_true", help="Persist DuckDB database to disk files (data/duckdb/<sme>.duckdb)")
    args = parser.parse_args()

    train_data_dir = root_dir / "data" / "train" / "train" / "data"
    test_data_dir = root_dir / "data" / "public_test" / "public_test" / "data"
    data_dir = test_data_dir if args.test_set else train_data_dir

    log_file = root_dir / "log" / "logs" / "semantic_cube_execution.log"
    persist_dir = root_dir / "data" / "duckdb" if args.persist else None

    logger = setup_logger(log_file)
    logger.info(f"Initializing Semantic Cube Runner at {datetime.now().isoformat()}")
    logger.info(f"Log output destination: {log_file}")
    if persist_dir:
        logger.info(f"Database persistence directory: {persist_dir}")

    if args.all:
        smes = sorted([d.name for d in data_dir.iterdir() if d.is_dir()])
    elif args.archetypes:
        smes = ["biz_107", "biz_110", "biz_112", "biz_123"]
    elif args.test_set:
        smes = sorted([d.name for d in data_dir.iterdir() if d.is_dir()])
    else:
        smes = [args.sme]

    overall_start = time.perf_counter()
    successes = []
    failures = []
    for s in smes:
        try:
            build_and_benchmark_sme(s, data_dir, logger, persist_dir=persist_dir)
            successes.append(s)
        except Exception as e:
            logger.error(f"[ERROR] SME {s} encountered an unhandled exception: {e}", exc_info=True)
            failures.append((s, str(e)))

    overall_time = (time.perf_counter() - overall_start) * 1000.0
    logger.info("=" * 80)
    logger.info(f"ALL BENCHMARKS COMPLETED in {overall_time:.1f}ms ({overall_time/1000.0:.2f}s)")
    logger.info(f"Summary: {len(successes)} succeeded, {len(failures)} failed")
    if failures:
        logger.error(f"Failed SMEs: {[f[0] for f in failures]}")
    logger.info("=" * 80)


if __name__ == "__main__":
    main()
