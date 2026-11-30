# E2E Test Infrastructure Specification: Data Preservation & Auditing Suite

## 1. Testing Philosophy & Guiding Principles

The Preprocessing Pipeline for the Zalo Challenge SME data is responsible for transforming raw, heterogeneous, and human-formatted accounting data (Excel `.xlsx`, `.csv`, `.sqlite`) into high-integrity Polars DataFrames and DuckDB analytical views.

Testing this pipeline follows these foundational tenets:

1. **Opaque-Box Requirement Derivation**:
   Tests must treat components as black/opaque boxes, testing observable behavioral contracts rather than internal variable states. Expected outputs are derived strictly from authoritative specifications (`ORIGINAL_REQUEST.md` R1-R4, `PROJECT.md` F1-F14, and domain accounting principles).
2. **Invariant-Driven Verification**:
   - **Zero Unexpected NaN Invariant**: Every row containing a discernable quantity (e.g. `3 quả`, `1 chai`, `2 lốc 6 lon`, `500k`, `1.500.000đ`, `1 hộp 30`) must be parsed to a valid numeric float; NaN is strictly forbidden on extractable values.
   - **Zero False-Positive Row Drop Invariant**: Real business transaction rows (especially rows with valid quantities, unit prices, or child items under merged cells) must NEVER be pruned as summary/garbage rows.
   - **Mass Conservation & Financial Balance Invariant**: In financial tables where summary rows (e.g. `Cộng ngày`, `Tổng cộng`) are pruned, the mathematical sum of the individual transaction line items must equal the pruned summary total within floating point precision (0.001 VND).
   - **Relational Integrity Invariant**: In multi-table relational datasets (e.g. SQLite databases like `biz_123`), foreign key associations between `orders`, `order_items`, and `products` must remain intact without orphan creation or dropped lines.
3. **Adversarial & Fault Injection Hardening**:
   Testing must probe known language and library failure modes:
   - Polars 3-valued boolean logic (`null | False` evaluates to `null`, causing accidental row dropping in `df.filter(~mask)`).
   - Vietnamese diacritics variations, unaccented inputs (`3 qua`, `2 hop`), non-breaking spaces (`\xa0`), and compound retail packaging notations (`1 hộp 30`, `bao 25kg`, `thùng 24 lon`).
   - Merged Excel cells where parent order IDs exist only on the first row, requiring forward-fill before summary pruning to prevent orphaning.
4. **Zero-Dependency Native Execution**:
   Because third-party test runners like `pytest` are not pre-installed in the execution environment, the entire test infrastructure operates seamlessly under Python's standard library `unittest` module via `.venv/Scripts/python.exe -m unittest`.

---

## 2. Feature Inventory & Test Mapping (F1 – F14)

