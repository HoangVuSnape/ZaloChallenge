# Project: Zalo Challenge Preprocessing & Parquet Lakehouse Pipeline

## Architecture
- **Raw Layer**: 44 Shops (30 train in `train/data/` + 14 test in `public_test/data/`), heterogeneous data in `.xlsx`, `.csv`, `.sqlite`.
- **Cleaning Layer (`src/data_prep/cleaner.py`)**:
  - `HeaderDetector`: Keyword-scored offset detection (rows 0–5) with title penalty and column name sanitization/deduplication.
  - `prune_summary_rows`: Regex matching (`SUMMARY_PATTERNS`, `SUMMARY_SUBSTRING_PATTERNS`) + null key ID check to prune summary rows (including 429 'Cộng ngày' rows in `biz_110`).
  - `apply_forward_fill`: Merged cell propagation on invoice headers for Excel workbooks.
  - `VNNormalizer`:
    - Numeric & Unit Parsing: Suffix stripping (`ly`, `hộp`, `chai`, etc.), currency multipliers (`k`, `triệu`, `tỷ`), and accounting parentheses parsing into pure `float`.
    - Date Normalization: Standardizes Excel serial floats (`1899-12-30` epoch), Vietnamese text (`1 thg 6 2025`), slashes, and ISO dates into `YYYY-MM-DD`.
  - Multi-sheet temporal consolidation: Merges partitioned monthly sheets (e.g. `biz_105`, `biz_119`).
- **Lakehouse Layer (`src/data_prep/lakehouse.py`)**:
  - Snappy Parquet storage in `data/lakehouse/{business_id}/{table}.parquet`.
  - In-memory DuckDB session.
  - Dynamic Canonical Views per shop:
    - `v_sales`: Order-level grain (`order_id`, `order_date`, `order_time`, `customer_name`, `customer_group`, `payment_method`, `status`, `total_amount`, `is_valid_revenue`).
    - `v_order_items`: Line-item grain (`order_id`, `order_date`, `product_name`, `category`, `qty_sold`, `unit_price`, `line_total`, `is_valid_revenue`).
    - `v_products`: Catalog grain (`product_name`, `base_unit`, `cost_price`, `selling_price`, `stock_qty`).
  - Revenue rule: `is_valid_revenue = TRUE` strictly excludes cancelled and returned orders (including partial returns); delivering orders count; order vouchers and shipping/VAT not deducted/added.
- **Auditing & Invariant Layer (`src/data_prep/invariants.py`)**:
  - `DataQualityAuditor`: Pandas/DuckDB compatible implementation of:
    - `check_row_count_integrity`: `original_rows == cleaned_rows + summary_rows_pruned + empty_rows_dropped`.
    - `check_schema_contract`: No control characters in column names; no string units lingering in numeric columns.
    - `check_zero_summary_leakage`: 0 rows matching summary keywords across all columns.

