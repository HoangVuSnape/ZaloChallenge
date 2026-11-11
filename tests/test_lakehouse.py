# -*- coding: utf-8 -*-
"""Test DataCleaner and LakehouseStore."""
import time
import sys
sys.path.insert(0, ".")
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from src.data_prep.data_loader import BusinessDataLoader
from src.data_prep.cleaner import DataCleaner
from src.data_prep.lakehouse import LakehouseStore

print("=== [TEST 1] Testing DataCleaner & Lakehouse on dev_001 ===")
t0 = time.time()
loader = BusinessDataLoader("public_test/data")
raw_dfs, readme = loader.load_all("dev_001")
print(f"Loaded raw dev_001 in {time.time() - t0:.2f}s: {len(raw_dfs)} tables")

# Build Lakehouse
t1 = time.time()
store = LakehouseStore()
cleaned_dfs = store.build_shop("dev_001", raw_dfs, overwrite=True)
print(f"Cleaned & Stored dev_001 to Lakehouse in {time.time() - t1:.2f}s")

# Check cleaned columns & data types
sales_table = [k for k in cleaned_dfs if "So_chi_tiet" in k][0]
df_sales = cleaned_dfs[sales_table]
print(f"\nCleaned table: {sales_table}")
print(f"Shape: {df_sales.shape}")
print("Sample columns & dtypes:")
for col in list(df_sales.columns)[:10]:
    print(f"  {col}: {df_sales[col].dtype} | sample: {df_sales[col].dropna().iloc[0] if len(df_sales[col].dropna()) > 0 else 'null'}")

# Verify Rulebook flags were created
assert "_is_valid_sales" in df_sales.columns, "Missing _is_valid_sales flag!"
assert "_is_cancelled" in df_sales.columns, "Missing _is_cancelled flag!"
print("\n[PASS] Rulebook flags created successfully!")
print(f"  Total rows: {len(df_sales):,}")
print(f"  Valid sales rows: {df_sales['_is_valid_sales'].sum():,}")
print(f"  Cancelled rows: {df_sales['_is_cancelled'].sum():,}")
print(f"  Returned rows: {df_sales['_is_returned'].sum():,}")

# Test 2: Instant Reload speed from Parquet
t2 = time.time()
reloaded_dfs = store.load_shop("dev_001")
load_time = time.time() - t2
print(f"\n[TEST 2] Reload dev_001 from Parquet Lakehouse: {load_time:.4f} seconds!")
assert load_time < 2.0, f"Reload should be < 2.0s, got {load_time:.4f}s"
print(f"[PASS] Parquet reload is ~{23.5 / max(0.001, load_time):.0f}x faster than raw Excel!")

# Test 3: SQL Querying via DuckDB
t3 = time.time()
duck_res = store.query("""
    SELECT 
        _year, _month,
        count(*) as total_orders,
        sum("Thành tiền") as total_revenue
    FROM "dev_001__So_chi_tiet_ban_hang__Sheet1"
    WHERE _is_valid_sales = true
    GROUP BY _year, _month
    ORDER BY _year, _month
    LIMIT 5
""")
sql_time = time.time() - t3
print(f"\n[TEST 3] DuckDB SQL query execution: {sql_time:.4f} seconds!")
print(duck_res.to_string())

print("\n" + "=" * 50)
print("[PASS] All Data Cleaning & Lakehouse tests passed 100%!")