| Feature ID | Feature Name | Target Component / Interface | Verification Tier | Key Invariants Tested |
|:---|:---|:---|:---|:---|
| **F1** | Quantity & Unit Root Cause Documentation | `docs/investigation_quantity_parsing_nan.md` | Tier 1, 4 | Verify documentation of omitted units (`quả`, `lốc`) and failure mechanism. |
| **F2** | 386k Row Filtering False Positive Documentation | `docs/audit_raw_filtering_false_positives.md` | Tier 1, 3, 4 | Audit false positives from Polars 3-valued boolean masking and step ordering. |
| **F3** | Vietnamese Commercial Unit Expansion | `VNNormalizer._UNIT_SUFFIX_PATTERN` / `parse_vn_number` | Tier 1, 2 | Supports `quả`, `lốc`, `bó`, `cục`, `cây`, `bịch`, `can`, `bình`, `hũ`, `túi`, `gói`, `hộp`, `chai`. |
| **F4** | Column-Aware Quantity Fallback | `VNNormalizer.extract_quantity` / `DataCleaner.cast_column_types` | Tier 1, 2 | Extract leading numeric float on quantity columns (`so_luong`, `sl`) regardless of unlisted unit. |
| **F5** | Polars Boolean Mask Bug Fix | `DataCleaner.prune_summary_rows` (`.fill_null(False)`) | Tier 1, 2, 3 | Rows with NULL optional fields must NOT be pruned when evaluating summary masks. |
| **F6** | Pipeline Step Re-ordering | `DataCleaner.clean_table` (Step 2: Ffill, Step 3: Prune) | Tier 1, 3 | Forward-fill merged headers prior to summary pruning so sub-rows are not orphaned or misidentified. |
| **F7** | Summary Keyword Expansion & Targeting | `DataCleaner.prune_summary_rows` | Tier 1, 3 | Include `tổng ngày`, restrict summary search to key identifying columns, protect valid positive qty/price rows. |
| **F8** | Fix Buggy Hardcoded Test Assertions | `tests/test_duckdb_execution.py`, `tests/test_cleaning_invariants.py` | Tier 1, 4 | Ensure test suites assert true invariant numbers rather than corrupted baseline values. |
| **F9** | Non-Tautological Invariant Checks | `zalochallenge.testing.invariants` | Tier 1, 3 | Standalone check functions (`check_zero_unexpected_nan`, `check_row_retention_anomaly`, `check_mass_conservation`). |
| **F10** | Master Data Quality Auditor Engine | `zalochallenge.testing.data_auditor` | Tier 3, 4 | Comprehensive auditor orchestrating all table checks for an SME. |
| **F11** | Automated Report Exporter (MD + JSON) | `zalochallenge.testing.reporting` | Tier 4 | Dual-format reporting for validation audits. |
| **F12** | Standalone Auditing CLI Tool | `scripts/audit_cleaning_quality.py` | Tier 4 | CLI interface supporting `--sme`, `--all`, `--report-md`, `--report-json`. |
| **F13** | Automated Unittest Suite | `tests/test_e2e_requirements.py` & `tests/test_data_quality_suite.py` | Tiers 1–4 | 100% executable under standard `unittest`. |
| **F14** | End-to-End Audit across 30 SMEs | Full Pipeline Execution | Tier 4 | E2E validation against real SME workloads (`biz_107`, `biz_103`, `biz_123`, `biz_110`). |

---

## 3. Four-Tier Test Architecture

The authoritative E2E test suite `tests/test_e2e_requirements.py` is organized into four hierarchical testing tiers:

```
tests/test_e2e_requirements.py
 ├── Tier 1: TestTier1FeatureCoverage
 │    ├── test_f3_vietnamese_retail_unit_parsing ('quả', 'lốc', 'chai', 'hộp', 'bịch', 'can', ...)
 │    ├── test_f4_column_aware_quantity_fallback (leading numeric extraction on qty columns)
 │    ├── test_f5_polars_boolean_mask_null_safety (preventing null-mask row drops)
 │    ├── test_f6_pipeline_step_order_ffill_before_pruning (merged cells preservation)
 │    └── test_f7_summary_keyword_targeting_and_protection (protect rows with qty/price > 0)
 │
 ├── Tier 2: TestTier2BoundaryCornerCases
 │    ├── test_extreme_and_boundary_quantities (0, 0.001, 1000000, negatives)
 │    ├── test_irregular_whitespace_and_unicode_spaces (NBSP \xa0, tabs, multi-spaces)
 │    ├── test_compound_packaging_specifications ('1 hộp 30', 'bao 25kg', 'thùng 24 lon')
 │    ├── test_unaccented_and_mixed_diacritics ('3 qua', '2 loc', '10 hop')
 │    ├── test_all_null_and_sparse_columns (all-null columns dropped, partially-null preserved)
 │    └── test_extreme_size_table_scaling (large batch synthetic dataframe stress)
 │
 ├── Tier 3: TestTier3CrossFeatureInteractions
 │    ├── test_merged_cells_with_varied_units_interaction (ffill + unit expansion)
 │    ├── test_summary_row_adjacent_to_valid_items (summary row pruned, valid items retained)
 │    ├── test_product_name_containing_summary_keywords ('Trà tổng hợp', 'Bánh cộng hòa')
 │    └── test_multi_table_relational_integrity (orders, items, products JOIN preservation)
 │
 └── Tier 4: TestTier4RealWorldSMEWorkloads
      ├── test_scenario_biz_107_retail_unit_preservation ('3 quả' Case 3 in notebook 05)
      ├── test_scenario_biz_103_invoice_line_item_preservation (merged cells + zero row drops)
      ├── test_scenario_biz_123_sqlite_multi_table_integrity (foreign key join consistency)
      └── test_scenario_biz_110_mass_conservation_and_summary_pruning (day revenue balance)
```