## Feature Inventory
| # | Feature | Description | Milestone | Source |
|---|---------|-------------|-----------|--------|
| 1 | Git Branch `Dan_process` | Initialize git if needed and check out branch `Dan_process` | M1 | R1 |
| 2 | Invariant Auditor Foundation | Port `DataQualityAuditor` to `src/data_prep/invariants.py` with pandas/DuckDB support | M1 | R4 |
| 3 | `HeaderDetector` | Scan first 5 rows, keyword scoring, title penalty, clean column names | M2 | R2 |
| 4 | `prune_summary_rows` | Regex patterns + null key ID check to prune summary trap rows (429 in biz_110) | M2 | R2 |
| 5 | `apply_forward_fill` | Unmerge merged header cells on Excel orders | M2 | R2 |
| 6 | Unit & Numeric Parsing | Convert string units ('1 ly', '2 hộp') and currency formats to float | M2 | R2 |
| 7 | Vietnamese Date Normalization | Parse Excel serial dates, '1 thg 6 2025', slashes into ISO `YYYY-MM-DD` | M2 | R2 |
| 8 | Multi-sheet Consolidation | Auto-concatenate monthly partitioned tables into unified fact tables | M2 | Architecture |
| 9 | DuckDB Canonical Views | Implement `v_sales`, `v_order_items`, `v_products` with `is_valid_revenue = TRUE` | M3 | R3 |
| 10 | Lakehouse Store Integration | Integrate cleaning, parquet persistence, and view registration in `LakehouseStore` | M3 | R3 |
| 11 | 44-Shop Batch Runner | Build lakehouse and run invariant audits across all 44 shops (30 train + 14 test) | M4 | R4 |
| 12 | Zero Leakage & Type Integrity Gate | Assert 0 summary leakage and 0 schema violations across all 44 shops | M4 | R4 |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| M1 | Git Branch & Audit Foundation | Check out `Dan_process`; implement `src/data_prep/invariants.py` | none | DONE |
| M2 | Preprocessing & Cleaning Modules Upgrade | Implement `HeaderDetector`, `prune_summary_rows`, `apply_forward_fill`, `VNNormalizer` in `src/data_prep/cleaner.py` | M1 | DONE |
| M3 | DuckDB Canonical Views & Lakehouse Layer | Implement `v_sales`, `v_order_items`, `v_products` (`is_valid_revenue = TRUE`) in `src/data_prep/lakehouse.py` | M2 | DONE |
| M4 | 44-Shop Automated Verification & Quality Audit | Run end-to-end build and invariant audits across all 44 shops; pass 100% checks | M3 | DONE |

## Interface Contracts

### `src/data_prep/cleaner.py`
- `HeaderDetector.detect_header_offset(rows: Sequence[Sequence[Any]], max_scan_rows: int = 5) -> int`
- `HeaderDetector.clean_column_names(raw_headers: Sequence[Any]) -> List[str]`
- `VNNormalizer.parse_vn_number(val: Any) -> Optional[float]`
- `VNNormalizer.parse_vn_date(val: Any) -> Optional[str]` (returns ISO `YYYY-MM-DD`)
- `DataCleaner.prune_summary_rows(df: pd.DataFrame, key_id_cols: Optional[List[str]] = None) -> Tuple[pd.DataFrame, int]`
- `DataCleaner.apply_forward_fill(df: pd.DataFrame, target_cols: Optional[List[str]] = None) -> Tuple[pd.DataFrame, bool]`
- `DataCleaner.clean_single_table(table_name: str, df: pd.DataFrame, is_excel: bool = False) -> pd.DataFrame`

### `src/data_prep/lakehouse.py`
- `LakehouseStore.build_shop(business_id: str, raw_tables: Dict[str, pd.DataFrame], overwrite: bool = True) -> Dict[str, Any]`
- `LakehouseStore.create_canonical_views(business_id: str) -> None`
  - Defines `"{business_id}__v_sales"` or context view `"v_sales"`
  - Defines `"{business_id}__v_order_items"` or context view `"v_order_items"`
  - Defines `"{business_id}__v_products"` or context view `"v_products"`
- `LakehouseStore.query(sql: str) -> pd.DataFrame`

### `src/data_prep/invariants.py`
- `DataQualityAuditor.check_row_count_integrity(original_rows: int, cleaned_rows: int, pruned_rows: int, empty_dropped: int) -> Dict[str, Any]`
- `DataQualityAuditor.check_schema_contract(df: pd.DataFrame) -> Dict[str, Any]`
- `DataQualityAuditor.check_zero_summary_leakage(df: pd.DataFrame) -> Dict[str, Any]`
- `DataQualityAuditor.audit_shop(business_id: str, cleaned_dfs: Dict[str, pd.DataFrame], audit_stats: Dict[str, Any]) -> Dict[str, Any]`

## Code Layout
- `src/data_prep/cleaner.py`: Cleaning, normalization, summary pruning, forward fill.
- `src/data_prep/lakehouse.py`: Parquet lakehouse builder, DuckDB session, canonical views.
- `src/data_prep/invariants.py`: Data quality invariant auditor (`DataQualityAuditor`).
- `scripts/build_lakehouse.py`: Lakehouse generation CLI across all 44 shops.
- `scripts/audit_lakehouse.py` / `tests/test_lakehouse.py`: End-to-end 44-shop invariant verification test runner.