---

## 4. Real-World Application Scenarios (SME Mapping)

### Scenario 1: `biz_107` (Retail Groceries & Produce)
- **Challenge**: Produce items sold by pieces (`3 quả`), packs (`2 lốc`), or bundles (`1 bó`).
- **Defect in Baseline**: `VNNormalizer._UNIT_SUFFIX_PATTERN` lacks `quả` and `lốc`, converting `3 quả` into `None` / `NaN`.
- **Expected Invariant**: `3 quả` -> `3.0`, `2 lốc` -> `2.0`, `1 bó` -> `1.0`. All valid lines retain numeric quantities; total quantities accurately aggregate.

### Scenario 2: `biz_103` (Multi-Item Invoices with Merged Cells)
- **Challenge**: Excel exports where Invoice ID, Date, and Customer Name are merged across multiple item rows. Optional notes or discount fields have widespread `NULL`s.
- **Defect in Baseline**: `DataCleaner.prune_summary_rows` runs before `apply_forward_fill`, and summary mask evaluates to `null` due to missing `.fill_null(False)`. Result: secondary item lines get dropped as false positives.
- **Expected Invariant**: All item rows under an invoice retain their parent invoice ID and date; 0% false positive drop rate; row count strictly matches non-empty data rows.

### Scenario 3: `biz_123` (Relational SQLite ERP Database)
- **Challenge**: 17 relational tables (`orders`, `order_items`, `products`, etc.) requiring join integrity.
- **Defect in Baseline**: Aggressive string-cleaning or row filtering on child tables creates orphaned foreign keys.
- **Expected Invariant**: Relational integrity is preserved: every `order_item` links to a valid `order` and `product`; line item sum equals master order total.

### Scenario 4: `biz_110` (Restaurant / Cafe POS Daily Logs)
- **Challenge**: Daily accounting logs with periodic `Cộng ngày` and `Tổng cộng` summary lines interspersed among individual bill records.
- **Defect in Baseline**: Pruning must accurately remove all 429 `Cộng ngày` rows without removing any customer order rows that have missing optional columns.
- **Expected Invariant**: Exactly 429 summary rows pruned; Day 1 (2025-05-01) bill sum equals exactly `5,786,000 VND` across all individual orders.

---

## 5. Coverage Thresholds & Quality Invariants

| Invariant Metric | Requirement Threshold | Description |
|:---|:---|:---|
| **Unexpected NaN Rate** | **0.00%** | Zero `NaN` values produced when parsing non-empty, extractable quantity strings. |
| **False Positive Row Drop** | **0.00%** | Zero valid business transaction rows pruned during cleaning. |
| **Summary Pruning Recall** | **100.00%** | All genuine summary/total rows (`Cộng ngày`, `Tổng cộng`, `Grand Total`) identified and removed. |
| **Mass Balance Discrepancy** | **< 0.001 VND** | Difference between pruned day summary totals and sum of cleaned item rows must be zero. |
| **Test Execution Reliability** | **100% Deterministic** | Runs under standard Python 3.12 `unittest` without external daemon or flaky timing. |

---

## 6. Test Runner & Diagnostic Commands

Run all E2E requirement tests:
```powershell
& .\.venv\Scripts\python.exe -m unittest tests/test_e2e_requirements.py -v
```

Run specific tier tests:
```powershell
# Tier 1: Feature Coverage
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier1FeatureCoverage -v

# Tier 2: Boundary & Corner Cases
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier2BoundaryCornerCases -v

# Tier 3: Cross-Feature Interactions
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier3CrossFeatureInteractions -v

# Tier 4: Real-World SME Workload Scenarios
& .\.venv\Scripts\python.exe -m unittest tests.test_e2e_requirements.TestTier4RealWorldSMEWorkloads -v
```

Discover and run all project tests:
```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
